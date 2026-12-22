"""Avisos por Telegram con el bot de AGENTES\\BotTelegram (solo envía, nunca lanza errores)."""
import json

import requests

from canalreddit.config import cargar_config


def enviar_telegram(strTexto: str, strFoto: str | None = None) -> None:
    try:
        dicBot = json.load(open(cargar_config()["ruta_config_telegram"], encoding="utf-8"))
        strBase = f"https://api.telegram.org/bot{dicBot['token']}"
        strChat = dicBot["chats_permitidos"][0]
        if strFoto:
            with open(strFoto, "rb") as f:
                requests.post(f"{strBase}/sendPhoto", data={"chat_id": strChat, "caption": strTexto[:1024]},
                              files={"photo": f}, timeout=60).raise_for_status()
        else:
            requests.post(f"{strBase}/sendMessage", data={"chat_id": strChat, "text": strTexto[:4096]},
                          timeout=60).raise_for_status()
    except Exception as ex:  # noqa: BLE001 - un aviso fallido no debe tumbar la noche
        print(f"aviso: no se pudo enviar el Telegram ({type(ex).__name__})", flush=True)


def enviar_audio_telegram(strRuta: str, strTexto: str = "") -> None:
    """Manda un audio (mp3/m4a/ogg) para escucharlo en Telegram."""
    try:
        dicBot = json.load(open(cargar_config()["ruta_config_telegram"], encoding="utf-8"))
        with open(strRuta, "rb") as f:
            requests.post(f"https://api.telegram.org/bot{dicBot['token']}/sendAudio",
                          data={"chat_id": dicBot["chats_permitidos"][0], "caption": strTexto[:1024]},
                          files={"audio": f}, timeout=120).raise_for_status()
    except Exception as ex:  # noqa: BLE001
        print(f"aviso: no se pudo enviar el audio ({type(ex).__name__})", flush=True)
