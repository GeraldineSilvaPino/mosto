"""Ensayo local de la flota operativa v2 sobre una base efímera y loopback."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
from getpass import getpass
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
from threading import Thread
import time

import httpx
import uvicorn


def ensayar(carpeta, dist, puerto, password, solo_comprobar, navegador):
    # Configurar el destino antes de importar los módulos que crean el motor SQL.
    os.environ.update(MOSTO_ENV="demo", JWT_SECRET_KEY=secrets.token_hex(32),
                      MOSTO_SIMULATOR_KEY=secrets.token_hex(32),
                      DATABASE_URL="sqlite:///" + (carpeta / "mosto_demo.db").as_posix())
    from starlette.applications import Starlette
    from starlette.routing import Mount, Route
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
    from app import models as m
    from app.database import engine, SessionLocal, settings
    from app.demo_seed import seed_demo
    from app.main import app
    from app.migrations import upgrade_local
    from app.simulation.winery import create_winery_fleet
    from app.simulation.worker import Worker

    upgrade_local(settings.database_url, "demo")
    with SessionLocal() as db, db.begin():
        seed_demo(db, password, tank_count=0, quick_logins=False, commit=False)
        fleet, keys = create_winery_fleet(db, db.query(m.Bodega).one(),
            db.query(m.PerfilFermentacion).one(), db.query(m.TipoMaterialCuba).first(),
            db.query(m.ModeloDispositivo).first(), db.query(m.Usuario).one())

    # A separate password keeps the platform role independent of the winery demo logins.
    clave_plataforma = secrets.token_urlsafe(24) if navegador else os.getenv("MOSTO_ENSAYO_CLAVE_PLATAFORMA")
    if clave_plataforma:
        from scripts.crear_admin_plataforma import crear
        with SessionLocal() as db:
            crear(db, "Administración de ensayo", "plataforma@example.invalid", clave_plataforma)

    async def frontend(request):
        return FileResponse(dist / "index.html")

    # Dejar / para Vue, incluso al recargar el monitor desde la barra del navegador.
    web = Starlette(routes=[
        Route("/api/{ruta:path}", app, methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]),
        Mount("/assets", StaticFiles(directory=dist / "assets")),
        Route("/{ruta:path}", frontend),
    ])

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", puerto))
        sock.listen()
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(web, log_level="warning", access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 20
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("La API local no pudo arrancar")
                time.sleep(.05)
            with httpx.Client(base_url=url, timeout=45, trust_env=False) as api:
                auth = api.post("/api/auth/login", json={"email": "demo@example.invalid", "password": password})
                api.headers["Authorization"] = "Bearer " + auth.raise_for_status().json()["access_token"]
                for rol in ("operador", "lector"):
                    api.post("/api/usuarios", json={"name": "Ensayo " + rol, "email": rol + "@example.invalid",
                        "role": rol, "password": password, "bodega_id": 1}).raise_for_status()
                config = fleet.model_copy(update={"base_url": url})
                with closing(Worker(config, carpeta / "emisor.sqlite", keys=keys, recover_history=True)) as worker:
                    ahora = datetime.now(timezone.utc)
                    # Reproducir la historia primero y después tres observaciones sucesivas.
                    for minutos in (10, 10, 10, 10, 5, 0):
                        worker.tick(ahora - timedelta(minutes=minutos), max_per_device=100)
                    nodo = config.devices[0]
                    api.post("/api/v2/telemetria/estado", headers={"X-Mosto-Device-Key": keys[nodo.key_env]},
                             json={"device_id": nodo.device_id, "observed_at": ahora.isoformat(),
                                   "battery_pct": 18, "battery_voltage": 3.48, "rssi_dbm": -72,
                                   "network_state": "conectado"}).raise_for_status()
                    cubas = api.get("/api/cubas").raise_for_status().json()
                    scores = {c["codigo_cuba"]: c["prediccion_ml"]["riesgo_pct"] for c in cubas
                              if c["codigo_cuba"].startswith("SIM-") and c["prediccion_ml"]}
                    alertas = api.get("/api/alertas").raise_for_status().json()
                    if len(scores) != 5 or None in scores.values() or not any(
                        a["cuba_codigo"] == "SIM-03" and a["version_regla"] for a in alertas):
                        raise RuntimeError(f"Ensayo incompleto. Riesgos {scores}, incidencias {len(alertas)}")
                    print(f"Ensayo preparado en {url} · Riesgo experimental (%) {scores}", flush=True)
                    print("SIM-03 tiene una incidencia. Cuentas: demo, operador y lector @example.invalid.", flush=True)
                    if navegador:
                        script = dist.parent / "tests" / "recorrido_mvp.py"
                        subprocess.run([os.getenv("MOSTO_PYTHON_NAVEGADOR", sys.executable), str(script), url],
                                       env={**os.environ, "MOSTO_ENSAYO_PASSWORD": password,
                                            "MOSTO_ENSAYO_CLAVE_PLATAFORMA": clave_plataforma}, check=True)
                    elif not solo_comprobar:
                        print("Ctrl+C finaliza el ensayo y elimina su base temporal.", flush=True)
                        while True:
                            worker.tick(max_per_device=100)
                            time.sleep(5)
        finally:
            server.should_exit = True
            thread.join()
            engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--puerto", type=int, default=8186)
    parser.add_argument("--comprobar", action="store_true", help="Verifica cinco estimaciones y la incidencia y termina")
    parser.add_argument("--probar-navegador", action="store_true", help="Ejecuta el recorrido funcional en Firefox")
    args = parser.parse_args()
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        parser.error("Compila el frontend con npm run build antes del ensayo")
    password = secrets.token_urlsafe(24) if args.comprobar or args.probar_navegador else (
        os.getenv("MOSTO_ENSAYO_PASSWORD") or getpass("Contraseña local de ensayo (12 caracteres como mínimo): "))
    if not 12 <= len(password) <= 256:
        parser.error("Usa entre 12 y 256 caracteres")
    try:
        with tempfile.TemporaryDirectory(prefix="mosto-ensayo-") as directorio:
            ensayar(Path(directorio), dist, args.puerto, password, args.comprobar, args.probar_navegador)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
