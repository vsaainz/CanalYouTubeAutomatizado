"""Crea la carpeta demo\\ con datos INVENTADOS para enseñar el panel sin tocar el canal de verdad.

    python crear_demo.py               borra demo\\ y la crea entera
    python crear_demo.py --simular     finge una producción en marcha (avanza sola) hasta pulsar Ctrl+C

Necesita Pillow y, para los vídeos y clips de relleno, ffmpeg. No se conecta a internet, no crea .venv
(así los botones del panel no pueden lanzar nada) y no usa ninguna ruta de fuera de esta carpeta.
Las fechas se calculan desde hoy: si la demo se queda vieja, basta con volver a ejecutarlo.
"""
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import time
import wave
from datetime import datetime, timedelta

from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(RAIZ, "demo")
SALIDA = os.path.join(DEMO, "salida")
PROCESOS = os.path.join(SALIDA, "procesos")
FUENTE = os.path.join(RAIZ, "PanelCanalReddit", "wwwroot", "fuentes", "Anton-Regular.ttf")
HOY = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
FASES = ["historia", "voz", "gameplay", "miniatura", "montaje", "comprobaciones", "subida", "programado"]
DIA_EN_MARCHA = 5   # días desde hoy del vídeo que se está haciendo
DIA_ERROR = 6       # el siguiente, que falló al subir
azar = random.Random(2026)

# (título, texto de la miniatura con *lo resaltado*, dibujo, paisaje)
HISTORIAS = [
    ("Mi vecino movió la valla dos metros mientras yo estaba de viaje, así que contraté a un TOPÓGRAFO", "MOVIÓ LA VALLA *DOS METROS*", "valla", "campo"),
    ("Mi cuñada vendió la bicicleta de mi padre por internet y el COMPRADOR resultó ser mi jefe", "VENDIÓ LA BICI *DE MI PADRE*", "bici", "ciudad"),
    ("Encontré una llave dentro del reloj de mi abuela y abría una casa que NADIE conocía", "LA LLAVE *DEL RELOJ*", "llave", "noche"),
    ("Mi jefa me pidió formar a mi sustituto, y le enseñé TODO menos una cosa", "FORMA A TU *SUSTITUTO*", "maletin", "ciudad"),
    ("La boda de mi hermana costó 40.000 euros y el salón me mandó la FACTURA a mí", "LA FACTURA *A MI NOMBRE*", "anillo", "atardecer"),
    ("Mi suegra cambió la cerradura de MI piso y se le olvidó un detalle del contrato", "CAMBIÓ *MI CERRADURA*", "llave", "ciudad"),
    ("Heredé un garaje lleno de trastos y mis primos se rieron, hasta que abrí el último ARMARIO", "SOLO ME DEJÓ *UN GARAJE*", "caja", "campo"),
    ("Un desconocido llevaba tres años pagando mi recibo de la luz y por fin supe QUIÉN era", "¿QUIÉN PAGA *MI LUZ?*", "bombilla", "noche"),
    ("Mi compañera de piso etiquetaba la comida con mi nombre y luego me cobraba por ella", "ME COBRÓ *MI COMIDA*", "tarta", "atardecer"),
    ("Mi hermano anunció su compromiso en MI graduación, así que esperé a su boda", "ESPERÉ *A SU BODA*", "anillo", "atardecer"),
    ("El taller me devolvió el coche con 300 kilómetros de más y una multa en la GUANTERA", "300 KM *DE MÁS*", "coche", "ciudad"),
    ("Mi tío dijo en Navidad que la casa era suya, y yo llevaba la ESCRITURA en el bolso", "TENÍA *LA ESCRITURA*", "casa", "nieve"),
    ("Contesté por error a un grupo de trabajo y así descubrí el PLAN de mis compañeros", "EL GRUPO *SECRETO*", "movil", "noche"),
    ("Mi exmarido pidió quedarse con el perro solo para hacerme daño, y el perro ELIGIÓ", "EL PERRO *ELIGIÓ*", "corazon", "campo"),
    ("La comunidad me prohibió tender la ropa, así que leí los estatutos ENTEROS", "LEÍ *LOS ESTATUTOS*", "sobre", "ciudad"),
    ("Mi madre guardaba 17 cartas sin abrir a mi nombre, y la última era de AYER", "17 CARTAS *SIN ABRIR*", "sobre", "noche"),
    ("El hotel perdió mi reserva de luna de miel y se la dio a la familia de mi SUEGRO", "MI LUNA DE MIEL *ERA DE OTRO*", "maleta", "mar"),
    ("Mi amigo me pidió 200 euros para una urgencia y esa noche subió fotos desde la PLAYA", "ERA UNA *URGENCIA*", "movil", "mar"),
    ("Dejé de cocinar en Nochebuena y mi familia descubrió quién hacía TODO", "ESTE AÑO *NO COCINO*", "tarta", "nieve"),
    ("Mi vecina denunciaba mis macetas cada semana hasta que vino el inspector y miró SU terraza", "DENUNCIÓ *MIS MACETAS*", "casa", "atardecer"),
    ("Mi primo se presentó a mi entrevista de trabajo haciéndose pasar por MÍ", "SE HIZO PASAR *POR MÍ*", "maletin", "ciudad"),
    ("La autocaravana de mi padre volvió sola a casa después de un año ROBADA", "VOLVIÓ *SOLA*", "coche", "campo"),
    ("Mi hermana me borró de la foto familiar y el fotógrafo me mandó los ORIGINALES", "ME BORRÓ *DE LA FOTO*", "foto", "atardecer"),
    ("Reservé 22 cubiertos para mi cumpleaños y solo vino la persona que menos ESPERABA", "SOLO VINO *UNA PERSONA*", "tarta", "noche"),
    ("Mi casero subió el alquiler sin avisar y no sabía que yo conocía al DUEÑO de verdad", "CONOCÍA *AL DUEÑO*", "casa", "ciudad"),
    ("Encontré mi diario del instituto en la mesilla de mi SUEGRA con frases subrayadas", "LEYÓ *MI DIARIO*", "libro", "noche"),
    ("El padrino perdió los anillos a propósito y la cámara del COCHE lo grabó todo", "LO GRABÓ *TODO*", "anillo", "mar"),
    ("Mi abuelo dejó una maleta en la estación en 1974 y ayer me llamaron para RECOGERLA", "LA MALETA *DE 1974*", "maleta", "nieve"),
    ("Le presté mi coche a mi cuñado un fin de semana y lo ALQUILÓ por horas", "ALQUILÓ *MI COCHE*", "coche", "mar"),
    ("Mi hijo me preguntó por qué papá tenía dos TELÉFONOS y yo solo conocía uno", "DOS *TELÉFONOS*", "movil", "noche"),
    ("La herencia era una caja de zapatos, y dentro estaba la dirección de MI hermana", "UNA CAJA *DE ZAPATOS*", "caja", "atardecer"),
    ("Mi empresa me despidió por correo a las 23:58 y a las 00:01 vencía mi CLÁUSULA", "DESPEDIDA *A LAS 23:58*", "reloj", "ciudad"),
    ("El reloj que mi padre me regaló tenía una fecha grabada, y ese día aún no había LLEGADO", "LA FECHA *GRABADA*", "reloj", "nieve"),
    ("Mi suegro invitó a su antigua novia a mi boda y ella traía un SOBRE para mi madre", "TRAÍA *UN SOBRE*", "sobre", "atardecer"),
    ("Compré una casa por 9.000 euros en un pueblo vacío y alguien encendía la CHIMENEA", "ALGUIEN VIVE *AQUÍ*", "casa", "nieve"),
    ("Mi mejor amiga registró el nombre de mi tienda antes que yo y le salió muy CARO", "REGISTRÓ *MI NOMBRE*", "maletin", "ciudad"),
    ("Cada año recibía un ramo sin tarjeta el mismo día, y este año llegó con una FOTO", "UN RAMO *SIN TARJETA*", "corazon", "campo"),
    ("Mi hermanastro vendió entradas para el funeral de mi padre, y la gente las PAGÓ", "VENDIÓ *ENTRADAS*", "sobre", "noche"),
    ("La niñera me dejó una nota en el frigorífico: revise la cámara del SALÓN", "REVISE *LA CÁMARA*", "foto", "noche"),
    ("Me tocó sentarme en un avión con la mujer que compró la casa de mi INFANCIA", "COMPRÓ *MI CASA*", "maleta", "mar"),
    ("Mi tía regaló a su perro el asiento que era para mi novia en la CENA", "EL SITIO *DEL PERRO*", "corazon", "atardecer"),
    ("Arreglé gratis el ordenador de mi vecino y encontré una carpeta con MI nombre", "UNA CARPETA *CON MI NOMBRE*", "libro", "noche"),
    ("Mi padre pagó dos veces la misma casa y el notario llevaba veinte años CALLADO", "LA PAGÓ *DOS VECES*", "llave", "campo"),
]

PAISAJES = {  # cielo arriba, cielo abajo, bloques de lejos a cerca
    "campo": ("#5FB4E8", "#D7F0F7", ["#7FB069", "#5E9A4A", "#3F7A35"]),
    "ciudad": ("#7C93C9", "#F2D7C4", ["#6E7BA3", "#4D5883", "#2F3760"]),
    "noche": ("#141B3F", "#3E4E93", ["#2B3568", "#1D2550", "#121838"]),
    "atardecer": ("#7A3E8E", "#FFB26B", ["#B0567F", "#7E3B69", "#4E2450"]),
    "mar": ("#3AA7DE", "#CFF3F4", ["#2C8FC2", "#1F72A6", "#E8CF98"]),
    "nieve": ("#8FB3D6", "#EEF5FA", ["#C5D7E6", "#A3BDD3", "#F4F8FB"]),
}


# ---------- miniaturas ----------

def dibujar_paisaje(strPaisaje, iAncho, iAlto):
    """Cielo con degradado y colinas de cubos, como el fondo de una partida."""
    strA, strB, lstCapas = PAISAJES[strPaisaje]
    colA, colB = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (strA, strB)]
    img = Image.new("RGB", (iAncho, iAlto))
    d = ImageDraw.Draw(img)
    for y in range(iAlto):
        t = y / iAlto
        d.line([(0, y), (iAncho, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(colA, colB)))
    if strPaisaje == "noche":
        for _ in range(90):
            x, y = azar.randrange(iAncho), azar.randrange(iAlto // 2)
            d.rectangle([x, y, x + 3, y + 3], fill="#DDE4FF")
    d.rectangle([iAncho * .13, iAlto * .12, iAncho * .13 + 110, iAlto * .12 + 110], fill="#FFF3C4")
    for iCapa, strColor in enumerate(lstCapas):
        iCubo = 40 + iCapa * 24
        dFase = azar.random() * 6
        base = tuple(int(strColor[i:i + 2], 16) for i in (1, 3, 5))
        for i in range(iAncho // iCubo + 1):
            dAltura = iAlto * (.42 - iCapa * .10) + math.sin(i * .6 + dFase) * 60 + azar.choice([0, 0, iCubo])
            if strPaisaje == "ciudad" and iCapa < 2:
                dAltura += azar.choice([0, 90, 190])
            iFilas = max(1, int(dAltura // iCubo))
            for j in range(iFilas):
                iTono = azar.randint(-12, 12) + (26 if j == iFilas - 1 else 0)
                x, y = i * iCubo, iAlto - (j + 1) * iCubo
                d.rectangle([x, y, x + iCubo, y + iCubo], fill=tuple(max(0, min(255, c + iTono)) for c in base))
                if strPaisaje == "ciudad" and iCapa < 2 and azar.random() < .3:
                    d.rectangle([x + 10, y + 10, x + iCubo - 14, y + iCubo - 16], fill="#FFE08A")
    return img


def dibujar_objeto(strObjeto, iLado=520):
    """Objeto de la historia con borde blanco de pegatina."""
    img = Image.new("RGBA", (iLado, iLado), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    n = "#1B1D22"
    c = lambda *v: [x * iLado / 100 for x in v]
    r = lambda caja, col, rad=3: d.rounded_rectangle(c(*caja), radius=rad * iLado / 100, fill=col, outline=n, width=9)
    e = lambda caja, col: d.ellipse(c(*caja), fill=col, outline=n, width=9)
    p = lambda pts, col: (d.polygon(c(*pts), fill=col), d.line(c(*pts, *pts[:4]), fill=n, width=9, joint="curve"))
    if strObjeto == "sobre":
        r((10, 26, 90, 78), "#F6EBD2"); p((10, 28, 50, 58, 90, 28), "#E9D6AC"); e((42, 48, 58, 64), "#C5281C")
    elif strObjeto == "llave":
        e((10, 30, 48, 68), "#F2B632"); e((22, 42, 36, 56), "#8A6212"); r((46, 44, 92, 54), "#F2B632", 1)
        r((72, 52, 79, 68), "#F2B632", 1); r((84, 52, 91, 64), "#F2B632", 1)
    elif strObjeto == "casa":
        r((20, 46, 80, 88), "#F1E3CB"); p((10, 50, 50, 14, 90, 50), "#C8412F"); r((42, 62, 58, 88), "#6B3F2A", 1)
        r((26, 56, 38, 68), "#FFD766", 1); r((62, 56, 74, 68), "#FFD766", 1)
    elif strObjeto == "anillo":
        e((20, 36, 80, 94), "#F2B632"); e((32, 48, 68, 82), "#5E4410"); p((36, 24, 64, 24, 72, 34, 50, 52, 28, 34), "#8FE3F2")
    elif strObjeto == "movil":
        r((28, 8, 72, 92), "#24272E", 7); r((33, 17, 67, 80), "#F3F6FA", 2)
        r((37, 24, 60, 34), "#A7D3F5"); r((42, 39, 64, 49), "#8FDBA4"); r((37, 54, 57, 64), "#A7D3F5"); e((58, 6, 82, 30), "#D9281C")
    elif strObjeto == "maletin":
        r((36, 18, 64, 40), "#4A2F1C"); r((10, 30, 90, 82), "#8A5530", 6); r((10, 50, 90, 57), "#5E371C", 1); r((44, 46, 56, 62), "#F2B632", 1)
    elif strObjeto == "coche":
        p((24, 46, 36, 26, 68, 26, 80, 46), "#BFE6F5"); r((6, 44, 94, 70), "#D43A2A", 6)
        e((16, 58, 38, 80), "#2A2D33"); e((62, 58, 84, 80), "#2A2D33"); e((23, 65, 31, 73), "#C9CED6"); e((69, 65, 77, 73), "#C9CED6")
    elif strObjeto == "tarta":
        r((14, 50, 86, 84), "#F7D9E3", 5); r((14, 46, 86, 60), "#E8779B", 5)
        for x in (30, 50, 70):
            r((x - 3, 26, x + 3, 47), "#FFF", 1); e((x - 4, 12, x + 4, 26), "#FFB52E")
    elif strObjeto == "maleta":
        r((38, 8, 62, 28), "#6D7886"); r((16, 22, 84, 88), "#D98A2B", 7); r((28, 22, 34, 88), "#7A4310", 1); r((66, 22, 72, 88), "#7A4310", 1); r((42, 46, 58, 60), "#F6EBD2", 1)
    elif strObjeto == "reloj":
        r((36, 2, 64, 98), "#6B3F2A"); e((14, 16, 86, 88), "#F2B632"); e((22, 24, 78, 80), "#FFFDF5")
        d.line(c(50, 52, 50, 32), fill=n, width=16); d.line(c(50, 52, 64, 60), fill="#D9281C", width=14)
    elif strObjeto == "bombilla":
        e((20, 8, 80, 68), "#FFD94A"); r((38, 64, 62, 88), "#9AA3AE", 2); d.line(c(40, 72, 60, 72), fill=n, width=8); d.line(c(40, 80, 60, 80), fill=n, width=8)
    elif strObjeto == "caja":
        r((14, 44, 86, 86), "#C98F52"); r((8, 28, 92, 48), "#E0AC70"); r((40, 60, 60, 72), "#F6EBD2", 1)
    elif strObjeto == "corazon":
        pts = []
        for i in range(60):
            t = i / 60 * 2 * math.pi
            pts += [50 + 2.5 * 16 * math.sin(t) ** 3, 46 - 2.5 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))]
        p(tuple(pts), "#E0352B")
    elif strObjeto == "foto":
        r((14, 14, 86, 88), "#FFFFFF", 2); r((21, 21, 79, 68), "#86C5EA", 1)
        for x, col in ((28, "#D98A2B"), (44, "#3F7A35"), (60, "#444A57")):
            e((x, 32, x + 13, 45), "#F2C9A1"); r((x - 1, 46, x + 14, 68), col, 1)
        d.line(c(58, 28, 76, 66), fill="#D9281C", width=16); d.line(c(76, 28, 58, 66), fill="#D9281C", width=16)
    elif strObjeto == "libro":
        r((16, 12, 84, 90), "#7B2D43", 4); r((22, 12, 28, 90), "#54192B", 1); r((36, 26, 76, 44), "#F6EBD2", 1); p((60, 80, 60, 98, 66, 91, 72, 98, 72, 80), "#F2B632")
    elif strObjeto == "bici":
        for x in (6, 58):
            d.ellipse(c(x, 46, x + 36, 82), outline=n, width=24); d.ellipse(c(x + 1, 47, x + 35, 81), outline="#D8DEE6", width=9)
        for a in ((24, 64, 40, 34), (40, 34, 66, 34), (24, 64, 50, 64), (50, 64, 66, 34), (40, 34, 50, 64), (66, 30, 76, 64)):
            d.line(c(*a), fill=n, width=26)
        for a in ((24, 64, 40, 34), (40, 34, 66, 34), (24, 64, 50, 64), (50, 64, 66, 34), (40, 34, 50, 64), (66, 30, 76, 64)):
            d.line(c(*a), fill="#2C9C8F", width=14)
        r((32, 27, 47, 33), n, 1); r((60, 24, 76, 30), n, 1)
    elif strObjeto == "valla":
        r((4, 42, 96, 50), "#B97F47", 1); r((4, 66, 96, 74), "#B97F47", 1)
        for x in (8, 26, 44, 62, 80):
            p((x, 30, x + 6, 20, x + 12, 30, x + 12, 90, x, 90), "#E6B77E")
    # Borde blanco: la silueta engordada por detrás.
    lienzo = Image.new("RGBA", (iLado + 60, iLado + 60), (0, 0, 0, 0))
    lienzo.paste(img, (30, 30), img)
    silueta = lienzo.getchannel("A").filter(ImageFilter.MaxFilter(25))
    borde = Image.new("RGBA", lienzo.size, (255, 255, 255, 0))
    borde.putalpha(silueta)
    borde.alpha_composite(lienzo)
    return borde


def miniatura(strTexto, strObjeto, strPaisaje, strRuta, iAncho=1280):
    img = dibujar_paisaje(strPaisaje, 1280, 720).filter(ImageFilter.GaussianBlur(5))
    img = Image.blend(img, Image.new("RGB", img.size, "#000"), .22).convert("RGBA")
    obj = dibujar_objeto(strObjeto).rotate(azar.choice([-9, -6, 6, 9]), resample=Image.BICUBIC, expand=True)
    sombra = Image.new("RGBA", obj.size, (0, 0, 0, 0))
    sombra.putalpha(obj.getchannel("A").point(lambda a: a // 2))
    x, y = 1280 - obj.width + 10, (720 - obj.height) // 2 + 10
    img.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(14)), (x + 12, y + 18))
    img.alpha_composite(obj, (x, y))
    d = ImageDraw.Draw(img)
    # Texto: líneas de una o dos palabras; lo marcado con * va sobre amarillo.
    strNormal, strFuerte = strTexto.replace("*", "|").split("|")[:2]

    def partir(strParte, iMax=9):
        lstLineas = []
        for strPalabra in strParte.split():
            if lstLineas and len(lstLineas[-1]) + len(strPalabra) < iMax:
                lstLineas[-1] += " " + strPalabra
            else:
                lstLineas.append(strPalabra)
        return lstLineas
    lstLineas = [(s, False) for s in partir(strNormal)] + [(s, True) for s in partir(strFuerte)]
    iTam = 210
    while iTam > 60:
        fuente = ImageFont.truetype(FUENTE, iTam)
        if max(d.textlength(s, fuente) for s, _ in lstLineas) <= 720 and len(lstLineas) * iTam * 1.17 <= 640:
            break
        iTam -= 4
    yLinea = (720 - len(lstLineas) * iTam * 1.17) / 2
    for strLinea, bFuerte in lstLineas:
        xi, yi, xf, yf = d.textbbox((50, yLinea), strLinea, font=fuente)
        if bFuerte:
            d.rectangle([xi - 16, yi - 12, xf + 16, yf + 12], fill="#FFD21F")
            d.text((50, yLinea), strLinea, font=fuente, fill="#14161A")
        else:
            d.text((50, yLinea), strLinea, font=fuente, fill="#FFF", stroke_width=9, stroke_fill="#14161A")
        yLinea += iTam * 1.17
    img.convert("RGB").resize((iAncho, iAncho * 9 // 16), Image.LANCZOS).save(strRuta, quality=86)


# ---------- archivos ----------

def guardar(strRuta, dato):
    os.makedirs(os.path.dirname(strRuta), exist_ok=True)
    with open(strRuta, "w", encoding="utf-8") as f:
        f.write(dato if isinstance(dato, str) else json.dumps(dato, ensure_ascii=False, indent=1))


def iso(dt):
    return dt.isoformat(timespec="seconds")


def texto_historia(strTitulo, iPalabras):
    """Relleno con aspecto de historia, del número de palabras pedido."""
    lstFrases = [
        "Llevaba semanas notando que algo no encajaba y nadie quería hablar del tema.",
        "Aquella tarde guardé los papeles en una carpeta azul y esperé.",
        "No levanté la voz: solo pregunté por la fecha.",
        "Mi madre dejó la taza en la mesa y miró hacia la ventana.",
        "Entonces sonó el teléfono y todos supimos quién era.",
        "Leí la carta dos veces antes de entender lo que decía.",
        "Al día siguiente pedí cita y llegué diez minutos antes.",
        "Me contestó con una sonrisa, como si ya hubiera ganado.",
        "Yo tenía una copia de todo, con sello y firma.",
        "Desde entonces las comidas de los domingos son mucho más tranquilas.",
    ]
    lstPalabras = (strTitulo + ". ").split()
    while len(lstPalabras) < iPalabras:
        lstPalabras += azar.choice(lstFrases).split()
    return " ".join(lstPalabras[:iPalabras])


def historia(strCarpeta, dtDia, tHistoria, strInspirado=""):
    iPalabras = azar.randint(3900, 6100)
    iTrozo = iPalabras // 4
    dicVoz = voz_del_dia(dtDia)
    guardar(os.path.join(strCarpeta, "historia.json"), {
        "titulo": tHistoria[0], "resumen": descripcion(tHistoria[0]), "tags": TAGS, "narrador": dicVoz["narrador"],
        "inspirado_en": strInspirado,
        "secciones": [{"nombre": s, "texto": texto_historia(tHistoria[0], iTrozo)}
                      for s in ("Historia", "Actualización 1", "Actualización 2", "Actualización final")]})
    return iPalabras


TAGS = ["historias de reddit", "reddit en español", "historias narradas", "relatos", "familia", "vecinos",
        "historias completas", "historias para dormir", "actualización final"]
VOCES = [("alex", "hombre"), ("dora", "mujer"), ("santa", "hombre")]


def voz_del_dia(dtDia):
    strNombre, strNarrador = VOCES[((dtDia - (HOY - timedelta(days=30))).days // 3) % 3]
    return {"nombre": strNombre, "narrador": strNarrador}


def descripcion(strTitulo):
    return (f"{strTitulo}.\n\nLo que empezó como un malentendido acabó con toda la familia sentada en la misma mesa y una "
            "carpeta de papeles encima. Quédate hasta la última actualización.\n\n0:00 Historia\n7:40 Actualización 1\n"
            "15:10 Actualización 2\n22:35 Actualización final\n\nHistoria de demostración, inventada para enseñar el panel.")


def estado(strCarpeta, strFase, dPorcentaje=100.0, strDetalle="", dtFin=None, strError=None, strFallida=None, iPid=0, dtFase=None):
    dtFin = dtFin or datetime.now()
    iHasta = FASES.index(strFallida or strFase)
    strRuta = os.path.join(strCarpeta, "estado.json")
    guardar(strRuta + ".tmp", {
        "fase": strFase, "porcentaje": round(dPorcentaje, 1), "detalle": strDetalle, "fases_hechas": FASES[:iHasta],
        "inicio": iso(dtFin - timedelta(hours=2, minutes=48)), "inicio_fase": iso(dtFase or dtFin), "actualizado": iso(dtFin),
        "pid": iPid, "error": strError, "fase_fallida": strFallida})
    os.replace(strRuta + ".tmp", strRuta)


def registro(strCarpeta, tHistoria, dtDia, strClip, dDuracion, dtInicio, strHasta="fin"):
    """registro.log con las mismas frases que busca el panel para sacar los tiempos."""
    dtVoz = dtInicio + timedelta(minutes=dDuracion / 60 * azar.uniform(4.4, 6.4))
    if strHasta == "marcha":  # la voz acabó hace un rato, nunca en el futuro
        dtVoz = datetime.now() - timedelta(minutes=14)
    dtMontado = dtVoz + timedelta(minutes=azar.uniform(11, 24))
    h = lambda dt: dt.strftime("%H:%M:%S")
    dicVoz = voz_del_dia(dtDia)
    lst = [f"{h(dtInicio)} Historia: {tHistoria[0]}", f"{h(dtInicio)} Voz: {dicVoz['nombre']} (narrador {dicVoz['narrador']})",
           f"{h(dtVoz)} Voz lista con chatterbox-cpu: {dDuracion / 60:.1f} min",
           f"{h(dtVoz + timedelta(seconds=4))} Gameplay: {strClip} desde {azar.randint(60, 2400)} s",
           f"{h(dtVoz + timedelta(seconds=9))} Miniatura creada"]
    if strHasta == "fin":
        lst += [f"{h(dtMontado)} Montado con libx264", f"{h(dtMontado + timedelta(minutes=1))} Comprobaciones: duración, sonido y subtítulos correctos",
                f"{h(dtMontado + timedelta(minutes=2))} Vídeo listo para subir"]
    elif strHasta == "error":
        lst += [f"{h(dtMontado)} Montado con libx264", f"{h(dtMontado + timedelta(minutes=2))} Vídeo listo para subir",
                f"{h(dtMontado + timedelta(minutes=9))} FALLO en subida: Studio no respondió en 5 minutos"]
    guardar(os.path.join(strCarpeta, "registro.log"), "\n".join(lst) + "\n")


def ffmpeg(*lstArgs):
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-v", "error", *lstArgs], check=True)


def tono(strRuta, lstNotas):
    """Muestra de voz de mentira: unas notas suaves."""
    os.makedirs(os.path.dirname(strRuta), exist_ok=True)
    with wave.open(strRuta, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", ""))
        for dHz in lstNotas:
            w.writeframes(b"".join(struct.pack("<h", int(5000 * math.sin(math.pi * i / 8000) * math.sin(2 * math.pi * dHz * i / 16000))) for i in range(8000)))


CLIPS = [("parkour_cubos_01.mp4", "Bloques Libres", "Carrera por las nubes, 2 horas sin comentarios", 124),
         ("parkour_cubos_02.mp4", "Bloques Libres", "Carrera por la lava, 1 hora", 63),
         ("parkour_cubos_03.mp4", "Bloques Libres", "Saltos de noche con lluvia, 3 horas", 187),
         ("conduccion_costa.mp4", "Volante Tranquilo", "Carretera de la costa al amanecer", 96),
         ("conduccion_nieve.mp4", "Volante Tranquilo", "Puerto de montaña con nieve", 71),
         ("conduccion_ciudad.mp4", "Volante Tranquilo", "Vuelta nocturna por la ciudad", 88),
         ("granja_pixel_a.mp4", "Huerto Pixel", "Un año entero en la granja, primavera", 142),
         ("granja_pixel_b.mp4", "Huerto Pixel", "Un año entero en la granja, otoño", 137),
         ("trenes_valle.mp4", "Andén Uno", "Tren por el valle, cabina completa", 156),
         ("submarino_arrecife.mp4", "Fondo Azul", "Explorando el arrecife sin música", 82),
         ("canicas_circuito.mp4", "Rueda y Rueda", "Circuito de canicas, 40 carreras", 58),
         ("ladrillos_castillo.mp4", "Bloques Libres", "Construyendo un castillo desde cero", 203)]

CANALES = [("UCdemoRelatosDelBuzon", "Buzón de Relatos", 184000, 412), ("UCdemoLaSobremesa", "La Sobremesa Cuenta", 96500, 268),
           ("UCdemoVecinosAlLimite", "Vecinos al Límite", 41200, 137)]
PREMISAS = [("MI HERMANO alquiló mi casa del pueblo sin decirme nada y los inquilinos me llamaron a mí", "casa", "campo", "ALQUILÓ *MI CASA*"),
            ("Mi compañero de oficina firmaba MIS informes hasta que cambié una sola letra", "maletin", "ciudad", "UNA SOLA *LETRA*"),
            ("La novia pidió que nadie llevara móvil y descubrimos POR QUÉ en el postre", "movil", "atardecer", "SIN *MÓVILES*"),
            ("Mi vecino aparcaba en mi plaza cada noche, así que le dejé UNA NOTA cada noche", "coche", "noche", "MI PLAZA *DE GARAJE*"),
            ("Mi suegro abrió el testamento antes de tiempo y leyó SU PROPIO NOMBRE", "sobre", "noche", "ABRIÓ *EL TESTAMENTO*"),
            ("Me dejaron fuera del viaje familiar y me pidieron que cuidara la casa, DIJE QUE SÍ", "maleta", "mar", "SIN MÍ *DE VIAJE*"),
            ("Mi prima copió mi vestido, mi tarta y mis votos, pero no copió LA FECHA", "anillo", "atardecer", "LO COPIÓ *TODO*"),
            ("El presidente de la comunidad cobraba una cuota que NO EXISTÍA", "casa", "ciudad", "LA CUOTA *FALSA*"),
            ("Mi ex devolvió el regalo de mi hija a la tienda y la dependienta me CONOCÍA", "caja", "nieve", "DEVOLVIÓ *EL REGALO*"),
            ("Un repartidor me trajo el paquete de mi difunta abuela con fecha de ESTA SEMANA", "caja", "noche", "EL PAQUETE *DE LA ABUELA*"),
            ("Mi cuñado organizó una cena para humillarme y se equivocó de RESTAURANTE", "tarta", "ciudad", "SE EQUIVOCÓ *DE SITIO*"),
            ("Mi jefe me negó el día libre de mi boda y se encontró la oficina VACÍA", "reloj", "ciudad", "LA OFICINA *VACÍA*")]


def crear():
    if os.path.isdir(DEMO):
        shutil.rmtree(DEMO)
    os.makedirs(PROCESOS)
    os.makedirs(os.path.join(DEMO, "perfil_chrome"))  # vacía: solo para que el panel no avise de que falta la sesión

    guardar(os.path.join(DEMO, "config.json"), {
        "hora_publicacion": "18:00", "min_minutos": 22, "max_minutos": 40, "dias_sin_repetir_clip": 7,
        "voz": {"motor": "chatterbox", "referencia": "voz/referencia_dora.wav", "voz_kokoro": "ef_dora"},
        "inicio_rotacion": (HOY - timedelta(days=30)).strftime("%Y-%m-%d"), "dias_por_voz": 3,
        "rotacion_voces": [{"nombre": n, "narrador": g} for n, g in VOCES],
        "horas_publicacion": ["18:00", "21:00"], "videos_por_dia": 1,
        "producir_hasta": (HOY + timedelta(days=24)).strftime("%Y-%m-%d"),
        "horario_pausa": {"activo": True, "dias": [0, 1, 2, 3, 4], "desde": "09:00", "hasta": "18:00"},
        "videos_en_paralelo": 1,
        "shorts": {"activo": True, "modo": "sugerido", "max_por_ejecucion": 3, "subtitulos_youtube": False}})

    # Días con un segundo vídeo a las 21:00.
    lstHuecos = []
    for iDia in range(-27, 14):
        lstHuecos.append((iDia, 1))
        if iDia in (-20, -6):
            lstHuecos.append((iDia, 2))
    dicVisitas, dicShorts, dicUsos, lstTitulos = {}, {}, {}, []
    for n, (iDia, iOrden) in enumerate(lstHuecos):
        t = HISTORIAS[n % len(HISTORIAS)]
        dtDia = HOY + timedelta(days=iDia)
        strId = dtDia.strftime("%Y-%m-%d") + (f"_{iOrden}" if iOrden > 1 else "")
        strCarpeta = os.path.join(SALIDA, strId)
        os.makedirs(strCarpeta)
        strInspirado = {8: "demoPremisa_00", 10: "demoPremisa_03", -3: "demoPremisa_06"}.get(iDia, "")
        iPalabras = historia(strCarpeta, dtDia, t, strInspirado)
        lstTitulos.append(t[0])
        if iDia > DIA_ERROR:
            if iDia <= 9:  # miniaturas hechas por adelantado
                miniatura(t[1], t[2], t[3], os.path.join(strCarpeta, "miniatura.jpg"))
            continue
        miniatura(t[1], t[2], t[3], os.path.join(strCarpeta, "miniatura.jpg"))
        strClip = CLIPS[n % len(CLIPS)][0]
        dDuracion = iPalabras / 164 * 60 * azar.uniform(.97, 1.04)
        dtPub = dtDia + timedelta(hours=18 if iOrden == 1 else 21)
        dicUsos[strClip] = dtDia.strftime("%Y-%m-%d")
        dtInicio = datetime.now() - timedelta(hours=2, minutes=48) if iDia == DIA_EN_MARCHA else dtDia - timedelta(days=6, minutes=azar.randint(60, 400))
        registro(strCarpeta, t, dtDia, strClip, dDuracion, dtInicio, {DIA_EN_MARCHA: "marcha", DIA_ERROR: "error"}.get(iDia, "fin"))
        guardar(os.path.join(strCarpeta, "metadatos.json"), {
            "titulo": t[0], "descripcion": descripcion(t[0]), "tags": TAGS, "fecha_publicacion": dtPub.strftime("%Y-%m-%d %H:%M"),
            "clip": strClip, "motor_voz": f"chatterbox-cpu ({voz_del_dia(dtDia)['nombre']})", "duracion_s": round(dDuracion, 1)})
        if iDia == DIA_EN_MARCHA:
            estado(strCarpeta, "montaje", 62, "Uniendo voz, imagen y subtítulos", dtFase=datetime.now() - timedelta(minutes=9))
            continue
        if iDia == DIA_ERROR:
            estado(strCarpeta, "error", 0, "", datetime.now() - timedelta(hours=3), "Studio no respondió en 5 minutos. Se volverá a intentar sola.", "subida")
        else:
            estado(strCarpeta, "programado", 100, f"Se publica el {dtPub:%Y-%m-%d %H:%M}", dtDia - timedelta(days=6))
            strUrl = f"https://youtu.be/demo{n:07d}"
            guardar(os.path.join(strCarpeta, "url.txt"), strUrl)
        if iDia >= -2:  # vídeo de verdad (la miniatura quieta) para que el reproductor funcione
            ffmpeg("-loop", "1", "-framerate", "1", "-i", os.path.join(strCarpeta, "miniatura.jpg"), "-t", str(int(dDuracion)), "-vf", "scale=640:360",
                   "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.join(strCarpeta, "video.mp4"))
        if iDia < 0:
            dBase = azar.lognormvariate(6.6, .75) * (1 + (27 + iDia) / 30)
            dicVisitas[strUrl] = {"lVisitas": int(dBase), "lLikes": int(dBase * .042), "lComentarios": int(dBase * .009), "dtLeido": iso(datetime.now())}
            if iDia < -1:
                dicShorts[strId] = {"estado": "publicado", "url_short": f"https://youtube.com/shorts/demo{n:07d}", "titulo": t[0][:72] + " #shorts",
                                    "modo": azar.choice(["sugerido", "principio"]), "error": "", "fecha": (dtDia + timedelta(hours=22, minutes=34)).strftime("%Y-%m-%d %H:%M")}
            if iDia == -4:
                dicShorts[strId] = {"estado": "error", "error": "YouTube todavía estaba procesando el vídeo", "modo": "sugerido", "fecha": (dtDia + timedelta(hours=22, minutes=41)).strftime("%Y-%m-%d %H:%M")}
            if iDia == -9:
                dicShorts[strId] = {"estado": "ya_tenia", "error": ""}
            if iDia == -13:
                dicShorts[strId] = {"estado": "borrador", "error": "Quedó como borrador en Studio", "titulo": t[0][:60], "url_short": f"https://youtube.com/shorts/demo{n:07d}"}
    guardar(os.path.join(SALIDA, "visitas.json"), dicVisitas)
    guardar(os.path.join(SALIDA, "shorts.json"), dicShorts)

    # Gameplay: clips de un píxel gordo pero con su duración real; se rellenan con ceros para que pesen algo (unos 350 MB en total).
    strGameplay = os.path.join(DEMO, "gameplay")
    os.makedirs(strGameplay)
    for strArchivo, _, _, iMin in CLIPS:
        strRuta = os.path.join(strGameplay, strArchivo)
        ffmpeg("-f", "lavfi", "-i", "color=c=0x3F7A35:s=32x18:r=1", "-t", str(iMin * 60), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", strRuta)
        if os.path.exists(strRuta):
            with open(strRuta, "r+b") as f:
                f.truncate(int(iMin * 0.25 * 1024 * 1024))
    guardar(os.path.join(strGameplay, "fuentes.json"), {a: {"url": "https://www.youtube.com/watch?v=demo", "canal": c, "titulo": t} for a, c, t, _ in CLIPS})
    for strArchivo, _, _, _ in CLIPS[::2]:  # la mitad, descansados: listos para usar
        dicUsos[strArchivo] = (HOY - timedelta(days=azar.randint(8, 16))).strftime("%Y-%m-%d")
    guardar(os.path.join(DEMO, "historial.json"), {"clips": dicUsos, "titulos": lstTitulos, "vetados": ["submarino_arrecife.mp4"]})
    dl = lambda t, c, m, e, p=100.0, err="": {"url": "https://www.youtube.com/watch?v=demo", "estado": e, "porcentaje": p, "titulo": t, "canal": c,
                                             "duracion_s": m * 60, "archivo": "", "error": err, "anadido": iso(datetime.now())}
    guardar(os.path.join(strGameplay, "descargas.json"), [
        dl(CLIPS[8][2], CLIPS[8][1], 156, "hecho"), dl(CLIPS[10][2], CLIPS[10][1], 58, "hecho"),
        dl("Partida corta en el desierto", "Bloques Libres", 14, "hecho"), dl("Faro en la tormenta", "Fondo Azul", 91, "error", 0, "El vídeo ya no está disponible"),
        dl(CLIPS[11][2], CLIPS[11][1], 203, "hecho"), dl("Dirigible sobre el desierto, 2 horas", "Andén Uno", 121, "descargando", 37.0),
        dl("Teleférico con niebla", "Andén Uno", 64, "en cola", 0)])

    # Competidores inventados. Sus miniaturas no existen en YouTube: quedan aquí para las capturas.
    strCompe = os.path.join(DEMO, "competencia")
    guardar(os.path.join(strCompe, "competidores.json"), [{"id": i, "nombre": n, "url": "https://www.youtube.com/@demo/videos", "suscriptores": s, "num_videos": v,
                                                           "actualizado": iso(datetime.now())} for i, n, s, v in CANALES])
    os.makedirs(os.path.join(strCompe, "miniaturas"))
    for iCanal, (strIdCanal, strNombre, _, _) in enumerate(CANALES):
        lstVideos = []
        for j, (strTitulo, strObj, strPais, strTexto) in enumerate(PREMISAS[iCanal:] + PREMISAS[:iCanal]):
            strIdVideo = f"demoPremisa_{PREMISAS.index((strTitulo, strObj, strPais, strTexto)):02d}" if iCanal == 0 else f"demo{iCanal}Premisa_{j:02d}"
            lstVideos.append({"id": strIdVideo, "titulo": strTitulo, "visitas": int(azar.lognormvariate(11.3, .9)), "duracion": azar.randint(1100, 4100)})
            miniatura(strTexto, strObj, strPais, os.path.join(strCompe, "miniaturas", strIdVideo + ".jpg"), 320)
        guardar(os.path.join(strCompe, "canales", strIdCanal + ".json"), {"id": strIdCanal, "nombre": strNombre, "videos": lstVideos})
    guardar(os.path.join(strCompe, "encargos.json"), [{"video": f"demoPremisa_{j:02d}", "titulo": PREMISAS[j][0], "canal": CANALES[0][1], "visitas": 0, "duracion": 0,
                                                      "anadido": iso(datetime.now())} for j in (0, 3, 6, 4, 9)])

    for strNombre, lstNotas in (("muestra_chatterbox_dora", [330, 392, 440]), ("muestra_chatterbox_alex", [196, 220, 262]), ("muestra_kokoro_santa", [147, 165, 196]),
                                ("referencia_dora", [330]), ("referencia_alex", [196]), ("referencia_santa", [147])):
        tono(os.path.join(DEMO, "voz", strNombre + ".wav"), lstNotas)

    guardar(os.path.join(PROCESOS, "cola.log"), "23:41:08 Siguiente vídeo pendiente: 6 en cola\n23:41:09 Voz: dora (narrador mujer)\n02:17:33 Voz lista\n02:17:40 Montando el vídeo\n")
    guardar(os.path.join(PROCESOS, "shorts.log"), "22:30:01 Shorts pendientes: 2\n22:34:18 Short publicado\n22:41:50 ERROR: YouTube todavía estaba procesando el vídeo\n")
    print("Demo creada en", DEMO)


def simular():
    """Este mismo proceso hace de fábrica: el panel ve un python vivo y un vídeo que avanza. No genera nada."""
    guardar(os.path.join(PROCESOS, "cola.pid"), str(os.getpid()))
    dtDia = HOY + timedelta(days=DIA_EN_MARCHA)
    strCarpeta = os.path.join(SALIDA, dtDia.strftime("%Y-%m-%d"))
    print("Simulando, pid", os.getpid(), flush=True)
    dPorcentaje = 58.0
    while True:
        dtFase = datetime.now() - timedelta(minutes=dPorcentaje * .23)
        estado(strCarpeta, "montaje", dPorcentaje, "Uniendo voz, imagen y subtítulos", iPid=os.getpid(), dtFase=dtFase)
        dPorcentaje = dPorcentaje + .1 if dPorcentaje < 71 else 58.0
        time.sleep(4)


if __name__ == "__main__":
    simular() if "--simular" in sys.argv else crear()
