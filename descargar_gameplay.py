"""Descarga gameplays (solo vídeo, máx. 1080p) a gameplay\\.

Uso:
  python descargar_gameplay.py <url> [<url> ...]   descarga esas URLs
  python descargar_gameplay.py --cola              procesa gameplay\\cola.txt (lo que se añade desde el panel)

Si YouTube pide «confirma que no eres un bot», pon en la variable de entorno YTDLP_COOKIES la ruta de un
cookies.txt exportado por Victor (fuera del proyecto: da acceso a su sesión; bórralo al acabar).

El progreso de cada descarga queda en gameplay\\descargas.json y el origen de cada clip en gameplay\\fuentes.json.
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gameplay")
YTDLP = os.path.join(os.path.dirname(sys.executable), "yt-dlp")
_PORCENTAJE = re.compile(r"\[download\]\s+([\d.]+)%")


def _ruta(strNombre: str) -> str:
    return os.path.join(CARPETA, strNombre)


def _leer_json(strNombre: str, valorDefecto):
    if not os.path.exists(_ruta(strNombre)):
        return valorDefecto
    with open(_ruta(strNombre), encoding="utf-8") as f:
        return json.load(f)


def _guardar_json(strNombre: str, valor) -> None:
    strTemporal = _ruta(strNombre + ".tmp")
    with open(strTemporal, "w", encoding="utf-8") as f:
        json.dump(valor, f, ensure_ascii=False, indent=1)
    for iIntento in range(20):  # el panel u otro proceso puede tenerlo abierto un instante (Windows)
        try:
            os.replace(strTemporal, _ruta(strNombre))
            return
        except PermissionError:
            if iIntento == 19:
                raise
            time.sleep(0.25)


def porcentaje_de_linea(strLinea: str) -> float | None:
    m = _PORCENTAJE.search(strLinea)
    return float(m.group(1)) if m else None


def tomar_cola() -> list[dict]:
    """Pasa las URLs de cola.txt a descargas.json como pendientes y vacía la cola."""
    lstDescargas = _leer_json("descargas.json", [])
    strCola = _ruta("cola.txt")
    if os.path.exists(strCola):
        strProcesando = _ruta("cola_procesando.txt")
        os.replace(strCola, strProcesando)
        with open(strProcesando, encoding="utf-8") as f:
            lstUrls = [l.strip() for l in f if l.strip()]
        os.remove(strProcesando)
        setYa = {d["url"] for d in lstDescargas if d["estado"] in ("pendiente", "descargando")}
        for strUrl in lstUrls:
            if strUrl not in setYa:
                lstDescargas.append({"url": strUrl, "estado": "pendiente", "porcentaje": 0.0, "titulo": "",
                                     "canal": "", "duracion_s": 0, "archivo": "", "error": "",
                                     "anadido": datetime.now().isoformat(timespec="seconds")})
        _guardar_json("descargas.json", lstDescargas)
    return lstDescargas


def _actualizar(dicDescarga: dict, **cambios) -> None:
    lstDescargas = _leer_json("descargas.json", [])
    for d in lstDescargas:
        if d["url"] == dicDescarga["url"] and d["anadido"] == dicDescarga["anadido"]:
            d.update(cambios)
    _guardar_json("descargas.json", lstDescargas)
    dicDescarga.update(cambios)


def _cookies() -> list[str]:
    strRuta = os.environ.get("YTDLP_COOKIES", "")
    return ["--cookies", strRuta] if strRuta else []


def descargar(dicDescarga: dict) -> None:
    strUrl = dicDescarga["url"]
    _actualizar(dicDescarga, estado="descargando", porcentaje=0.0)
    try:
        info = subprocess.run([YTDLP, "--no-playlist", *_cookies(), "--print",
                               "%(id)s|%(duration)s|%(channel)s|%(title)s", "--skip-download", strUrl],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        if info.returncode != 0:
            raise RuntimeError(" | ".join(l for l in info.stderr.splitlines() if l.startswith("ERROR"))[-300:])
        strInfo = info.stdout.strip()
        strId, strDuracion, strCanal, strTitulo = strInfo.splitlines()[0].split("|", 3)
        _actualizar(dicDescarga, titulo=strTitulo, canal=strCanal,
                    duracion_s=int(float(strDuracion)) if strDuracion not in ("NA", "None") else 0)
        strArchivo = f"{strId}.mp4"
        if not os.path.exists(_ruta(strArchivo)):
            proceso = subprocess.Popen([YTDLP, "--no-playlist", *_cookies(), "--newline", "-f", "bv*[height<=1080][ext=mp4]",
                                        "-o", os.path.join(CARPETA, "%(id)s.%(ext)s"), strUrl],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                       encoding="utf-8", errors="replace")
            dUltimo = -5.0
            lstCola = []
            for strLinea in proceso.stdout:
                lstCola = (lstCola + [strLinea.strip()])[-5:]
                dPorcentaje = porcentaje_de_linea(strLinea)
                if dPorcentaje is not None and dPorcentaje - dUltimo >= 1:
                    _actualizar(dicDescarga, porcentaje=dPorcentaje)
                    dUltimo = dPorcentaje
            if proceso.wait() != 0:
                raise RuntimeError(" | ".join(lstCola))
        dicFuentes = _leer_json("fuentes.json", {})
        dicFuentes[strArchivo] = {"url": strUrl, "canal": strCanal, "titulo": strTitulo}
        _guardar_json("fuentes.json", dicFuentes)
        _actualizar(dicDescarga, estado="hecho", porcentaje=100.0, archivo=strArchivo)
        print("hecho", strId, strCanal, flush=True)
    except Exception as ex:  # noqa: BLE001 - se anota y se sigue con la siguiente
        _actualizar(dicDescarga, estado="error", error=str(ex)[:300])
        print("ERROR", strUrl, ex, flush=True)


def procesar_cola() -> None:
    strBloqueo = _ruta(".descargando")
    if os.path.exists(strBloqueo):
        try:
            iPid = int(open(strBloqueo).read().strip())
            os.kill(iPid, 0)
            print("Ya hay una descarga en marcha.")
            return
        except (OSError, ValueError):
            pass  # bloqueo de un proceso muerto
    with open(strBloqueo, "w") as f:
        f.write(str(os.getpid()))
    try:
        while True:
            lstPendientes = [d for d in tomar_cola() if d["estado"] in ("pendiente", "descargando")]
            if not lstPendientes:
                break
            descargar(lstPendientes[0])
    finally:
        os.remove(strBloqueo)


if __name__ == "__main__":
    os.makedirs(CARPETA, exist_ok=True)
    if sys.argv[1:] == ["--cola"]:
        procesar_cola()
    else:
        with open(_ruta("cola.txt"), "a", encoding="utf-8") as f:
            f.write("\n".join(sys.argv[1:]) + "\n")
        procesar_cola()
