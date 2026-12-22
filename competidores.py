"""Canales competidores: trae la lista de vídeos largos de un canal de YouTube (solo títulos y visitas).

Uso: python competidores.py <url o @canal>   → añade o actualiza ese canal
     python competidores.py --todos          → actualiza todos los guardados
Guarda la lista de canales en competencia\\competidores.json y los vídeos de cada uno en
competencia\\canales\\<id>.json. No descarga ni transcribe vídeos: solo lee el catálogo público.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime

from canalreddit.config import RUTA_PROYECTO

CARPETA = RUTA_PROYECTO / "competencia"
RUTA_COMPETIDORES = CARPETA / "competidores.json"
CARPETA_CANALES = CARPETA / "canales"
DURACION_MINIMA = 120  # fuera Shorts y clips
MAX_VIDEOS = 1000

_RE_CANAL = re.compile(r"^(?:https?://)?(?:www\.|m\.)?youtube\.com/(@[\w.\-]+|channel/UC[\w\-]{22}|c/[\w.\-]+|user/[\w.\-]+)",
                       re.I)


def url_videos(strEntrada: str) -> str:
    """URL de la pestaña «Vídeos» del canal; ValueError si no es un canal de YouTube."""
    strEntrada = (strEntrada or "").strip()
    if re.fullmatch(r"@[\w.\-]+", strEntrada):
        strEntrada = "https://www.youtube.com/" + strEntrada
    m = _RE_CANAL.match(strEntrada)
    if not m:
        raise ValueError(f"No parece un canal de YouTube: {strEntrada!r}")
    return f"https://www.youtube.com/{m.group(1)}/videos"


def canal_desde_ytdlp(dic: dict, strUrl: str) -> dict:
    """Canal con sus vídeos largos ordenados de más a menos visitas."""
    lstVideos = [{"id": e["id"], "titulo": e.get("title") or "", "visitas": e.get("view_count") or 0,
                  "duracion": int(e.get("duration") or 0)}
                 for e in dic.get("entries") or []
                 if e.get("id") and (e.get("duration") or 0) >= DURACION_MINIMA]
    lstVideos.sort(key=lambda v: -v["visitas"])
    return {"id": dic.get("channel_id") or dic.get("id") or "", "nombre": dic.get("channel") or dic.get("title") or "",
            "url": strUrl, "suscriptores": dic.get("channel_follower_count") or 0, "videos": lstVideos}


def registrar_canal(lstCanales: list, dicCanal: dict) -> list:
    """Añade o actualiza el canal en la lista (sin los vídeos, que van en su propio archivo)."""
    dicResumen = {k: v for k, v in dicCanal.items() if k != "videos"}
    dicResumen["num_videos"] = len(dicCanal["videos"])
    dicResumen["actualizado"] = datetime.now().isoformat(timespec="seconds")
    return [c for c in lstCanales if c["id"] != dicCanal["id"]] + [dicResumen]


def _guardar(strRuta, dato) -> None:
    os.makedirs(os.path.dirname(strRuta), exist_ok=True)
    with open(str(strRuta) + ".tmp", "w", encoding="utf-8") as f:
        json.dump(dato, f, ensure_ascii=False, indent=1)
    os.replace(str(strRuta) + ".tmp", strRuta)


def leer_competidores() -> list:
    try:
        return json.load(open(RUTA_COMPETIDORES, encoding="utf-8"))
    except (OSError, ValueError):
        return []


def comando_ytdlp(strYtdlp: str, strUrl: str) -> list[str]:
    """Catálogo sin descargar nada; lang=es pide los títulos en español (si no, YouTube da los traducidos al inglés)."""
    return [strYtdlp, "--flat-playlist", "-J", "--playlist-end", str(MAX_VIDEOS),
            "--extractor-args", "youtube:lang=es", strUrl]


def actualizar(strEntrada: str) -> dict:
    strUrl = url_videos(strEntrada)
    strYtdlp = os.path.join(os.path.dirname(sys.executable), "yt-dlp")
    salida = subprocess.run(comando_ytdlp(strYtdlp, strUrl), capture_output=True, text=True, encoding="utf-8")
    if salida.returncode != 0 or not salida.stdout:
        raise RuntimeError(f"yt-dlp no pudo leer {strUrl}: {salida.stderr.strip()[-300:]}")
    dicCanal = canal_desde_ytdlp(json.loads(salida.stdout), strUrl)
    if not dicCanal["id"]:
        raise RuntimeError(f"No se encontró el id del canal en {strUrl}")
    _guardar(CARPETA_CANALES / f"{dicCanal['id']}.json", dicCanal)
    _guardar(RUTA_COMPETIDORES, registrar_canal(leer_competidores(), dicCanal))
    print(f"{dicCanal['nombre']}: {len(dicCanal['videos'])} vídeos largos", flush=True)
    return dicCanal


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    lstEntradas = [c["url"] for c in leer_competidores()] if sys.argv[1] == "--todos" else sys.argv[1:]
    iFallos = 0
    for strEntrada in lstEntradas:
        try:
            actualizar(strEntrada)
        except (ValueError, RuntimeError) as ex:
            iFallos += 1
            print(f"ERROR: {ex}", flush=True)
    sys.exit(1 if iFallos else 0)
