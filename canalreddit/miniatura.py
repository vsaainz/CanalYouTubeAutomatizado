"""Miniatura 1280x720 con el estilo del canal: tarjeta de post de Reddit sobre gameplay."""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plantilla_miniatura")
FUENTE_TITULAR = os.path.join(CARPETA, "Anton-Regular.ttf")
FUENTE_TEXTO = os.path.join(CARPETA, "Montserrat.ttf")
LOGO = os.path.join(CARPETA, "logo.png")

ANCHO, ALTO = 1280, 720
ROJO = (224, 27, 27)
NEGRO = (17, 17, 17)
GRIS = (110, 110, 110)
TARJETA = (90, 40, 1190, 690)  # x0, y0, x1, y1
ZONA_TEXTO = (130, 175, 1150, 650)


def _fuente_texto(iTamano: int, strPeso: str = "Bold") -> ImageFont.FreeTypeFont:
    fuente = ImageFont.truetype(FUENTE_TEXTO, iTamano)
    try:
        fuente.set_variation_by_name(strPeso)
    except (OSError, ValueError):
        pass
    return fuente


def _repartir(lstPalabras: list[str], fuente, iAncho: int) -> list[list[str]]:
    lstLineas, lstActual = [], []
    for strPalabra in lstPalabras:
        lstPrueba = lstActual + [strPalabra]
        if lstActual and fuente.getlength(" ".join(lstPrueba)) > iAncho:
            lstLineas.append(lstActual)
            lstActual = [strPalabra]
        else:
            lstActual = lstPrueba
    if lstActual:
        lstLineas.append(lstActual)
    return lstLineas


def _ajustar(lstPalabras: list[str], iAncho: int, iAlto: int):
    """Busca el cuerpo más grande que cabe en la zona de texto."""
    for iCuerpo in range(110, 39, -2):
        fuente = ImageFont.truetype(FUENTE_TITULAR, iCuerpo)
        lstLineas = _repartir(lstPalabras, fuente, iAncho)
        iAltoLinea = int(iCuerpo * 1.12)
        if len(lstLineas) * iAltoLinea <= iAlto:
            return iCuerpo, fuente, lstLineas, iAltoLinea
    raise ValueError("El texto de la miniatura no cabe ni con cuerpo 40")


def _limpiar(strPalabra: str) -> str:
    return strPalabra.strip(".,;:¡!¿?«»\"'()").upper()


def generar_miniatura(strTexto: str, lstPalabrasRojas: list[str], strEtiqueta: str,
                      strFondo: str, strSalida: str) -> int:
    """Genera la miniatura y devuelve el cuerpo de letra usado para el texto."""
    with Image.open(strFondo) as imFondo:
        lienzo = imFondo.convert("RGB").resize((ANCHO, ALTO)).filter(ImageFilter.GaussianBlur(3))
    dibujo = ImageDraw.Draw(lienzo)

    # sombra y tarjeta
    sombra = Image.new("RGBA", (ANCHO, ALTO), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([c + 8 for c in TARJETA], 28, fill=(0, 0, 0, 120))
    lienzo.paste(sombra.filter(ImageFilter.GaussianBlur(10)), (0, 0), sombra.filter(ImageFilter.GaussianBlur(10)))
    dibujo.rounded_rectangle(TARJETA, 28, fill=(255, 255, 255))

    # cabecera: logo, nombre y @
    with Image.open(LOGO) as imLogo:
        logo = imLogo.convert("RGBA").resize((86, 86))
    mascara = Image.new("L", (86, 86), 0)
    ImageDraw.Draw(mascara).ellipse((0, 0, 85, 85), fill=255)
    lienzo.paste(logo, (130, 62), mascara)
    dibujo.text((232, 68), "LoMejorDeReddit", font=_fuente_texto(34, "Bold"), fill=NEGRO)
    dibujo.text((232, 110), "@LoMejorDeRedditES", font=_fuente_texto(24, "Medium"), fill=GRIS)

    # texto principal centrado, palabras clave en rojo
    setRojas = {_limpiar(p) for p in lstPalabrasRojas}
    lstPalabras = strTexto.upper().split()
    iAnchoZona = ZONA_TEXTO[2] - ZONA_TEXTO[0]
    iAltoZona = ZONA_TEXTO[3] - ZONA_TEXTO[1]
    iCuerpo, fuente, lstLineas, iAltoLinea = _ajustar(lstPalabras, iAnchoZona, iAltoZona)
    iY = ZONA_TEXTO[1] + (iAltoZona - len(lstLineas) * iAltoLinea) // 2
    iEspacio = fuente.getlength(" ")
    for lstLinea in lstLineas:
        iAnchoLinea = fuente.getlength(" ".join(lstLinea))
        dX = ZONA_TEXTO[0] + (iAnchoZona - iAnchoLinea) / 2
        for strPalabra in lstLinea:
            tColor = ROJO if _limpiar(strPalabra) in setRojas else NEGRO
            dibujo.text((dX, iY), strPalabra, font=fuente, fill=tColor)
            dX += fuente.getlength(strPalabra) + iEspacio
        iY += iAltoLinea

    # cinta de actualizaciones
    if strEtiqueta:
        fuenteCinta = ImageFont.truetype(FUENTE_TITULAR, 40)
        iAnchoCinta = int(fuenteCinta.getlength(strEtiqueta)) + 50
        x1 = TARJETA[2] + 30
        dibujo.rounded_rectangle((x1 - iAnchoCinta, 14, x1, 76), 12, fill=ROJO)
        dibujo.text((x1 - iAnchoCinta + 25, 20), strEtiqueta, font=fuenteCinta, fill=(255, 255, 255))

    lienzo.save(strSalida, "JPEG", quality=90)
    return iCuerpo
