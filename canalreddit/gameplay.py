"""Clips de gameplay: duración y tramo aleatorio."""
import random
import subprocess

MARGEN = 5.0


def duracion_media(strRuta: str) -> float:
    strSalida = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", strRuta],
        capture_output=True, text=True, check=True).stdout
    return float(strSalida.strip())


def elegir_inicio(dDuracionClip: float, dDuracionVoz: float, rnd: random.Random) -> float:
    """Segundo del clip donde empieza el vídeo. Si el clip es más corto que la voz, el montaje lo repite
    en bucle (Victor, 11/12/2026), así que basta con empezar en cualquier punto de la primera vuelta."""
    if dDuracionClip < dDuracionVoz + 2 * MARGEN:
        return rnd.uniform(0.0, max(0.0, dDuracionClip - 2 * MARGEN))
    return rnd.uniform(MARGEN, dDuracionClip - dDuracionVoz - MARGEN)


BRILLO_MAXIMO = 140.0  # luma media (0-255) por encima de la cual el gameplay se ve lavado


def brillo_medio(strRuta: str, dInicio: float, dDuracion: float, iMuestras: int = 12,
                 dDuracionClip: float | None = None) -> float:
    """Luma media (0-255) de unos fotogramas repartidos por el tramo que se va a usar
    (con dDuracionClip, el tramo da la vuelta al clip como en el montaje en bucle)."""
    lstValores = []
    for i in range(iMuestras):
        dSegundo = dInicio + dDuracion * (i + 0.5) / iMuestras
        if dDuracionClip:
            dSegundo %= dDuracionClip
        strSalida = subprocess.run(
            ["ffmpeg", "-hide_banner", "-ss", f"{dSegundo:.1f}", "-i", strRuta, "-frames:v", "1",
             "-vf", "scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
        for strLinea in strSalida.splitlines():
            if "YAVG=" in strLinea:
                lstValores.append(float(strLinea.split("YAVG=")[1]))
    if not lstValores:
        raise ValueError(f"No se pudo medir el brillo de {strRuta}")
    return sum(lstValores) / len(lstValores)
