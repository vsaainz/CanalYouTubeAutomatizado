"""Abre Studio en el navegador de subidas para que Victor lo use a mano (verificar su identidad, crear un
Short...). Coge el candado de subidas: mientras esté abierto, las subidas esperan. Al cerrar la ventana, sigue todo.
Uso: python abrir_studio_victor.py [url]"""
import sys

from playwright.sync_api import sync_playwright

import subir as s
from canalreddit.candado import candado

strUrl = sys.argv[1] if len(sys.argv) > 1 else f"https://studio.youtube.com/channel/{s.ID_CANAL}"
with candado(s.RUTA_CANDADO), sync_playwright() as p:
    contexto = s._abrir(p)
    pagina = contexto.pages[0]
    pagina.bring_to_front()
    pagina.goto(strUrl, timeout=0)
    pagina.wait_for_event("close", timeout=0)
    contexto.close()
