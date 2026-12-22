# Tarea: historias para LoMejorDeReddit (1 vídeo al día)

Carpeta del proyecto: `D:\REPOSITORIO CLAUDE\PROYECTOS REALIZADOS\CanalReddit`
Python: `.venv\Scripts\python.exe` (ejecutar siempre desde la carpeta del proyecto).

## Pasos

Desde el 7/1/2027 hay **1 vídeo por día** (`videos_por_dia` de `config.json`), hasta la fecha `producir_hasta`:
va en `salida\AAAA-MM-DD` y se publica a las 18:00. Antes eran 2 al día (Victor, 19/12/2026).
Tu trabajo es solo **escribir historias**; la cola (`cola.py`) las convierte en vídeos y las sube.

1. Mira qué falta: `.venv\Scripts\python.exe -X utf8 huecos.py 2`
   Imprime cuántas historias hay ya escritas esperando y los 2 primeros huecos, cada uno con su
   voz y su `narrador`. Si «En espera» es **6 o más**, no escribas nada (la cola va por detrás): salta al paso 4.
   Si no sale ningún hueco, salta al paso 4.
   **Encargos**: si sale «Encargos pendientes» con alguno, escríbelos SIEMPRE (aunque haya 6 o más en
   espera), antes que el resto, en los primeros huecos. Victor los marcó con «+» en la zona de competidores
   del panel. De cada encargo usa **solo la premisa general de su título** (el tipo de conflicto: herencia
   para el hermano favorito, divorcio con revelación...). NO abras, veas, transcribas ni busques ese vídeo
   ni su guion: la historia es tuya, con personajes, hechos, giros, final y título nuevos. Pon en el JSON
   `"inspirado_en": "<video>"` con el id del encargo (así el panel le pone el tick verde).
   **Encargo con transcripción (Creative Commons)**: si existe `competencia\transcripciones\<video>.txt`,
   ese vídeo tiene licencia CC BY (comprobada) y aquí SÍ se sigue su historia: léela entera y cuenta los
   mismos hechos en el mismo orden (planteamiento, giros y final), pero con tus palabras, otros nombres,
   ambientada en España, con los ganchos de la guía y sin copiar frases. Si el original hace que el
   protagonista cometa delitos (fraude, acoso, difundir secretos), cámbialo por algo legal con el mismo
   resultado. Pon en el JSON `"credito"` con la primera línea del .txt (empieza por «Basada en el vídeo»).
   Sin transcripción, solo la premisa del título como siempre.
   **Duración del encargo**: escríbelo con las `palabras≈N` que imprime `huecos.py` para ese encargo
   (±300), en vez de las 5.500-6.200 de siempre, para que dure lo mismo que el vídeo del competidor.
   Si pasa de ~7.000 palabras, añade más actualizaciones con giros nuevos, no relleno.
2. Lee `historial.json` → los últimos 60 `titulos`, y los títulos de todas las `salida\*\historia.json`
   de los próximos días. La historia nueva NO puede repetir el conflicto principal ni el pariente
   protagonista de las 7 historias anteriores ni de las otras de ese mismo día.
3. Para cada uno de esos huecos (máximo 2 por ejecución, también si son encargos; en el orden que salen): crea la carpeta y
   escribe `salida\<HUECO>\historia.json` (UTF-8) siguiendo la guía de abajo, con OP del género que
   marca `narrador` y ese mismo valor en el campo `narrador` del JSON. Compruébala con
   `.venv\Scripts\python.exe -c "from canalreddit.historia import *; h=cargar_historia(r'salida\<HUECO>\historia.json'); print(contar_palabras(h), caracteres_tags(h.lstTags), validar_historia(h))"`
   y corrígela hasta que la lista de errores salga vacía y tenga 5.500-6.200 palabras.
4. Asegúrate de que la cola está en marcha (si ya lo está, `cola.py` sale solo sin hacer nada), en PowerShell:
   `Start-Process -WindowStyle Hidden -WorkingDirectory "D:\REPOSITORIO CLAUDE\PROYECTOS REALIZADOS\CanalReddit" -FilePath ".venv\Scripts\python.exe" -ArgumentList "cola.py" -RedirectStandardOutput "salida\procesos\cola.log" -RedirectStandardError "salida\procesos\cola_err.log"`
   No esperes a nada más: tu trabajo acaba aquí.

No preguntes nada: la tarea corre sin nadie delante. Nunca toques carpetas que ya tengan `url.txt`.

## Guía de la historia

Formato de `historia.json`:

```json
{
  "titulo": "...",
  "resumen": "...",
  "tags": ["...", "..."],
  "secciones": [{"nombre": "Historia", "texto": "..."}, {"nombre": "Actualización 1", "texto": "..."}],
  "texto_miniatura": "...",
  "palabras_rojas": ["...", "..."],
  "etiqueta": "+N ACTUALIZACIONES",
  "narrador": "mujer",
  "inspirado_en": ""
}
```

- **Idioma**: SIEMPRE en español (título, texto, resumen, miniatura y tags), aunque el encargo venga de un
  vídeo con título en inglés u otro idioma.
- **Original**: inventada por ti. Nunca copies ni traduzcas un post real de Reddit ni el guion de otro canal.
- **Longitud**: entre 5.500 y 6.200 palabras en total, para un vídeo de unos 35 minutos (la voz va a
  ~164 palabras/min; el programa rechaza < 3.000 o > 11.500; los encargos usan su propia longitud, ver paso 1). Los éxitos de la competencia duran 30-70 min.
  Para llegar sin relleno: Historia más detallada (escenas con diálogo, el pasado de la familia que
  explica la injusticia) y 3-4 actualizaciones con giros de verdad. Escríbela por partes si hace falta.
- **Ganchos** (para que no se vayan; YouTube mide la retención):
  - Las 2-3 primeras frases de «Historia» son el momento más fuerte de la historia contado en presente
    o una frase literal de alguien («"Eres una vergüenza para esta familia", dijo mi padre delante de
    todos»), y en la siguiente frase una pregunta abierta («Lo que no sabían era lo que yo llevaba en el
    bolso»). Nada de «Hola, soy...» ni contexto antes del conflicto.
  - Dentro de los primeros ~150 palabras, la promesa del final sin desvelarlo («y esa noche lo perdieron todo»).
  - Cada sección termina con un gancho hacia la siguiente (una llamada, un mensaje, un sobre, alguien que
    aparece en la puerta) y cada «Actualización N» empieza con una frase que recupera la tensión.
  - Cada ~800-1.000 palabras, un pequeño giro o revelación para que no decaiga.
- **Narradora/or en primera persona** (del género que marque la voz del día; con narrador hombre, concordancias en masculino: «estaba cansado», «me quedé callado»), tono de post de Reddit contado en voz alta: cercano, con detalles
  concretos (edades, cantidades de dinero, lugares cotidianos), diálogos cortos entre comillas «».
  Español neutro con sabor de España (vale «vale», «móvil», «piso»), sin anglicismos raros.
- **Estructura**: sección «Historia» (60-70 %) con planteamiento, injusticia que indigna y una decisión
  de la protagonista; luego 2-4 secciones «Actualización N», cada una con un giro nuevo (alguien
  descubre algo, la familia toma partido, consecuencias legales o económicas) y un cierre satisfactorio
  en la última (la persona injusta recibe las consecuencias de sus actos).
- **Temas que funcionan** (análisis de la competencia, 8/12/2026, `competencia\informe.md`), por orden:
  1. **Dinero e injusticia familiar**: herencias repartidas al hermano favorito, padres que venden la casa
     o gastan los ahorros del hijo, el hijo «fracasado» que en realidad tiene mucho dinero y la familia lo
     descubre (el éxito más repetido de todos los canales).
  2. **Hermano o hermana favorito/a** y padres que echan de casa o excluyen al protagonista.
  3. **Divorcio o pareja que humilla** y el protagonista se va en silencio y con calma; luego se revela algo
     (dinero, una propiedad, quién pagaba todo) y la otra parte se arrepiente.
  4. **Escenas de reunión familiar**: cena de Navidad, comida del domingo, cumpleaños, fiesta de ascenso,
     boda (en diciembre y enero da prioridad a la cena de Navidad y Nochevieja).
  Variedad (lo que más se busca en YouTube tras «historias de reddit»: hermano, graciosas, raras): como mucho
  1 de cada 7 puede ser una historia graciosa o rara del día a día, también con final satisfactorio.
  Las suegras y los vecinos rinden mucho menos: úsalos como mucho una vez cada 7 historias.
  Alterna estos temas sin repetir el conflicto de las 7 anteriores.
- **Apto para anuncios**: nada sexual explícito, sin violencia gráfica, sin insultos fuertes, sin
  autolesiones, sin drogas, sin nombres de marcas ni de personas reales. Escribe «infidelidad» en vez
  de términos sexuales.
- **Frases**: no más de ~40 palabras por frase (se leen en voz alta). Nada de emojis, listas, títulos
  dentro del texto, URLs ni abreviaturas («EE. UU.» → «Estados Unidos»; cifras como «26.000 euros»).
- **Título** (≤ 100 caracteres, mejor 85-99): primera persona, en frase narrativa normal (solo
  mayúscula inicial; como mucho 1-2 palabras clave en MAYÚSCULAS: los títulos llenos de mayúsculas
  rinden menos). Fórmula ganadora: escena concreta + **frase literal de alguien entre comillas** +
  final en suspense con «...» sin desvelar qué pasa. Ejemplos de forma: «En la cena de Navidad, mi
  padre dijo: "Eres una carga para esta familia"... No sabía lo que yo tenía guardado» o «Mis padres
  le dejaron todo a mi hermano, pero cuando descubrieron cuánto ganaba yo...». No pongas
  «[HISTORIA COMPLETA]» ni la palabra Reddit en el título.
- **Resumen**: 3-5 frases en tercera persona empezando por «OP», sin desvelar el final.
- **Tags**: llenar todo lo posible los 500 caracteres de YouTube: **entre 450 y 500** (unos 25-30
  tags; el programa rechaza menos de 450). YouTube cuenta las comas y 2 comillas por cada tag con
  espacios; compruébalo con `caracteres_tags(h.lstTags)`. En minúsculas: siempre «historias de
  reddit», «reddit en español», «reddit historias», «lomejordereddit», «reddit», «historias reddit»,
  «askreddit», «redit», «historias de redit», «reddit espanol», «reddit latino», «historias de reddit
  en español», «relatos de reddit», «reddit 2026», «historias de reddit minecraft de fondo»,
  «historias de reddit completas», «historias de reddit en español completas» (búsquedas reales; nuestros vídeos
  llevan Minecraft de fondo), «historias de reddit hermano» si sale un hermano o hermana (los más usados por los canales que triunfan, con
  sus faltas típicas de búsqueda), más «historias de venganza», «historias de traición» o
  «historia de infidelidad» si encajan, más los del tema
  (parentesco, situación, variantes como «suegra tóxica», «mi suegra») y genéricos («historias
  reales», «aita en español», «historias narradas», «karma instantáneo»…).
- **texto_miniatura**: 8-16 palabras que resumen el gancho (no tiene que ser el título exacto).
- **palabras_rojas**: 3-5 palabras del texto_miniatura (las de más carga: parentesco, dinero, boda…).
- **etiqueta**: «+N ACTUALIZACIONES» con N = número de actualizaciones, o «» si no hay.
