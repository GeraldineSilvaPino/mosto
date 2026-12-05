"""Alta atómica y suspensión por el administrador de plataforma."""
import pytest
from sqlalchemy import func

from app.database import SessionLocal
from app.models import Bodega, EmpresaCliente, Usuario
from scripts.crear_admin_plataforma import crear

URL = "/api/plataforma/clientes"
PASSWORD = "clave-solo-de-ensayo"
ALTA = dict(nombre="Viña Norte", direccion="Ruta 8", correo="contacto@example.invalid",
            bodega="Bodega Norte", administrador="Encargada Norte",
            correo_administrador="norte@example.invalid", clave_inicial=PASSWORD)


def login(client, email):
    return client.post("/api/auth/login", json={"email": email, "password": PASSWORD})


@pytest.fixture
def plataforma(client):
    with SessionLocal() as db:
        crear(db, "Plataforma", "plataforma@example.invalid", PASSWORD)
    response = login(client, "plataforma@example.invalid").json()
    assert response["user"]["platform_admin"] and not response["user"]["company_admin"]
    return {"Authorization": "Bearer " + response["access_token"]}


def test_alta_suspension_y_reactivacion(client, plataforma):
    for method, path, datos in (("GET", URL, None), ("POST", URL, ALTA), ("PATCH", URL + "/1/estado", {"activo": False})):
        assert client.request(method, path, json=datos).status_code == 403
    assert client.get("/api/cubas", headers=plataforma).status_code == 403
    identidad = client.get("/api/auth/me", headers=plataforma).json()
    assert identidad["platform_admin"]
    assert client.patch(f"/api/usuarios/{identidad['id']}/password", json={"password": PASSWORD}).status_code == 404
    assert client.patch("/api/usuarios/1/rol", json={"bodega_id": 1, "role": "administrador_plataforma"}).status_code == 422
    respuesta = client.post(URL, json=ALTA, headers=plataforma)
    assert respuesta.status_code == 201, respuesta.text
    empresa = respuesta.json()
    assert empresa["activo"] and empresa["nombre"] == ALTA["nombre"]
    estado = URL + "/" + str(empresa["id"]) + "/estado"
    sesion = login(client, ALTA["correo_administrador"]).json()
    assert sesion["user"]["company_admin"] and not sesion["user"]["platform_admin"]
    personal = {"Authorization": "Bearer " + sesion["access_token"]}
    bodegas = client.get("/api/bodegas", headers=personal).json()
    assert [b["nombre"] for b in bodegas] == ["Bodega Norte"]
    assert client.patch(estado, json={"activo": False}, headers=plataforma).status_code == 200
    assert login(client, ALTA["correo_administrador"]).status_code == 403
    for method, path, datos in (("GET", "/api/bodegas", None), ("PUT", "/api/empresa", {"brandName": "Cambio"})):
        denied = client.request(method, path, json=datos, headers=personal)
        assert denied.status_code == 403 and denied.headers["x-mosto-session"] == "suspended"
    assert client.get("/api/bodegas").status_code == 200
    assert client.patch(estado, json={"activo": True}, headers=plataforma).status_code == 200
    assert login(client, ALTA["correo_administrador"]).status_code == 200
    assert client.get("/api/bodegas", headers=personal).json() == bodegas


def test_duplicate_or_invalid_onboarding_has_no_partial_data(client, plataforma):
    assert client.post(URL, headers=plataforma, json=ALTA).status_code == 201
    for delta, status in (({"nombre": "Otra"}, 409), ({"correo_administrador": "otro@example.invalid"}, 409),
                          ({"correo": "sin-dominio"}, 422), ({"direccion": "   "}, 422)):
        assert client.post(URL, headers=plataforma, json={**ALTA, **delta}).status_code == status
    with SessionLocal() as db:
        assert db.query(EmpresaCliente).count() == db.query(Bodega).count() == 2
        assert db.query(Usuario).filter(func.lower(Usuario.correo_elec) == "otro@example.invalid").count() == 0


def test_platform_access_rechecked_after_account_deactivation(client, plataforma):
    with SessionLocal() as db:
        db.query(Usuario).filter_by(correo_elec="plataforma@example.invalid").one().activo = False
        db.commit()
    assert client.get(URL, headers=plataforma).status_code == 401


@pytest.mark.parametrize("tipo,datos,cambio,duplicado,lectura", [
    ("materiales", {"nombre": "Granito"}, {"nombre": "Piedra"}, {"nombre": " piedra "}, "/api/materiales-cuba"),
    ("cepas", {"nombre_variedad": "Cariñena"}, {"tipo_uva": "Tinto"}, {"nombre_variedad": "cariñena"}, "/api/cepas"),
    ("modelos", {"modelo": "Nodo V"}, {"arquitectura": "Xtensa"}, {"modelo": "nodo v"}, "/api/modelos-dispositivo"),
])
def test_mantener_catalogos(client, plataforma, tipo, datos, cambio, duplicado, lectura):
    url = "/api/plataforma/catalogos/" + tipo
    assert client.post(url, json=datos).status_code == 403
    alta = client.post(url, json=datos, headers=plataforma)
    assert alta.status_code == 201, alta.text
    ident = alta.json()["id"]
    path = f"{url}/{ident}"
    assert client.put(path, json=cambio).status_code == 403
    edit = client.put(path, json={**datos, **cambio}, headers=plataforma)
    assert edit.status_code == 200 and edit.json().items() >= cambio.items()
    assert client.post(url, json=duplicado, headers=plataforma).status_code == 409
    assert edit.json() in client.get(url, headers=plataforma).json()
    assert any(fila["id"] == ident for fila in client.get(lectura).json())
    if tipo == "modelos":
        assert client.post(url, json={**datos, "marca": "Otra"}, headers=plataforma).status_code == 201


def test_catalogo_roles_conserva_los_permisos(client, plataforma):
    url = "/api/plataforma/catalogos/roles"
    rol = client.get(url, headers=plataforma).json()[0]
    path = f"{url}/{rol['id']}"
    datos = {"codigo": rol["codigo"], "descripcion": "Descripción revisada"}
    assert client.put(path, json=datos).status_code == 403
    assert client.put(path, json=datos, headers=plataforma).json()["descripcion"] == datos["descripcion"]
    assert client.post(url, json=datos, headers=plataforma).status_code == 409
    assert client.post(url, json={"codigo": "supervisor"}, headers=plataforma).status_code == 422
    assert client.put(path, json={"codigo": "otro"}, headers=plataforma).status_code == 409
    assert "admin" in client.get("/api/roles").json()
