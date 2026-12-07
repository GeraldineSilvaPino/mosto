"""Exercise both orders through the same API endpoints as the tank and inventory forms."""
from datetime import timedelta

import pytest

from app import models as m
from app.database import SessionLocal
from app.services.telemetry_v2 import utc_now
from app.simulation.assigned import emit_due, provision_tank



@pytest.mark.parametrize("brix", [10, 35])
def test_fixed_esp32_cycle(client, tmp_path, monkeypatch, brix):
    # Add a new empty tank and discover it just as the fleet service does.
    with SessionLocal.begin() as db:
        old = db.get(m.Cuba, 1)
        tank = m.Cuba(codigo="VACIA", bodega_id=old.bodega_id, material_id=old.material_id,
                      cap_litros=10000, estado_operativo="disponible")
        db.add(tank)
        db.flush()
        tank_id = tank.id
    with SessionLocal.begin() as db:
        device, token = provision_tank(db, tank_id, tmp_path)
    with SessionLocal.begin() as db:
        assert provision_tank(db, tank_id, tmp_path) == (device, token)
    assert client.get(f"/api/cubas/{tank_id}").json()["esp32_fijo_id"] == device
    assert client.post("/api/dispositivos/desvincular", json={"dispositivo_id":device}).status_code == 409
    def start():
        response = client.post("/api/procesos/iniciar", json={"cuba_id": tank_id, "perfil_id": 1, "brix_inicial": brix,
                                    "volumen_litros": 1000, "brix_objetivo": 2, "dias_estimados": 14})
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def tick(now=None):
        with SessionLocal() as db:
            return emit_due(db, device, token, now)

    assert tick() is None
    process = start()
    receipt = tick()
    assert receipt.process_id == process
    assert receipt.brix_apparent.value == pytest.approx(brix, abs=0.15)
    assert receipt.temperature_c.value is not None and receipt.ph is not None
    assert tick() is None
    later = utc_now() + timedelta(minutes=5)
    monkeypatch.setattr("app.services.telemetry_v2.utc_now", lambda: later)
    assert tick(later).process_id == process
    assert client.patch(f"/api/procesos/{process}/finalizar").status_code == 200
    assert tick(later) is None
    assert client.get(f"/api/dispositivos/{device}").json()["assignedCubaId"] == tank_id
    new_process = start()
    assert tick().process_id == new_process
    with SessionLocal() as db:
        assert db.query(m.LecturaTelemetria).filter_by(fermentacion_id=process).count() == 2
