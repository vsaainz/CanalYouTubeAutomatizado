"""Carga de config.json del proyecto."""
import json
from pathlib import Path

RUTA_PROYECTO = Path(__file__).resolve().parent.parent


def cargar_config(strRuta: str | None = None) -> dict:
    rutaConfig = Path(strRuta) if strRuta else RUTA_PROYECTO / "config.json"
    with open(rutaConfig, encoding="utf-8") as f:
        return json.load(f)
