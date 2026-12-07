"""
Router de Catálogos Maestros (Cepas, Materiales de Cubas y Bodegas).
Provee datos canónicos para selectores dinámicos en toda la aplicación.
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.services.access import KNOWN_ROLES, business_db, company_admin_ids, lock_company, normalize_role
from app.models import Cepa, TipoMaterialCuba, Bodega, ModeloDispositivo, Rol, UsuarioBodega
from app.schemas import CepaOut, TipoMaterialCubaOut

router = APIRouter(prefix="/api", tags=["Catálogos Maestros"])


@router.get("/bodegas")
def listar_bodegas(db: Session = Depends(business_db("catalogs"))):
    return [{"id": b.id, "nombre": b.nombre} for b in db.query(Bodega).order_by(Bodega.id)]


@router.get("/cepas", response_model=List[CepaOut])
def listar_cepas(db: Session = Depends(business_db("catalogs"))):
    """Retorna el catálogo oficial de cepas viníferas."""
    cepas = db.query(Cepa).order_by(Cepa.id.asc()).all()
    return [CepaOut(id=c.id, name=c.nombre_variedad, tipo_uva=c.tipo_uva) for c in cepas]


@router.get("/materiales-cuba", response_model=List[TipoMaterialCubaOut])
def listar_materiales(db: Session = Depends(business_db("catalogs"))):
    """Retorna los tipos de material para tanques y cubas."""
    materiales = db.query(TipoMaterialCuba).order_by(TipoMaterialCuba.id.asc()).all()
    return [TipoMaterialCubaOut(id=m.id, nombre=m.nombre) for m in materiales]



@router.get("/roles")
def listar_roles(db: Session = Depends(business_db("catalogs"))):
    roles = {normalize_role(r.codigo) for r in db.query(Rol).order_by(Rol.id)}
    return sorted(roles & KNOWN_ROLES)


@router.get("/modelos-dispositivo")
def listar_modelos_dispositivo(db: Session = Depends(business_db("catalogs"))):
    modelos = db.query(ModeloDispositivo).order_by(ModeloDispositivo.modelo, ModeloDispositivo.id)
    return [{"id": m.id, "modelo": m.modelo, "marca": m.marca, "version": m.version_hardware} for m in modelos]


class BodegaDatos(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    nombre: str = Field(min_length=1, max_length=100)
    direccion: str = Field(min_length=1, max_length=200)
    valle_vitivinicola: str = Field(min_length=1, max_length=100)
    comuna: str = Field(min_length=1, max_length=100)
    region: str = Field(min_length=1, max_length=100)


def ficha_bodega(bodega):
    return {"id": bodega.id, **{key: getattr(bodega, key) for key in BodegaDatos.model_fields}}


def guardar_bodega(db, bodega):
    try:
        db.flush()
        ficha = ficha_bodega(bodega)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "No se pudo guardar la bodega. Comprueba que el nombre sea único en la empresa")
    return ficha


@router.post("/bodegas", status_code=201)
def crear_bodega(payload: BodegaDatos, db: Session = Depends(business_db("admin"))):
    lock_company(db)
    admins = company_admin_ids(db)
    role_id = db.query(Rol.id).filter_by(codigo="admin").scalar()
    bodega = Bodega(empresa_id=db.info["access"].company_id, **payload.model_dump())
    db.add(bodega)
    db.add_all([UsuarioBodega(usuario_id=ident, bodega=bodega, rol_id=role_id) for ident in admins])
    return guardar_bodega(db, bodega)


@router.get("/bodegas/{id}")
def consultar_bodega(id: int, db: Session = Depends(business_db("catalogs"))):
    bodega = db.query(Bodega).filter_by(id=id).first()
    if bodega is None:
        raise HTTPException(404, "Bodega no encontrada")
    return ficha_bodega(bodega)


@router.put("/bodegas/{id}")
def editar_bodega(id: int, payload: BodegaDatos, db: Session = Depends(business_db("admin"))):
    lock_company(db)
    bodega = db.query(Bodega).filter_by(id=id).first()
    if bodega is None:
        raise HTTPException(404, "Bodega no encontrada")
    for key, value in payload.model_dump().items():
        setattr(bodega, key, value)
    return guardar_bodega(db, bodega)
