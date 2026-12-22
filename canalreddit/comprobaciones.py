"""Comprobaciones antes de subir. Devuelve una lista de errores (vacía = todo bien)."""
import os
import re
import subprocess

from canalreddit.gameplay import duracion_media
from canalreddit.historia import Historia, MAX_TITULO


class ArchivoIlegible(Exception):
    pass


def _ffmpeg_stderr(lstArgs: list[str]) -> str:
    proceso = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *lstArgs, "-f", "null", "-"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proceso.returncode != 0:
        raise ArchivoIlegible(proceso.stderr.strip().splitlines()[-1] if proceso.stderr.strip() else "ffmpeg falló")
    return proceso.stderr


def _tiene_audio(strVideo: str) -> bool:
    strSalida = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                "stream=index", "-of", "csv=p=0", strVideo],
                               capture_output=True, text=True).stdout
    return bool(strSalida.strip())


PREFIJO_NEGRO = "El vídeo tiene"  # los errores de negro empiezan así (ver solo_revisables)
PREFIJO_SILENCIO = "La voz tiene"
PREFIJO_DURACION = "La duración"  # 16/12/2026: vídeo más largo/corto de lo previsto -> se sube igual y se avisa


def tramos_negros(strVideo: str) -> list[float]:
    """Segundos donde empieza cada tramo negro de verdad de más de 2 s.
    pix_th=0.03: solo cuenta píxeles casi negros puros (con el 0.10 de serie saltaba con cuevas oscuras de
    Minecraft, 11/12/2026). pic_th=0.97: deja pasar los subtítulos blancos encima del negro."""
    return [float(s) for s in re.findall(r"black_start:([\d.]+)", _ffmpeg_stderr(
        ["-i", strVideo, "-an", "-vf", "blackdetect=d=2:pix_th=0.03:pic_th=0.97"]))]


def solo_revisables(lstErrores: list[str]) -> bool:
    """True si los únicos errores son tramos negros o silencios largos en la voz: el vídeo se sube en
    privado y Victor decide (pedido el 11/12 para negros y el 13/12/2026 para silencios)."""
    return bool(lstErrores) and all((e.startswith(PREFIJO_NEGRO) and "negro" in e) or e.startswith(PREFIJO_SILENCIO)
                                    or e.startswith(PREFIJO_DURACION)
                                    for e in lstErrores)


solo_negros = solo_revisables  # nombre antiguo


def silencios_voz(strVoz: str) -> list[float]:
    """Segundos donde empieza cada silencio de más de 3 s en la voz."""
    return [float(s) for s in re.findall(r"silence_start: ([\d.]+)",
                                         _ffmpeg_stderr(["-i", strVoz, "-af", "silencedetect=n=-45dB:d=3"]))]


def comprobar_todo(strVideo: str, strVoz: str, strMiniatura: str, h: Historia, dicConfig: dict) -> list[str]:
    try:
        return _comprobar(strVideo, strVoz, strMiniatura, h, dicConfig)
    except (ArchivoIlegible, subprocess.CalledProcessError, ValueError) as ex:
        return [f"No se puede leer el vídeo o la voz: {ex}"]


def _comprobar(strVideo: str, strVoz: str, strMiniatura: str, h: Historia, dicConfig: dict) -> list[str]:
    lstErrores = []
    dMinutos = duracion_media(strVideo) / 60
    if not dicConfig["min_minutos"] <= dMinutos <= dicConfig["max_minutos"]:
        lstErrores.append(f"La duración {dMinutos:.1f} min está fuera de "
                          f"{dicConfig['min_minutos']}–{dicConfig['max_minutos']} min.")
    if not _tiene_audio(strVideo):
        lstErrores.append("El vídeo no tiene pista de audio.")
    lstSilencios = silencios_voz(strVoz)
    if lstSilencios:
        strMomentos = ", ".join(f"{int(d // 60)}:{int(d % 60):02d}" for d in lstSilencios)
        lstErrores.append(f"{PREFIJO_SILENCIO} {len(lstSilencios)} silencio(s) de más de 3 s ({strMomentos}).")
    lstNegros = tramos_negros(strVideo)
    if lstNegros:
        strMomentos = ", ".join(f"{int(d // 60)}:{int(d % 60):02d}" for d in lstNegros)
        lstErrores.append(f"{PREFIJO_NEGRO} {len(lstNegros)} tramo(s) en negro de más de 2 s ({strMomentos}).")
    if len(h.strTitulo) > MAX_TITULO:
        lstErrores.append(f"El título tiene {len(h.strTitulo)} caracteres.")
    if not os.path.exists(strMiniatura) or os.path.getsize(strMiniatura) >= 2_000_000:
        lstErrores.append("La miniatura no existe o pesa 2 MB o más.")
    return lstErrores
