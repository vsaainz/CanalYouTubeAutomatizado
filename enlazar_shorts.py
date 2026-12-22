"""Pone en cada Short el «Vídeo relacionado» de Studio: un botón que lleva a su historia completa.

Uso: python enlazar_shorts.py [--max N] [dia ...]   (sin días: todos los que falten)
     python enlazar_shorts.py --probar <dia>         (busca el vídeo y no guarda nada)

Los Shorts suman miles de visitas, pero solo decían «historia completa en el canal» (Victor, 19/12/2026).
Los pares Short-vídeo salen de salida\\shorts.json y del url.txt de cada día. Lo ya enlazado se apunta en
salida\\shorts_enlazados.json. Un vídeo que Studio todavía no deja elegir (sin publicar) se reintenta otro día.
"""
import json
import os
import re
import sys
from datetime import datetime

from playwright.sync_api import sync_playwright

import shorts
import subir
from canalreddit.candado import candado

RUTA_ENLAZADOS = os.path.join(shorts.RUTA_SALIDA, "shorts_enlazados.json")


def id_video(strUrl: str | None) -> str | None:
    m = re.search(r"(?:shorts/|youtu\.be/|v=)([\w-]{11})", strUrl or "")
    return m.group(1) if m else None


def leer_enlazados() -> dict:
    try:
        with open(RUTA_ENLAZADOS, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def pares_pendientes(lstDias: list[str]) -> list[tuple[str, str, str, str]]:
    """(día, id del Short, id del vídeo largo, título) de los Shorts sin enlazar."""
    dicHechos, lstPares = leer_enlazados(), []
    for strDia, dicShort in sorted(shorts.leer_estado().items()):
        strShort = id_video(dicShort.get("url_short"))
        if not strShort or strDia in dicHechos or (lstDias and strDia not in lstDias):
            continue
        strCarpeta = os.path.join(shorts.RUTA_SALIDA, strDia)
        try:
            with open(os.path.join(strCarpeta, "url.txt"), encoding="utf-8") as f:
                strLargo = id_video(f.read())
            with open(os.path.join(strCarpeta, "metadatos.json"), encoding="utf-8") as f:
                dicMeta = json.load(f)
            strTitulo = dicMeta["titulo"]
            if datetime.strptime(dicMeta["fecha_publicacion"], "%Y-%m-%d %H:%M") > datetime.now():
                continue  # Studio solo deja elegir vídeos ya publicados
        except (OSError, ValueError, KeyError):
            continue
        if strLargo:
            lstPares.append((strDia, strShort, strLargo, strTitulo))
    return lstPares


def enlazar(pagina, strShort: str, strLargo: str, strTitulo: str, bProbar: bool) -> str:
    """«enlazado», «no disponible» (Studio aún no deja elegir el vídeo) o «encontrado» (modo prueba)."""
    subir._paso("abrir Short", lambda: pagina.goto(f"https://studio.youtube.com/video/{strShort}/edit", timeout=subir.ESPERA))
    selector = pagina.locator("ytcp-shorts-content-links-picker #linked-video-editor-link").first
    subir._paso("vídeo relacionado", lambda: selector.wait_for(timeout=subir.ESPERA))
    pagina.wait_for_timeout(2000)
    if strTitulo[:25] in selector.inner_text():
        return "enlazado"  # ya lo tenía puesto
    subir._paso("abrir lista", lambda: selector.click(timeout=subir.ESPERA))
    dialogo = pagina.locator("ytcp-video-pick-dialog").first
    subir._paso("lista de vídeos", lambda: dialogo.locator("ytcp-entity-card").first.wait_for(timeout=subir.ESPERA))
    strBusqueda = re.sub(r"[^\w\s]", " ", strTitulo)
    dialogo.get_by_placeholder("Buscar en tus vídeos").first.fill(" ".join(strBusqueda.split()[:9]), timeout=15000)
    # La tarjeta se elige por el id del vídeo en su miniatura: el Short y el largo se llaman igual
    tarjeta = dialogo.locator("ytcp-entity-card", has=pagina.locator(f"[style*='/{strLargo}/']")).first
    try:
        tarjeta.wait_for(state="visible", timeout=9000)
    except Exception:  # noqa: BLE001 - no sale en la búsqueda
        return "no disponible"
    if bProbar:
        return "encontrado"
    tarjeta.click()
    pagina.wait_for_timeout(2000)
    pagina.screenshot(path=os.path.join(shorts.RUTA_SALIDA, "procesos", "enlazar_ultimo.png"))
    guardar = pagina.locator("ytcp-button#save").first
    subir._paso("guardar", lambda: guardar.click(timeout=15000))
    subir._paso("confirmación", lambda: pagina.get_by_text("Se han guardado los cambios").first.wait_for(timeout=subir.ESPERA))
    return "enlazado"


def main() -> int:
    lstArgs = sys.argv[1:]
    bProbar = "--probar" in lstArgs
    iMax = int(lstArgs[lstArgs.index("--max") + 1]) if "--max" in lstArgs else 100
    lstDias = [a for a in lstArgs if re.fullmatch(r"\d{4}-\d{2}-\d{2}(_\d+)?", a)]
    lstPares = pares_pendientes(lstDias)[:iMax]
    print(f"{datetime.now():%Y-%m-%d %H:%M} {len(lstPares)} Shorts por enlazar", flush=True)
    if not lstPares:
        return 0
    iFallos = 0
    with candado(subir.RUTA_CANDADO), sync_playwright() as p:
        contexto = subir._abrir(p)
        try:
            pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
            for strDia, strShort, strLargo, strTitulo in lstPares:
                try:
                    strResultado = enlazar(pagina, strShort, strLargo, strTitulo, bProbar)
                    iFallos = 0
                except Exception as ex:  # noqa: BLE001 - se apunta y se sigue
                    strResultado, iFallos = f"FALLO {str(ex)[:150]}", iFallos + 1
                    pagina.screenshot(path=os.path.join(shorts.RUTA_SALIDA, "procesos", "enlazar_error.png"))
                print(f"{strDia} {strShort} -> {strLargo}: {strResultado}", flush=True)
                if strResultado == "enlazado":
                    dicHechos = leer_enlazados()
                    dicHechos[strDia] = {"short": strShort, "video": strLargo, "cuando": f"{datetime.now():%Y-%m-%d %H:%M}"}
                    with open(RUTA_ENLAZADOS, "w", encoding="utf-8") as f:
                        json.dump(dicHechos, f, ensure_ascii=False, indent=1)
                if iFallos >= 3:
                    print("Tres fallos seguidos: lo dejo aquí", flush=True)
                    return 1
        finally:
            contexto.close()
    return 1 if iFallos else 0


if __name__ == "__main__":
    sys.exit(main())
