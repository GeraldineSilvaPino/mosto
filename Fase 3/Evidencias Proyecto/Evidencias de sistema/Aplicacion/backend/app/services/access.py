"""Request-scoped authorization. Memberships, never JWT roles, grant access.

Authorization loads scalar columns only, leaving the identity map empty when
the business scope is installed. Core SQL and bulk mutations are unavailable.
"""
from dataclasses import dataclass
from functools import lru_cache

from fastapi import Depends, HTTPException, Request
from sqlalchemy import text, func, and_, event, inspect, or_, select
from sqlalchemy.orm import with_loader_criteria

from app import models as m
from app.database import get_db, settings
from app.services.auth_service import token_user_id


def normalize_role(value):
    return {"operario": "operador", "enólogo": "enologo"}.get(value, value)


@dataclass(frozen=True)
class AccessContext:
    user_id: int
    company_id: int
    warehouses: tuple[int, ...]
    company_admin: bool
    policy: str
    writable: bool


WRITE_ROLES = {
    "operations": {"admin", "enologo", "operador"},
    "devices": {"admin", "operador"},
    "tanks": {"admin", "operador"},
    "profiles": {"admin", "enologo"},
    "profile_overrides": {"admin", "enologo"},
    "kinetic_rules": {"admin", "enologo"},
    "admin": {"admin"},
    "demo": {"admin"},
    "catalogs": set(),
    "provision": {"admin"},
}
KNOWN_ROLES = {"admin", "enologo", "operador", "lector"}


@dataclass(frozen=True)
class CompanyAccess:
    user_id: int
    name: str
    email: str
    company_id: int
    company_name: str
    memberships: tuple[tuple[int, str, str], ...]
    company_admin: bool


def load_company_access(db, user_id):
    rows = (db.query(m.Usuario.nomb_compl, m.Usuario.correo_elec, m.Usuario.empresa_id.label("assigned_company"), m.EmpresaCliente.id.label("company_id"),
                     m.EmpresaCliente.nomb_emp, m.Bodega.id.label("warehouse_id"), m.Bodega.nombre,
                     m.UsuarioBodega.id.label("membership_id"), m.Rol.codigo)
            .select_from(m.Usuario)
            .outerjoin(m.EmpresaCliente, and_(m.EmpresaCliente.id == m.Usuario.empresa_id,
                                              m.EmpresaCliente.activo.is_(True)))
            .outerjoin(m.Bodega, m.Bodega.empresa_id == m.EmpresaCliente.id)
            .outerjoin(m.UsuarioBodega, and_(m.UsuarioBodega.bodega_id == m.Bodega.id,
                                             m.UsuarioBodega.usuario_id == m.Usuario.id))
            .outerjoin(m.Rol, m.Rol.id == m.UsuarioBodega.rol_id)
            .filter(m.Usuario.id == user_id, m.Usuario.activo.is_(True))
            .order_by(m.Bodega.id).all())
    if not rows:
        raise HTTPException(401, "Usuario inactivo o no encontrado en el sistema.")
    user = rows[0]
    if user.company_id is None:
        if user.assigned_company is not None:
            raise HTTPException(403, "La empresa está suspendida", headers={"X-Mosto-Session": "suspended"})
        raise HTTPException(403, "Empresa inactiva o sin configurar")
    memberships = tuple((r.warehouse_id, r.nombre, normalize_role(r.codigo))
                        for r in rows if r.membership_id is not None)
    roles = {warehouse: role for warehouse, _, role in memberships}
    if not roles or len(roles) != len(memberships) or not set(roles.values()) <= KNOWN_ROLES:
        raise HTTPException(403, "Sin asignaciones válidas a bodegas")
    admin = len(memberships) == len(rows) and all(role == "admin" for role in roles.values())
    return CompanyAccess(user_id, user.nomb_compl, user.correo_elec, user.company_id,
                         user.nomb_emp, memberships, admin)


def current_access(user_id: int = Depends(token_user_id), db=Depends(get_db)):
    return load_company_access(db, user_id)


def actor_id(db):
    context = db.info.get("access")
    if context is None:
        raise HTTPException(403, "Se requiere una sesión con ámbito de autorización")
    return context.user_id


def scope_predicates(ctx):
    # Core subqueries avoid recursive injection of ORM loader criteria.
    c, p, d, a, u = (x.__table__.c for x in
                     (m.Cuba, m.ProcesoFermentacion, m.Dispositivo,
                      m.AsignacionDispositivo, m.Usuario))
    cube_ids = select(c.id).where(c.bodega_id.in_(ctx.warehouses))
    process_ids = select(p.id).where(p.cuba_id.in_(cube_ids))
    # A current assignment outside the scope excludes the entire device. A
    # historical assignment alone never grants access to its current state.
    outside = select(a.dispositivo_id).where(
        a.activo.is_(True), ~a.cuba_id.in_(cube_ids))
    device_ids = select(d.id).where(d.empresa_id == ctx.company_id,
                                    ~d.id.in_(outside))
    own_users = select(u.id).where(u.empresa_id == ctx.company_id)
    alerts = m.EventoAlerta.__table__.c
    alert_ids = select(alerts.id).where(or_(alerts.fermentacion_id.in_(process_ids), and_(
        alerts.fermentacion_id.is_(None), alerts.dispositivo_id.in_(device_ids))))
    note_scope = or_(m.BitacoraIntervencion.cuba_id.in_(cube_ids), and_(
        m.BitacoraIntervencion.cuba_id.is_(None),
        m.BitacoraIntervencion.fermentacion_id.is_(None),
        m.BitacoraIntervencion.usuario_id.in_(own_users) if ctx.company_admin
        else m.BitacoraIntervencion.usuario_id == ctx.user_id))
    return {
        m.EmpresaCliente: m.EmpresaCliente.id == ctx.company_id,
        m.Bodega: and_(m.Bodega.empresa_id == ctx.company_id,
                      m.Bodega.id.in_(ctx.warehouses)),
        m.Cuba: m.Cuba.bodega_id.in_(ctx.warehouses),
        m.PerfilFermentacion: m.PerfilFermentacion.bodega_id.in_(ctx.warehouses),
        m.VersionPerfil: m.VersionPerfil.perfil_id.in_(select(m.PerfilFermentacion.__table__.c.id).where(
            m.PerfilFermentacion.__table__.c.bodega_id.in_(ctx.warehouses))),
        m.ProcesoFermentacion: m.ProcesoFermentacion.cuba_id.in_(cube_ids),
        m.Dispositivo: m.Dispositivo.id.in_(device_ids),
        m.AsignacionDispositivo: and_(m.AsignacionDispositivo.cuba_id.in_(cube_ids),
                                      m.AsignacionDispositivo.dispositivo_id.in_(device_ids)),
        m.LecturaTelemetria: m.LecturaTelemetria.fermentacion_id.in_(process_ids),
        m.TelemetriaEstadoNodo: m.TelemetriaEstadoNodo.dispositivo_id.in_(device_ids),
        m.EventoAlerta: or_(m.EventoAlerta.fermentacion_id.in_(process_ids), and_(
            m.EventoAlerta.fermentacion_id.is_(None),
            m.EventoAlerta.dispositivo_id.in_(device_ids))),
        m.BitacoraIntervencion: note_scope,
        m.IntervencionOperativa: m.IntervencionOperativa.fermentacion_id.in_(process_ids),
        m.MedicionManual: m.MedicionManual.fermentacion_id.in_(process_ids),
        m.AjustePerfilProceso: m.AjustePerfilProceso.fermentacion_id.in_(process_ids),
        m.AnulacionMedicion: m.AnulacionMedicion.medicion_id.in_(select(
            m.MedicionManual.__table__.c.id).where(m.MedicionManual.__table__.c.fermentacion_id.in_(process_ids))),
        m.EventoIntervencion: m.EventoIntervencion.intervencion_id.in_(select(
            m.IntervencionOperativa.__table__.c.id).where(
                m.IntervencionOperativa.__table__.c.fermentacion_id.in_(process_ids))),
        m.Usuario: m.Usuario.empresa_id == ctx.company_id,
        m.UsuarioBodega: and_(m.UsuarioBodega.bodega_id.in_(ctx.warehouses),
                              m.UsuarioBodega.usuario_id.in_(own_users)),
        m.CredencialDispositivo: m.CredencialDispositivo.dispositivo_id.in_(device_ids),
        m.CalibracionDispositivo: m.CalibracionDispositivo.dispositivo_id.in_(device_ids),
        m.MensajeTelemetria: m.MensajeTelemetria.fermentacion_id.in_(process_ids),
        m.RelojProceso: m.RelojProceso.fermentacion_id.in_(process_ids),
        m.EstadoRegla: m.EstadoRegla.fermentacion_id.in_(process_ids),
        m.AuditoriaAlerta: m.AuditoriaAlerta.alerta_id.in_(alert_ids),
    }


@lru_cache(maxsize=128)
def _scope_options(context):
    # Cache SQL expressions only. Membership and row visibility are checked on every request.
    predicates = scope_predicates(context)
    options = tuple(with_loader_criteria(model, predicate, include_aliases=True,
                                         propagate_to_loaders=False)
                    for model, predicate in predicates.items())
    return frozenset(predicates) | {m.Rol, m.Cepa, m.TipoMaterialCuba, m.ModeloDispositivo}, options


def install_scope(db, context):
    db.info["access"] = context
    permitted, options = _scope_options(context)

    def filter_queries(state):
        if not state.is_select or not state.is_orm_statement:
            raise HTTPException(403, "La sesión de negocio no permite SQL directo ni mutaciones masivas")
        if any(mapper.class_ not in permitted for mapper in state.all_mappers):
            raise HTTPException(403, "Entidad sin política de acceso")
        state.statement = state.statement.options(*options)

    def validate_flush(session, *_):
        references = {}
        process_pairs = set()

        def visible(model, key):
            if key is None:
                raise HTTPException(404, "Referencia inexistente o fuera del ámbito autorizado")
            references.setdefault(model, set()).add(key)

        changed = session.new.union(session.dirty).union(session.deleted)
        if changed and not context.writable:
            raise HTTPException(403, "Esta sesión es de solo lectura")
        allowed = {
            "operations": {m.Cuba, m.ProcesoFermentacion, m.EventoAlerta, m.BitacoraIntervencion, m.EstadoRegla, m.AuditoriaAlerta, m.VersionPerfil, m.IntervencionOperativa, m.EventoIntervencion, m.MedicionManual, m.AnulacionMedicion},
            "profiles": {m.PerfilFermentacion, m.VersionPerfil},
            "profile_overrides": {m.AjustePerfilProceso, m.BitacoraIntervencion},
            "kinetic_rules": {m.EstadoRegla},
            "tanks": {m.Cuba},
            "devices": {m.Dispositivo, m.AsignacionDispositivo},
            "admin": {m.Usuario, m.UsuarioBodega, m.EmpresaCliente, m.Bodega,
                      m.LecturaTelemetria, m.EventoAlerta},
            "demo": {m.ProcesoFermentacion, m.Dispositivo, m.AsignacionDispositivo,
                     m.LecturaTelemetria, m.EventoAlerta, m.MensajeTelemetria,
                     m.EstadoRegla, m.AuditoriaAlerta, m.TelemetriaEstadoNodo},
            "provision": {m.Dispositivo, m.CredencialDispositivo, m.CalibracionDispositivo},
        }.get(context.policy, set())
        for obj in changed:
            if type(obj) not in allowed:
                raise HTTPException(403, "La operación no permite modificar esta entidad")
            state = inspect(obj)
            if isinstance(obj, m.AjustePerfilProceso):
                if state.persistent or obj in db.deleted:
                    raise HTTPException(409, "Los ajustes de perfil son inmutables")
                if obj.usuario_id != context.user_id:
                    raise HTTPException(403, "La aprobación debe corresponder al usuario autenticado")
                visible(m.BitacoraIntervencion, obj.bitacora_id)
            if isinstance(obj, (m.MedicionManual, m.AnulacionMedicion)):
                if state.persistent or obj in db.deleted:
                    raise HTTPException(409, "La evidencia manual es inmutable; registra una anulación")
                if obj.usuario_id != context.user_id:
                    raise HTTPException(403, "El autor debe ser el usuario autenticado")
                visible(m.BitacoraIntervencion, obj.bitacora_id)
                if isinstance(obj, m.AnulacionMedicion):
                    visible(m.MedicionManual, obj.medicion_id)
                else:
                    if obj.alerta_id is not None:
                        visible(m.EventoAlerta, obj.alerta_id)
                    if obj.intervencion_id is not None:
                        visible(m.IntervencionOperativa, obj.intervencion_id)
            if isinstance(obj, m.EventoIntervencion):
                if state.persistent or obj in db.deleted:
                    raise HTTPException(409, "El historial de intervenciones es inmutable")
                visible(m.IntervencionOperativa, obj.intervencion_id)
                visible(m.BitacoraIntervencion, obj.bitacora_id)
            if isinstance(obj, (m.IntervencionOperativa, m.EventoIntervencion)):
                if not state.persistent and obj.usuario_id != context.user_id:
                    raise HTTPException(403, "El autor debe ser el usuario autenticado")
            if isinstance(obj, m.IntervencionOperativa):
                if obj in db.deleted:
                    raise HTTPException(409, "Las intervenciones se cancelan, no se eliminan")
                visible(m.Usuario, obj.responsable_id)
                if obj.alerta_id is not None:
                    visible(m.EventoAlerta, obj.alerta_id)
                if state.persistent and any(state.attrs[field].history.has_changes() for field in (
                        "alerta_id", "responsable_id", "usuario_id", "tipo", "accion", "motivo",
                        "registrado_en", "request_id", "solicitud")):
                    raise HTTPException(409, "La propuesta original es inmutable")
            if isinstance(obj, m.VersionPerfil) and (state.persistent or obj in db.deleted):
                raise HTTPException(409, "Las versiones de perfil son inmutables")
            if isinstance(obj, m.ProcesoFermentacion) and state.persistent:
                if state.attrs.perfil_snapshot.history.has_changes() or state.attrs.perfil_id.history.has_changes():
                    raise HTTPException(409, "El perfil aplicado al proceso es inmutable")
            if context.policy == "kinetic_rules" and (state.persistent or obj in db.deleted):
                raise HTTPException(409, "La configuración cinética del proceso es inmutable")
            if state.persistent:
                visible(type(obj), obj.id)
                # Moving historical entities invalidates their audit trail.
                for field in ("id", "empresa_id", "bodega_id", "cuba_id", "fermentacion_id", "dispositivo_id"):
                    if field in state.attrs and state.attrs[field].history.has_changes():
                        raise HTTPException(409, "No se permite trasladar registros entre ámbitos")
            if hasattr(obj, "empresa_id") and obj.empresa_id != context.company_id:
                raise HTTPException(404, "Empresa fuera del ámbito autorizado")
            # During warehouse creation the FK is assigned after before_flush.
            initial_membership = (context.policy == "admin" and isinstance(obj, m.UsuarioBodega)
                                  and obj in session.new and obj.bodega is not None and obj.bodega in session.new
                                  and obj.bodega.empresa_id == context.company_id)
            if hasattr(obj, "bodega_id") and obj.bodega_id not in context.warehouses and not initial_membership:
                raise HTTPException(404, "Bodega fuera del ámbito autorizado")
            for field, model in (("cuba_id", m.Cuba), ("perfil_id", m.PerfilFermentacion),
                                 ("fermentacion_id", m.ProcesoFermentacion),
                                 ("dispositivo_id", m.Dispositivo), ("usuario_id", m.Usuario)):
                key = getattr(obj, field, None)
                if key is not None:
                    visible(model, key)
            if isinstance(obj, (m.AuditoriaAlerta, m.BitacoraIntervencion)) and obj.alerta_id is not None:
                visible(m.EventoAlerta, obj.alerta_id)
            if isinstance(obj, m.AuditoriaAlerta) and (state.persistent or obj in db.deleted):
                raise HTTPException(409, "La auditoría de alertas es inmutable")
            if isinstance(obj, m.BitacoraIntervencion) and obj.usuario_id != context.user_id:
                raise HTTPException(403, "El autor debe ser el usuario autenticado")
            if isinstance(obj, m.ProcesoFermentacion) and obj.perfil_id:
                process_pairs.add((obj.cuba_id, obj.perfil_id))

        warehouses = {}
        for model, keys in references.items():
            check_warehouse = bool(process_pairs) and model in (m.Cuba, m.PerfilFermentacion)
            columns = (model.id, model.bodega_id) if check_warehouse else (model.id,)
            found = set()
            for row in db.query(*columns).filter(model.id.in_(keys)):
                found.add(row[0])
                if check_warehouse:
                    warehouses[model, row[0]] = row[1]
            if found != keys:
                raise HTTPException(404, "Referencia inexistente o fuera del ámbito autorizado")
        for cube_id, profile_id in process_pairs:
            if warehouses.get((m.Cuba, cube_id)) != warehouses.get((m.PerfilFermentacion, profile_id)):
                raise HTTPException(409, "Cuba y perfil deben pertenecer a la misma bodega")

    event.listen(db, "do_orm_execute", filter_queries)
    event.listen(db, "before_flush", validate_flush)


def activate_web_role(db, company_id, *, platform=False):
    """Scope the production role to this authenticated request, including post-commit reads."""
    if settings.environment != "production":
        return

    def configure(connection):
        connection.execute(text(
            "SELECT set_config('role', 'mosto_web', true), set_config('mosto.empresa', :company, true), "
            "set_config('mosto.ambito', :scope, true)"
        ), {"company": str(company_id or ""), "scope": "plataforma" if platform else "empresa"})

    # Access resolution already started a transaction on this session.
    configure(db.connection())

    @event.listens_for(db, "after_begin")
    def configure_next_transaction(session, transaction, connection):
        if not transaction.nested:
            configure(connection)


@lru_cache
def business_db(policy="operations"):
    if policy not in WRITE_ROLES:
        raise ValueError("Política de autorización desconocida")

    def dependency(request: Request, access=Depends(current_access), db=Depends(get_db)):
        writable = request.method not in {"GET", "HEAD", "OPTIONS"}
        if policy == "admin" and not access.company_admin:
            raise HTTPException(403, "Requiere administración de todas las bodegas de la empresa")
        warehouses = tuple(i for i, _, role in access.memberships if not writable or role in WRITE_ROLES[policy])
        if not warehouses:
            raise HTTPException(403, "Sin permisos para esta operación")
        activate_web_role(db, access.company_id)
        db.expunge_all()
        install_scope(db, AccessContext(access.user_id, access.company_id, warehouses,
                                        access.company_admin, policy, writable))
        return db
    return dependency


def lock_company(db):
    # Serialize administrative changes in PostgreSQL, including the last-admin check.
    db.query(m.EmpresaCliente).with_for_update().one()
    # A competing administrator may have revoked this request while it waited.
    actor = db.query(m.Usuario).filter_by(id=actor_id(db), activo=True).first()
    grants = dict(db.query(m.UsuarioBodega.bodega_id, m.Rol.codigo).join(m.Rol).filter(
        m.UsuarioBodega.usuario_id == actor_id(db)).all())
    locations = m.Bodega.__table__
    warehouse_count = select(func.count(locations.c.id)).where(
        locations.c.empresa_id == m.EmpresaCliente.id).correlate(m.EmpresaCliente).scalar_subquery()
    _, count = db.query(m.EmpresaCliente.id, warehouse_count).one()
    if count != len(db.info["access"].warehouses):
        raise HTTPException(409, "Las bodegas cambiaron. Actualiza el directorio e inténtalo nuevamente")
    if actor is None or any(normalize_role(grants.get(i)) != "admin"
                            for i in db.info["access"].warehouses):
        raise HTTPException(403, "Los permisos administrativos han cambiado")


def company_admin_ids(db):
    rows = (db.query(m.UsuarioBodega.usuario_id).join(m.Usuario).join(m.Rol)
            .filter(m.Usuario.activo.is_(True), m.Rol.codigo == "admin")
            .group_by(m.UsuarioBodega.usuario_id)
            .having(func.count(m.UsuarioBodega.id) == len(db.info["access"].warehouses)).all())
    return [row[0] for row in rows]


PLATFORM_ROLE = "administrador_plataforma"


def is_platform_admin(user):
    return bool(user and user.activo and user.empresa_id is None and user.rol == PLATFORM_ROLE)


def require_platform_admin(user_id: int = Depends(token_user_id), db=Depends(get_db)):
    user = db.get(m.Usuario, user_id)
    if user is None or not user.activo:
        raise HTTPException(401, "Cuenta no disponible")
    if not is_platform_admin(user):
        raise HTTPException(403, "Se requiere una cuenta de administración de plataforma")
    activate_web_role(db, None, platform=True)
    return user
