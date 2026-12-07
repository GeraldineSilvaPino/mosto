"""
Router de Inventario de Hardware y Device Hub IoT.
Gestiona el estado en vivo de microcontroladores (ESP32/ESP8266), registro y vinculación con cubas.
"""
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError

import os
from app.simulation.assigned import fixed_devices
from app.models import Bodega
from app.services.telemetry_v2 import aware as utc_aware
from app.services.access import business_db
from app.models import (
    Dispositivo,
    ModeloDispositivo,
    AsignacionDispositivo,
    Cuba,
    TelemetriaEstadoNodo,
    LecturaTelemetria,
    EmpresaCliente
)
from app.schemas import (
    DispositivoOut,
    DispositivoVincularIn,
    DispositivoDesvincularIn,
    DispositivoCreateIn, DispositivoEdicionIn
)

router = APIRouter(prefix="/api/dispositivos", tags=["Device Hub e Inventario IoT"])


def _formatear_tiempo_relativo(delta_segundos: float) -> str:
    """Retorna una cadena legible en español para la última telemetría."""
    if delta_segundos < 60:
        return f"Hace {max(1, int(delta_segundos))} seg"
    elif delta_segundos < 3600:
        return f"Hace {int(delta_segundos // 60)} min"
    elif delta_segundos < 86400:
        return f"Hace {int(delta_segundos // 3600)} h"
    else:
        return f"Hace {int(delta_segundos // 86400)} d"


def _evaluar_calidad_senal(rssi: Optional[int]) -> str:
    """Determina la calidad de enlace Wi-Fi en función del valor RSSI en dBm."""
    if rssi is None or rssi == 0:
        return "none"
    if rssi >= -60:
        return "excellent"
    elif rssi >= -72:
        return "good"
    elif rssi >= -85:
        return "weak"
    else:
        return "none"


def _inventario(db):
    estado = (select(TelemetriaEstadoNodo.id).where(TelemetriaEstadoNodo.dispositivo_id == Dispositivo.id)
        .order_by(TelemetriaEstadoNodo.timestamp.desc(), TelemetriaEstadoNodo.id.desc())
        .limit(1).correlate(Dispositivo).scalar_subquery())
    lectura = (select(LecturaTelemetria.id).where(LecturaTelemetria.dispositivo_id == Dispositivo.id)
        .order_by(LecturaTelemetria.timestamp.desc(), LecturaTelemetria.id.desc())
        .limit(1).correlate(Dispositivo).scalar_subquery())
    return (db.query(Dispositivo, AsignacionDispositivo, TelemetriaEstadoNodo, LecturaTelemetria,
                     Dispositivo.id.in_(fixed_devices()))
        .select_from(Dispositivo)
        .outerjoin(AsignacionDispositivo, and_(AsignacionDispositivo.dispositivo_id == Dispositivo.id,
                                               AsignacionDispositivo.activo.is_(True),
                                               AsignacionDispositivo.desasignado_en.is_(None)))
        .outerjoin(TelemetriaEstadoNodo, TelemetriaEstadoNodo.id == estado)
        .outerjoin(LecturaTelemetria, LecturaTelemetria.id == lectura)
        .options(joinedload(Dispositivo.modelo), joinedload(AsignacionDispositivo.cuba)))


def _mapear_dispositivo_out(d, asignacion_activa, ultimo_estado_nodo, ultima_lectura, fijo=False) -> DispositivoOut:
    cuba_asignada = asignacion_activa.cuba if asignacion_activa else None

    # Determinar la marca temporal más reciente de conexión
    timestamps_conexion = [d.ultima_recepcion] if d.ultima_recepcion else []
    if ultimo_estado_nodo and ultimo_estado_nodo.timestamp:
        timestamps_conexion.append(ultimo_estado_nodo.timestamp)
    if ultima_lectura and ultima_lectura.timestamp:
        timestamps_conexion.append(ultima_lectura.timestamp)

    ultima_conexion = d.ultima_recepcion or (max(timestamps_conexion) if timestamps_conexion else None)

    # 4. Cálculo dinámico de estado en línea: si now() - ultima_conexion > 120s -> 'offline'
    ahora_utc = datetime.now(timezone.utc)
    status = "offline"
    status_label = "Desconectado"
    last_telemetry_str = "Sin transmisiones"

    if ultima_conexion:
        if ultima_conexion.tzinfo is None:
            ts_aware = ultima_conexion.replace(tzinfo=timezone.utc)
        else:
            ts_aware = ultima_conexion

        delta_seg = (ahora_utc - ts_aware).total_seconds()
        last_telemetry_str = _formatear_tiempo_relativo(delta_seg)

        if delta_seg <= (600 if d.origen else 120):
            status = "online"
            status_label = "En Línea"
        else:
            status = "offline"
            status_label = "Desconectado"

    if fijo and cuba_asignada and cuba_asignada.estado_operativo == "disponible":
        status, status_label = "standby", "En espera de fermentación"

    # Si el estado administrativo de la BD es mantención, prevalece
    if d.estado == "mantencion":
        status = "maintenance"
        status_label = "En Mantención"
    elif d.estado == "inactivo":
        status = "inactive"
        status_label = "Inactivo"

    # 5. Sensor y Fuente de Energía
    tipo_str = (d.tipo_dispositivo or "").upper()
    if "FLOTADOR" in tipo_str or "MPU" in tipo_str or "TILT" in tipo_str or "INCLINOMETRO" in tipo_str:
        sensor_type = "MPU-6050"
        sensor_label = "Inclinómetro Giroscopio MPU-6050"
    elif "PH" in tipo_str:
        sensor_type = "PH-4502C"
        sensor_label = "Sonda de pH Analógica PH-4502C"
    elif "DUAL" in tipo_str:
        sensor_type = "DUAL"
        sensor_label = "Temperatura e inclinación"
    elif "DS18B20" in tipo_str or "TERM" in tipo_str:
        sensor_type = "DS18B20"
        sensor_label = "Sonda Térmica Estanco DS18B20"
    else:
        sensor_type = d.tipo_dispositivo or "desconocido"
        sensor_label = d.tipo_dispositivo or "Sin tipo registrado"

    bateria_val = int(ultimo_estado_nodo.bateria_pct) if (ultimo_estado_nodo and ultimo_estado_nodo.bateria_pct is not None) else None
    rssi_val = int(ultimo_estado_nodo.rssi_dbm) if (ultimo_estado_nodo and ultimo_estado_nodo.rssi_dbm is not None) else None
    qual_val = _evaluar_calidad_senal(rssi_val)

    modelo_nombre = d.modelo.modelo if d.modelo else "Sin modelo"
    values = []
    if ultima_lectura is not None:
        if ultima_lectura.temp_mosto is not None:
            values.append(f"{float(ultima_lectura.temp_mosto):.2f} °C")
        if ultima_lectura.brix is not None:
            values.append(f"{float(ultima_lectura.brix):.2f} °Bx aparente")


    return DispositivoOut(
        id=d.id, estado=d.estado, asignacion_id=asignacion_activa.id if asignacion_activa else None,
        code=f"DEV-{d.id:02d}",
        name=f"ESP32 fijo · {cuba_asignada.codigo}" if fijo and cuba_asignada else f"Nodo {sensor_type} ({cuba_asignada.codigo if cuba_asignada else 'Sin Asignar'})",
        mac=d.mac_address,
        model=modelo_nombre,
        sensorType=sensor_type,
        fixedInstallation=bool(fijo and cuba_asignada),
        sensorLabel="Temperatura, °Brix y pH" if fijo and cuba_asignada else sensor_label,
        assignedCubaId=cuba_asignada.id if cuba_asignada else None,
        assignedCubaCode=cuba_asignada.codigo if cuba_asignada else None,
        assignedCubaName=f"Cuba {cuba_asignada.codigo}" if cuba_asignada else None,
        status=status,
        statusLabel=status_label,
        signalRssi=rssi_val,
        signalQuality=qual_val,
        powerSource="battery" if bateria_val is not None else "unknown",
        batteryLevel=bateria_val,
        batteryVoltage=ultimo_estado_nodo.bateria_volt if ultimo_estado_nodo else None,
        networkState=ultimo_estado_nodo.estado_red if ultimo_estado_nodo else None,
        statusObservedAt=utc_aware(ultimo_estado_nodo.timestamp) if ultimo_estado_nodo else None,
        firmware=d.firmware_version,
        lastTelemetry=last_telemetry_str,
        ultima_conexion=ultima_conexion,
        source=d.origen,
        lastReadingValue=" / ".join(values) if values else "Sin medición válida"
    )


@router.get("", response_model=List[DispositivoOut], summary="Listar inventario de dispositivos IoT")
def listar_dispositivos(
    cuba_id: Optional[int] = Query(None, description="Filtrar por cuba asignada"),
    status: Optional[str] = Query(None, description="Filtrar por estado: 'online', 'offline', 'maintenance'"),
    db: Session = Depends(business_db("devices"))
):
    """
    Lista todos los dispositivos microcontroladores registrados con su estado telemétrico
    dinámico (online si transmitió en los últimos 120s, de lo contrario offline).
    """
    query = _inventario(db)
    if cuba_id is not None:
        query = query.filter(AsignacionDispositivo.cuba_id == cuba_id)
    resultado = [_mapear_dispositivo_out(*fila) for fila in query.order_by(Dispositivo.id)]

    if status is not None:
        resultado = [r for r in resultado if r.status == status]

    return resultado


@router.post("", response_model=DispositivoOut, status_code=status.HTTP_201_CREATED, summary="Registrar nuevo dispositivo IoT")
def crear_dispositivo(payload: DispositivoCreateIn, db: Session = Depends(business_db("devices"))):
    """
    Registra un nuevo microcontrolador ESP32/ESP8266 en la base de datos
    y opcionalmente lo vincula a una cuba de fermentación.
    """
    mac_clean = payload.mac.strip().upper()
    existente = db.query(Dispositivo).filter(func.upper(Dispositivo.mac_address) == mac_clean).first()
    if existente:
        raise HTTPException(
            status_code=400,
            detail=f"Ya existe un dispositivo registrado con la dirección MAC '{mac_clean}'."
        )

    # Models are shared catalogs, provisioned outside tenant CRUD.
    if payload.modelId is not None:
        modelo = db.get(ModeloDispositivo, payload.modelId)
    else:
        nombre_modelo = payload.model or "ESP32-WROOM-32D"
        modelo = db.query(ModeloDispositivo).filter(func.lower(ModeloDispositivo.modelo) == nombre_modelo.lower()).first()
    if modelo is None:
        raise HTTPException(409, "Modelo no aprovisionado en el catálogo")
    cuba = None
    if payload.cubaId is not None:
        if payload.estado != "activo":
            raise HTTPException(409, "Solo se puede asignar un dispositivo activo")
        try:
            cuba_id = int(payload.cubaId)
        except (TypeError, ValueError):
            raise HTTPException(422, "Identificador de cuba inválido")
        cuba = db.query(Cuba).filter_by(id=cuba_id).first()
        if cuba is None:
            raise HTTPException(404, "Cuba no encontrada")
    if cuba is not None:
        _comprobar_destino(db, cuba)
    nuevo_dispositivo = Dispositivo(
        mac_address=mac_clean, tipo_dispositivo=payload.sensorType,
        firmware_version=payload.firmware or None, estado=payload.estado,
        empresa_id=db.info["access"].company_id, modelo_id=modelo.id)
    try:
        db.add(nuevo_dispositivo)
        db.flush()
        if cuba is not None:
            db.add(AsignacionDispositivo(dispositivo_id=nuevo_dispositivo.id,
                                        cuba_id=cuba.id, activo=True))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "No se pudo registrar el dispositivo con los datos proporcionados")
    db.refresh(nuevo_dispositivo)
    return obtener_dispositivo(nuevo_dispositivo.id, db)


@router.get("/{dispositivo_id}", response_model=DispositivoOut, summary="Obtener detalle de un dispositivo")
def obtener_dispositivo(dispositivo_id: int, db: Session = Depends(business_db("devices"))):
    """Retorna el estado detallado y última telemetría de un dispositivo IoT."""
    fila = _inventario(db).filter(Dispositivo.id == dispositivo_id).first()
    if not fila:
        raise HTTPException(status_code=404, detail=f"Dispositivo con ID {dispositivo_id} no encontrado")
    return _mapear_dispositivo_out(*fila)


def _bloquear_dispositivo(db, ident):
    equipo = db.query(Dispositivo).filter_by(id=ident).with_for_update().first()
    if equipo is None or db.query(Dispositivo.id).filter_by(id=ident).first() is None:
        raise HTTPException(404, "Dispositivo no encontrado")
    return equipo


def _asignacion_actual(db, ident):
    return db.query(AsignacionDispositivo).filter_by(dispositivo_id=ident, activo=True).one_or_none()


def _proteger_instalacion(db, equipo):
    if db.query(Dispositivo.id).filter(Dispositivo.id == equipo.id, Dispositivo.id.in_(fixed_devices())).first():
        raise HTTPException(409, "El ESP32 está instalado permanentemente en su cuba")


def _comprobar_destino(db, cuba):
    base = os.getenv("MOSTO_DEMO_WAREHOUSE", "")
    if base.isdigit() and db.query(Bodega.id).filter_by(id=int(base), empresa_id=cuba.bodega.empresa_id).first():
        raise HTTPException(409, "Esta cuba recibe su ESP32 automáticamente")
    if db.query(AsignacionDispositivo.id).join(Dispositivo).filter(
        AsignacionDispositivo.cuba_id == cuba.id, AsignacionDispositivo.activo,
        Dispositivo.id.in_(fixed_devices())).first():
        raise HTTPException(409, "La cuba ya tiene un ESP32 fijo")


def _cerrar_asignacion(asignacion):
    fin = datetime.now(timezone.utc)
    inicio = asignacion.asignado_en
    if inicio.tzinfo is None:
        inicio = inicio.replace(tzinfo=timezone.utc)
    if fin <= inicio:
        raise HTTPException(409, "El cierre debe ser posterior al inicio de la asignación")
    asignacion.activo = False
    asignacion.desasignado_en = fin


@router.patch("/{dispositivo_id}", response_model=DispositivoOut)
def editar_dispositivo(dispositivo_id: int, payload: DispositivoEdicionIn, db: Session = Depends(business_db("devices"))):
    equipo = _bloquear_dispositivo(db, dispositivo_id)
    _proteger_instalacion(db, equipo)
    if payload.estado != "activo":
        actual = _asignacion_actual(db, equipo.id)
        if actual:
            if payload.confirmar_asignacion_id != actual.id:
                raise HTTPException(409, "Actualiza la ficha y confirma el cierre de la asignación vigente")
            _cerrar_asignacion(actual)
    equipo.estado = payload.estado
    equipo.firmware_version = payload.firmware or None
    db.commit()
    return obtener_dispositivo(dispositivo_id, db)


@router.post("/vincular", response_model=DispositivoOut, summary="Vincular dispositivo a una cuba")
def vincular_dispositivo(payload: DispositivoVincularIn, db: Session = Depends(business_db("devices"))):
    """Vincula un dispositivo a una cuba."""
    d = _bloquear_dispositivo(db, payload.dispositivo_id)
    if d.estado != "activo":
        raise HTTPException(409, "Solo se puede asignar un dispositivo activo")

    c = db.query(Cuba).filter(Cuba.id == payload.cuba_id).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Cuba con ID {payload.cuba_id} no encontrada")

    if c.bodega and c.bodega.empresa_id != d.empresa_id:
        raise HTTPException(
            status_code=400,
            detail=f"Inconsistencia de empresa: la cuba pertenece a la bodega {c.bodega_id} (empresa {c.bodega.empresa_id}), mientras que el dispositivo pertenece a la empresa {d.empresa_id}."
        )

    if _asignacion_actual(db, d.id):
        raise HTTPException(409, "Desvincula el dispositivo antes de asignarlo a otra cuba")
    _comprobar_destino(db, c)
    nueva_asignacion = AsignacionDispositivo(
        dispositivo_id=d.id,
        cuba_id=c.id,
        activo=True,
        asignado_en=datetime.now(timezone.utc),
        desasignado_en=None
    )
    db.add(nueva_asignacion)
    db.commit()
    db.refresh(d)

    return obtener_dispositivo(d.id, db)


@router.post("/desvincular", response_model=DispositivoOut, summary="Desvincular dispositivo de su cuba actual")
def desvincular_dispositivo(payload: DispositivoDesvincularIn, db: Session = Depends(business_db("devices"))):
    """Libera un dispositivo cerrando su asignación activa."""
    d = _bloquear_dispositivo(db, payload.dispositivo_id)
    _proteger_instalacion(db, d)
    actual = _asignacion_actual(db, d.id)
    if actual:
        _cerrar_asignacion(actual)
    db.commit()
    db.refresh(d)

    return obtener_dispositivo(d.id, db)
