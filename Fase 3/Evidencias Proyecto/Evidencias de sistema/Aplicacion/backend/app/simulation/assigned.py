"""Permanent simulated hardware, with measurements scoped to the open lot."""
from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from app import models as m
from app.services.telemetry_v2 import aware, ingest, token_hash, utc_now
from app.simulation.model import SimulationSpec, Trajectory
from app.telemetry_contract import CalibrationCreate, TelemetryV2

FIRMWARE = "mosto-esp32-demo-1"


def fixed_devices():
    from sqlalchemy import select
    return select(m.CalibracionDispositivo.dispositivo_id).where(
        m.CalibracionDispositivo.version == FIRMWARE,
        m.CalibracionDispositivo.metodo == "synthetic_identity")



class AssignedSpec(SimulationSpec):
    # Attached devices continue sampling until the operator closes the lot.
    duration_hours: int


def provision_tank(db, tank_id, state):
    """Adopt the installed hardware, or install one device under the tank lock."""
    from app.services.access import activate_web_role
    from scripts.simulate_assigned import load_key
    warehouse_id, company = (db.query(m.Cuba.bodega_id, m.Bodega.empresa_id)
                             .join(m.Bodega).filter(m.Cuba.id == tank_id).one())
    activate_web_role(db, company)
    tank = db.query(m.Cuba).filter_by(id=tank_id).with_for_update().one()
    assignment = db.query(m.AsignacionDispositivo).filter_by(cuba_id=tank.id, activo=True).one_or_none()
    device = db.get(m.Dispositivo, assignment.dispositivo_id) if assignment else None
    if device and (device.origen != "simulado" or device.empresa_id != company):
        raise ValueError(f"Revisar equipo instalado en {tank.codigo}")
    # Preserve the pre-existing DEV-27 key, calibration, assignment and boot identity.
    old_mac = "02:DE:" + ":".join(f"{b:02X}" for b in company.to_bytes(4, "big"))
    directory = state if device and device.mac_address == old_mac else state / f"tank-{tank.id}"
    token = load_key(directory)
    ident = token.split(".")[1]
    if device:
        credential = db.get(m.CredencialDispositivo, ident)
        if credential:
            if credential.dispositivo_id != device.id or credential.token_hash != token_hash(token):
                raise ValueError(f"Credencial incompatible en {tank.codigo}")
            return device.id, token
        if db.query(m.CalibracionDispositivo.id).filter_by(dispositivo_id=device.id, version=FIRMWARE).first():
            raise ValueError(f"Restaurar la clave persistente de {tank.codigo}")
    actor = (db.query(m.Usuario).join(m.UsuarioBodega).join(m.Rol)
             .filter(m.UsuarioBodega.bodega_id == warehouse_id, m.Rol.codigo == "admin",
                     m.Usuario.activo.is_(True), m.Usuario.empresa_id == company)
             .order_by(m.Usuario.id).first())
    if not actor:
        raise ValueError(f"Falta administrador en la bodega {warehouse_id}")
    now = utc_now()
    if not device:
        model = db.query(m.ModeloDispositivo).filter(m.ModeloDispositivo.modelo.ilike("%ESP32%")).order_by(m.ModeloDispositivo.id).first()
        if not model:
            raise ValueError("Falta el modelo ESP32")
        mac = "02:CF:" + ":".join(f"{b:02X}" for b in tank.id.to_bytes(4, "big"))
        device = m.Dispositivo(empresa_id=company, modelo_id=model.id, mac_address=mac,
                               tipo_dispositivo="DUAL", firmware_version=FIRMWARE, estado="activo", origen="simulado")
        db.add(device)
        db.flush()
        db.add(m.AsignacionDispositivo(cuba_id=tank.id, dispositivo_id=device.id, asignado_en=now, activo=True))
    params = CalibrationCreate(method="synthetic_identity", version=FIRMWARE, valid_from=now)
    db.add(m.CalibracionDispositivo(dispositivo_id=device.id, version=FIRMWARE, metodo=params.method,
                                    parametros=params.model_dump(mode="json"), valida_desde=now, creada_en=now, creada_por=actor.id))
    db.add(m.CredencialDispositivo(id=ident, dispositivo_id=device.id, token_hash=token_hash(token),
                                   etiqueta=f"ESP32 fijo {tank.codigo}", creada_en=now,
                                   expira_en=now + timedelta(days=365), creada_por=actor.id))
    db.flush()
    return device.id, token


def emit_due(db, device_id, token, now=None):
    now = now or utc_now()
    # Same lock order as ingestion. Closing a lot locks its tank, unlinking locks its device.
    if not db.query(m.AsignacionDispositivo.id).filter_by(dispositivo_id=device_id, activo=True).first():
        return
    device = db.query(m.Dispositivo).filter_by(id=device_id, origen="simulado",
                                               estado="activo").with_for_update().one_or_none()
    if device is None:
        raise RuntimeError(f"Equipo {device_id} inactivo o sin permiso de emisión")
    assignment = db.query(m.AsignacionDispositivo).filter_by(dispositivo_id=device_id, activo=True).one_or_none()
    if assignment is None:
        return
    tank = db.query(m.Cuba).filter_by(id=assignment.cuba_id).with_for_update().one()
    process = db.query(m.ProcesoFermentacion).filter_by(cuba_id=tank.id).filter(m.ProcesoFermentacion.abierto).one_or_none()
    if process is None or process.brix_inicial is None:
        return
    cal = db.query(m.CalibracionDispositivo).filter_by(dispositivo_id=device_id, version=FIRMWARE,
                                                       revocada_en=None).one_or_none()
    if cal is None:
        return
    start = aware(process.fecha_inicio)
    anchor = max(start, aware(assignment.asignado_en), aware(cal.valida_desde))
    if now < anchor:
        return
    cadence = 300
    sequence = int((now - anchor).total_seconds() // cadence)
    observed = anchor + timedelta(seconds=sequence * cadence)
    boot = str(uuid5(NAMESPACE_URL, f"mosto/esp32/{device_id}/{assignment.id}/{process.id}"))
    if db.query(m.MensajeTelemetria.id).filter_by(dispositivo_id=device_id, boot_id=boot, secuencia=sequence).first():
        return
    # Sampling begins on attachment; the wine's age still starts at the lot's start time.
    age = int((observed - start).total_seconds() // cadence)
    spec = AssignedSpec(process_id=process.id, process_start=start, seed=process.id % (2**31),
                          initial_brix=float(process.brix_inicial), scenario="healthy", duration_hours=max(24, age // 12 + 1))
    curve = Trajectory(spec)
    sample = curve.sample(age)
    packet = TelemetryV2(schema_version=2, device_id=device_id, boot_id=boot, sequence=sequence,
                         observed_at=observed, calibration_id=cal.id,
                         temperature_c={"quality": "good", "value": sample["temperature_c"]},
                         brix_apparent={"quality": "good", "value": sample["brix_apparent"]},
                         ph=curve.ph(age, 3.50))
    return ingest(db, packet, token)
