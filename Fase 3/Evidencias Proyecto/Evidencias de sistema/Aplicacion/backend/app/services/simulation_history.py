"""Restore late synthetic readings behind a live v2 watermark in one transaction."""
from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app import models as m
from app.simulation.model import SimulationSpec
from app.services.telemetry_v2 import (
    DELAY_THRESHOLD, _validate_trajectory_sample, authenticate_device, aware,
    evaluate_channels, payload_identity, utc_now,
)


def restore_history(db, packets, token):
    first, last = packets[0], packets[-1]
    now = utc_now()
    device, credential = authenticate_device(db, token, first.device_id, now)
    if device.origen != "simulado":
        raise HTTPException(403, "Solo se puede recuperar historial simulado")
    calibration = db.query(m.CalibracionDispositivo).filter_by(
        id=first.calibration_id, dispositivo_id=device.id).first()
    if (not calibration or calibration.metodo != "synthetic_identity" or calibration.revocada_en
            or not calibration.parametros.get("simulation")
            or calibration.parametros.get("simulation_clock") or calibration.parametros.get("emitter_faults")):
        raise HTTPException(409, "Se requiere una trayectoria ordinaria vigente")
    spec = SimulationSpec.model_validate(calibration.parametros["simulation"])
    for offset, packet in enumerate(packets):
        if (packet.sequence != first.sequence + offset or packet.device_id != device.id
                or packet.boot_id != first.boot_id or packet.calibration_id != calibration.id):
            raise HTTPException(422, "Se requiere un tramo consecutivo del mismo emisor")
        _validate_trajectory_sample(spec, packet)
    start, end = first.observed_at, last.observed_at
    if start < aware(calibration.valida_desde) or (calibration.valida_hasta and end >= aware(calibration.valida_hasta)):
        raise HTTPException(409, "El tramo está fuera de la calibración")
    watermark = db.query(m.MensajeTelemetria).filter_by(dispositivo_id=device.id,
        boot_id=str(first.boot_id), calibracion_id=calibration.id, fermentacion_id=spec.process_id,
        origen="simulado").filter(m.MensajeTelemetria.observado_en > end).first()
    if watermark is None:
        raise HTTPException(409, "El tramo debe preceder a una muestra ya recibida de la misma trayectoria")
    assignments = db.query(m.AsignacionDispositivo).filter(m.AsignacionDispositivo.dispositivo_id == device.id,
        m.AsignacionDispositivo.asignado_en <= end, or_(m.AsignacionDispositivo.desasignado_en.is_(None),
        m.AsignacionDispositivo.desasignado_en > start)).all()
    if len(assignments) != 1 or assignments[0].id != watermark.asignacion_id or aware(assignments[0].asignado_en) > start:
        raise HTTPException(409, "Asignación no continua")
    tank = db.query(m.Cuba).filter_by(id=assignments[0].cuba_id).with_for_update().one()
    if not db.query(m.Bodega.id).filter_by(id=tank.bodega_id, empresa_id=device.empresa_id).first():
        raise HTTPException(409, "Bodega ajena al dispositivo")
    processes = db.query(m.ProcesoFermentacion).filter(m.ProcesoFermentacion.cuba_id == tank.id,
        m.ProcesoFermentacion.fecha_inicio <= end, or_(m.ProcesoFermentacion.fecha_real_fin.is_(None),
        m.ProcesoFermentacion.fecha_real_fin > start)).all()
    if (len(processes) != 1 or processes[0].id != spec.process_id or
            aware(processes[0].fecha_inicio) != spec.process_start or
            (processes[0].fecha_real_fin and aware(processes[0].fecha_real_fin) <= end) or
            (assignments[0].desasignado_en and aware(assignments[0].desasignado_en) <= end)):
        raise HTTPException(409, "El tramo no pertenece por completo al proceso")
    existing = {msg.secuencia: msg for msg in db.query(m.MensajeTelemetria).filter_by(
        dispositivo_id=device.id, boot_id=str(first.boot_id)).filter(
        m.MensajeTelemetria.secuencia.between(first.sequence, last.sequence)).all()}
    pending = []
    for packet in packets:
        raw, digest = payload_identity(packet)
        saved = existing.get(packet.sequence)
        if saved:
            if saved.payload_hash != digest:
                raise HTTPException(409, "Conflicto con una secuencia ya recibida")
            continue
        temp, tq, brix, bq, diagnostics = evaluate_channels(device, packet, calibration, packet.observed_at)
        if tq != "good" or bq != "good" or not -999.99 <= brix <= 999.99:
            raise HTTPException(422, "La recuperación rápida requiere canales válidos")
        reading = m.LecturaTelemetria(dispositivo_id=device.id, fermentacion_id=spec.process_id,
            timestamp=packet.observed_at, temp_mosto=temp, brix=brix, ph=packet.ph, densidad_sg=packet.density_sg,
            origen_dato="v2_simulado", lectura_valida=True)
        msg = m.MensajeTelemetria(dispositivo_id=device.id, credencial_id=credential.id,
            boot_id=str(packet.boot_id), secuencia=packet.sequence, observado_en=packet.observed_at,
            recibido_en=now, origen="simulado", payload_hash=digest, payload=raw,
            asignacion_id=assignments[0].id, fermentacion_id=spec.process_id, calibracion_id=calibration.id,
            temperatura=temp, brix=brix, calidad_temperatura=tq, calidad_brix=bq, diagnosticos=diagnostics,
            fuera_de_orden=True, retrasado=now-packet.observed_at > DELAY_THRESHOLD)
        pending.append((reading, msg))
        existing[packet.sequence] = msg
    try:
        db.add_all([reading for reading, _ in pending])
        db.flush()
        for reading, msg in pending:
            msg.lectura_id = reading.id
            db.add(msg)
        db.flush()
        ids = [existing[packet.sequence].id for packet in packets]
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Conflicto al guardar el historial")
    return {"device_id": first.device_id, "boot_id": str(first.boot_id), "process_id": spec.process_id,
            "first_sequence": first.sequence, "message_ids": ids}
