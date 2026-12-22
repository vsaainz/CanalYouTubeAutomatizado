"""Proceso nocturno completo: generar -> subir -> aviso final por Telegram.

Uso: python noche.py <carpeta_dia>
La tarea programada solo escribe historia.json y lanza este programa en segundo plano.
"""
import json
import os
import subprocess
import sys

from canalreddit import aviso, comprobaciones
from generar import generar
from subir import subir


def lanzar_recopilacion() -> None:
    """Una vez por semana (lunes), recopilacion.py une 6 vídeos subidos en uno de ~2 h (si no toca, no hace nada)."""
    strRuta = os.path.dirname(os.path.abspath(__file__))
    subprocess.run([sys.executable, os.path.join(strRuta, "recopilacion.py")], cwd=strRuta)


INTENTOS_SUBIDA = 3
ESPERA_ENTRE_INTENTOS = 120  # segundos


def subir_con_reintentos(strCarpeta: str) -> int:
    """Si la subida falla, se reintenta (Victor, 15/12/2026: «intenta volver a subir el vídeo en cada error»).
    Solo se avisa por Telegram si fallan todos los intentos."""
    import time
    for iIntento in range(1, INTENTOS_SUBIDA + 1):
        bUltimo = iIntento == INTENTOS_SUBIDA
        if subir(strCarpeta, bAvisar=bUltimo) == 0:
            return 0
        if not bUltimo:
            print(f"Subida fallida (intento {iIntento}); se reintenta en {ESPERA_ENTRE_INTENTOS} s", flush=True)
            time.sleep(ESPERA_ENTRE_INTENTOS)
    return 1


def avisos_revisar(strCarpeta: str, dicMeta: dict, strEnlace: str) -> str:
    """Texto con enlaces directos a cada silencio, para que Victor lo mire si quiere (ya no se pide permiso:
    desde el 15/12/2026 los vídeos con aviso de silencio o negro se programan igual)."""
    strTexto = f"\n🔍 Aviso: {dicMeta['revisar']}"
    try:
        lstMomentos = comprobaciones.silencios_voz(os.path.join(strCarpeta, "voz.wav"))
        if lstMomentos:
            strTexto += "\nMíralo aquí: " +" ".join(f"{strEnlace}?t={max(0, int(d) - 5)}" for d in lstMomentos)
    except Exception:  # noqa: BLE001
        pass
    return strTexto


def noche(strCarpeta: str) -> int:
    strUrl = os.path.join(strCarpeta, "url.txt")
    if os.path.exists(strUrl) and open(strUrl, encoding="utf-8").read().strip():
        print("Ya subido; no se hace nada.")
        return 0
    if generar(strCarpeta) != 0:
        return 1  # generar ya ha avisado
    with open(os.path.join(strCarpeta, "metadatos.json"), encoding="utf-8") as f:
        dicMeta = json.load(f)
    if subir_con_reintentos(strCarpeta) != 0:
        return 1  # subir ya ha avisado (en el último intento)
    with open(strUrl, encoding="utf-8") as f:
        strEnlace = f.read().strip()
    strTexto = (f"✅ Programado para el {dicMeta['fecha_publicacion']}: {dicMeta['titulo']}\n{strEnlace}\n"
                "Si no te gusta, pásalo a privado en Studio.")
    if dicMeta.get("revisar"):
        strTexto += avisos_revisar(strCarpeta, dicMeta, strEnlace)
    if not dicMeta.get("motor_voz", "").startswith("chatterbox"):
        strTexto += f"\n⚠️ Se ha usado la voz de reserva ({dicMeta.get('motor_voz')}): suena distinta a la habitual."
    strMiniatura = os.path.join(strCarpeta, "miniatura.jpg")
    aviso.enviar_telegram(strTexto, strMiniatura if os.path.exists(strMiniatura) else None)
    lanzar_recopilacion()
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(noche(sys.argv[1]))
