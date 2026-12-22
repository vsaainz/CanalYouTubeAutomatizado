"""Shorts hechos a mano (formato propio): vertical 1080x1920 con el comienzo de un vídeo, título arriba,
subtítulos palabra a palabra y final «¿CÓMO TERMINA? Historia completa en el canal».

No confundir con shorts.py (Shorts automáticos con la herramienta «Nuevo Short» de Studio, otra sesión).

Uso:
  python shorts_manual.py <carpeta_dia> [clip_gameplay] [segundo_inicio_clip]   crea salida\\shorts\\<dia>_short.mp4
  python shorts_manual.py --subir <carpeta_dia>        lo sube en PRIVADO (Victor lo revisa)
  python shorts_manual.py --buscar <carpeta_dia>       busca en Studio el enlace de uno ya subido
  python shorts_manual.py --lote [AAAA-MM-DD]          hace y PROGRAMA el short de cada vídeo subido sin publicar
                                                       (mismo día que su vídeo, 19:00 / 22:00)
Pedido por Victor el 13/12/2026.
"""
import json
import os
import re
import subprocess
import sys

from canalreddit import montaje
from canalreddit.historia import cargar_historia
from canalreddit.subtitulos import tramos_a_ass_palabras, tramos_desde_srt

RUTA = os.path.dirname(os.path.abspath(__file__))
CARPETA_SHORTS = os.path.join(RUTA, "salida", "shorts")
MAX_SEGUNDOS = 55.0
# Los Shorts tienen enlace youtube.com/shorts/ID (no youtu.be/ID): por eso falló la primera subida
_PATRON_ENLACE = re.compile(r"(?:youtube\.com/shorts/|youtu\.be/)([\w-]{11})")

_CABECERA_VERTICAL = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Palabra,Montserrat ExtraBold,120,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,8,3,2,60,60,560,1
Style: Titulo,Montserrat ExtraBold,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&HB4000000,0,0,0,0,100,100,0,0,3,18,0,8,70,70,230,1
Style: Final,Montserrat ExtraBold,80,&H0000E5FF,&H00FFFFFF,&H00000000,&HB4000000,0,0,0,0,100,100,0,0,3,20,0,5,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _t(d: float) -> str:
    iCs = round(max(0.0, d) * 100)
    return f"{iCs // 360000}:{iCs // 6000 % 60:02d}:{iCs // 100 % 60:02d}.{iCs % 100:02d}"


def _id(strCarpeta: str) -> str:
    return os.path.basename(os.path.normpath(strCarpeta))


def hacer_short(strCarpeta: str, strClip: str | None = None, dInicioClip: float = 600.0) -> str:
    h = cargar_historia(os.path.join(strCarpeta, "historia.json"))
    with open(os.path.join(strCarpeta, "subtitulos.srt"), encoding="utf-8") as f:
        lstTramos = tramos_desde_srt(f.read(), h.lstSecciones)
    lstCorte = [t for t in lstTramos if t.dFin <= MAX_SEGUNDOS] or lstTramos[:1]
    dFin = lstCorte[-1].dFin + 0.3
    dTotal = dFin + 3.0
    with open(os.path.join(strCarpeta, "metadatos.json"), encoding="utf-8") as f:
        strClip = strClip or json.load(f)["clip"]
    os.makedirs(CARPETA_SHORTS, exist_ok=True)
    strAss = os.path.join(CARPETA_SHORTS, f"{_id(strCarpeta)}.ass")
    strCuerpo = tramos_a_ass_palabras(lstCorte).split("[Events]", 1)[1].split("\n", 2)[2]
    strTitulo = h.strTitulo.replace("{", "(").replace("}", ")")
    with open(strAss, "w", encoding="utf-8") as f:
        f.write(_CABECERA_VERTICAL + strCuerpo
                + f"Dialogue: 1,{_t(0)},{_t(dFin)},Titulo,,0,0,0,,{strTitulo}\n"
                + f"Dialogue: 1,{_t(dFin)},{_t(dTotal)},Final,,0,0,0,,¿CÓMO TERMINA?\\N"
                  f"{{\\c&H00FFFFFF&}}Historia completa en el canal\n")
    strVideo = os.path.join(CARPETA_SHORTS, f"{_id(strCarpeta)}_short.mp4")
    strFiltro = ("scale=-2:1920,crop=1080:1920,fps=30,"
                 f"ass=filename='{montaje._ruta_para_filtro(strAss)}':fontsdir='{montaje._ruta_para_filtro(montaje.CARPETA_FUENTES)}'")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{dInicioClip:.1f}", "-t", f"{dTotal:.2f}",
                    "-i", os.path.join(RUTA, "gameplay", strClip),
                    "-t", f"{dFin:.2f}", "-i", os.path.join(strCarpeta, "voz.wav"),
                    "-filter_complex", f"[0:v]{strFiltro}[v];[1:a]apad=whole_dur={dTotal:.2f}[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{dTotal:.2f}",
                    "-movflags", "+faststart", strVideo], check=True)
    print(f"{strVideo} ({dTotal:.1f} s)")
    return strVideo


def _enlace_en_pagina(pagina, iSegundos: int = 120) -> str | None:
    """Busca el enlace del vídeo en el cuadro de subida (aparece pasado un rato)."""
    for _ in range(iSegundos // 2):
        for strHref in pagina.locator("a[href]").evaluate_all("l => l.map(a => a.href)"):
            m = _PATRON_ENLACE.search(strHref or "")
            if m:
                return f"https://youtube.com/shorts/{m.group(1)}"
        pagina.wait_for_timeout(2000)
    return None


def _guardar_url(strCarpeta: str, strUrl: str) -> None:
    with open(os.path.join(CARPETA_SHORTS, f"{_id(strCarpeta)}_url.txt"), "w", encoding="utf-8") as f:
        f.write(strUrl)
    print(strUrl)


def _titulo(strCarpeta: str) -> str:
    # Sin «#»: la almohadilla abre sugerencias en Studio y rompe la subida. Vertical y <60 s ya cuenta como Short.
    return cargar_historia(os.path.join(strCarpeta, "historia.json")).strTitulo[:100]


def buscar_subido(strCarpeta: str) -> str | None:
    """Enlace de un short ya subido: lo busca por título en Studio → Contenido → Shorts."""
    import subir as s
    from canalreddit.candado import candado
    from playwright.sync_api import sync_playwright
    strTitulo = _titulo(strCarpeta)
    with candado(s.RUTA_CANDADO), sync_playwright() as p:
        contexto = s._abrir(p)
        pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
        try:
            pagina.goto(f"https://studio.youtube.com/channel/{s.ID_CANAL}/videos/short", timeout=s.ESPERA)
            pagina.wait_for_timeout(6000)
            lstFilas = pagina.locator("ytcp-video-row").all()
            for fila in lstFilas:
                if strTitulo[:40] in fila.inner_text():
                    for strHref in fila.locator("a[href]").evaluate_all("l => l.map(a => a.href)"):
                        m = re.search(r"/video/([\w-]{11})/", strHref)
                        if m:
                            strUrl = f"https://youtube.com/shorts/{m.group(1)}"
                            _guardar_url(strCarpeta, strUrl)
                            return strUrl
            pagina.screenshot(path=os.path.join(CARPETA_SHORTS, f"{_id(strCarpeta)}_buscar.png"))
            return None
        finally:
            contexto.close()


def _programar_en_dialogo(pagina, dtProgramar) -> None:
    import subir as s
    strFecha, strHora = s.fecha_studio(dtProgramar)
    s._paso("programar", lambda: pagina.locator("#second-container-expand-button").click(timeout=s.ESPERA))
    s._paso("abrir calendario", lambda: pagina.locator("#datepicker-trigger").click(timeout=s.ESPERA))
    s._paso("fecha", lambda: s._escribir_en(pagina, s._campo_por_valor(pagina, s._PATRON_FECHA), strFecha))
    pagina.keyboard.press("Enter")
    pagina.wait_for_timeout(800)
    s._paso("hora", lambda: s._escribir_en(pagina, s._campo_por_valor(pagina, s._PATRON_HORA), strHora))
    pagina.keyboard.press("Enter")
    pagina.wait_for_timeout(1000)
    strF = pagina.locator("#datepicker-trigger").first.inner_text().strip()
    strH = s._campo_por_valor(pagina, s._PATRON_HORA, bSoloVisibles=False).input_value().strip()
    if strF.replace(".", "") != strFecha or strH.lstrip("0") != strHora:
        raise s.PasoFallido(f"paso «programar»: Studio muestra «{strF} {strH}» en vez de «{strFecha} {strHora}»")


# Clips que no van bien en vertical (demasiado claros: Victor no quiere gameplay muy claro)
CLIPS_EVITAR = {"0c4KWfPhgWA.mp4"}
HORA_SHORT = {1: (19, 0), 2: (22, 0)}  # una hora después de su vídeo (18:00 y 21:00): el enlace ya funciona


def lote_programar(strHasta: str | None = None) -> None:
    """Hace y programa el short de cada vídeo ya subido y aún sin publicar (salvo recopilaciones _3).
    El short sale el mismo día que su vídeo, una hora después. Lo marca en salida\\shorts.json como
    «ya_tenia» para que shorts.py (automático) no haga otro."""
    import glob
    import hashlib
    from datetime import datetime, timedelta
    import shorts as auto
    from canalreddit import aviso
    lstHechos, lstFallos = [], []
    dicEstadoAuto = auto.leer_estado()
    for strCarpeta in sorted(glob.glob(os.path.join(RUTA, "salida", "????-??-??*"))):
        strId = _id(strCarpeta)
        iNum = int(strId.split("_")[1]) if "_" in strId else 1
        if iNum not in HORA_SHORT or not os.path.exists(os.path.join(strCarpeta, "url.txt")):
            continue
        if strHasta and strId[:10] > strHasta:
            continue
        if dicEstadoAuto.get(strId, {}).get("estado") in ("publicado", "ya_tenia"):
            continue
        if os.path.exists(os.path.join(CARPETA_SHORTS, f"{strId}_url.txt")):
            continue
        iH, iM = HORA_SHORT[iNum]
        dtShort = datetime.strptime(strId[:10], "%Y-%m-%d").replace(hour=iH, minute=iM)
        if dtShort <= datetime.now() + timedelta(minutes=30):
            continue
        try:
            with open(os.path.join(strCarpeta, "metadatos.json"), encoding="utf-8") as f:
                strClip = json.load(f).get("clip") or ""
            if strClip in CLIPS_EVITAR or not os.path.exists(os.path.join(RUTA, "gameplay", strClip)):
                strClip = "mix_gta6.mp4"
            dDur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                         os.path.join(RUTA, "gameplay", strClip)], capture_output=True, text=True).stdout)
            dInicio = 60 + int(hashlib.md5(strId.encode()).hexdigest(), 16) % max(1, int(dDur - 200))
            hacer_short(strCarpeta, strClip, dInicio)
            strUrl = subir_short(strCarpeta, dtShort)
            auto.guardar_estado(strId, estado="ya_tenia", error="", url_short=strUrl,
                                fecha=dtShort.strftime("%Y-%m-%d %H:%M"), modo="manual")
            lstHechos.append(f"{dtShort:%d/%m %H:%M} {strUrl}")
            print(f"OK {strId} -> {dtShort:%d/%m %H:%M} {strUrl}", flush=True)
        except Exception as ex:  # noqa: BLE001 - se apunta y se sigue con el siguiente
            lstFallos.append(f"{strId}: {ex}")
            print(f"FALLO {strId}: {ex}", flush=True)
    strTexto = f"🎬 Shorts programados: {len(lstHechos)}\n" + "\n".join(lstHechos)
    if lstFallos:
        strTexto += "\n\n❌ Fallaron:\n" + "\n".join(f[:200] for f in lstFallos)
    aviso.enviar_telegram(strTexto[:3900])


def subir_short(strCarpeta: str, dtProgramar=None) -> str:
    """Sube el short en PRIVADO (o programado para dtProgramar) con el enlace al vídeo completo. Devuelve la URL."""
    import subir as s
    from canalreddit.candado import candado
    from playwright.sync_api import sync_playwright
    strVideo = os.path.join(CARPETA_SHORTS, f"{_id(strCarpeta)}_short.mp4")
    h = cargar_historia(os.path.join(strCarpeta, "historia.json"))
    with open(os.path.join(strCarpeta, "url.txt"), encoding="utf-8") as f:
        strUrlLargo = f.read().strip()
    strDescripcion = f"Historia completa aquí 👉 {strUrlLargo}\n\nHistoria narrada inspirada en el formato de Reddit."
    # Al programar, Studio confirma con «Se ha programado la publicación del vídeo»
    s._CONFIRMACION = re.compile(s._CONFIRMACION.pattern.rstrip(")") + "|Se ha programado la publicación)", re.I)
    with candado(s.RUTA_CANDADO), sync_playwright() as p:
        contexto = s._abrir(p)
        pagina = contexto.pages[0] if contexto.pages else contexto.new_page()
        try:
            s._paso("abrir Studio", lambda: pagina.goto(s.URL_STUDIO, timeout=s.ESPERA))
            s._abrir_dialogo_subida(pagina)
            s._paso("elegir archivo", lambda: pagina.locator("input[type=file]").first.set_input_files(strVideo, timeout=s.ESPERA))
            s._paso("título", lambda: s._escribir(pagina, "#title-textarea #textbox", _titulo(strCarpeta)))
            s._paso("descripción", lambda: s._escribir(pagina, "#description-textarea #textbox", strDescripcion))
            s._paso("no es para niños", lambda: pagina.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").click(timeout=s.ESPERA))
            s._paso("mostrar más", lambda: pagina.locator("#toggle-button").click(timeout=s.ESPERA))
            s._paso("tags", lambda: pagina.locator("#tags-container input, ytcp-free-text-chip-bar input").first.fill(s.unir_tags(h.lstTags[:15]) + ",", timeout=s.ESPERA))
            for _ in range(3):
                s._paso("siguiente", lambda: pagina.locator("#next-button").click(timeout=s.ESPERA))
            if dtProgramar is None:
                s._paso("privado", lambda: pagina.locator("tp-yt-paper-radio-button[name='PRIVATE']").click(timeout=s.ESPERA))
            else:
                _programar_en_dialogo(pagina, dtProgramar)
            strUrl = _enlace_en_pagina(pagina)
            for _ in range(120):  # espera a que termine de subir (es pequeño)
                strTexto = pagina.locator("ytcp-video-upload-progress").first.inner_text(timeout=s.ESPERA).strip()
                if s.subida_terminada(strTexto):
                    break
                pagina.wait_for_timeout(5000)
            strUrl = strUrl or _enlace_en_pagina(pagina, 30)
            s._paso("volver a visibilidad", lambda: s._volver_a_visibilidad(pagina))
            if dtProgramar is not None:
                strFecha, _ = s.fecha_studio(dtProgramar)
                strLeida = pagina.locator("#datepicker-trigger").first.inner_text().strip()
                if strLeida.replace(".", "") != strFecha:
                    raise s.PasoFallido(f"paso «guardar»: Studio muestra la fecha «{strLeida}» en vez de «{strFecha}»")
            s._paso("guardar", lambda: pagina.locator("#done-button").click(timeout=s.ESPERA))
            s._paso("confirmación", lambda: s._esperar_confirmacion(pagina))
        except Exception:
            pagina.screenshot(path=os.path.join(CARPETA_SHORTS, f"{_id(strCarpeta)}_error.png"))
            raise
        finally:
            contexto.close()
    if not strUrl:
        strUrl = buscar_subido(strCarpeta) or "(subido, pero sin enlace: míralo en Studio → Contenido → Shorts)"
    else:
        _guardar_url(strCarpeta, strUrl)
    return strUrl


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--lote":
        lote_programar(sys.argv[2] if len(sys.argv) > 2 else None)
        sys.exit(0)
    if len(sys.argv) >= 3 and sys.argv[1] in ("--subir", "--buscar"):
        print((subir_short if sys.argv[1] == "--subir" else buscar_subido)(sys.argv[2]))
        sys.exit(0)
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    hacer_short(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None,
                float(sys.argv[3]) if len(sys.argv) > 3 else 600.0)
