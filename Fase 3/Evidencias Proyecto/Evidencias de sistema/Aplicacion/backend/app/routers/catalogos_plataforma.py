"""Mantenimiento de referencias compartidas por todas las bodegas."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Cepa, ModeloDispositivo, Rol, TipoMaterialCuba
from app.services.access import KNOWN_ROLES, normalize_role, require_platform_admin

router = APIRouter(prefix="/api/plataforma/catalogos", tags=["Catálogos de plataforma"],
                   dependencies=[Depends(require_platform_admin)])
Nombre = Annotated[str, StringConstraints(min_length=1, max_length=100)]
Corto = Annotated[str, StringConstraints(max_length=50)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MaterialDatos(Entrada):
    nombre: Nombre


class CepaDatos(Entrada):
    nombre_variedad: Nombre
    tipo_uva: Corto | None = None


class ModeloDatos(Entrada):
    modelo: Nombre
    marca: Nombre | None = None
    version_hardware: Corto | None = None
    arquitectura: Nombre | None = None


class RolDatos(Entrada):
    codigo: Nombre
    descripcion: Annotated[str, StringConstraints(max_length=200)] | None = None


Catalogo = Literal["cepas", "materiales", "modelos", "roles"]
Datos = CepaDatos | MaterialDatos | ModeloDatos | RolDatos
CATALOGOS = {
    "cepas": (Cepa, CepaDatos),
    "materiales": (TipoMaterialCuba, MaterialDatos),
    "modelos": (ModeloDispositivo, ModeloDatos),
    "roles": (Rol, RolDatos),
}


def ficha(fila, esquema):
    return {"id": fila.id, **{k: getattr(fila, k) for k in esquema.model_fields}}


@router.get("/{catalogo}")
def listar(catalogo: Catalogo, db: Session = Depends(get_db)):
    modelo, esquema = CATALOGOS[catalogo]
    return [ficha(fila, esquema) for fila in db.query(modelo).order_by(modelo.id)]


def guardar(catalogo, datos, db, ident=None):
    modelo, esquema = CATALOGOS[catalogo]
    if not isinstance(datos, esquema):
        raise HTTPException(422, "Los campos no corresponden al catálogo elegido")
    fila = modelo() if ident is None else db.get(modelo, ident, with_for_update=True)
    if fila is None:
        raise HTTPException(404, "Entrada de catálogo inexistente")
    if catalogo == "roles":
        if ident is not None and datos.codigo != fila.codigo:
            raise HTTPException(409, "El código de un rol existente es permanente")
        if ident is None:
            if datos.codigo not in KNOWN_ROLES:
                raise HTTPException(422, "El código debe corresponder a un rol con permisos definidos")
            if any(normalize_role(codigo) == datos.codigo for codigo, in db.query(Rol.codigo)):
                raise HTTPException(409, "Ese rol ya existe")
    for campo, valor in datos.model_dump().items():
        setattr(fila, campo, valor or None)
    db.add(fila)
    try:
        db.flush()
        resultado = ficha(fila, esquema)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "El valor ya existe en este catálogo") from exc
    return resultado


@router.post("/{catalogo}", status_code=201)
def crear(catalogo: Catalogo, datos: Datos, db: Session = Depends(get_db)):
    return guardar(catalogo, datos, db)


@router.put("/{catalogo}/{ident}")
def editar(catalogo: Catalogo, ident: int, datos: Datos, db: Session = Depends(get_db)):
    return guardar(catalogo, datos, db, ident)
