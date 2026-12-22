"""historia.json: carga y validación del guion del día."""
import json
from dataclasses import dataclass, field

MIN_PALABRAS = 500  # 22/12/2026 Victor: «haz el vídeo aunque esté por debajo del tiempo»
MAX_PALABRAS = 11500  # encargos que imitan la duración de vídeos de ~65 min
MAX_TITULO = 100
MAX_TAGS = 500
MIN_TAGS = 450  # hay que aprovechar casi todo el límite de YouTube


@dataclass
class Seccion:
    strNombre: str
    strTexto: str


@dataclass
class Historia:
    strTitulo: str
    strResumen: str
    lstTags: list[str]
    lstSecciones: list[Seccion]
    strTextoMiniatura: str
    lstPalabrasRojas: list[str] = field(default_factory=list)
    strEtiqueta: str = ""
    strNarrador: str = "mujer"
    strCredito: str = ""  # vídeo Creative Commons en el que se basa (la licencia CC BY obliga a citarlo)


def cargar_historia(strRuta: str) -> Historia:
    with open(strRuta, encoding="utf-8") as f:
        dicDatos = json.load(f)
    return Historia(
        strTitulo=dicDatos["titulo"],
        strResumen=dicDatos["resumen"],
        lstTags=list(dicDatos.get("tags", [])),
        lstSecciones=[Seccion(s["nombre"], s["texto"]) for s in dicDatos.get("secciones", [])],
        strTextoMiniatura=dicDatos["texto_miniatura"],
        lstPalabrasRojas=list(dicDatos.get("palabras_rojas", [])),
        strEtiqueta=dicDatos.get("etiqueta", ""),
        strNarrador=dicDatos.get("narrador", "mujer"),
        strCredito=dicDatos.get("credito", ""),
    )


def contar_palabras(h: Historia) -> int:
    return sum(len(s.strTexto.split()) for s in h.lstSecciones)


def caracteres_tags(lstTags: list[str]) -> int:
    """Como los cuenta YouTube: comas entre tags y 2 comillas por cada tag con espacios."""
    lstLimpios = [t.strip() for t in lstTags if t.strip()]
    return sum(len(t) + (2 if " " in t else 0) for t in lstLimpios) + max(0, len(lstLimpios) - 1)


def validar_historia(h: Historia) -> list[str]:
    lstErrores = []
    if not h.strTitulo.strip() or len(h.strTitulo) > MAX_TITULO:
        lstErrores.append(f"El título tiene {len(h.strTitulo)} caracteres (máximo {MAX_TITULO}).")
    if not h.lstSecciones:
        lstErrores.append("La historia no tiene secciones.")
    iPalabras = contar_palabras(h)
    if not MIN_PALABRAS <= iPalabras <= MAX_PALABRAS:
        lstErrores.append(f"El guion tiene {iPalabras} palabras (debe tener entre {MIN_PALABRAS} y {MAX_PALABRAS}).")
    iTags = caracteres_tags(h.lstTags)
    if not MIN_TAGS <= iTags <= MAX_TAGS:
        lstErrores.append(f"Los tags suman {iTags} caracteres (deben ser entre {MIN_TAGS} y {MAX_TAGS}).")
    if h.strNarrador not in ("mujer", "hombre"):
        lstErrores.append(f"El narrador debe ser «mujer» u «hombre», no «{h.strNarrador}».")
    if not h.strTextoMiniatura.strip():
        lstErrores.append("Falta el texto de la miniatura.")
    return lstErrores
