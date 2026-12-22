# Canal LoMejorDeReddit: un vídeo diario automático (diseño)

Fecha: 7/12/2026 · Autor: Claude con Victor Sainz

## Por qué

Victor tiene el canal **LoMejorDeReddit** (@LoMejorDeRedditES, 204K suscriptores, cuenta de marca de promo4yt). Ganó unos 2.233 € en total, y su mejor año fue 2020. Lleva un año sin publicar. Los 14 vídeos que quedan visibles tienen entre 9 y 900 visitas. **El objetivo es volver a monetizar el canal y cobrar.** Para eso, Claude hace y publica **un vídeo diario de unos 20 minutos** con una historia distinta. Victor no tiene que intervenir, salvo una revisión rápida opcional.

## Objetivos

- Publicar 1 vídeo al día, de 18 a 25 minutos. Cada vídeo tiene una historia nueva en español, voz generada en el PC de Victor, un gameplay de fondo, una miniatura con el estilo del canal, y título, descripción, capítulos y tags.
- Que todo funcione de noche en el PC (i7-9700K, 32 GB, GTX 970 de 4 GB), sin que Victor haga nada.
- **Modo revisión (opción C), las 2 primeras semanas.** El vídeo se sube cada noche *programado* para el día siguiente a las 18:00 (España). Victor recibe por Telegram la miniatura, el título y el enlace de Studio. Si no hace nada, se publica. Si algo está mal, lo pasa a privado.
- Cuando Victor confíe en el resultado, el aviso pasa a ser solo informativo. El flujo es el mismo.

## Lo que no entra (por ahora)

- Shorts, otros idiomas y otros canales.
- Un panel web. Si hace falta, se añade luego a MisApps.
- Subir por la API oficial de YouTube. Se pedirá la auditoría aparte (ver Riesgos).

## Lo que lo haría un fracaso aunque funcione

- Que YouTube clasifique el canal como "contenido repetitivo / producido en masa" y no lo monetice. Contra eso, cada historia tiene que ser distinta en tema, personajes y estructura. Nada de plantillas con nombres cambiados.
- Que se publique algo roto: audio cortado, vídeo negro, texto con errores gordos o una miniatura ilegible.
- Copiar textos ajenos literalmente: posts reales de Reddit o guiones de otros canales.
- Que una reclamación de Content ID por el gameplay se lleve los ingresos de los vídeos.

## Lo que hace la competencia (analizado el 7/12/2026)

**HistoriasRedditYa** (242K, publica casi a diario) es la referencia:
- **Duración:** 20 a 37 minutos, a veces 47 o más de 2 h. Visitas: 37K a 160K por vídeo.
- **Títulos:** largos, en primera persona y con palabras clave en MAYÚSCULAS. Siguen la fórmula *"Mi CUÑADA hizo X, pero cuando Y…"*. Los protagonistas son familia, pareja, suegra, jefe o vecino. Se cortan sobre los 100 caracteres.
- **Estructura:** historia principal más "Actualización 1…N". Los capítulos aparecen en la descripción (`0:00 Historia`, `16:28 Actualización 1`…).
- **Descripción:** un resumen de unas 5 líneas en tercera persona ("OP…"), seguido de los capítulos.
- **Miniatura:** una tarjeta blanca tipo post de Reddit, con el logo y el @ del canal, sobre un fondo de colores o de Minecraft. Lleva la frase del título en mayúsculas, a veces con una etiqueta "+3 ACTUALIZACIONES".

**Los vídeos antiguos de LoMejorDeReddit ya usaban el mismo estilo:** tarjeta tipo post con el texto en negro y rojo sobre Minecraft. Se mantiene para conservar la identidad del canal.

**VozDeReddit** (274K) traduce historias reales. No se ha analizado a fondo.

## Enfoques considerados

| Enfoque | Ventajas | Pegas |
|---|---|---|
| **A. Tarea programada de Claude cada noche + programa local** | Guiones de calidad Claude sin coste de API; reutiliza la infraestructura que ya existe (tareas programadas, bot de Telegram) | Subir por el navegador puede fallar si YouTube cambia su web |
| B. Programa Python independiente + API de Claude | No depende de una sesión de Claude Code | Cuesta dinero por historia; tiene el mismo problema con la subida por API |
| **C. A con revisión previa** | Menos riesgo mientras se ajusta | Victor tiene que mirar el aviso |

**Elegido: A con el modo de revisión de C.** Victor dijo "La C sí, como tú veas". La revisión se hace subiendo el vídeo programado, así que si Victor no tiene tiempo, se publica igual.

## Cómo funciona

```
22:30  Tarea programada de Claude ("canal-reddit-diario")
        1. Lee historial.json (temas, títulos y gameplays ya usados)
        2. Escribe historia.json: título, guion con secciones, descripción, tags,
           texto de miniatura, etiqueta "+N ACTUALIZACIONES"
        3. Lanza el programa local:  python generar.py <carpeta del día>
              a) voz: XTTS v2 en GPU, frase a frase → voz.wav + tiempos
              b) subtítulos .srt a partir de los tiempos
              c) gameplay: elige un clip de la biblioteca no usado hace poco,
                 recorta un tramo aleatorio tan largo como la voz, quita su audio
              d) miniatura 1280x720 (Pillow) con el estilo del canal
              e) ffmpeg: gameplay + voz (+ música de fondo opcional) → video.mp4
              f) comprobaciones (ver más abajo)
        4. subir.py: Playwright con perfil de Chrome persistente de promo4yt →
           YouTube Studio → sube el vídeo, la miniatura, título, descripción, tags,
           subtítulos y "no es para niños", y lo programa para mañana a las 18:00
        5. Telegram a Victor: miniatura + título + enlace de Studio (o el error)
```

### Decisiones tomadas en la conversación

- Un vídeo al día, de unos 20 minutos. Claude hace todo: título, guion, voz, gameplay, montaje, miniatura, metadatos, subida y publicación.
- La voz se genera en el PC de Victor por la noche. Si es lenta, no importa.
- El fondo es gameplay de Minecraft (let's play o parkour) **sin comentarios**, descargado de YouTube en fragmentos. Victor acepta el riesgo de copyright.
- Opción C: revisión previa al principio.

### Decisiones de Claude (Victor puede corregirlas)

- **Historias originales** escritas por Claude, con la estructura de Reddit (OP, "Actualización N"). No se traducen posts reales, para no copiar textos ajenos. En la descripción se añade una línea discreta: *"Historia narrada inspirada en el formato de Reddit"*.
- **Voz: XTTS v2** (`coqui-tts`, el fork de idiap) con PyTorch 2.6 + CUDA 12.4. Esa versión todavía funciona con la GTX 970 (Maxwell, sm_52); a partir de CUDA 12.8 ya no.
  - Se usa una voz fija, siempre la misma para que el canal tenga identidad: una de las voces de serie de XTTS. Opcionalmente, Victor puede grabar 20 segundos de su voz.
  - **No se clona la voz de nadie más.**
  - Si XTTS falla en la GPU, se intenta en la CPU. Si también falla, se usa Piper (`es_ES`).
- **Biblioteca de gameplay** en `gameplay\`. Se descargan con yt-dlp unos 15 a 20 vídeos largos (de 1 h o más, en 1080p), buscando "minecraft parkour sin comentarios", "minecraft longplay no commentary" y similares, de varios canales distintos. Un clip no se repite en 7 días, y el tramo usado de cada uno se elige al azar.
- **Duración:** el guion apunta a unas 3.000 palabras, que son unos 20 minutos a unas 150 palabras por minuto. Se aceptan vídeos de 17 a 26 minutos. Superar los 8 minutos permite poner anuncios a mitad de vídeo.
- **Hora de publicación: las 18:00.** Se puede ajustar luego con las estadísticas.
- **Subtítulos .srt** sacados de los tiempos de la voz. Es barato y ayuda al SEO.
- **Música de fondo:** ninguna en la v1. Solo voz.
- **Comprobaciones antes de subir:**
  - la duración está dentro del rango;
  - el audio no tiene silencios de más de 3 s;
  - el vídeo no tiene fotogramas negros;
  - el título tiene 100 caracteres o menos;
  - la miniatura pesa menos de 2 MB.

  Si alguna falla, no se sube y se avisa por Telegram.
- **Si una noche falla**, ese día no se publica nada y no se recupera después: al día siguiente se sigue normal. La biblioteca de gameplay ocupa unos 40 a 60 GB, en D:.
- **Carpeta:** `PROYECTOS REALIZADOS\CanalReddit\`, con:
  - `generar.py`, `subir.py`, `config.json` (sin secretos), `historial.json`;
  - las carpetas `gameplay\`, `voz\` (la muestra de voz) y `salida\AAAA-MM-DD\`;
  - `plantilla_miniatura\`, con el logo del canal, fuentes y la tarjeta.

  Los vídeos de `salida\` se borran a los 14 días; historia.json, la miniatura y el registro se conservan.
- **Telegram:** se usa el bot que ya existe en `AGENTES\BotTelegram` solo para enviar mensajes.

## Requisitos previos (los hace Victor, una vez)

1. **Ver en YouTube Studio de LoMejorDeReddit si el canal sigue en el Programa de Partners** (Monetización). Si se perdió, primero hay que volver a cumplir los requisitos (4.000 horas o 10M de visualizaciones de Shorts). Esto cambia cuándo se empieza a cobrar, no el sistema.
2. **Iniciar sesión una vez** con la cuenta promo4yt en la ventana de Chrome que abre `subir.py` la primera vez. Claude no escribe contraseñas.
3. **Elegir la voz** entre 3 o 4 muestras de 30 segundos que Claude genera al empezar.

## Riesgos

- **Subida por la web de Studio.** Si YouTube cambia la interfaz, `subir.py` falla y llega un aviso por Telegram. En paralelo, se pide la auditoría de la API de YouTube para el proyecto `youtubeingresos`. Si la aprueban, se cambia a la subida por API, que es más estable.
- **Sesión de Google caducada.** Telegram avisa y Victor vuelve a iniciar sesión.
- **Política de contenido repetitivo o "inauténtico".** Se reduce variando las historias y con la revisión de Victor. No se puede eliminar del todo.
- **Content ID del gameplay.** Se reduce con varias fuentes y tramos aleatorios. Si un clip recibe reclamaciones, se marca en `historial.json` como vetado.
- **La tarea programada de Claude solo funciona si el PC está encendido** y la app de Claude abierta, o lo que exija el sistema de tareas programadas. Hay que comprobarlo en la primera semana.

## Lo que queda en manos de quien lo construya

- La estructura interna de los scripts y el formato exacto de historia.json.
- La disposición fina de la miniatura, que se ajusta comparándola con las antiguas del canal.
- La forma de recortar y escalar el gameplay. El vídeo se exporta en 1080p, H.264, a 30 fps.
- Los selectores concretos de Studio en Playwright.
- Cómo se divide el texto en frases para XTTS, que admite unos 250 caracteres por fragmento en español.

## Primer hito (para comprobar que funciona antes de automatizar)

Un primer vídeo completo generado a mano de principio a fin. Victor lo ve, y se sube como **privado** para comprobar la subida. Solo después se programa la tarea diaria.
