"""Crea una cuenta de plataforma en la base configurada, sin modificar cuentas existentes."""
import argparse
from getpass import getpass

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import Usuario, Rol
from app.routers.clientes import Correo, Nombre
from app.services.access import PLATFORM_ROLE
from app.services.auth_service import hash_password
from pydantic import TypeAdapter


def crear(db, nombre, correo, clave):
    nombre = TypeAdapter(Nombre).validate_python(nombre)
    correo = TypeAdapter(Correo).validate_python(correo).lower()
    if not 12 <= len(clave) <= 256:
        raise ValueError("La contraseña debe tener entre 12 y 256 caracteres")
    if db.query(Rol).filter_by(codigo="admin").first() is None:
        db.add(Rol(codigo="admin", descripcion="Administrador de bodega"))
    db.add(Usuario(nomb_compl=nombre, correo_elec=correo, empresa_id=None, rol=PLATFORM_ROLE,
                   activo=True, password_hash=hash_password(clave)))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("No se pudo crear la cuenta. Comprueba que el correo esté disponible") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nombre", required=True)
    parser.add_argument("--correo", required=True)
    args = parser.parse_args()
    clave = getpass("Contraseña de plataforma: ")
    if getpass("Repite la contraseña: ") != clave:
        parser.error("Las contraseñas deben coincidir")
    with SessionLocal() as db:
        try:
            crear(db, args.nombre, args.correo, clave)
        except ValueError as exc:
            parser.error(str(exc))
    print("Cuenta de plataforma creada.")
