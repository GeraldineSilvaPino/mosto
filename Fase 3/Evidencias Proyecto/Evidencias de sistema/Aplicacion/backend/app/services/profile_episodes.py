"""Desviaciones observadas de pH y de caída diaria de Brix, bajo el bloqueo de la cuba."""
from datetime import timedelta

from app import models as m
from app.services.episodes import record_action, _condition
from app.services.profile_overrides import applied_profile
from app.services.telemetry_v2 import aware


def _daily_drop(db, message):
    if message.calidad_brix != "good" or message.brix is None or not message.calibracion_id:
        return None, {}
    observed = aware(message.observado_en)
    target = observed - timedelta(days=1)
    # Dos observaciones comparables, separadas por 24 h con tolerancia de una muestra.
    sample = db.query(m.MensajeTelemetria).filter_by(
        fermentacion_id=message.fermentacion_id, asignacion_id=message.asignacion_id,
        calibracion_id=message.calibracion_id, calidad_brix="good").filter(
        m.MensajeTelemetria.brix.isnot(None),
        m.MensajeTelemetria.observado_en.between(target - timedelta(minutes=5), target),
    ).order_by(m.MensajeTelemetria.observado_en.desc(), m.MensajeTelemetria.id.desc()).first()
    if sample is None:
        return None, {}
    elapsed = (observed - aware(sample.observado_en)).total_seconds()
    return (sample.brix - message.brix) * 86400 / elapsed, {
        "baseline_message_id": sample.id, "baseline_brix": sample.brix, "current_brix": message.brix,
        "elapsed_seconds": elapsed, "calibration_id": message.calibracion_id}


def _evaluate(db, process, message, profile, code, field, value, above, evidence):
    observed = aware(message.observado_en)
    state = db.query(m.EstadoRegla).filter_by(fermentacion_id=process.id, codigo=code).first()
    if state and observed <= aware(state.ultima_observacion):
        return
    limit = profile.get(field)
    if not state and (limit is None or value is None):
        return
    if state is None:
        state = m.EstadoRegla(fermentacion_id=process.id, codigo=code, configuracion={})
        db.add(state)
    state.ultima_observacion = observed
    episode = db.get(m.EventoAlerta, state.episodio_id, with_for_update=True) if state.episodio_id else None
    if episode:
        limit = float(episode.valor_limite)
    if value is None or limit is None:
        if episode:
            _condition(db, episode, "desconocida", message)
        return
    outside = value > limit if above else value < limit
    if episode:
        episode.ultima_observacion = observed
        if outside:
            _condition(db, episode, "activa", message)
        else:
            episode.fin_condicion = observed
            _condition(db, episode, "recuperada", message)
            state.episodio_id = None
        return
    if not outside:
        return
    # Una incidencia recuperada puede seguir esperando atención humana.
    if db.query(m.EventoAlerta.id).filter_by(fermentacion_id=process.id, tipo_alerta=code, estado="pendiente").first():
        return
    version = "perfil-quimico-v1"
    datos = {**evidence, "configuration": {field: limit, "profile_id": process.perfil_id,
             "profile_revision": profile.get("revision"), "override_revision": profile.get("override_revision")},
             "trigger_message_id": message.id, "measured": value, "limit": limit, "source": message.origen}
    titles = {"ph_alto": "pH superior al máximo", "ph_bajo": "pH inferior al mínimo",
              "caida_brix_baja": "Caída diaria de Brix inferior al mínimo"}
    episode = m.EventoAlerta(fermentacion_id=process.id, dispositivo_id=message.dispositivo_id,
        tipo_alerta=code, met_dispar="perfil_v2", version_regla=version, origen=message.origen,
        estado="pendiente", severidad="media", timestamp=message.recibido_en, inicio_condicion=observed,
        ultima_observacion=observed, estado_condicion="activa", valor_registrado=value, valor_limite=limit,
        evidencia=datos, mensaje=titles[code])
    db.add(episode)
    db.flush()
    state.episodio_id = episode.id
    record_action(db, episode, "creada", message=message, detail=datos, observed=observed,
                  registered=aware(message.recibido_en))


def evaluate_profile_channels(db, process, message, effective_at):
    if process.fecha_real_fin is not None or message.fuera_de_orden:
        return
    profile = applied_profile(db, process, process.perfil, effective_at)
    ph = message.payload.get("ph")
    for code, key, above in (("ph_alto", "ph_max", True), ("ph_bajo", "ph_min", False)):
        _evaluate(db, process, message, profile, code, key, ph, above, {})
    drop, evidence = _daily_drop(db, message)
    _evaluate(db, process, message, profile, "caida_brix_baja", "brix_caida_min_dia", drop, False, evidence)
