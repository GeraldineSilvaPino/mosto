"""Invocado por scripts.ensayar_presentacion sobre su propia flota efímera."""
import csv
from datetime import datetime
import os
from pathlib import Path
import re
import secrets
import sys

from playwright.sync_api import expect, sync_playwright


def ingresar(page, cuenta, password=None):
    page.get_by_label("Correo electrónico").fill(cuenta + "@example.invalid")
    clave = page.get_by_label("Contraseña", exact=True)
    clave.fill(password or os.environ["MOSTO_ENSAYO_PASSWORD"])
    clave.press("Enter")


def ficha(page, url):
    page.goto(url + "/historial-alertas")
    page.get_by_role("combobox", name="Cuba", exact=True).select_option(label="SIM-03")
    page.get_by_role("button", name=re.compile("Abrir ficha")).first.click()
    return page.get_by_role("dialog")


def comprobar_csv(page, nombre):
    with page.expect_download() as descarga:
        page.get_by_role("button", name=nombre).click()
    with Path(descarga.value.path()).open(encoding="utf-8-sig", newline="") as entrada:
        return list(csv.DictReader(entrada))


def recorrido(url):
    with sync_playwright() as pw, pw.firefox.launch() as browser:
        escritorio = browser.new_context(viewport={"width": 1366, "height": 900})
        page = escritorio.new_page()
        page.set_default_timeout(15000)
        page.goto(url + "/cubas/3")
        ingresar(page, "operador")
        expect(page).to_have_url(url + "/cubas/3")
        expect(page.get_by_role("heading", name=re.compile("SIM-03"))).to_be_visible()
        # Una respuesta 401 durante la consulta vuelve a guardar la ruta solicitada.
        page.evaluate("sessionStorage.setItem('mosto_auth_token', 'sesion-de-ensayo-expirada')")
        page.reload()
        expect(page.get_by_label("Correo electrónico")).to_be_visible()
        ingresar(page, "operador")
        expect(page).to_have_url(url + "/cubas/3")
        panel = ficha(page, url)
        with page.expect_response(lambda res: res.url.endswith("/atender")) as respuesta:
            panel.get_by_role("button", name="Atender incidencia").click()
        assert respuesta.value.ok, (respuesta.value.status, respuesta.value.text())
        expect(panel.locator(".attendance-record")).to_contain_text("Atención registrada")
        panel.get_by_text("Añadir nota de seguimiento").click()
        panel.get_by_label("Observación de seguimiento").fill("Revisión del enfriamiento simulado.")
        panel.get_by_role("button", name="Guardar nota").click()
        expect(panel.get_by_text("Revisión del enfriamiento simulado.", exact=True)).to_be_visible()
        panel.get_by_text("Registrar medición manual", exact=True).click()
        panel.get_by_role("region", name="Mediciones manuales").get_by_role("combobox", name=re.compile("^Variable")).select_option("temperatura")
        panel.get_by_label(re.compile("^Valor ")).fill("15")
        panel.get_by_label("Instrumento o referencia de equipo").fill("Patrón simulado de ensayo")
        panel.get_by_label("Evidencia y condiciones de la muestra").fill("Contraste ficticio para la presentación")
        panel.get_by_role("button", name="Guardar medición").click()
        expect(panel.get_by_text("Contraste ficticio para la presentación", exact=False).last).to_be_visible()
        panel.get_by_role("button", name="Cerrar ficha", exact=True).first.click()
        seleccion = comprobar_csv(page, re.compile("CSV selección"))
        assert seleccion and all(row["Cuba"] == "SIM-03" for row in seleccion)
        historico = comprobar_csv(page, "CSV histórico completo")
        assert len(historico) >= len(seleccion)
        page.get_by_label("Buscar incidencias").fill("ensayo sin coincidencias")
        expect(page.get_by_text("Sin incidencias para esta búsqueda")).to_be_visible()
        expect(page.get_by_role("button", name=re.compile("CSV selección"))).to_be_disabled()
        page.get_by_label("Buscar incidencias").fill("")
        page.route("**/api/alertas/exportar", lambda route: route.abort())
        page.get_by_role("button", name="CSV histórico completo").click()
        expect(page.get_by_text(re.compile("^Falló la descarga"))).to_be_visible()

        if os.getenv("MOSTO_CAPTURAS_ENSAYO"):
            page.screenshot(path=str(Path(os.environ["MOSTO_CAPTURAS_ENSAYO"]) / "auditoria.png"))
        movil = browser.new_context(viewport={"width": 390, "height": 844})
        lector = movil.new_page()
        lector.goto(url + "/historial-alertas")
        ingresar(lector, "lector")
        expect(lector).to_have_url(url + "/historial-alertas")
        panel = ficha(lector, url)
        expect(panel.get_by_text("Revisión del enfriamiento simulado.", exact=True)).to_be_visible()
        expect(panel.get_by_text("Contraste ficticio para la presentación", exact=False).last).to_be_visible()
        expect(panel.get_by_role("button", name="Atender incidencia")).to_have_count(0)
        expect(panel.get_by_role("button", name=re.compile("Resolver incidencia", re.I))).to_have_count(0)
        expect(panel.get_by_text("Registrar medición manual", exact=True)).to_have_count(0)
        assert lector.evaluate("document.documentElement.scrollWidth <= innerWidth")
        lector.keyboard.press("Escape")
        expect(panel).to_have_count(0)
        lector.goto(url + "/cubas/6")
        expect(lector.get_by_text("Sin registros de telemetría disponibles")).to_be_visible()
        expect(lector.get_by_role("button", name=re.compile("Iniciar Fermentación"))).to_have_count(0)
        for ruta, titulo, accion in [
            ("/dispositivos", "Dispositivos IoT", "Registrar dispositivo"),
            ("/perfiles-umbrales", "Perfil y umbrales", "Nuevo perfil"),
            ("/bitacora", "Bitácora de bodega", "Nueva entrada"),
        ]:
            lector.goto(url + ruta, wait_until="networkidle")
            expect(lector.get_by_role("heading", name=titulo, exact=True)).to_be_visible()
            expect(lector.get_by_role("button", name=accion, exact=True)).to_have_count(0)
        for ruta in ("/usuarios", "/configuracion-empresa"):
            lector.goto(url + ruta)
            expect(lector.get_by_role("heading", name="Acceso restringido")).to_be_visible()
        page.goto(url + "/perfiles-umbrales", wait_until="networkidle")
        expect(page.get_by_role("button", name="Editar umbrales")).to_have_count(0)
        page.goto(url + "/dispositivos")
        expect(page.get_by_role("button", name="Registrar dispositivo")).to_be_visible()
        page.get_by_role("button", name="Registrar dispositivo").click()
        alta = page.get_by_role("dialog")
        alta.get_by_label("Dirección MAC").fill("02:00:00:12:34:56")
        alta.get_by_role("combobox", name=re.compile("^Modelo")).select_option(label="Espressif · ESP32-WROOM-32D")
        alta.get_by_role("button", name="Registrar equipo").click()
        expect(alta.get_by_text("Dispositivo registrado.", exact=True)).to_be_visible()
        expect(alta.get_by_text("02:00:00:12:34:56", exact=True)).to_be_visible()
        alta.get_by_role("button", name="Asignar cuba", exact=True).click()
        alta.get_by_role("combobox", name=re.compile("^Cuba de destino")).select_option(label="Cuba REAL-06")
        alta.get_by_role("button", name="Confirmar asignación").click()
        expect(alta.get_by_text("Asignación actualizada.", exact=True)).to_be_visible()
        lector.clock.install()
        lector.goto(url + "/")
        lector.get_by_role("button", name="Estado térmico", exact=True).click()
        expect(lector.locator(".thermal-row .state.normal").first).to_be_visible()
        if os.getenv("MOSTO_CAPTURAS_ENSAYO"):
            lector.screenshot(path=str(Path(os.environ["MOSTO_CAPTURAS_ENSAYO"]) / "monitor-movil.png"))
        movil.set_offline(True)
        lector.clock.fast_forward(16 * 60000)
        expect(lector.locator(".thermal-row .state").filter(has_text="Lectura antigua")).to_have_count(5)
        expect(lector.get_by_text("Sin conexión con la telemetría")).to_be_visible()
        movil.set_offline(False)
        lector.clock.set_system_time(datetime.now().astimezone())
        lector.reload()
        expect(lector.get_by_text("SIM-03", exact=True).first).to_be_visible()
        admin = browser.new_context(viewport={"width": 1366, "height": 900}).new_page()
        admin.goto(url + "/usuarios")
        ingresar(admin, "demo")
        admin.get_by_role("button", name=re.compile("Ensayo lector")).click()
        admin.get_by_role("button", name="Restablecer contraseña").click()
        nueva = secrets.token_urlsafe(20)
        admin.get_by_label("Nueva contraseña").fill(nueva)
        admin.get_by_role("button", name="Guardar contraseña").click()
        expect(admin.get_by_role("status").filter(has_text="Contraseña actualizada")).to_be_visible()
        acceso = browser.new_page(viewport={"width": 1366, "height": 900})
        acceso.goto(url + "/recuperar-password")
        acceso.evaluate("document.documentElement.style.zoom = '2'")
        enlace = acceso.get_by_role("link", name="Volver al inicio de sesión")
        enlace.focus()
        enlace.press("Enter")
        ingresar(acceso, "lector", nueva)
        expect(acceso.get_by_role("heading", name="Monitor de bodega")).to_be_visible()
        print("Firefox: recuperación asistida, acceso y retorno, actuación, medición, lectura móvil, CSV y desconexión verificados.", flush=True)


if __name__ == "__main__":
    recorrido(sys.argv[1])
