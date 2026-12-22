"""Crea en YouTube Studio un Short de cada vídeo ya publicado (Clips y Shorts → Nuevo Short) y lo publica.

El Short lo recorta y procesa YouTube a partir del vídeo largo: aquí solo se elige el tramo y se rellenan los datos.

Uso:
  python shorts.py                      crea los Shorts pendientes (como mucho config shorts.max_por_ejecucion)
  python shorts.py <carpeta_dia>        crea ya el Short de ese vídeo (aunque haya fallado antes)
  python shorts.py --terminar <carpeta_dia> <id_short>   publica un Short que quedó como borrador privado

Modo (config.json → shorts.modo): «sugerido» = primer recorte que propone YouTube;
«principio» = desde la primera palabra hasta el final de la frase que acaba antes de 58 s.
Estado de cada vídeo en salida/shorts.json (no se escribe nada en las carpetas ya subidas).
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

import subir
from canalreddit import aviso
from canalreddit.candado import candado
from canalreddit.config import cargar_config

RUTA = os.path.dirname(os.path.abspath(__file__))
RUTA_SALIDA = os.path.join(RUTA, "salida")
RUTA_ESTADO = os.path.join(RUTA_SALIDA, "shorts.json")
RUTA_CAPTURAS = os.path.join(RUTA_SALIDA, "procesos", "shorts")
ESPERA = 60_000
SEGUNDOS_MAX = 58.0
HORAS_TRAS_PUBLICAR = 1
# «Se está subiendo el vídeo… se marcará como público» sale mientras YouTube genera el Short: ya queda publicado.
_PUBLICADO = re.compile(r"(Se ha publicado el vídeo|Vídeo publicado|Video published|se marcará como|Se está subiendo el vídeo|Se está procesando el vídeo)", re.I)  # el vídeo largo tiene que llevar un rato publicado


# ---------- estado ----------

def leer_estado() -> dict:
    try:
        with open(RUTA_ESTADO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def guardar_estado(strDia: str, **kwargs) -> None:
    dicEstado = leer_estado()
    dicDia = dicEstado.get(strDia, {})
    dicDia.update(kwargs)
    dicDia["actualizado"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    dicEstado[strDia] = dicDia
    strTmp = RUTA_ESTADO + ".tmp"
    with open(strTmp, "w", encoding="utf-8") as f:
        json.dump(dicEstado, f, ensure_ascii=False, indent=1)
    os.replace(strTmp, RUTA_ESTADO)


def config_shorts() -> dict:
    dicCfg = cargar_config().get("shorts", {})
    return {"modo": dicCfg.get("modo", "sugerido"),
            "max_por_ejecucion": int(dicCfg.get("max_por_ejecucion", 4)),
            "subtitulos_youtube": bool(dicCfg.get("subtitulos_youtube", False)),
            "activo": bool(dicCfg.get("activo", True))}


def leer_video(strDia: str) -> dict | None:
    """Datos del vídeo largo de una carpeta de salida, o None si no está subido."""
    strCarpeta = os.path.join(RUTA_SALIDA, strDia)
    try:
        with open(os.path.join(strCarpeta, "url.txt"), encoding="utf-8") as f:
            strUrl = f.read().strip()
        with open(os.path.join(strCarpeta, "metadatos.json"), encoding="utf-8") as f:
            dicMeta = json.load(f)
    except (OSError, ValueError):
        return None
    return {"dia": strDia, "url": strUrl, "id": strUrl.rstrip("/").split("/")[-1], "titulo": dicMeta.get("titulo", ""),
            "publicacion": datetime.strptime(dicMeta["fecha_publicacion"], "%Y-%m-%d %H:%M")}


def pendientes(fAhora: datetime | None = None) -> list[dict]:
    """Vídeos ya publicados (hace más de una hora) sin Short hecho, del más antiguo al más nuevo."""
    fAhora = fAhora or datetime.now()
    dicEstado = leer_estado()
    lstVideos = []
    for strDia in sorted(os.listdir(RUTA_SALIDA)):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(_\d+)?", strDia):
            continue
        if strDia in dicEstado and dicEstado[strDia].get("estado") in ("publicado", "ya_tenia"):
            continue
        dicVideo = leer_video(strDia)
        if dicVideo and dicVideo["publicacion"] + timedelta(hours=HORAS_TRAS_PUBLICAR) <= fAhora:
            lstVideos.append(dicVideo)
    return sorted(lstVideos, key=lambda v: v["publicacion"])


def fin_de_frase(lstPalabras: list, dSegundosMax: float = SEGUNDOS_MAX) -> int | None:
    """Milisegundo de la primera palabra de la frase siguiente a la última que acaba antes de dSegundosMax
    (contando desde la primera palabra). lstPalabras = [[ms, palabra], ...] de la transcripción de Studio."""
    if not lstPalabras:
        return None
    iInicio = lstPalabras[0][0]
    iFin = None
    for k, (iMs, strPal) in enumerate(lstPalabras[:-1]):
        if iMs - iInicio > dSegundosMax * 1000:
            break
        if strPal.endswith((".", "?", "!", "…")) and lstPalabras[k + 1][0] - iInicio <= dSegundosMax * 1000:
            iFin = lstPalabras[k + 1][0]
    return iFin


def titulo_short(strTitulo: str) -> str:
    strTitulo = strTitulo.strip()
    if len(strTitulo) > 90:
        strTitulo = strTitulo[:90].rsplit(" ", 1)[0]
    return f"{strTitulo} #shorts"


def descripcion_short(dicVideo: dict) -> str:
    # Termina en texto normal: si acaba en un hashtag, Studio deja abierta la lista de sugerencias y tapa los botones.
    return (f"#reddit #historiasdereddit #shorts\n\nHistoria completa aquí 👉 {dicVideo['url']}\n"
            "Suscríbete para no perderte ninguna historia.")


# ---------- Studio ----------

def _paso(strNombre, funcion):
    return subir._paso(strNombre, funcion)


def _tiene_short(pagina) -> bool:
    return pagina.locator("ytcp-video-row").count() > 0


def _elegir_principio(pagina) -> str:
    lstPal = pagina.evaluate("""() => [...document.querySelectorAll('span[id^=timestamp-]')]
        .map(e => [parseInt(e.id.split('-')[1]), e.innerText.trim()])""")
    iFin = fin_de_frase(lstPal)
    if iFin is None:
        raise subir.PasoFallido("paso «tramo»: la transcripción no tiene frases para cortar")
    for iMs, strItem in ((lstPal[0][0], "Empezar aquí"), (iFin, "Terminar aquí")):
        _paso("palabra", lambda: pagina.locator(f"span#timestamp-{iMs}").click(timeout=ESPERA))
        pagina.wait_for_timeout(800)
        _paso(strItem, lambda: pagina.locator("tp-yt-paper-item:visible").filter(has_text=strItem).first.click(timeout=15000))
        pagina.wait_for_timeout(800)
    return ""


def _elegir_sugerido(pagina) -> str:
    """Pulsa el primer recorte sugerido y devuelve su título (vacío si no hay sugerencias)."""
    filas = pagina.locator("ytve-video-highlight-suggestion-row:visible")
    try:
        filas.first.wait_for(timeout=30_000)  # la lista tarda más que la transcripción
    except PlaywrightTimeout:
        return ""
    fila = filas.first
    strTitulo = fila.inner_text().strip().split("\n")[0].strip()
    _paso("sugerencia", lambda: fila.click(timeout=ESPERA))
    pagina.wait_for_timeout(1500)
    return strTitulo


def _rellenar_y_publicar(pagina, dicVideo: dict, strTitulo: str) -> None:
    """Cuadro de detalles del Short (el mismo que el de subida): título, descripción, no es para niños, público."""
    _paso("título", lambda: subir._escribir(pagina, "ytcp-uploads-dialog #title-textarea #textbox", titulo_short(strTitulo)))
    _paso("descripción", lambda: subir._escribir(pagina, "ytcp-uploads-dialog #description-textarea #textbox", descripcion_short(dicVideo)))
    _paso("no es para niños", lambda: pagina.locator("ytcp-uploads-dialog tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").click(timeout=ESPERA))
    for _ in range(3):
        _paso("siguiente", lambda: pagina.locator("#next-button").click(timeout=ESPERA))
        pagina.wait_for_timeout(1000)
    _paso("público", lambda: pagina.locator("tp-yt-paper-radio-button[name='PUBLIC']").click(timeout=ESPERA))
    pagina.wait_for_timeout(1000)
    _paso("publicar", lambda: pagina.locator("#done-button").click(timeout=ESPERA))
    # Al publicar sale «Se ha publicado el vídeo» (los Shorts no pasan por el aviso de subir.py).
    _paso("confirmación", lambda: pagina.get_by_text(_PUBLICADO).first.wait_for(timeout=180_000))


def _subtitulos_marcados(pagina) -> bool | None:
    """Estado de la casilla «Habilitar subtítulos automáticos» (None si no se sabe leer)."""
    strValor = pagina.evaluate("""() => {
        const el = [...document.querySelectorAll('*')].find(e => e.childElementCount === 0
            && e.textContent.trim() === 'Habilitar subtítulos automáticos' && e.offsetParent !== null);
        for (let p = el, i = 0; p && i < 6; p = p.parentElement, i++) {
            const c = p.matches('[aria-checked]') ? p : p.querySelector('[aria-checked]');
            if (c) return c.getAttribute('aria-checked');
        }
        return null;
    }""")
    return {"true": True, "false": False}.get(strValor)


def _pulsar_previsualizar(pagina) -> None:
    """«Previsualizar Short»: por su texto (con #save-button a veces no respondía y fallaba cada noche,
    20/12/2026). Se trae la ventana al frente y, si algo lo tapa, se pulsa a la fuerza."""
    pagina.bring_to_front()
    boton = pagina.get_by_role("button", name=re.compile(r"Previsualizar", re.I)).first
    if boton.count() == 0:
        boton = pagina.locator("#save-button").first
    boton.scroll_into_view_if_needed(timeout=ESPERA)
    try:
        boton.click(timeout=20_000)
    except PlaywrightTimeout:
        boton.click(timeout=ESPERA, force=True)


def _crear(pagina, dicVideo: dict, strModo: str, bSubtitulosYoutube: bool) -> dict:
    """Devuelve {"estado": "publicado"|"ya_tenia", "url_short", "titulo", "modo"}."""
    _paso("abrir Clips y Shorts", lambda: pagina.goto(f"https://studio.youtube.com/video/{dicVideo['id']}/clips", timeout=ESPERA))
    if "accounts.google.com" in pagina.url:
        raise subir.PasoFallido("la sesión de Google ha caducado: ejecuta subir.py --iniciar-sesion")
    boton = pagina.get_by_role("button", name="Crear clip o Short").first
    _paso("cargar Clips y Shorts", lambda: boton.wait_for(state="visible", timeout=ESPERA))
    pagina.wait_for_timeout(3000)
    if _tiene_short(pagina):
        return {"estado": "ya_tenia"}
    _paso("crear clip o Short", lambda: boton.click(timeout=ESPERA))
    _paso("nuevo Short", lambda: pagina.locator("tp-yt-paper-item:visible").filter(has_text="Nuevo Short").first.click(timeout=ESPERA))
    _paso("transcripción", lambda: pagina.locator("span[id^=timestamp-]").first.wait_for(timeout=ESPERA))
    pagina.wait_for_timeout(3000)
    strTitulo = ""
    if strModo == "sugerido":
        strTitulo = _elegir_sugerido(pagina)
    if not strTitulo:
        strModo = "principio"
        _elegir_principio(pagina)
        strTitulo = dicVideo["titulo"]
    _paso("duración", lambda: pagina.get_by_text("Duración del Short").first.wait_for(timeout=15000))
    _paso("previsualizar", lambda: _pulsar_previsualizar(pagina))
    _paso("vista previa", lambda: pagina.get_by_role("button", name="Crear borrador").first.wait_for(timeout=ESPERA))
    if not bSubtitulosYoutube:
        # Los vídeos ya llevan subtítulos quemados: los automáticos de YouTube saldrían encima.
        _paso("subtítulos", lambda: pagina.get_by_role("button", name="Subtítulos").first.click(timeout=ESPERA))
        etiqueta = pagina.get_by_text("Habilitar subtítulos automáticos").first
        _paso("casilla subtítulos", lambda: etiqueta.wait_for(timeout=15000))
        if _subtitulos_marcados(pagina) is not False:  # por defecto vienen marcados
            etiqueta.click(timeout=15000)
            pagina.wait_for_timeout(800)
        if _subtitulos_marcados(pagina) is True:
            raise subir.PasoFallido("paso «subtítulos»: no se han podido quitar los subtítulos automáticos")
        _paso("subtítulos hecho", lambda: pagina.locator("#autocaptions-done-button").click(timeout=15000))
        pagina.wait_for_timeout(1500)
    _paso("crear borrador", lambda: pagina.get_by_role("button", name="Crear borrador").first.click(timeout=ESPERA))
    enlace = pagina.locator("a#video-link").first
    _paso("borrador creado", lambda: enlace.wait_for(timeout=120_000))
    strUrlShort = enlace.get_attribute("href") or ""
    guardar_estado(dicVideo["dia"], estado="borrador", url_short=strUrlShort, titulo=titulo_short(strTitulo), modo=strModo)
    _rellenar_y_publicar(pagina, dicVideo, strTitulo)
    return {"estado": "publicado", "url_short": strUrlShort, "titulo": titulo_short(strTitulo), "modo": strModo}


def _terminar(pagina, dicVideo: dict, strIdShort: str, strTitulo: str) -> None:
    """Publica un Short que se quedó como borrador privado: se abre en Contenido y se sigue el mismo cuadro."""
    _paso("abrir borrador", lambda: pagina.goto(f"https://studio.youtube.com/video/{strIdShort}/edit", timeout=ESPERA))
    pagina.wait_for_timeout(6000)
    # La página de detalles también tiene título y descripción, pero publicar se hace desde el cuadro del borrador.
    _paso("editar borrador", lambda: pagina.get_by_role("button", name="Editar borrador").first.click(timeout=ESPERA))
    _paso("cuadro del borrador", lambda: pagina.locator("ytcp-uploads-dialog #title-textarea").first.wait_for(timeout=ESPERA))
    _rellenar_y_publicar(pagina, dicVideo, strTitulo)


def _con_navegador(strDia: str, funcion):
    """Abre el navegador de subida (con el candado compartido con subir.py), ejecuta y guarda captura si falla."""
    with candado(subir.RUTA_CANDADO), sync_playwright() as p:
        contexto = subir._abrir(p)
        pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
        try:
            return funcion(pagina)
        except Exception as ex:
            if subir._pide_verificacion(pagina):
                raise subir.PasoFallido("Google pide «Verifica que eres tú»: inicia sesión en Studio con el perfil de subida") from ex
            try:
                os.makedirs(RUTA_CAPTURAS, exist_ok=True)
                pagina.screenshot(path=os.path.join(RUTA_CAPTURAS, f"error_{strDia}.png"))
            except Exception:  # noqa: BLE001
                pass
            raise
        finally:
            contexto.close()


def hacer_short(dicVideo: dict, dicCfg: dict) -> bool:
    strDia = dicVideo["dia"]
    print(f"{datetime.now():%H:%M:%S} Short de {strDia} ({dicCfg['modo']}): {dicVideo['titulo']}", flush=True)
    try:
        dicRes = _con_navegador(strDia, lambda pg: _crear(pg, dicVideo, dicCfg["modo"], dicCfg["subtitulos_youtube"]))
    except Exception as ex:  # noqa: BLE001 - se apunta y se avisa
        strError = str(ex).splitlines()[0] if str(ex) else type(ex).__name__
        if isinstance(ex, PlaywrightTimeout):
            strError = f"Studio no respondió: {strError}"
        guardar_estado(strDia, estado="error", error=strError, fecha=datetime.now().strftime("%Y-%m-%d %H:%M"))
        aviso.enviar_telegram(f"❌ Short de {strDia} falló: {strError}")
        print(f"ERROR: {strError}", flush=True)
        return False
    if dicRes["estado"] == "ya_tenia":
        guardar_estado(strDia, estado="ya_tenia", error="")
        print("  ya tenía Short en Studio: se salta", flush=True)
        return True
    guardar_estado(strDia, error="", fecha=datetime.now().strftime("%Y-%m-%d %H:%M"), video=dicVideo["url"], **dicRes)
    aviso.enviar_telegram(f"🎬 Short publicado ({strDia}, {dicRes['modo']}): {dicRes['titulo']}\n{dicRes['url_short']}")
    print(f"  publicado: {dicRes['url_short']}", flush=True)
    return True


def terminar(strDia: str, strIdShort: str) -> int:
    dicVideo = leer_video(strDia)
    if dicVideo is None:
        print(f"ERROR: {strDia} no tiene vídeo subido")
        return 1
    strTitulo = leer_estado().get(strDia, {}).get("titulo", "").replace(" #shorts", "") or dicVideo["titulo"]
    try:
        _con_navegador(strDia, lambda pg: _terminar(pg, dicVideo, strIdShort, strTitulo))
    except Exception as ex:  # noqa: BLE001
        print(f"ERROR: {ex}")
        return 1
    strUrl = f"https://youtube.com/shorts/{strIdShort}"
    guardar_estado(strDia, estado="publicado", url_short=strUrl, titulo=titulo_short(strTitulo), error="",
                   fecha=datetime.now().strftime("%Y-%m-%d %H:%M"), video=dicVideo["url"])
    aviso.enviar_telegram(f"🎬 Short publicado ({strDia}): {titulo_short(strTitulo)}\n{strUrl}")
    print(f"publicado: {strUrl}")
    return 0


def main(lstArgs: list[str]) -> int:
    dicCfg = config_shorts()
    if lstArgs[:1] == ["--terminar"] and len(lstArgs) == 3:
        return terminar(lstArgs[1], lstArgs[2])
    if lstArgs:
        dicVideo = leer_video(os.path.basename(os.path.normpath(lstArgs[0])))
        if dicVideo is None:
            print(f"ERROR: {lstArgs[0]} no tiene vídeo subido")
            return 1
        return 0 if hacer_short(dicVideo, dicCfg) else 1
    if not dicCfg["activo"]:
        print("Shorts desactivados en config.json")
        return 0
    lstPend = pendientes()
    print(f"{len(lstPend)} vídeos publicados sin Short; se hacen como mucho {dicCfg['max_por_ejecucion']}", flush=True)
    iFallos = sum(not hacer_short(v, dicCfg) for v in lstPend[:dicCfg["max_por_ejecucion"]])
    return 1 if iFallos else 0


if __name__ == "__main__":
    if sys.stdout is None:  # lanzado con pythonw por la tarea programada: la salida va a un registro
        os.makedirs(os.path.dirname(RUTA_CAPTURAS), exist_ok=True)
        sys.stdout = sys.stderr = open(os.path.join(RUTA_SALIDA, "procesos", "shorts.log"), "a", encoding="utf-8", buffering=1)
        print(f"===== {datetime.now():%Y-%m-%d %H:%M} =====")
    sys.exit(main(sys.argv[1:]))
