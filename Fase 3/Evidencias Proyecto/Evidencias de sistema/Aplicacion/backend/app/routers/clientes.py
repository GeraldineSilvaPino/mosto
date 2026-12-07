"""Administración de clientes por la cuenta independiente de plataforma."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Bodega, EmpresaCliente, Rol, Usuario, UsuarioBodega
from app.services.access import require_platform_admin
from app.services.auth_service import hash_password

router = APIRouter(prefix="/api/plataforma/clientes", tags=["Empresas cliente"],
                   dependencies=[Depends(require_platform_admin)])
Correo = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100,
                   pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class AltaCliente(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    correo: Correo
    direccion: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    bodega: Nombre
    administrador: Nombre
    correo_administrador: Correo
    clave_inicial: str = Field(min_length=12, max_length=256, repr=False)


class EstadoCliente(BaseModel):
    activo: bool = Field(strict=True)


def ficha(empresa):
    return dict(id=empresa.id, nombre=empresa.nomb_emp, correo=empresa.email_emp,
                direccion=empresa.direccion_emp, activo=empresa.activo)


@router.get("")
def listar(db: Session = Depends(get_db)):
    return [ficha(e) for e in db.query(EmpresaCliente).order_by(EmpresaCliente.nomb_emp, EmpresaCliente.id)]


@router.post("", status_code=201)
def registrar(datos: AltaCliente, db: Session = Depends(get_db)):
    rol = db.query(Rol).filter_by(codigo="admin").first()
    if rol is None:
        raise HTTPException(409, "Falta el rol de administrador en el catálogo")
    correo = datos.correo_administrador.lower()
    if db.query(Usuario.id).filter(func.lower(Usuario.correo_elec) == correo).first():
        raise HTTPException(409, "El correo del administrador ya tiene cuenta")
    empresa = EmpresaCliente(nomb_emp=datos.nombre, email_emp=datos.correo.lower(), direccion_emp=datos.direccion,
                             activo=True)
    sede = Bodega(nombre=datos.bodega, empresa=empresa)
    admin = Usuario(nomb_compl=datos.administrador, correo_elec=correo, empresa=empresa, activo=True,
                    password_hash=hash_password(datos.clave_inicial), rol="admin")
    db.add(UsuarioBodega(usuario=admin, bodega=sede, rol=rol))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Ya existe una empresa o cuenta con los datos indicados")
    return ficha(empresa)


@router.patch("/{id}/estado")
def cambiar_estado(id: int, datos: EstadoCliente, db: Session = Depends(get_db)):
    empresa = db.query(EmpresaCliente).filter_by(id=id).with_for_update().first()
    if empresa is None:
        raise HTTPException(404, "Empresa no encontrada")
    empresa.activo = datos.activo
    db.commit()
    return ficha(empresa)
