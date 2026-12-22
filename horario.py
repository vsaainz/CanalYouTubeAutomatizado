"""Horario de trabajo de Victor: pausa la fábrica de vídeos en esas horas y la reanuda al terminar.

Uso: pythonw horario.py   (lo lanza cada 5 minutos la tarea de Windows «CanalReddit horario»)
El horario está en config.json → "horario_pausa": {"activo", "dias" (0 = lunes), "desde", "hasta"}
y se cambia desde «En directo» del panel. Pausar = congelar cola.py y sus hijos (igual que el botón del panel),
apuntado en salida\\procesos\\pausa.json con "motivo": "horario". Una pausa a mano ("manual") nunca se
quita sola, y si Victor reanuda a mano dentro del horario, ese día ya no se vuelve a pausar
(salida\\procesos\\horario_saltado.txt).
"""
import json
import os
import sys
from datetime import date, datetime

import psutil

from canalreddit.config import RUTA_PROYECTO, cargar_config

CARPETA = RUTA_PROYECTO / "salida" / "procesos"
RUTA_PID = CARPETA / "cola.pid"
RUTA_PAUSA = CARPETA / "pausa.json"
RUTA_SALTADO = CARPETA / "horario_saltado.txt"


def _minutos(strHora: str) -> int:
    iH, iM = strHora.split(":")
    return int(iH) * 60 + int(iM)


def debe_pausar(dicHorario: dict | None, dtAhora: datetime) -> bool:
    if not dicHorario or not dicHorario.get("activo"):
        return False
    iAhora, iDesde, iHasta = dtAhora.hour * 60 + dtAhora.minute, _minutos(dicHorario["desde"]), _minutos(dicHorario["hasta"])
    if dtAhora.weekday() not in dicHorario.get("dias", []):
        # en un horario que cruza la medianoche, la madrugada pertenece al día anterior
        return iDesde > iHasta and iAhora < iHasta and (dtAhora.weekday() - 1) % 7 in dicHorario.get("dias", [])
    if iDesde < iHasta:
        return iDesde <= iAhora < iHasta
    return iAhora >= iDesde or iAhora < iHasta


def accion(bDebePausar: bool, strEstado: str, strMotivo: str | None, bSaltadoHoy: bool) -> str | None:
    if strEstado == "marcha" and bDebePausar and not bSaltadoHoy:
        return "pausar"
    if strEstado == "pausada" and strMotivo == "horario" and not bDebePausar:
        return "reanudar"
    return None


def _cola() -> psutil.Process | None:
    try:
        proceso = psutil.Process(int(RUTA_PID.read_text().strip()))
        return proceso if proceso.name().lower().startswith("python") else None
    except (OSError, ValueError, psutil.Error):
        return None


def _arbol(proceso: psutil.Process) -> list[psutil.Process]:
    return [proceso] + proceso.children(recursive=True)


def _leer_pausa() -> dict | None:
    try:
        return json.loads(RUTA_PAUSA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def main() -> int:
    dicHorario = cargar_config().get("horario_pausa")
    proceso = _cola()
    dicPausa = _leer_pausa()
    strEstado = "parada" if proceso is None else ("pausada" if dicPausa is not None else "marcha")
    bSaltado = RUTA_SALTADO.exists() and RUTA_SALTADO.read_text().strip() == date.today().isoformat()
    strAccion = accion(debe_pausar(dicHorario, datetime.now()), strEstado, (dicPausa or {}).get("motivo"), bSaltado)
    if strAccion == "pausar":
        lstArbol = _arbol(proceso)
        for p in lstArbol:
            try:
                p.suspend()
            except psutil.Error:
                pass
        RUTA_PAUSA.write_text(json.dumps({"desde": datetime.now().isoformat(timespec="seconds"),
                                          "pids": [p.pid for p in lstArbol], "motivo": "horario"}), encoding="utf-8")
    elif strAccion == "reanudar":
        setPids = set(dicPausa.get("pids", [])) | {p.pid for p in _arbol(proceso)}
        for iPid in setPids:
            try:
                psutil.Process(iPid).resume()
            except psutil.Error:
                pass
        RUTA_PAUSA.unlink(missing_ok=True)
    if strAccion:
        with open(CARPETA / "horario.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M} {strAccion}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
