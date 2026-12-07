"""
Router de Cubas para consulta del Frontend (Dashboard, CubaDetail).
Controlador REST para monitoreo en tiempo real y curvas de fermentación.
"""
from typing import List, Optional
from datetime import datetime, timedelta, timezone
import random
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, desc, func, or_, select
from pydantic import AwareDatetime

from app.simulation.assigned import fixed_devices
from app.database import settings
from app.services.demo_access import require_demo_mode, require_legacy_tank
from app.services.access import business_db
from app.models import (
    Bodega,
    Cuba,
    TipoMaterialCuba,
    AjustePerfilProceso,
    PerfilFermentacion,
    ProcesoFermentacion,
    LecturaTelemetria,
    EventoAlerta,
    Dispositivo,
    AsignacionDispositivo,
    EmpresaCliente,
    ModeloDispositivo
)
from app.models import MensajeTelemetria
from app.schemas import CubaEstadoIn, CubaCreateIn, CubaOut, LecturaOut, HistoricoCubaOut, MLPredictionOut, SimulacionAnomaliaOut
from app.services.ml_service import evaluar_riesgo_parada_cuba, evaluar_proceso_cinetica, ventana_modelo_legacy
from app.services.monitoring import SILENCE_SECONDS
from app.services.rules_engine import rules_engine
from app.services.profile_versions import effective_profile
from app.services.telemetry_v2 import aware, utc_now

router = APIRouter(prefix="/api/cubas", tags=["Cubas y Monitoreo"])


def _resolver_dispositivo_cuba(db: Session, cuba_id: int) -> int:
    """
    Obtiene o asigna un dispositivo activo para la cuba.
    Garantiza el cumplimiento del trigger fn_validar_lectura de PostgreSQL.
    """
    asig = (
        db.query(AsignacionDispositivo)
        .filter(
            AsignacionDispositivo.cuba_id == cuba_id,
            AsignacionDispositivo.activo == True
        )
        .first()
    )
    if asig:
        return asig.dispositivo_id

    disp = db.query(Dispositivo).filter(Dispositivo.origen.is_(None)).first()
    if not disp:
        empresa = db.query(EmpresaCliente).first()
        modelo = db.query(ModeloDispositivo).first()
        disp = Dispositivo(
            mac_address="AA:BB:CC:DD:EE:01",
            tipo_dispositivo="ESP32_NODO_CUBA",
            empresa_id=empresa.id if empresa else 1,
            modelo_id=modelo.id if modelo else 1,
            estado="activo"
        )
        db.add(disp)
        db.commit()
        db.refresh(disp)

    nueva_asig = AsignacionDispositivo(
        dispositivo_id=disp.id,
        cuba_id=cuba_id,
        activo=True,
        desasignado_en=None
    )
    db.add(nueva_asig)
    db.commit()
    return disp.id


def _calcular_prediccion_ml(db: Session, proceso: ProcesoFermentacion, tiene_mensajes=None) -> Optional[MLPredictionOut]:
    """Calcula la predicción cinético-enológica sobre la telemetría del proceso."""
    if not proceso:
        return None
    if tiene_mensajes is None:
        tiene_mensajes = db.query(MensajeTelemetria.id).filter_by(fermentacion_id=proceso.id).first()
    if tiene_mensajes:
        pred_cinetica = evaluar_proceso_cinetica(db, proceso)
        if pred_cinetica:
            return MLPredictionOut(**pred_cinetica)

    lecturas = ventana_modelo_legacy(db, proceso.id, 17)

    if not lecturas:
        return MLPredictionOut(
            riesgo_pct=None,
            estado_ia="RECOLECTANDO_DATOS",
            alerta_ia=False,
            mensaje="Sin lecturas históricas para calcular predicción",
            brix_suavizado=None,
            temp_suavizada=None,
            pendiente_brix_ventana=None,
            pendiente_temp_ventana=None,
            turbulencia_brix_std=None
        )

    lecturas_cron = list(reversed(lecturas))
    lecturas_brix = [float(l.brix) for l in lecturas_cron]
    lecturas_temp = [float(l.temp_mosto) for l in lecturas_cron]

    pred = evaluar_riesgo_parada_cuba(lecturas_brix, lecturas_temp)
    # A deterministic trailing average of overlapping model windows, based on
    # samples rather than requests. Refreshing cannot advance the displayed risk.
    if pred['estado_ia'] == 'RECOLECTANDO_DATOS' and lecturas[0].origen_dato == 'simulado_legacy':
        pred['mensaje'] = (f"{len(lecturas)} de 4 muestras temporales disponibles. "
                           "Con lecturas continuas, la primera estimación requiere unos 45 minutos "
                           "(una muestra cada 15 minutos).")
    instant = pred['riesgo_pct']
    if len(lecturas_cron) >= 12 and instant is not None and pred['estado_ia'] != 'FINALIZADA':
        estimates = [evaluar_riesgo_parada_cuba(lecturas_brix[:end], lecturas_temp[:end])['riesgo_pct']
                     for end in range(max(12, len(lecturas_cron) - 5), len(lecturas_cron) + 1)]
        if all(value is not None for value in estimates):
            pred['riesgo_pct'] = round(sum(estimates) / len(estimates), 1)
            risk = pred['riesgo_pct']
            pred['estado_ia'] = 'CRITICO' if risk >= 70 else 'ADVERTENCIA' if risk >= 40 else 'NORMAL'
            pred['alerta_ia'] = risk >= 70
            pred['mensaje'] = 'Estimación experimental suavizada sobre ventanas de lecturas demo.'
    return MLPredictionOut(
        riesgo_instantaneo_pct=instant,
        riesgo_pct=pred["riesgo_pct"],
        estado_ia=pred["estado_ia"],
        alerta_ia=pred["alerta_ia"],
        mensaje=pred["mensaje"],
        brix_suavizado=pred.get("brix_suavizado"),
        temp_suavizada=pred.get("temp_suavizada"),
        pendiente_brix_ventana=pred.get("pendiente_brix_ventana"),
        pendiente_temp_ventana=pred.get("pendiente_temp_ventana"),
        turbulencia_brix_std=pred.get("turbulencia_brix_std")
    )


def _mapear_cuba_out(
    c: Cuba,
    proceso_activo: Optional[ProcesoFermentacion],
    ultima_lectura: Optional[LecturaTelemetria],
    prediccion_ml: Optional[MLPredictionOut] = None,
    ajuste: Optional[AjustePerfilProceso] = None
) -> CubaOut:
    """Helper para transformar la entidad Cuba y sus relaciones al DTO CubaOut."""
    variedad = None
    nombre_perfil = None
    temp_min = None
    temp_max = None
    dia_ferm = None

    applied = {}
    if proceso_activo:
        if proceso_activo.perfil:
            applied = ajuste.configuracion if ajuste else effective_profile(proceso_activo, proceso_activo.perfil)
            nombre_perfil = applied.get("nomb_perfil")
            temp_min = applied.get("temp_min")
            temp_max = applied.get("temp_max")
            if proceso_activo.perfil.cepa:
                variedad = proceso_activo.perfil.cepa.nombre_variedad
        

        if proceso_activo.fecha_inicio:
            delta_dias = (datetime.utcnow().date() - proceso_activo.fecha_inicio.date()).days
            dia_ferm = max(1, delta_dias + 1)


    inicio = proceso_activo.fecha_inicio if proceso_activo else None
    fin = proceso_activo.fecha_estimada_fin if proceso_activo else None
    # Telemetría v2 proyecta los relojes acelerados al instante real de entrega esperado.
    lectura_en = aware(ultima_lectura.timestamp) if ultima_lectura else None
    return CubaOut(
        escenarios_demo=settings.environment in {"demo", "test"},
        id=c.id,
        bodega_id=c.bodega_id,
        codigo_cuba=c.codigo,
        material_id=c.material_id,
        fecha_instalacion=c.fecha_cuba.date() if isinstance(c.fecha_cuba, datetime) else c.fecha_cuba,
        nombre=f"Cuba {c.codigo}",
        capacidad_lts=float(c.cap_litros) if c.cap_litros is not None else None,
        ubicacion_en_bodega=c.sector_cuba,
        estado_operativo=c.estado_operativo or "disponible",
        
        # Datos del proceso
        proceso_activo_id=proceso_activo.id if proceso_activo else None,
        perfil_activo_id=proceso_activo.perfil_id if proceso_activo else None,
        variedad=variedad,
        lote=None,
        volumen_actual_lts=float(proceso_activo.volumen_litros) if proceso_activo and proceso_activo.volumen_litros else None,
        dia_fermentacion=dia_ferm,
        dias_estimados=(fin.date() - inicio.date()).days if fin and inicio else None,
        fecha_estimada_fin=aware(fin) if fin else None,
        nombre_perfil_aplicado=nombre_perfil,
        origen_ultima_lectura=ultima_lectura.origen_dato if ultima_lectura else None,
        ph_min_perfil=applied.get("ph_min"), ph_max_perfil=applied.get("ph_max"),
        temp_min_perfil=temp_min,
        temp_max_perfil=temp_max,
        
        # Datos de telemetría reciente
        ultima_temperatura=float(ultima_lectura.temp_mosto) if ultima_lectura and ultima_lectura.temp_mosto is not None else None,
        ultimos_brix=float(ultima_lectura.brix) if ultima_lectura and ultima_lectura.brix is not None else None,
        ultimo_ph=float(ultima_lectura.ph) if ultima_lectura and ultima_lectura.ph is not None else None,
        ultima_lectura_timestamp=lectura_en,
        lectura_vigente_hasta=lectura_en + timedelta(seconds=SILENCE_SECONDS) if lectura_en else None,

        # Predicción IA / ML
        prediccion_ml=prediccion_ml
    )


def _lectura_utilizable():
    # V2 conserva por separado los canales buenos de un paquete parcial.
    return or_(LecturaTelemetria.lectura_valida.is_(True),
               LecturaTelemetria.origen_dato.in_(("v2_fisico", "v2_simulado")))


def _ultimas_por_canal(db, proceso_id, corte):
    lectura = LecturaTelemetria
    nombres = ("temp_mosto", "brix", "ph", "densidad_sg")
    recientes = [
        select(lectura.id).where(lectura.fermentacion_id == proceso_id, lectura.timestamp <= corte,
                                _lectura_utilizable(), getattr(lectura, canal).isnot(None))
        .order_by(lectura.timestamp.desc(), lectura.id.desc()).limit(1).correlate(None).scalar_subquery()
        for canal in nombres
    ]
    filas = db.query(lectura).filter(lectura.id.in_(recientes)).order_by(lectura.timestamp.desc(), lectura.id.desc())
    canales = {}
    for fila in filas:
        for canal in nombres:
            valor = getattr(fila, canal)
            if canal not in canales and valor is not None:
                canales[canal] = {"valor": float(valor), "fecha": aware(fila.timestamp), "origen": fila.origen_dato}
    return canales


def _consultar_cubas(db: Session, *, incluir_prediccion: bool, cuba_id: Optional[int] = None):
    corte = utc_now()
    ultima_id = (select(LecturaTelemetria.id)
        .where(LecturaTelemetria.fermentacion_id == ProcesoFermentacion.id,
               LecturaTelemetria.timestamp <= corte, _lectura_utilizable())
        .order_by(LecturaTelemetria.timestamp.desc(), LecturaTelemetria.id.desc())
        .limit(1).correlate(ProcesoFermentacion).scalar_subquery())
    ajuste_id = (select(AjustePerfilProceso.id)
        .where(AjustePerfilProceso.fermentacion_id == ProcesoFermentacion.id,
               AjustePerfilProceso.vigente_desde <= corte)
        .order_by(AjustePerfilProceso.revision.desc())
        .limit(1).correlate(ProcesoFermentacion).scalar_subquery())

    consulta = (db.query(Cuba, ProcesoFermentacion, LecturaTelemetria, AjustePerfilProceso)
        .select_from(Cuba)
        .outerjoin(ProcesoFermentacion, and_(ProcesoFermentacion.cuba_id == Cuba.id,
                                             ProcesoFermentacion.abierto))
        .outerjoin(LecturaTelemetria, LecturaTelemetria.id == ultima_id)
        .outerjoin(AjustePerfilProceso, AjustePerfilProceso.id == ajuste_id)
        .options(joinedload(ProcesoFermentacion.perfil).joinedload(PerfilFermentacion.cepa))
        .order_by(Cuba.id))
    if cuba_id is not None:
        consulta = consulta.filter(Cuba.id == cuba_id)
    if incluir_prediccion:
        mensajes = select(MensajeTelemetria.id).where(
            MensajeTelemetria.fermentacion_id == ProcesoFermentacion.id).exists()
        consulta = consulta.add_columns(mensajes.label("tiene_mensajes"))

    esp32 = (select(AsignacionDispositivo.dispositivo_id).join(Dispositivo)
             .where(AsignacionDispositivo.cuba_id == Cuba.id, AsignacionDispositivo.activo,
                    Dispositivo.id.in_(fixed_devices())).order_by(AsignacionDispositivo.id).limit(1)
             .correlate(Cuba).scalar_subquery())
    consulta = consulta.add_columns(esp32.label("esp32_fijo_id"))
    resultado = []
    for fila in consulta.all():
        cuba, proceso, lectura, ajuste = fila[:4]
        pred = _calcular_prediccion_ml(db, proceso, fila.tiene_mensajes) if incluir_prediccion and proceso else None
        ficha = _mapear_cuba_out(cuba, proceso, lectura, pred, ajuste)
        ficha.esp32_fijo_id = fila.esp32_fijo_id
        if proceso and cuba_id is not None:
            ficha.mediciones_por_canal = _ultimas_por_canal(db, proceso.id, corte)
        resultado.append(ficha)
    return resultado


@router.post("", response_model=CubaOut, status_code=201, summary="Registrar una cuba")
def crear_cuba(payload: CubaCreateIn, db: Session = Depends(business_db("tanks"))):
    if db.query(Bodega.id).filter_by(id=payload.bodega_id).first() is None:
        raise HTTPException(404, "Bodega no encontrada")
    if db.query(TipoMaterialCuba.id).filter_by(id=payload.material_id).first() is None:
        raise HTTPException(422, "Selecciona un material del catálogo")
    cuba = Cuba(bodega_id=payload.bodega_id, codigo=payload.codigo_cuba,
                cap_litros=payload.capacidad_lts, sector_cuba=payload.ubicacion_en_bodega,
                material_id=payload.material_id, estado_operativo=payload.estado_operativo,
                fecha_cuba=datetime.combine(payload.fecha_instalacion, datetime.min.time()))
    db.add(cuba)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.query(Cuba.id).filter_by(bodega_id=payload.bodega_id, codigo=payload.codigo_cuba).first():
            raise HTTPException(409, "Ya existe una cuba con ese código en esta bodega")
        raise
    return _mapear_cuba_out(cuba, None, None)


@router.patch("/{cuba_id}/estado")
def cambiar_estado(cuba_id: int, payload: CubaEstadoIn, db: Session = Depends(business_db("tanks"))):
    cuba = db.query(Cuba).filter_by(id=cuba_id).with_for_update().first()
    if cuba is None:
        raise HTTPException(404, "Cuba no encontrada")
    if payload.estado_operativo != "en_uso" and db.query(ProcesoFermentacion.id).filter(
            ProcesoFermentacion.cuba_id == cuba_id, ProcesoFermentacion.abierto).first():
        raise HTTPException(409, "Cierra la fermentación antes de cambiar el estado de la cuba")
    cuba.estado_operativo = payload.estado_operativo
    db.commit()
    return {"estado_operativo": cuba.estado_operativo}


@router.get("", response_model=List[CubaOut], summary="Listar todas las cubas con telemetría en tiempo real")
def listar_cubas(response: Response, incluir_prediccion: bool = True, db: Session = Depends(business_db("demo"))):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return _consultar_cubas(db, incluir_prediccion=incluir_prediccion)


@router.get("/{cuba_id}", response_model=CubaOut, summary="Obtener detalle de una cuba por ID")
def obtener_cuba(cuba_id: int, response: Response, db: Session = Depends(business_db("demo"))):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    cubas = _consultar_cubas(db, incluir_prediccion=True, cuba_id=cuba_id)
    if not cubas:
        raise HTTPException(status_code=404, detail=f"Cuba con ID {cuba_id} no encontrada")
    return cubas[0]


@router.get("/{cuba_id}/historico", response_model=HistoricoCubaOut, summary="Curvas históricas de telemetría (para Chart.js)")
def obtener_historico_cuba(
    cuba_id: int,
    rango_horas: int = Query(24, ge=1, le=168, description="Ventana de tiempo en horas, de 1 a 168"),
    as_of: AwareDatetime | None = None,
    db: Session = Depends(business_db("demo"))
):
    """
    Entrega series temporales de temperatura de vino, grados Brix y pH
    listas para renderizar en los gráficos de Chart.js en CubaDetailView.vue.
    """
    c = db.query(Cuba).filter(Cuba.id == cuba_id).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Cuba con ID {cuba_id} no encontrada")

    now = utc_now()
    cutoff = aware(as_of) if as_of else now
    if cutoff > now:
        raise HTTPException(422, "El corte de disponibilidad no puede ser futuro")
    processes = db.query(ProcesoFermentacion).filter_by(cuba_id=c.id)
    if as_of is None:
        processes = processes.filter_by(estado="en_proceso")
    else:
        processes = processes.filter(ProcesoFermentacion.fecha_inicio <= cutoff,
            or_(ProcesoFermentacion.fecha_real_fin.is_(None), ProcesoFermentacion.fecha_real_fin > cutoff))
    proceso_activo = processes.order_by(desc(ProcesoFermentacion.id)).first()

    # Si la cuba no tiene un proceso activo, retornar datasets vacíos de forma segura
    if not proceso_activo:
        return HistoricoCubaOut(
            cuba_id=c.id,
            nombre_cuba=f"Cuba {c.codigo}",
            proceso_id=None,
            as_of=cutoff,
            rango_horas=rango_horas,
            total_muestras=0,
            timestamps=[],
            temperaturas_vino=[],
            grados_brix=[],
            valores_ph=[],
            labels=[],
            temp=[],
            brix=[]
        )

    from app.services.simulation_time import process_clock_at, observation_end
    clock = process_clock_at(db, proceso_activo.id, cutoff)
    hasta_tiempo = observation_end(proceso_activo, cutoff, clock)
    desde_tiempo = hasta_tiempo - timedelta(hours=rango_horas)

    # Filtrar por proceso activo y ventana temporal solicitada
    observed = func.coalesce(MensajeTelemetria.observado_en, LecturaTelemetria.timestamp)
    rows = db.query(observed.label("timestamp"), LecturaTelemetria.temp_mosto,
                    LecturaTelemetria.brix, LecturaTelemetria.ph, LecturaTelemetria.densidad_sg, LecturaTelemetria.origen_dato).outerjoin(
        MensajeTelemetria, MensajeTelemetria.lectura_id == LecturaTelemetria.id).filter(
        LecturaTelemetria.fermentacion_id == proceso_activo.id, observed >= desde_tiempo, observed <= hasta_tiempo)
    available = MensajeTelemetria.recibido_en <= cutoff
    if as_of is None and clock is None:
        available = or_(available, MensajeTelemetria.id.is_(None))
    lecturas = rows.filter(available, _lectura_utilizable()).order_by(observed.desc(), LecturaTelemetria.id.desc()).limit(10001).all()

    # Enough for the full seven-day v2 window (2016 samples). Higher-rate legacy
    # history is bounded explicitly, without silently pretending it is complete.
    truncated = len(lecturas) > 10000
    lecturas = lecturas[:10000]

    # Ordenar cronológicamente (de izquierda a derecha para Chart.js)
    lecturas = list(reversed(lecturas))

    # Formateo de marcas temporales: horario si es <= 24h, fecha/hora si es mayor
    formato_fecha = "%H:%M:%S" if rango_horas <= 24 else "%d/%m %H:%M"
    timestamps_list = [aware(l.timestamp).isoformat() for l in lecturas]
    labels_list = [aware(l.timestamp).strftime(formato_fecha) for l in lecturas]
    temp_list = [float(l.temp_mosto) if l.temp_mosto is not None else None for l in lecturas]
    brix_list = [float(l.brix) if l.brix is not None else None for l in lecturas]
    ph_list = [float(l.ph) if l.ph is not None else None for l in lecturas]

    return HistoricoCubaOut(
        cuba_id=c.id,
        nombre_cuba=f"Cuba {c.codigo}",
        proceso_id=proceso_activo.id,
        as_of=cutoff, observation_as_of=hasta_tiempo,
        simulation_clock=clock.model_dump(mode="json") if clock else None,
        rango_horas=rango_horas,
        total_muestras=len(lecturas),
        timestamps=timestamps_list,
        origenes=[l.origen_dato for l in lecturas],
        temperaturas_vino=temp_list,
        grados_brix=brix_list,
        valores_ph=ph_list,
        densidades_sg=[float(l.densidad_sg) if l.densidad_sg is not None else None for l in lecturas],
        labels=labels_list,
        truncated=truncated,
        temp=temp_list,
        brix=brix_list
    )


@router.get("/{cuba_id}/ml-prediction", response_model=MLPredictionOut, summary="Predicción de Machine Learning para parada de fermentación")
def obtener_prediccion_ml(cuba_id: int, response: Response, db: Session = Depends(business_db("demo"))):
    """
    Retorna la inferencia en tiempo real del modelo GradientBoostingClassifier para la cuba especificada,
    incluyendo porcentaje de riesgo, clasificación de severidad y métricas de cinética de fermentación.
    """
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    c = db.query(Cuba).filter(Cuba.id == cuba_id).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Cuba con ID {cuba_id} no encontrada")

    proceso_activo = (
        db.query(ProcesoFermentacion)
        .filter(ProcesoFermentacion.cuba_id == c.id, ProcesoFermentacion.estado == "en_proceso")
        .order_by(desc(ProcesoFermentacion.id))
        .first()
    )
    if not proceso_activo:
        return MLPredictionOut(
            riesgo_pct=None,
            estado_ia="RECOLECTANDO_DATOS",
            alerta_ia=False,
            mensaje="Cuba sin proceso de fermentación activo"
        )

    pred = _calcular_prediccion_ml(db, proceso_activo)
    return pred or MLPredictionOut(
        riesgo_pct=None,
        estado_ia="RECOLECTANDO_DATOS",
        alerta_ia=False,
        mensaje="Datos insuficientes para predicción"
    )


@router.post("/{cuba_id}/simular-anomalia", response_model=SimulacionAnomaliaOut, summary="Inyectar escenario de parada de fermentación para demo en vivo")
def simular_anomalia_parada(cuba_id: int, db: Session = Depends(business_db("demo")), _demo=Depends(require_demo_mode)):
    """
    Inyecta una secuencia de telemetría con consumo de azúcar estancado y alta temperatura
    para provocar que el modelo predictivo clasifique riesgo crítico y active las alertas enológicas.
    """
    c = db.query(Cuba).filter(Cuba.id == cuba_id).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Cuba con ID {cuba_id} no encontrada")

    require_legacy_tank(db, c.id)
    proceso_activo = (
        db.query(ProcesoFermentacion)
        .filter(ProcesoFermentacion.cuba_id == c.id, ProcesoFermentacion.estado == "en_proceso")
        .order_by(desc(ProcesoFermentacion.id))
        .first()
    )
    if not proceso_activo:
        ahora = datetime.utcnow()
        proceso_activo = ProcesoFermentacion(
            cuba_id=c.id,
            volumen_litros=8500.0,
            brix_inicial=24.0,
            brix_objetivo=2.0,
            densidad_inicial_sg=1.0960,
            estado="en_proceso",
            fecha_inicio=ahora - timedelta(minutes=14),
            fecha_estimada_fin=ahora + timedelta(days=14),
            creado_en=ahora
        )
        db.add(proceso_activo)
        db.commit()
        db.refresh(proceso_activo)

    require_legacy_tank(db, c.id)
    ahora = datetime.utcnow()
    dispositivo_id = _resolver_dispositivo_cuba(db, c.id)
    lecturas_creadas = []
    temp_escalones = [29.0, 30.5, 31.8, 32.5, 33.2, 33.8, 34.5, 35.2]
    for i, t_val in enumerate(temp_escalones):
        ts = ahora - timedelta(minutes=(len(temp_escalones) - 1 - i) * 2)
        brix_val = round(14.50 + random.gauss(0.0, 0.02), 2)
        temp_val = round(t_val + random.gauss(0.0, 0.08), 2)

        lectura = LecturaTelemetria(
            dispositivo_id=dispositivo_id,
            fermentacion_id=proceso_activo.id,
            timestamp=ts,
            temp_mosto=temp_val,
            temp_ambiente=22.5,
            densidad_sg=round(1.0000 + (brix_val * 0.0039), 4),
            brix=brix_val,
            ph=3.42,
            origen_dato="simulacion_anomalia_ia",
            lectura_valida=True
        )
        db.add(lectura)
        lecturas_creadas.append(lectura)

    db.commit()
    ultima = lecturas_creadas[-1]
    db.refresh(ultima)
    rules_engine.procesar_alertas_lectura(
        db=db,
        lectura=ultima,
        cuba_id=c.id,
        dispositivo_id=dispositivo_id
    )
    lecturas_count = len(lecturas_creadas)

    prediccion = _calcular_prediccion_ml(db, proceso_activo)

    return SimulacionAnomaliaOut(
        status="ok",
        mensaje="Escenario de desviación cinética inyectado exitosamente.",
        cuba_id=c.id,
        proceso_id=proceso_activo.id,
        lecturas_inyectadas=lecturas_count,
        prediccion_ml=prediccion
    )


@router.post("/{cuba_id}/restaurar-normalidad", summary="Restaurar cinética normal de fermentación para resetear la demo")
def restaurar_normalidad_cuba(cuba_id: int, db: Session = Depends(business_db("demo")), _demo=Depends(require_demo_mode)):
    """
    Inyecta lecturas con cinética saludable (caída sostenida de Brix a ~22 °C)
    y normaliza el proceso para restablecer la condición de la cuba.
    """
    c = db.query(Cuba).filter(Cuba.id == cuba_id).first()
    if not c:
        raise HTTPException(status_code=404, detail=f"Cuba con ID {cuba_id} no encontrada")

    proceso_activo = (
        db.query(ProcesoFermentacion)
        .filter(ProcesoFermentacion.cuba_id == c.id, ProcesoFermentacion.estado == "en_proceso")
        .order_by(desc(ProcesoFermentacion.id))
        .first()
    )
    if not proceso_activo:
        raise HTTPException(status_code=400, detail="La cuba no tiene un proceso activo")

    require_legacy_tank(db, c.id)
    ahora = datetime.utcnow()
    dispositivo_id = _resolver_dispositivo_cuba(db, c.id)
    brix_escalones = [18.0, 17.5, 17.0, 16.5, 16.0, 15.5, 15.0, 14.5]
    for i, b_val in enumerate(brix_escalones):
        ts = ahora - timedelta(minutes=(len(brix_escalones) - 1 - i) * 2)
        lectura = LecturaTelemetria(
            dispositivo_id=dispositivo_id,
            fermentacion_id=proceso_activo.id,
            timestamp=ts,
            temp_mosto=round(22.0 + random.gauss(0.0, 0.15), 2),
            temp_ambiente=20.5,
            densidad_sg=round(1.0000 + (b_val * 0.0039), 4),
            brix=round(b_val + random.gauss(0.0, 0.03), 2),
            ph=3.40,
            origen_dato="restauracion_normalidad",
            lectura_valida=True
        )
        db.add(lectura)

    alertas_parada = (
        db.query(EventoAlerta)
        .filter(
            EventoAlerta.fermentacion_id == proceso_activo.id,
            EventoAlerta.tipo_alerta == "parada_fermentacion",
            EventoAlerta.estado == "pendiente"
        )
        .all()
    )
    for a in alertas_parada:
        a.estado = "resuelta"
        a.fecha_resolucion = ahora
        a.nota_resolucion = "Cinética normalizada tras intervención enológica correctiva."

    db.commit()

    prediccion = _calcular_prediccion_ml(db, proceso_activo)
    return {
        "status": "ok",
        "mensaje": "Cinética saludable restaurada con éxito",
        "cuba_id": c.id,
        "prediccion_ml": prediccion
    }
