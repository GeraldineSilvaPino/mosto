"""Run the reusable ESP32 for the explicitly selected winery."""
import argparse
import logging
import secrets
import time
from pathlib import Path
from uuid import uuid4

from app.database import SessionLocal
from app import models as m
from app.simulation.assigned import emit_due, provision_tank
from app.simulation.worker import FleetConfig
import os


def load_key(directory):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "device.key"
    if not path.exists():
        # Link a fully written file atomically, including when two workers start together.
        temporary = directory / str(uuid4())
        temporary.touch(mode=0o600)
        try:
            temporary.write_text(f"mosto_v2.{uuid4()}.{secrets.token_urlsafe(32)}", encoding="ascii")
            try:
                path.hardlink_to(temporary)
            except FileExistsError:
                pass
        finally:
            temporary.unlink()
    return path.read_text(encoding="ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bodega", type=int, default=os.getenv("MOSTO_DEMO_WAREHOUSE"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    args = parser.parse_args()
    if not args.bodega:
        parser.error("Configurar MOSTO_DEMO_WAREHOUSE de la empresa simulada")
    fleet = FleetConfig.model_validate_json(args.manifest.read_text(encoding="utf8"))
    original = {item.device_id: item.simulation.process_id for item in fleet.devices}
    installed = {}
    next_sample = {}
    refresh_at = 0
    while True:
        try:
            if time.monotonic() >= refresh_at:
                with SessionLocal() as db:
                    company = db.query(m.Bodega.empresa_id).filter_by(id=args.bodega).scalar()
                    if company is None:
                        raise ValueError("Bodega de simulación desconocida")
                    tanks = db.query(m.Cuba.id).join(m.Bodega).filter(m.Bodega.empresa_id == company).order_by(m.Cuba.id).all()
                for (tank_id,) in tanks:
                    if tank_id in installed:
                        continue
                    try:
                        with SessionLocal.begin() as db:
                            hardware = provision_tank(db, tank_id, args.state)
                        installed[tank_id] = hardware
                        print(f"Cuba {tank_id}: ESP32 fijo DEV-{hardware[0]:02d}", flush=True)
                    except Exception as error:
                        logging.error("Cuba %s: instalación pendiente (%s)", tank_id, type(error).__name__)
                refresh_at = time.monotonic() + 30
            with SessionLocal() as db:
                lots = db.query(m.ProcesoFermentacion.id, m.ProcesoFermentacion.cuba_id).filter(
                    m.ProcesoFermentacion.abierto, m.ProcesoFermentacion.cuba_id.in_(installed)).all()
            for process_id, tank_id in lots:
                device_id, token = installed[tank_id]
                last_process, due = next_sample.get(tank_id, (None, 0))
                if original.get(device_id) == process_id or (last_process == process_id and due > time.time()):
                    continue
                try:
                    with SessionLocal() as db:
                        receipt = emit_due(db, device_id, token)
                    if receipt:
                        next_sample[tank_id] = (process_id, receipt.observed_at.timestamp() + 300)
                        print(f"Proceso {receipt.process_id}, muestra {receipt.message_id}", flush=True)
                except Exception as error:
                    logging.error("DEV-%s, proceso %s: %s", device_id, process_id, type(error).__name__)
        except Exception as error:
            logging.error("No se pudo consultar la instalación (%s)", type(error).__name__)
        time.sleep(5)


if __name__ == "__main__":
    main()
