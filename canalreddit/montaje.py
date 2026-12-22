"""Montaje con ffmpeg: gameplay (sin su audio) + voz -> 1080p H.264 30 fps."""
import os
import subprocess

FILTRO = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30"
CARPETA_FUENTES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plantilla_miniatura")
ESTILO_SUBTITULOS = ("FontName=Montserrat,Bold=1,FontSize=17,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
                     "BorderStyle=1,Outline=2.2,Shadow=0,Alignment=2,MarginV=38")


def _ruta_para_filtro(strRuta: str) -> str:
    return os.path.abspath(strRuta).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def filtro_video(strSubtitulos: str | None = None) -> str:
    """Escala a 1080p30 y quema los subtítulos."""
    lstPartes = [FILTRO]
    if strSubtitulos and strSubtitulos.lower().endswith(".ass"):
        # Subtítulos animados: el .ass ya lleva su estilo (fuente, tamaño, posición y animación)
        lstPartes.append(f"ass=filename='{_ruta_para_filtro(strSubtitulos)}'"
                         f":fontsdir='{_ruta_para_filtro(CARPETA_FUENTES)}'")
    elif strSubtitulos:
        lstPartes.append(f"subtitles=filename='{_ruta_para_filtro(strSubtitulos)}'"
                         f":fontsdir='{_ruta_para_filtro(CARPETA_FUENTES)}'"
                         f":force_style='{ESTILO_SUBTITULOS}'")
    return ",".join(lstPartes)


def comando_montaje(strClip: str, dInicio: float, strVoz: str, strSalida: str, bGpu: bool = True,
                    strFiltro: str = FILTRO) -> list[str]:
    # -stream_loop -1: si el clip es más corto que la voz se repite; -shortest corta al acabar la voz
    lstCodec = (["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "23"] if bGpu
                else ["-c:v", "libx264", "-preset", "faster", "-crf", "21"])
    return ["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1", "-stream_loop", "-1", "-ss", f"{dInicio:.3f}",
            "-i", strClip, "-i", strVoz, "-map", "0:v", "-map", "1:a", "-vf", strFiltro, *lstCodec,
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", strSalida]


def montar(strClip: str, dInicio: float, strVoz: str, strSalida: str, progreso=None, strFiltro: str = FILTRO) -> str:
    """Monta el vídeo; si NVENC falla repite con libx264. Devuelve el códec usado.

    progreso(dSegundos) recibe los segundos de vídeo ya escritos.
    """
    strError = ""
    for bGpu in (True, False):
        proceso = subprocess.Popen(comando_montaje(strClip, dInicio, strVoz, strSalida, bGpu, strFiltro),
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   encoding="utf-8", errors="replace")
        for strLinea in proceso.stdout:
            if strLinea.startswith("out_time_us=") and progreso:
                try:
                    progreso(int(strLinea.split("=", 1)[1]) / 1_000_000)
                except ValueError:
                    pass
        strError = proceso.stderr.read()
        if proceso.wait() == 0:
            return "h264_nvenc" if bGpu else "libx264"
    strCola = "\n".join(strError.splitlines()[-20:])
    raise RuntimeError(f"ffmpeg falló al montar:\n{strCola}")
