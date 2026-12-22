"""estado.json de cada día: fase, porcentaje y detalle, para el panel web."""
import json
import os
import time
from datetime import datetime

FASES = ["historia", "voz", "gameplay", "miniatura", "montaje", "comprobaciones", "subida", "programado"]
NOMBRE = "estado.json"


def leer_estado(strCarpeta: str) -> dict | None:
    strRuta = os.path.join(strCarpeta, NOMBRE)
    if not os.path.exists(strRuta):
        return None
    with open(strRuta, encoding="utf-8") as f:
        return json.load(f)


def escribir_estado(strCarpeta: str, strFase: str, dPorcentaje: float = 0.0, strDetalle: str = "",
                    strError: str | None = None) -> None:
    dicAnterior = leer_estado(strCarpeta) or {}
    strAhora = datetime.now().isoformat(timespec="seconds")
    dicEstado = {
        "fase": strFase,
        "porcentaje": round(dPorcentaje, 1),
        "detalle": strDetalle,
        "fases_hechas": FASES[: FASES.index(strFase)] if strFase in FASES else dicAnterior.get("fases_hechas", []),
        "inicio": dicAnterior.get("inicio", strAhora) if dicAnterior.get("fase") != "programado" else strAhora,
        "inicio_fase": dicAnterior.get("inicio_fase", strAhora) if dicAnterior.get("fase") == strFase else strAhora,
        "actualizado": strAhora,
        "pid": os.getpid(),
        "error": strError,
        "fase_fallida": dicAnterior.get("fase") if strFase == "error" else None,
    }
    strTemporal = os.path.join(strCarpeta, NOMBRE + ".tmp")
    with open(strTemporal, "w", encoding="utf-8") as f:
        json.dump(dicEstado, f, ensure_ascii=False, indent=1)
    # En Windows el cambio falla si alguien (el panel, una consulta) está leyendo estado.json justo en ese
    # momento: se reintenta un rato y, si sigue ocupado, se deja sin actualizar (no es motivo para tirar el vídeo).
    for iIntento in range(20):
        try:
            os.replace(strTemporal, os.path.join(strCarpeta, NOMBRE))
            return
        except PermissionError:
            time.sleep(0.25)
    if strFase in ("error", "programado"):
        os.replace(strTemporal, os.path.join(strCarpeta, NOMBRE))  # estados finales: que se note si falla
