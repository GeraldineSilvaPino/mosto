"""Device-key HTTP ingress; JWT and shared demo keys do not authorize ingestion."""
from typing import Annotated
from fastapi import APIRouter, Body, Depends, HTTPException, Header, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.telemetry_v2 import ingest, accepted, authenticate_device, utc_now, aware, MAX_FUTURE_SKEW
from app.services.access import business_db
from app.telemetry_contract import TelemetryV2, TelemetryAccepted, EstadoNodoV2
from app.models import MensajeTelemetria, CalibracionDispositivo, TelemetriaEstadoNodo

ingest_router = APIRouter(prefix="/api/v2/telemetria", tags=["Telemetría v2"])
audit_router = APIRouter(prefix="/api/v2/telemetria", tags=["Auditoría de telemetría"])


@ingest_router.get("/configuracion/{device_id}/{calibration_id}")
def emitter_configuration(device_id: int, calibration_id: int, response: Response,
                          device_key: str | None = Header(default=None, alias="X-Mosto-Device-Key"),
                          db: Session = Depends(get_db)):
    from fastapi import HTTPException
    device, _ = authenticate_device(db, device_key, device_id, utc_now())
    calibration = db.query(CalibracionDispositivo).filter_by(id=calibration_id, dispositivo_id=device.id).first()
    if calibration is None or calibration.revocada_en is not None:
        raise HTTPException(409, "Calibración no disponible")
    response.headers["Cache-Control"] = "no-store"
    return {"device_id": device.id, "source": device.origen, "calibration_id": calibration.id,
            "simulation": calibration.parametros.get("simulation"),
            "simulation_clock": calibration.parametros.get("simulation_clock"),
            "emitter_faults": calibration.parametros.get("emitter_faults")}


@ingest_router.post("", response_model=TelemetryAccepted, status_code=201)
def receive(payload: TelemetryV2, response: Response,
            device_key: str | None = Header(default=None, alias="X-Mosto-Device-Key"),
            db: Session = Depends(get_db)):
    result = ingest(db, payload, device_key)
    response.status_code = 200 if result.duplicate else 201
    response.headers["Cache-Control"] = "no-store"
    return result


@ingest_router.post("/estado", status_code=201)
def recibir_estado(payload: EstadoNodoV2, response: Response,
                   device_key: str | None = Header(default=None, alias="X-Mosto-Device-Key"),
                   db: Session = Depends(get_db)):
    recibido = utc_now()
    dispositivo, _ = authenticate_device(db, device_key, payload.device_id, recibido)
    instante = aware(payload.observed_at)
    if instante > recibido + MAX_FUTURE_SKEW:
        raise HTTPException(422, "La observación supera la tolerancia de reloj")
    datos = dict(bateria_pct=payload.battery_pct, bateria_volt=payload.battery_voltage,
                 rssi_dbm=payload.rssi_dbm, estado_red=payload.network_state)
    def existente():
        return db.query(TelemetriaEstadoNodo).filter_by(dispositivo_id=payload.device_id, timestamp=instante).first()

    def confirmar_reenvio(fila):
        guardados = {k: getattr(fila, k) for k in datos} if fila else {}
        if guardados.get("bateria_volt") is not None:
            guardados["bateria_volt"] = float(guardados["bateria_volt"])
        if guardados != datos:
            raise HTTPException(409, "Existe un reporte distinto para ese instante")
        response.status_code = 200
        return {"id": fila.id, "duplicado": True}

    anterior = existente()
    if anterior:
        return confirmar_reenvio(anterior)
    fila = TelemetriaEstadoNodo(dispositivo_id=dispositivo.id, timestamp=instante, **datos)
    db.add(fila)
    dispositivo.ultima_recepcion = recibido
    try:
        db.flush()
        ident = fila.id
        db.commit()
    except IntegrityError:
        db.rollback()
        return confirmar_reenvio(existente())
    return {"id": ident, "duplicado": False}


@ingest_router.post("/historial-simulado")
def simulated_history(packets: Annotated[list[TelemetryV2], Body(min_length=1, max_length=100)],
                      device_key: str | None = Header(default=None, alias="X-Mosto-Device-Key"),
                      db: Session = Depends(get_db)):
    from app.services.simulation_history import restore_history
    return restore_history(db, packets, device_key)


@audit_router.get("/{message_id}", response_model=TelemetryAccepted)
def get_receipt(message_id: int, response: Response, db: Session = Depends(business_db("operations"))):
    from fastapi import HTTPException
    message = db.query(MensajeTelemetria).filter_by(id=message_id).first()
    if message is None:
        raise HTTPException(404, "Mensaje no encontrado")
    response.headers["Cache-Control"] = "no-store"
    return accepted(message)
