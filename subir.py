"""Sube el vídeo del día a YouTube Studio (LoMejorDeReddit) con Playwright y Brave.

Uso:
  python subir.py --iniciar-sesion        abre Studio para que Victor inicie sesión con promo4yt (una vez)
  python subir.py <carpeta_dia>           sube y programa según metadatos.json
  python subir.py <carpeta_dia> --privado sube en privado (pruebas)
  python subir.py <carpeta_dia> --probar-programacion  rellena y comprueba la programación, pero guarda en privado
  python subir.py <carpeta_dia> --programar-subido  programa un vídeo ya subido en privado (OK de Victor)
Devuelve 0 si se ha subido (imprime la URL), 1 si falla (guarda error_subida.png y avisa por Telegram).
"""
import json
import os
import re
import sys
from datetime import datetime

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

from canalreddit import aviso
from canalreddit.candado import candado
from canalreddit.estado import escribir_estado

RUTA = os.path.dirname(os.path.abspath(__file__))
PERFIL = os.path.join(RUTA, "perfil_chrome")
RUTA_CANDADO = os.path.join(RUTA, "salida", "procesos", "subida.lock")  # una subida a la vez (mismo perfil)
BRAVE = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
ID_CANAL = "UCcuhAOTXRnLI3frkY-aUN_w"
URL_STUDIO = f"https://studio.youtube.com/channel/{ID_CANAL}/videos/upload?d=ud"
ESPERA = 60_000
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"]  # como los escribe Studio


def fecha_studio(fFecha: datetime) -> tuple[str, str]:
    return f"{fFecha.day} {MESES[fFecha.month - 1]} {fFecha.year}", f"{fFecha.hour}:{fFecha.minute:02d}"


def unir_tags(lstTags: list[str]) -> str:
    return ", ".join(t.strip() for t in lstTags if t.strip())


def _no_recuperar_pestanas() -> None:
    """Brave recuperaba al abrir todas las pestañas de la vez anterior y se iban acumulando decenas
    (Victor, 13/12/2026): se borran las sesiones guardadas y se le dice que empiece con una pestaña nueva."""
    import glob
    import shutil
    strDefault = os.path.join(PERFIL, "Default")
    shutil.rmtree(os.path.join(strDefault, "Sessions"), ignore_errors=True)
    for strArchivo in glob.glob(os.path.join(strDefault, "Current *")) + glob.glob(os.path.join(strDefault, "Last *")):
        try:
            os.remove(strArchivo)
        except OSError:
            pass
    strPrefs = os.path.join(strDefault, "Preferences")
    try:
        with open(strPrefs, encoding="utf-8") as f:
            dicPrefs = json.load(f)
        dicPrefs.setdefault("session", {})["restore_on_startup"] = 5  # 5 = abrir la página de nueva pestaña
        dicPrefs.setdefault("profile", {})["exit_type"] = "Normal"
        with open(strPrefs, "w", encoding="utf-8") as f:
            json.dump(dicPrefs, f)
    except (OSError, ValueError):
        pass


def limpiar_copias_studio() -> float:
    """Studio guarda en el navegador una copia de cada vídeo que se sube (IndexedDB, para reanudar la subida)
    y, como cerramos el navegador al acabar, no la borra nunca: llegó a 25 GB (Victor, 14/12/2026).
    Se borra el almacén de Studio antes de abrir el navegador (la sesión de Google está en las cookies, no aquí).
    Devuelve los GB liberados."""
    import shutil
    strCarpeta = os.path.join(PERFIL, "Default", "IndexedDB")
    iBytes = 0
    for strNombre in ("https_studio.youtube.com_0.indexeddb.blob", "https_studio.youtube.com_0.indexeddb.leveldb"):
        strRuta = os.path.join(strCarpeta, strNombre)
        if not os.path.isdir(strRuta):
            continue
        for strRaiz, _, lstArchivos in os.walk(strRuta):
            for strArchivo in lstArchivos:
                try:
                    iBytes += os.path.getsize(os.path.join(strRaiz, strArchivo))
                except OSError:
                    pass
        shutil.rmtree(strRuta, ignore_errors=True)
    return iBytes / 1024 ** 3


def _abrir(p):
    _no_recuperar_pestanas()
    try:
        limpiar_copias_studio()
    except Exception:  # noqa: BLE001 - la limpieza nunca debe impedir subir
        pass
    contexto = p.chromium.launch_persistent_context(
        PERFIL, executable_path=BRAVE, headless=False, locale="es-ES", timezone_id="Europe/Madrid",
        ignore_default_args=["--enable-automation"],
        args=["--disable-blink-features=AutomationControlled", "--hide-crash-restore-bubble"],
        viewport={"width": 1400, "height": 900})
    # Por si aun así se abre con varias pestañas: se deja solo una
    for pagina in contexto.pages[1:]:
        try:
            pagina.close()
        except Exception:  # noqa: BLE001
            pass
    return contexto


def iniciar_sesion() -> int:
    with sync_playwright() as p:
        contexto = _abrir(p)
        pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
        pagina.goto(f"https://studio.youtube.com/channel/{ID_CANAL}")
        print("Inicia sesión con la cuenta de LoMejorDeReddit y cierra la ventana al terminar.")
        pagina.wait_for_event("close", timeout=0)
        contexto.close()
    return 0


class PasoFallido(Exception):
    pass


def _paso(strNombre: str, funcion):
    try:
        return funcion()
    except PlaywrightTimeout as ex:
        raise PasoFallido(f"paso «{strNombre}»: {ex.message.splitlines()[0]}") from ex


def _escribir(pagina, strSelector: str, strTexto: str) -> None:
    caja = pagina.locator(strSelector).first
    caja.wait_for(timeout=ESPERA)
    caja.click()
    pagina.keyboard.press("Control+A")
    pagina.keyboard.press("Delete")
    pagina.keyboard.insert_text(strTexto)


_PORCENTAJE = re.compile(r"(\d+(?:[.,]\d+)?)\s?%")
_TERMINADA = re.compile(r"(completad|procesad|procesamiento|retrasad|comprobaciones|complete|processing|checks|delayed)", re.I)


def porcentaje_subida(strTexto: str) -> float | None:
    m = _PORCENTAJE.search(strTexto)
    return float(m.group(1).replace(",", ".")) if m else None


def subida_terminada(strTexto: str) -> bool:
    return bool(strTexto) and porcentaje_subida(strTexto) is None and bool(_TERMINADA.search(strTexto))


def minutos_maximos_subida(iBytes: int) -> int:
    """90 min para un vídeo normal; las recopilaciones (~18 GB) tienen 15 min más por cada GB de más."""
    return max(90, round(15 * iBytes / 1e9))


def _esperar_subida(pagina, strCarpeta: str) -> None:
    """Sigue el % de subida de Studio y lo apunta en estado.json."""
    progreso = pagina.locator("ytcp-video-upload-progress").first
    iMinutos = minutos_maximos_subida(os.path.getsize(os.path.join(strCarpeta, "video.mp4")))
    for _ in range(iMinutos * 12):
        strTexto = progreso.inner_text(timeout=ESPERA).strip()
        if subida_terminada(strTexto):
            escribir_estado(strCarpeta, "subida", 100, "Subida completada")
            return
        dPorcentaje = porcentaje_subida(strTexto)
        escribir_estado(strCarpeta, "subida", dPorcentaje or 0, strTexto.splitlines()[0][:80] if strTexto else "")
        pagina.wait_for_timeout(5000)
    raise PasoFallido(f"paso «esperar subida»: más de {iMinutos} minutos subiendo")


_PATRON_FECHA = re.compile(r"\d{1,2} \w+\.? \d{4}")
_PATRON_HORA = re.compile(r"\d{1,2}:\d{2}")


def _campo_por_valor(pagina, patron, bSoloVisibles: bool = True):
    """Campo de texto de Studio cuyo valor actual encaja con el patrón (los id de Studio cambian)."""
    campos = pagina.locator("tp-yt-paper-input input")
    for _ in range(30):  # hasta 15 s: el calendario tarda en abrirse
        for i in range(campos.count()):
            campo = campos.nth(i)
            if (not bSoloVisibles or campo.is_visible()) and patron.fullmatch(campo.input_value().strip()):
                return campo
        pagina.wait_for_timeout(500)
    raise PlaywrightTimeout(f"no hay ningún campo con valor tipo {patron.pattern}")


def _escribir_en(pagina, caja, strTexto: str) -> None:
    caja.click(timeout=ESPERA)
    pagina.keyboard.press("Control+A")
    pagina.keyboard.press("Delete")
    pagina.keyboard.insert_text(strTexto)


def _leer(pagina, strSelector: str) -> str:
    return pagina.locator(strSelector).first.evaluate("e => e.value !== undefined ? e.value : e.innerText")


def _abrir_dialogo_subida(pagina) -> None:
    """Espera el cuadro «Subir vídeos» (lo abre ?d=ud); si no sale, lo abre con Crear → Subir vídeos."""
    boton = pagina.get_by_text("Seleccionar archivos").first
    try:
        boton.wait_for(state="visible", timeout=15000)
        return
    except PlaywrightTimeout:
        pass
    _paso("botón crear", lambda: pagina.locator("ytcp-button.ytcpAppHeaderCreateIcon").first.click(timeout=ESPERA))
    _paso("menú subir vídeos", lambda: pagina.get_by_text("Subir vídeos").first.click(timeout=ESPERA))
    _paso("cuadro de subida", lambda: boton.wait_for(state="visible", timeout=ESPERA))


_CONFIRMACION = re.compile(r"(Se está procesando el vídeo|Vídeo publicado|Vídeo programado|se configurará como|Video processing|Video published)", re.I)


_AVISO_COMPROBANDO = re.compile(r"(Aún estamos comprobando tu contenido|still checking your content)", re.I)
_BOTON_ENTENDIDO = re.compile(r"^(Entendido|Got it)$", re.I)


def _esperar_confirmacion(pagina) -> None:
    """Tras «Guardar» Studio cierra el cuadro de subida y muestra un aviso final (procesando, publicado o programado).

    Si las comprobaciones de copyright aún no han terminado, antes sale el aviso «Aún estamos
    comprobando tu contenido» con un botón «Entendido» que hay que pulsar para que se guarde.
    """
    for _ in range(24):  # 2 minutos
        if pagina.get_by_text(_AVISO_COMPROBANDO).count() > 0:
            boton = pagina.get_by_role("button", name=_BOTON_ENTENDIDO)
            if boton.count() > 0 and boton.first.is_visible():
                boton.first.click()
                print("aviso «aún estamos comprobando» aceptado", flush=True)
                pagina.wait_for_timeout(3000)
        if pagina.get_by_text(_CONFIRMACION).count() > 0 or not pagina.locator("#done-button").first.is_visible():
            return
        pagina.wait_for_timeout(5000)
    raise PlaywrightTimeout("Studio no ha confirmado el guardado en 2 minutos")


def _subir_en(pagina, strCarpeta: str, dicMeta: dict, bPrivado: bool, bProbarProgramacion: bool = False) -> str:
    strVideo = os.path.abspath(os.path.join(strCarpeta, "video.mp4"))
    strMiniatura = os.path.abspath(os.path.join(strCarpeta, "miniatura.jpg"))
    _paso("abrir Studio", lambda: pagina.goto(URL_STUDIO, timeout=ESPERA))
    if "accounts.google.com" in pagina.url:
        raise PasoFallido("la sesión de Google ha caducado: ejecuta subir.py --iniciar-sesion")
    _abrir_dialogo_subida(pagina)
    _paso("elegir archivo", lambda: pagina.locator("input[type=file]").first.set_input_files(strVideo, timeout=ESPERA))
    _paso("título", lambda: _escribir(pagina, "#title-textarea #textbox", dicMeta["titulo"]))
    _paso("descripción", lambda: _escribir(pagina, "#description-textarea #textbox", dicMeta["descripcion"]))
    strDescripcion = _leer(pagina, "#description-textarea #textbox")
    if "\n0:00 " not in strDescripcion:
        raise PasoFallido("paso «descripción»: los saltos de línea de los capítulos no se han conservado")
    _paso("miniatura", lambda: pagina.locator("input#file-loader").set_input_files(strMiniatura, timeout=ESPERA))
    _paso("no es para niños", lambda: pagina.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").click(timeout=ESPERA))
    _paso("mostrar más", lambda: pagina.locator("#toggle-button").click(timeout=ESPERA))
    _paso("tags", lambda: pagina.locator("#tags-container input, ytcp-free-text-chip-bar input").first.fill(unir_tags(dicMeta["tags"]) + ",", timeout=ESPERA))
    for _ in range(3):
        _paso("siguiente", lambda: pagina.locator("#next-button").click(timeout=ESPERA))
    if bPrivado and not bProbarProgramacion:
        _paso("privado", lambda: pagina.locator("tp-yt-paper-radio-button[name='PRIVATE']").click(timeout=ESPERA))
    else:
        fPub = datetime.strptime(dicMeta["fecha_publicacion"], "%Y-%m-%d %H:%M")
        strFecha, strHora = fecha_studio(fPub)
        _paso("programar", lambda: pagina.locator("#second-container-expand-button").click(timeout=ESPERA))
        _paso("abrir calendario", lambda: pagina.locator("#datepicker-trigger").click(timeout=ESPERA))
        _paso("fecha", lambda: _escribir_en(pagina, _campo_por_valor(pagina, _PATRON_FECHA), strFecha))
        pagina.keyboard.press("Enter")
        pagina.wait_for_timeout(800)
        _paso("hora", lambda: _escribir_en(pagina, _campo_por_valor(pagina, _PATRON_HORA), strHora))
        pagina.keyboard.press("Enter")
        pagina.wait_for_timeout(1000)
        strFechaLeida = pagina.locator("#datepicker-trigger").first.inner_text().strip()
        strHoraLeida = _campo_por_valor(pagina, _PATRON_HORA, bSoloVisibles=False).input_value().strip()
        if strFechaLeida.replace(".", "") != strFecha or strHoraLeida.lstrip("0") != strHora:
            raise PasoFallido(f"paso «programar»: Studio muestra «{strFechaLeida} {strHoraLeida}» en vez de «{strFecha} {strHora}»")
        print(f"programación comprobada: {strFechaLeida} {strHoraLeida}", flush=True)
        if bProbarProgramacion:
            _paso("desplegar visibilidad", lambda: pagina.get_by_text("Guardar o publicar").first.click(timeout=ESPERA))
            _paso("volver a privado", lambda: pagina.locator("tp-yt-paper-radio-button[name='PRIVATE']").click(timeout=ESPERA))
    strUrl = _paso("leer enlace", lambda: pagina.locator("a[href*='youtu.be/'], a.ytcp-video-info, span.video-url-fadeable a").first.get_attribute("href", timeout=ESPERA))
    if not strUrl:
        raise PasoFallido("paso «leer enlace»: Studio no ha dado el enlace del vídeo")
    _paso("ver progreso", lambda: pagina.locator("ytcp-video-upload-progress").first.wait_for(timeout=ESPERA))
    _paso("esperar subida", lambda: _esperar_subida(pagina, strCarpeta))
    _paso("volver a visibilidad", lambda: _volver_a_visibilidad(pagina))
    if not (bPrivado and not bProbarProgramacion):
        strFechaFinal = pagina.locator("#datepicker-trigger").first.inner_text().strip()
        if strFechaFinal.replace(".", "") != strFecha:
            raise PasoFallido(f"paso «guardar»: tras la subida Studio muestra la fecha «{strFechaFinal}» en vez de «{strFecha}»")
    _paso("guardar", lambda: pagina.locator("#done-button").click(timeout=ESPERA))
    # Al guardar se cierra el cuadro de subida (luego sale «Vídeo publicado» o «Se está procesando el vídeo»).
    _paso("confirmación", lambda: _esperar_confirmacion(pagina))
    return strUrl


def _volver_a_visibilidad(pagina) -> None:
    """Con vídeos muy grandes, al terminar la subida Studio vuelve el cuadro a «Detalles» y el botón
    «Guardar» desaparece: se pulsa «Siguiente» hasta volver a la pestaña de visibilidad."""
    for _ in range(4):
        if pagina.locator("#done-button").first.is_visible():
            return
        pagina.locator("#next-button").click(timeout=ESPERA)
        pagina.wait_for_timeout(1500)
    pagina.locator("#done-button").first.wait_for(state="visible", timeout=ESPERA)


def _pide_verificacion(pagina) -> bool:
    try:
        return pagina.get_by_text("Verifica que eres tú").count() > 0
    except Exception:  # noqa: BLE001 - el navegador puede estar caído
        return False


def subir(strCarpeta: str, bPrivado: bool = False, bProbarProgramacion: bool = False, bAvisar: bool = True) -> int:
    """Si otro vídeo (hecho en paralelo) está subiendo, espera a que acabe: los dos usan el mismo navegador."""
    def esperando() -> None:
        try:
            escribir_estado(strCarpeta, "subida", 0, "Esperando a que acabe la otra subida")
        except OSError:
            pass
    with candado(RUTA_CANDADO, alEsperar=esperando):
        return _subir(strCarpeta, bPrivado, bProbarProgramacion, bAvisar)


def _subir(strCarpeta: str, bPrivado: bool = False, bProbarProgramacion: bool = False, bAvisar: bool = True) -> int:
    contexto = pagina = None
    try:
        escribir_estado(strCarpeta, "subida", 0, "Abriendo Studio")
        with open(os.path.join(strCarpeta, "metadatos.json"), encoding="utf-8") as f:
            dicMeta = json.load(f)
        with sync_playwright() as p:
            contexto = _abrir(p)
            try:
                pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
                strUrl = _subir_en(pagina, strCarpeta, dicMeta, bPrivado or bProbarProgramacion, bProbarProgramacion)
            except Exception as exPaso:
                if pagina is not None and _pide_verificacion(pagina):
                    raise PasoFallido("Google pide «Verifica que eres tú»: abre Ajustes → Iniciar sesión en Google, "
                                      "entra en Studio, completa la verificación y cierra la ventana") from exPaso
                if pagina is not None:
                    try:
                        # Campos visibles y su cadena de padres: sirve para corregir selectores si Studio cambia.
                        lstCampos = pagina.evaluate("""() => [...document.querySelectorAll('input, textarea, [contenteditable=true]')]
                            .filter(e => e.offsetParent !== null).map(e => {
                              let c = [], p = e;
                              for (let i = 0; p && i < 6; i++, p = p.parentElement) c.push(p.tagName.toLowerCase() + (p.id ? '#' + p.id : ''));
                              return c.join(' < ') + ' | valor=' + (e.value ?? e.innerText ?? '').slice(0, 40);
                            })""")
                        with open(os.path.join(strCarpeta, "error_subida.txt"), "w", encoding="utf-8") as f:
                            f.write("\n".join(lstCampos))
                    except Exception:  # noqa: BLE001
                        pass
                    try:
                        pagina.screenshot(path=os.path.join(strCarpeta, "error_subida.png"))
                    except Exception:  # noqa: BLE001 - el navegador puede estar caído
                        pass
                raise
            finally:
                contexto.close()
        with open(os.path.join(strCarpeta, "url.txt"), "w", encoding="utf-8") as f:
            f.write(strUrl)
        escribir_estado(strCarpeta, "programado", 100,
                        "Privado" if bPrivado or bProbarProgramacion else f"Se publica el {dicMeta['fecha_publicacion']}")
        print(strUrl)
        return 0
    except Exception as ex:  # noqa: BLE001 - cualquier fallo se avisa
        try:
            escribir_estado(strCarpeta, "error", strError=f"Subida: {ex}")
        except OSError:
            pass
        if bAvisar:
            aviso.enviar_telegram(f"❌ LoMejorDeReddit: falló la subida ({os.path.basename(os.path.normpath(strCarpeta))}).\n{ex}")
        print(f"ERROR: {ex}")
        return 1


def programar_subido(strCarpeta: str) -> int:
    """Programa un vídeo que ya se subió en privado (url.txt) para la fecha de metadatos.json.
    Se usa cuando Victor da el OK a un vídeo que quedó en privado para revisar."""
    try:
        with open(os.path.join(strCarpeta, "metadatos.json"), encoding="utf-8") as f:
            dicMeta = json.load(f)
        with open(os.path.join(strCarpeta, "url.txt"), encoding="utf-8") as f:
            strUrl = f.read().strip()
        strId = strUrl.rstrip("/").split("/")[-1]
        fPub = datetime.strptime(dicMeta["fecha_publicacion"], "%Y-%m-%d %H:%M")
        if fPub <= datetime.now():
            raise PasoFallido(f"la fecha {dicMeta['fecha_publicacion']} ya ha pasado: publícalo a mano en Studio")
        strFecha, strHora = fecha_studio(fPub)
        with candado(RUTA_CANDADO), sync_playwright() as p:
            contexto = _abrir(p)
            pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
            try:
                _paso("abrir vídeo", lambda: pagina.goto(f"https://studio.youtube.com/video/{strId}/edit", timeout=ESPERA))
                pagina.wait_for_timeout(5000)
                _paso("visibilidad", lambda: pagina.locator("ytcp-video-metadata-visibility #select-button, ytcp-video-metadata-visibility").first.click(timeout=ESPERA))
                _paso("programar", lambda: pagina.locator("#second-container-expand-button").first.click(timeout=ESPERA))
                _paso("abrir calendario", lambda: pagina.locator("#datepicker-trigger").first.click(timeout=ESPERA))
                _paso("fecha", lambda: _escribir_en(pagina, _campo_por_valor(pagina, _PATRON_FECHA), strFecha))
                pagina.keyboard.press("Enter")
                pagina.wait_for_timeout(800)
                _paso("hora", lambda: _escribir_en(pagina, _campo_por_valor(pagina, _PATRON_HORA), strHora))
                pagina.keyboard.press("Enter")
                pagina.wait_for_timeout(1000)
                strFechaLeida = pagina.locator("#datepicker-trigger").first.inner_text().strip()
                strHoraLeida = _campo_por_valor(pagina, _PATRON_HORA, bSoloVisibles=False).input_value().strip()
                if strFechaLeida.replace(".", "") != strFecha or strHoraLeida.lstrip("0") != strHora:
                    raise PasoFallido(f"Studio muestra «{strFechaLeida} {strHoraLeida}» en vez de «{strFecha} {strHora}»")
                _paso("hecho", lambda: pagina.locator("#save-button").first.click(timeout=ESPERA))
                pagina.wait_for_timeout(2000)
                _paso("guardar", lambda: pagina.locator("ytcp-button#save").first.click(timeout=ESPERA))
                _paso("confirmación", lambda: pagina.get_by_text("Se han guardado los cambios").first.wait_for(timeout=ESPERA))
            except Exception:
                try:
                    pagina.screenshot(path=os.path.join(strCarpeta, "error_subida.png"))
                except Exception:  # noqa: BLE001
                    pass
                raise
            finally:
                contexto.close()
        escribir_estado(strCarpeta, "programado", 100, f"Se publica el {dicMeta['fecha_publicacion']}")
        print(f"Programado para el {dicMeta['fecha_publicacion']}: {strUrl}")
        return 0
    except Exception as ex:  # noqa: BLE001
        print(f"ERROR: {ex}")
        return 1


if __name__ == "__main__":
    if "--iniciar-sesion" in sys.argv:
        sys.exit(iniciar_sesion())
    if "--programar-subido" in sys.argv:
        sys.exit(programar_subido([a for a in sys.argv[1:] if not a.startswith("--")][0]))
    lstArgs = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(lstArgs) != 1:
        print(__doc__)
        sys.exit(2)
    sys.exit(subir(lstArgs[0], "--privado" in sys.argv, "--probar-programacion" in sys.argv))
