"""Cola continua: genera y sube, uno tras otro, los vídeos que tienen historia y aún no están subidos.

Uso: python cola.py
Va siempre a por el que se publica antes (fecha de la carpeta + su hora). Cada vídeo se lanza con
`noche.py` en un proceso aparte, así que los cambios de código se aplican al siguiente. Si no hay
nada pendiente espera 10 minutos y vuelve a mirar; así recoge las historias que se van escribiendo.
`videos_en_paralelo` (config.json, 1 o 2; se cambia en el panel) dice cuántos hace a la vez; los
núcleos se reparten entre ellos (CANAL_HILOS) y las subidas van de una en una (candado en subir.py).
Nunca lanza un vídeo que ya está haciendo otro proceso vivo (estado.json → pid).
Solo puede haber una cola a la vez (salida\\procesos\\cola.pid).
"""
import glob
import json
import os
import subprocess
import sys
import time
from datetime import datetime

import psutil

from canalreddit import aviso
from canalreddit.config import RUTA_PROYECTO, cargar_config
from generar import _partes_carpeta, hora_publicacion

ESPERA_SIN_TRABAJO = 600
ESPERA_TRABAJANDO = 30
MAXIMO_PARALELO = 2
FASES_TERMINADAS = ("programado", "error")
INTENTOS_MAXIMOS = 2
RUTA_PID = RUTA_PROYECTO / "salida" / "procesos" / "cola.pid"


def momento_publicacion(strCarpeta: str, dicConfig: dict) -> datetime:
    fFecha, _ = _partes_carpeta(strCarpeta)
    iH, iM = (int(x) for x in hora_publicacion(strCarpeta, dicConfig).split(":"))
    return datetime(fFecha.year, fFecha.month, fFecha.day, iH, iM)


def siguiente_pendiente(strSalida: str, dicConfig: dict, dtAhora: datetime, setDescartes: set) -> str | None:
    """Carpeta con historia.json, sin url.txt, no descartada y aún por publicar que se publica antes."""
    lstCandidatas = []
    for strCarpeta in glob.glob(os.path.join(strSalida, "????-??-??*")):
        strId = os.path.basename(strCarpeta)
        try:
            dtPublicacion = momento_publicacion(strCarpeta, dicConfig)
        except ValueError:
            continue
        if (strId in setDescartes or dtPublicacion <= dtAhora
                or not os.path.exists(os.path.join(strCarpeta, "historia.json"))
                or os.path.exists(os.path.join(strCarpeta, "url.txt"))):
            continue
        lstCandidatas.append((dtPublicacion, strCarpeta))
    return min(lstCandidatas)[1] if lstCandidatas else None


def videos_en_paralelo(dicConfig: dict) -> int:
    try:
        iValor = int(dicConfig.get("videos_en_paralelo", 1))
    except (TypeError, ValueError):
        iValor = 1
    return min(MAXIMO_PARALELO, max(1, iValor))


def hilos_por_video(iParalelo: int, iNucleos: int | None = None) -> int:
    return max(1, (iNucleos or os.cpu_count() or 8) // iParalelo)


def _pid_vivo(iPid: int) -> bool:
    try:
        return psutil.Process(iPid).name().lower().startswith("python")
    except (psutil.Error, ValueError):
        return False


def en_marcha(strSalida: str) -> set[str]:
    """Carpetas que está haciendo ahora mismo algún proceso vivo (aunque lo lanzara otra cola)."""
    setIds = set()
    for strEstado in glob.glob(os.path.join(strSalida, "????-??-??*", "estado.json")):
        try:
            with open(strEstado, encoding="utf-8") as f:
                dicEstado = json.load(f)
        except (OSError, ValueError):
            continue
        if dicEstado.get("fase") not in FASES_TERMINADAS and _pid_vivo(int(dicEstado.get("pid") or 0)):
            setIds.add(os.path.basename(os.path.dirname(strEstado)))
    return setIds


def _otra_cola_viva() -> bool:
    try:
        iPid = int(RUTA_PID.read_text().strip())
    except (OSError, ValueError):
        return False
    if iPid == os.getpid():
        return False
    return _pid_vivo(iPid)


def main() -> int:
    if _otra_cola_viva():
        print("Ya hay una cola en marcha.")
        return 0
    RUTA_PID.parent.mkdir(parents=True, exist_ok=True)
    RUTA_PID.write_text(str(os.getpid()))
    # Por debajo de lo normal (lo heredan voz y ffmpeg): si no, el panel web no cargaba (Victor, 21/12/2026)
    try:
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    except (psutil.Error, OSError, AttributeError):
        pass
    dicFallos: dict[str, int] = {}
    dicEnCurso: dict[str, subprocess.Popen] = {}
    strSalida = str(RUTA_PROYECTO / "salida")
    while True:
        for strId, proceso in list(dicEnCurso.items()):
            if proceso.poll() is None:
                continue
            del dicEnCurso[strId]
            if proceso.returncode != 0:
                dicFallos[strId] = dicFallos.get(strId, 0) + 1
                if dicFallos[strId] >= INTENTOS_MAXIMOS:
                    aviso.enviar_telegram(f"⚠️ Cola LoMejorDeReddit: {strId} ha fallado {INTENTOS_MAXIMOS} veces; lo salto y sigo con el siguiente.")
        dicConfig = cargar_config()
        iParalelo = videos_en_paralelo(dicConfig)
        setOcupados = set(dicEnCurso) | en_marcha(strSalida)
        setDescartes = {k for k, v in dicFallos.items() if v >= INTENTOS_MAXIMOS}
        while len(setOcupados) < iParalelo:
            strCarpeta = siguiente_pendiente(strSalida, dicConfig, datetime.now(), setDescartes | setOcupados)
            if strCarpeta is None:
                break
            strId = os.path.basename(strCarpeta)
            print(f"=== {datetime.now():%Y-%m-%d %H:%M:%S} {strId} ({iParalelo} a la vez)", flush=True)
            dicEntorno = {**os.environ, "CANAL_HILOS": str(hilos_por_video(iParalelo))}
            dicEnCurso[strId] = subprocess.Popen([sys.executable, str(RUTA_PROYECTO / "noche.py"), strCarpeta],
                                                 cwd=str(RUTA_PROYECTO), env=dicEntorno)
            setOcupados.add(strId)
        time.sleep(ESPERA_TRABAJANDO if setOcupados else ESPERA_SIN_TRABAJO)


if __name__ == "__main__":
    sys.exit(main())
