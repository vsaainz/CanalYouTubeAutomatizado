# Canal LoMejorDeReddit: vídeo diario automático. Plan de implementación

> **Para agentes:** SUB-SKILL OBLIGATORIA: superpowers:subagent-driven-development (recomendada) o superpowers:executing-plans. Los pasos usan casillas (`- [ ]`).

**Objetivo:** cada noche se genera un vídeo de unos 20 minutos para LoMejorDeReddit, con historia, voz, gameplay, miniatura y metadatos. Se sube a YouTube Studio programado para las 18:00 del día siguiente y se avisa a Victor por Telegram.

**Arquitectura:**
- Un paquete Python (`canalreddit`) con módulos pequeños y puros: validación, división del texto, subtítulos, capítulos, elección de clip, comando de ffmpeg y comprobaciones.
- Tres envoltorios con efectos secundarios: voz XTTS, Playwright para Studio y Telegram.
- Dos scripts de entrada: `generar.py <carpeta_dia>` y `subir.py <carpeta_dia>`.
- Cada noche, una tarea programada de Claude escribe `historia.json` y lanza los dos scripts.

**Tecnología:**
- Python 3.12 (venv propio), pytest.
- `coqui-tts` (fork de idiap, XTTS v2), con torch 2.6 + CUDA 12.4 (cu124).
- Piper como reserva para la voz.
- Pillow, yt-dlp, ffmpeg/ffprobe (ya instalados), Playwright (Chromium).
- Telegram Bot API por HTTP con `requests`.

**Spec:** `PROYECTOS REALIZADOS\CanalReddit\docs\2026-12-07-canal-reddit-diseno.md`

## Restricciones globales

- **Raíz del proyecto:** `D:\REPOSITORIO CLAUDE\PROYECTOS REALIZADOS\CanalReddit\`. Todas las rutas del plan son relativas a ella.
- **Nombres en español** con los prefijos de Victor: `strTexto`, `iNumero`, `dSegundos`, `lstFrases`, `dicConfig`, `bActivo`. Funciones con verbo en español. Es el mismo estilo que `AGENTES\BotTelegram\bot.py`.
- **No hay git en el repositorio**, así que no hay pasos de commit. Al terminar cada tarea se ejecuta la batería de tests.
- **Ningún secreto en el proyecto:**
  - el token de Telegram se lee de `AGENTES\BotTelegram\config.json` (`token`, `chats_permitidos[0]`);
  - la sesión de Google vive en `perfil_chrome\`, que está fuera de cualquier copia y que Victor inicia a mano.
- **Duración:**
  - el guion debe tener entre 2.600 y 3.900 palabras (unas 3.000, a 150 palabras por minuto);
  - el vídeo final debe durar entre 17 y 26 minutos.
- **Título:** 100 caracteres o menos. Suma de los tags: 500 caracteres o menos. Miniatura: 1280×720, PNG o JPG, menos de 2 MB.
- **Vídeo:** 1920×1080, H.264, 30 fps, audio AAC a 192k. Solo la voz; el audio del gameplay se quita.
- **Voz:**
  - un clip de gameplay no se repite en 7 días;
  - un clip vetado no se usa nunca;
  - cada fragmento para XTTS tiene 250 caracteres o menos;
  - nunca se clona la voz de un tercero: solo se usan voces de serie de XTTS o `voz\victor.wav`.
- **Publicación:** programada para el día siguiente a las 18:00 (Europe/Madrid), marcada "No es contenido para niños".
- **Descripción:** termina con la línea literal `Historia narrada inspirada en el formato de Reddit.`
- **Errores:** si una noche falla algo, no se sube nada y se manda un Telegram con el error. No se recupera el día perdido.
- **Limpieza:** se borran los `.mp4` y `.wav` de `salida\` con más de 14 días. `historia.json`, la miniatura y `registro.log` se conservan.

## Puntos a vigilar en la revisión

1. **El guion supera los 250 caracteres en una sola frase** (diálogos largos sin punto). Se espera que se parta por comas o espacios, nunca a mitad de palabra. → test en la Tarea 3.
2. **La voz sale más corta o más larga que el rango** (XTTS habla más rápido o más lento de lo previsto). Se espera que `generar.py` no suba nada y avise con la duración real. → test en la Tarea 7.
3. **Todos los clips están usados en los últimos 7 días o vetados.** Se espera que se elija el que se usó hace más tiempo y que el registro lo avise, sin romper la noche. → test en la Tarea 2.
4. **El clip es más corto que la voz.** Se espera que se descarte ese clip y se pruebe otro. Nunca se hace un bucle ni se deja un vídeo negro. → test en la Tarea 5.
5. **Las tildes, eñes y comillas españolas** en la miniatura, el título y el SRT. Se espera que se vean bien, en UTF-8 y con una fuente que tenga esos caracteres. → tests en las Tareas 3 y 6.

---

## Estructura de archivos

```
CanalReddit\
  requirements.txt  config.json  historial.json  README.md
  generar.py  subir.py  muestras_voz.py  descargar_gameplay.py
  tarea_programada.md            # prompt de la tarea nocturna
  canalreddit\
    __init__.py
    config.py        # cargar_config() -> dict
    historia.py      # Historia, Seccion, cargar_historia(), validar_historia()
    historial.py     # Historial: elegir_clip(), registrar_uso(), vetar_clip()
    texto.py         # dividir_frases()
    subtitulos.py    # Tramo, tramos_a_srt()
    capitulos.py     # crear_capitulos(), componer_descripcion()
    voz.py           # sintetizar() con XTTS -> CPU -> Piper
    gameplay.py      # duracion_media(), elegir_inicio()
    miniatura.py     # generar_miniatura()
    montaje.py       # comando_montaje(), montar()
    comprobaciones.py# comprobar_todo() -> list[str]
    aviso.py         # enviar_telegram()
  plantilla_miniatura\  # logo.png (del canal), fuente .ttf
  gameplay\  voz\  salida\AAAA-MM-DD\  perfil_chrome\
  tests\
```

---

### Tarea 1: Entorno, configuración y `historia.json`

**Archivos:**
- Crear: `requirements.txt`, `config.json`, `canalreddit\__init__.py`, `canalreddit\config.py`, `canalreddit\historia.py`
- Test: `tests\test_historia.py`, `tests\ejemplos\historia_ok.json`

**Interfaces que produce:**
- `cargar_config() -> dict`. Lee `config.json`. Las claves:
  - `"voz_xtts"` (nombre de la voz de serie o ruta a un wav);
  - `"hora_publicacion": "18:00"`, `"zona": "Europe/Madrid"`;
  - `"min_minutos": 17`, `"max_minutos": 26`;
  - `"dias_sin_repetir_clip": 7`;
  - `"ruta_config_telegram"`.
- `@dataclass Seccion(strNombre: str, strTexto: str)`.
- `@dataclass Historia`, con los campos:
  - `strTitulo`, `strResumen`;
  - `lstTags: list[str]`, `lstSecciones: list[Seccion]`;
  - `strTextoMiniatura`, `lstPalabrasRojas: list[str]`;
  - `strEtiqueta` (por ejemplo `"+3 ACTUALIZACIONES"` o `""`).
- Formato JSON de `historia.json`. Las claves son los nombres anteriores sin prefijo:

  ```
  titulo, resumen, tags[], secciones[{nombre, texto}],
  texto_miniatura, palabras_rojas[], etiqueta
  ```

- `cargar_historia(strRuta: str) -> Historia`
- `validar_historia(h: Historia) -> list[str]` (lista vacía si todo está bien)

- [ ] **Paso 1: crear el venv e instalar.**
  - `requirements.txt` debe contener: `torch==2.6.0`, `torchaudio==2.6.0` (con el índice `https://download.pytorch.org/whl/cu124`), `coqui-tts`, `piper-tts`, `pillow`, `yt-dlp`, `playwright`, `requests`, `pytest`.
  - Ejecutar: `py -3.12 -m venv .venv; .venv\Scripts\pip install -r requirements.txt; .venv\Scripts\playwright install chromium`
  - Comprobar: `.venv\Scripts\python -c "import torch;print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"` debe imprimir `True NVIDIA GeForce GTX 970`. Si da `False` o el aviso "sm_52 not compatible", probar con torch 2.5.1 cu121 antes de seguir.
- [ ] **Paso 2: escribir los tests que fallan.**
  - `test_historia_valida_sin_errores`: carga `historia_ok.json` (3.000 palabras, 3 secciones) y `validar_historia` devuelve `[]`.
  - `test_titulo_largo`: con un título de 101 caracteres, la lista contiene un error que menciona `"título"`.
  - `test_pocas_palabras`: con 2.000 palabras, el error menciona `"palabras"`. Con 4.000, también.
  - `test_tags_largos`: si la suma de los tags supera 500 caracteres, da error.
  - `test_sin_secciones`: si `secciones` está vacío, da error.
  - `test_tildes`: `"Mi CUÑADA «nunca» pidió perdón"` se conserva idéntico tras cargar.
- [ ] **Paso 3:** comprobar que fallan: `.venv\Scripts\pytest tests\test_historia.py -v`.
- [ ] **Paso 4: implementar `config.py` y `historia.py`.** Las palabras se cuentan con `len(strTexto.split())` sumando todas las secciones. Se lee con `encoding="utf-8"`.
- [ ] **Paso 5:** comprobar que pasan.

### Tarea 2: Historial y elección de clip

**Archivos:** crear `canalreddit\historial.py`, `historial.json` (vacío: `{"clips": {}, "titulos": [], "vetados": []}`). Test: `tests\test_historial.py`.

**Interfaces que produce:**
- `class Historial`, con:
  - el constructor `__init__(strRuta)`;
  - `elegir_clip(lstClips: list[str], fHoy: date) -> str`;
  - `registrar_uso(strClip: str, strTitulo: str, fHoy: date) -> None`, que guarda en disco;
  - `vetar_clip(strClip) -> None`;
  - `titulos_recientes(iCuantos=60) -> list[str]`.
- `"clips"` guarda la última fecha ISO de uso de cada clip (nombre de archivo).

- [ ] **Paso 1: escribir los tests que fallan.**
  - `test_no_repite_en_7_dias`: con los clips A (usado hace 3 días) y B (nunca usado), se elige B.
  - `test_ignora_vetados`: con A vetado y B usado hace 2 días, se elige B. Es el único posible, así que entra en el caso del test siguiente.
  - `test_todos_recientes_elige_el_mas_antiguo`: con A usado hace 2 días y B hace 5, se elige B.
  - `test_sin_clips_lanza_error`: si la lista está vacía o todos están vetados, salta `ValueError("No hay clips de gameplay disponibles")`.
  - `test_persistencia`: tras `registrar_uso`, se crea un `Historial` nuevo sobre el mismo archivo y conserva la fecha y el título.
- [ ] **Paso 2:** comprobar que fallan.
- [ ] **Paso 3: implementar.** Entre los no vetados, se escoge al azar entre los que no se han usado en 7 días. Si no hay ninguno, el de uso más antiguo.
- [ ] **Paso 4:** comprobar que pasan.

### Tarea 3: Texto, subtítulos y capítulos

**Archivos:** crear `canalreddit\texto.py`, `canalreddit\subtitulos.py`, `canalreddit\capitulos.py`. Test: `tests\test_texto.py`, `tests\test_subtitulos.py`, `tests\test_capitulos.py`.

**Interfaces que produce:**
- `dividir_frases(strTexto: str, iMax: int = 250) -> list[str]`
- `@dataclass Tramo(dInicio: float, dFin: float, strTexto: str, iSeccion: int)`
- `tramos_a_srt(lstTramos: list[Tramo]) -> str`
- `crear_capitulos(lstSecciones: list[Seccion], lstTramos: list[Tramo]) -> str`. Cada línea tiene la forma `M:SS Nombre` o `H:MM:SS Nombre`, y la primera es siempre `0:00`.
- `componer_descripcion(h: Historia, strCapitulos: str) -> str`. Devuelve el resumen, una línea en blanco, los capítulos, una línea en blanco y `Historia narrada inspirada en el formato de Reddit.`

- [ ] **Paso 1: escribir los tests que fallan.**
  - `test_divide_por_puntos`: `"Hola. Adiós."` da `["Hola.", "Adiós."]`.
  - `test_frase_larga_se_parte_por_comas`: una frase de 400 caracteres con comas da trozos de 250 caracteres o menos. Al unirlos con un espacio se obtiene el texto original sin espacios dobles.
  - `test_sin_comas_parte_por_espacio`: con 400 caracteres sin comas, ningún trozo termina a mitad de palabra.
  - `test_srt_formato`: dos tramos (0–1,5 s y 1,5–3,25 s) dan `1\n00:00:00,000 --> 00:00:01,500\n...` y `00:00:03,250`. Las tildes se conservan.
  - `test_capitulos`: con 3 secciones que empiezan en 0, 985,2 y 1.226 s, el resultado es `"0:00 Historia\n16:25 Actualización 1\n20:26 Actualización 2"`.
  - `test_descripcion_termina_con_aviso`.
- [ ] **Paso 2:** comprobar que fallan.
- [ ] **Paso 3: implementar.** `dividir_frases` corta por `[.!?…]` seguido de espacio. Cada frase de más de `iMax` caracteres se divide en el último `, ; :` antes de `iMax`, o si no hay, en el último espacio.
- [ ] **Paso 4:** comprobar que pasan.

### Tarea 4: Voz (XTTS en GPU, luego CPU, luego Piper) y muestras

**Archivos:** crear `canalreddit\voz.py`, `muestras_voz.py`. Test: `tests\test_voz.py` (marcado `@pytest.mark.lento`).

**Interfaces:**
- Usa: `dividir_frases`, `Tramo`, `Seccion`.
- Produce: `sintetizar(lstSecciones: list[Seccion], strVoz: str, strSalidaWav: str) -> list[Tramo]`. El wav es de 24 kHz mono. Entre frases van 0,25 s de silencio y entre secciones 1,0 s.
- Produce: `strMotorUsado` en el registro (`"xtts-cuda"`, `"xtts-cpu"` o `"piper"`).

- [ ] **Paso 1: escribir el test que falla.** `test_sintetiza_dos_secciones` usa 2 secciones de 2 frases cada una. Comprueba que:
  - el wav existe y su duración (con `wave`) coincide con `lstTramos[-1].dFin` ±0,1 s;
  - los tramos son crecientes;
  - el `iSeccion` del primer tramo de la segunda sección es 1.
- [ ] **Paso 2:** comprobar que falla.
- [ ] **Paso 3: implementar.**
  - Se usa `TTS("tts_models/multilingual/multi-dataset/xtts_v2")` con `language="es"` y `speaker=strVoz`, o `speaker_wav=strVoz` si es una ruta.
  - Se intenta con `cuda`. Si salta `RuntimeError`/OOM, se repite todo en `cpu`. Si falla de nuevo, Piper `es_ES-davefx-medium`.
  - Los tiempos de cada tramo salen de sumar las muestras generadas.
- [ ] **Paso 4:** comprobar que pasa con `.venv\Scripts\pytest -m lento tests\test_voz.py -v`. Anotar en `README.md` el factor de tiempo real que se ha medido en la GTX 970.
- [ ] **Paso 5: muestras de voz.** `muestras_voz.py` genera `voz\muestra_<voz>.wav` (unos 30 s del mismo párrafo) para 4 voces de serie de XTTS:
  - 2 femeninas: `Ana Florence`, `Claribel Dervla`;
  - 2 masculinas: `Damien Black`, `Viktor Menelaos`;
  - y `voz\victor.wav` si existe.

  Se ejecuta y se mandan a Victor para que elija. Su elección se guarda en `config.json` → `voz_xtts`.

### Tarea 5: Biblioteca de gameplay

**Archivos:** crear `descargar_gameplay.py`, `canalreddit\gameplay.py`. Test: `tests\test_gameplay.py`.

**Interfaces que produce:**
- `duracion_media(strRuta) -> float`, con ffprobe.
- `elegir_inicio(dDuracionClip: float, dDuracionVoz: float, rnd: random.Random) -> float`. Lanza `ValueError` si el clip es más corto que la voz más 10 s. Deja un margen de 5 s al principio y al final.
- `descargar_gameplay.py <url> [<url>...]`:
  - usa yt-dlp con `-f "bv*[height<=1080][ext=mp4]"`, solo vídeo;
  - guarda en `gameplay\<id>.mp4`;
  - añade `gameplay\fuentes.json` con la url, el canal y el título.

- [ ] **Paso 1: escribir los tests que fallan.**
  - `test_inicio_dentro_de_margenes`: con un clip de 3.600 s y una voz de 1.200 s, el inicio está en `[5, 2395]` en 100 semillas.
  - `test_clip_corto_lanza`: con un clip de 1.000 s y una voz de 1.200 s, salta `ValueError`.
- [ ] **Paso 2:** comprobar que fallan. **Paso 3:** implementar. **Paso 4:** comprobar que pasan.
- [ ] **Paso 5: llenar la biblioteca.**
  - Buscar en YouTube (con el navegador) entre 15 y 20 vídeos de 1 h o más: "minecraft parkour sin comentarios", "minecraft longplay no commentary", "minecraft survival sin comentarios 1 hora".
  - Que sean de al menos 6 canales distintos, sin música con copyright evidente ni voces.
  - Descargarlos y comprobar que en `gameplay\` hay 15 o más `.mp4` de 1080p. Anotar en el README el espacio que ocupan.

### Tarea 6: Miniatura

**Archivos:** crear `canalreddit\miniatura.py` y `plantilla_miniatura\`:
- `logo.png`, recortado del avatar del canal;
- `fondo_*.png`: 6 fotogramas de gameplay, sacados con ffmpeg de la biblioteca;
- una fuente `.ttf` pesada con tildes, por ejemplo Anton o Montserrat Black, de licencia OFL.

Test: `tests\test_miniatura.py`.

**Interfaces que produce:**
`generar_miniatura(strTexto: str, lstPalabrasRojas: list[str], strEtiqueta: str, strFondo: str, strSalida: str) -> None`. Genera un JPG de 1280×720 y menos de 2 MB. Su contenido:
- el fondo difuminado;
- una tarjeta blanca centrada con esquinas redondeadas;
- arriba, el logo con `LoMejorDeReddit` y `@LoMejorDeRedditES`;
- el texto en MAYÚSCULAS, negro, con las palabras de `lstPalabrasRojas` en rojo `#E01B1B`, ajustado automáticamente a 4–6 líneas;
- si `strEtiqueta` no está vacía, una cinta roja en la esquina superior derecha.

- [ ] **Paso 1: escribir los tests que fallan.**
  - `test_tamano_y_peso`: el resultado es de 1280×720 y pesa menos de 2.000.000 bytes.
  - `test_texto_largo_cabe`: con 140 caracteres no salta ninguna excepción, y el cuerpo de letra que devuelve el ajuste es de 48 px o más.
  - `test_tildes_y_enie`: `"MI CUÑADA ÉRASE"` se renderiza sin el glifo de carácter que falta (se comprueba que `font.getmask("Ñ")` no está vacío).
- [ ] **Paso 2:** comprobar que fallan. **Paso 3:** implementar. **Paso 4:** comprobar que pasan.
- [ ] **Paso 5: comprobación visual.** Generar 3 miniaturas de ejemplo en `salida\_pruebas\`, abrirlas y compararlas con las antiguas del canal. Ajustar hasta que el estilo encaje.

### Tarea 7: Montaje y comprobaciones

**Archivos:** crear `canalreddit\montaje.py`, `canalreddit\comprobaciones.py`. Test: `tests\test_montaje.py`, `tests\test_comprobaciones.py`.

**Interfaces que produce:**
- `comando_montaje(strClip, dInicio, strVoz, strSalida) -> list[str]`. Es la línea de ffmpeg:
  ```
  -ss dInicio -i clip -i voz -map 0:v -map 1:a
  -vf scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30
  -c:v h264_nvenc -preset p5 -cq 23 -c:a aac -b:a 192k -shortest
  ```
  Si NVENC falla, se repite con `libx264 -crf 21`.
- `montar(...)`: tiene la misma firma, ejecuta el comando y lanza `RuntimeError` con las últimas 20 líneas de stderr.
- `comprobar_todo(strVideo, strVoz, strMiniatura, h: Historia, dicConfig) -> list[str]`. Comprueba:
  - que la duración está entre `min_minutos` y `max_minutos`;
  - que no hay silencios de más de 3 s (`silencedetect=n=-45dB:d=3` sobre la voz);
  - que no hay negro de más de 2 s (`blackdetect=d=2`);
  - el título;
  - el peso de la miniatura;
  - que el vídeo tiene una pista de audio.

- [ ] **Paso 1: escribir los tests que fallan.**
  - `test_comando_contiene`: el comando contiene `-ss`, `-shortest`, `-map 1:a`, el crop a 1920:1080 y no contiene `-an`.
  - `test_detecta_duracion_corta` (lento): un vídeo sintético de 60 s (`ffmpeg -f lavfi testsrc` más `sine`) da un error que contiene `"duración"`.
  - `test_detecta_silencio` (lento): una voz con 5 s de silencio da un error que contiene `"silencio"`.
  - `test_detecta_negro` (lento): un tramo negro de 4 s da un error que contiene `"negro"`.
  - `test_todo_ok` (lento): un vídeo de 17,5 min, generado de forma sintética y rápida a 1 fps, devuelve `[]`.
- [ ] **Paso 2:** comprobar que fallan. **Paso 3:** implementar. **Paso 4:** comprobar que pasan con `pytest -m "lento or not lento"`.

### Tarea 8: `generar.py` y avisos

**Archivos:** crear `generar.py`, `canalreddit\aviso.py`. Test: `tests\test_generar.py`.

**Interfaces:**
- Usa todas las anteriores.
- Produce `generar.py <carpeta_dia>`:
  - lee `<carpeta_dia>\historia.json`;
  - escribe en esa carpeta `voz.wav`, `subtitulos.srt`, `miniatura.jpg`, `video.mp4`, `metadatos.json` y `registro.log`;
  - `metadatos.json` contiene `{titulo, descripcion, tags, fecha_publicacion: "AAAA-MM-DD 18:00", clip, motor_voz, duracion_s}`;
  - devuelve 0 si todo ha ido bien, o 1 si ha fallado, tras mandar el aviso.
- Produce `enviar_telegram(strTexto: str, strFoto: str | None = None) -> None`:
  - usa `sendMessage` o `sendPhoto` con el `token` y `chats_permitidos[0]` de `AGENTES\BotTelegram\config.json`;
  - no lanza errores: si falla, solo lo anota en el registro.

- [ ] **Paso 1: escribir los tests que fallan** (con `voz.sintetizar`, `montaje.montar` y `aviso.enviar_telegram` simulados con monkeypatch).
  - `test_historia_invalida_no_genera`: con un título de 120 caracteres, devuelve 1, no crea `video.mp4` y se llama al aviso con un texto que contiene `"título"`.
  - `test_flujo_ok_escribe_metadatos`: `metadatos.json` tiene `fecha_publicacion` igual a mañana a las 18:00, la descripción termina con el aviso, y `historial.json` registra el clip.
  - `test_comprobacion_falla_avisa`: si `comprobar_todo` devuelve `["duración 15,2 min fuera de 17–26"]`, devuelve 1 y se avisa con ese texto.
  - `test_limpia_salida_antigua`: un `.mp4` en `salida\2026-11-01\` se borra y el `historia.json` de esa carpeta se conserva.
- [ ] **Paso 2:** comprobar que fallan. **Paso 3:** implementar. **Paso 4:** comprobar que pasan.

### Tarea 9: `subir.py` (YouTube Studio con Playwright)

**Archivos:** crear `subir.py`. No tiene tests automáticos: se verifica a mano subiendo en privado.

**Interfaces:**
- Usa `metadatos.json` y los archivos de la Tarea 8.
- `subir.py <carpeta_dia> [--privado]`:
  - usa `launch_persistent_context("perfil_chrome", channel="chrome", headless=False)`;
  - se mueve por Studio del canal LoMejorDeReddit;
  - devuelve 0 e imprime la URL del vídeo, o devuelve 1, guarda `error_subida.png` y manda un aviso.
- La primera vez (`subir.py --iniciar-sesion`) solo abre `studio.youtube.com` y espera a que Victor inicie sesión con promo4yt.

- [ ] **Paso 1: `--iniciar-sesion`.** Victor inicia sesión y elige el canal LoMejorDeReddit. Comprobar que al reabrir con el mismo perfil Studio muestra ese canal sin pedir credenciales.
- [ ] **Paso 2: implementar la subida.**
  1. Subir el vídeo con `set_input_files` en el input de tipo file.
  2. Título y descripción.
  3. Miniatura.
  4. "No, no es contenido creado para niños".
  5. "Mostrar más": tags (unidos con coma), idioma "Español", subtítulos (subir el `.srt`).
  6. Esperar a que el procesamiento llegue a "Comprobaciones completadas" o a que la subida esté al 100 %.
  7. En Visibilidad, "Programar" con la fecha y hora de `metadatos.json`, o "Privado" si se pasa `--privado`.
  8. Guardar y leer el enlace del vídeo.

  Cada selector se busca por texto o aria-label, no por clases. Cada paso tiene una espera de 60 s como máximo y un mensaje de error que dice en qué paso falló.
- [ ] **Paso 3: comprobar.** Ejecutar `subir.py salida\_pruebas --privado` con un vídeo de prueba de 1 minuto. En Studio deben aparecer el título, la miniatura, los tags, los subtítulos y "Privado". Después borrar ese vídeo de prueba **con el permiso de Victor**.

### Tarea 10: Primer vídeo completo a mano (el hito)

- [ ] **Paso 1: escribir la historia.** Claude escribe `salida\<mañana>\historia.json` siguiendo la guía de `tarea_programada.md` (Tarea 11, que se redacta aquí primero):
  - historia original, en primera persona;
  - conflicto familiar o laboral;
  - de 2 a 4 actualizaciones;
  - título al estilo de la competencia.
- [ ] **Paso 2: generar.** Ejecutar `generar.py salida\<mañana>`. Debe devolver 0. Anotar el tiempo que tarda en total.
- [ ] **Paso 3: revisión de Victor.** Mandarle el vídeo y la miniatura. Ajustar la voz, la miniatura o el guion según lo que diga.
- [ ] **Paso 4: subir en privado.** Ejecutar `subir.py salida\<mañana> --privado` y comprobarlo en Studio. Victor decide si lo programa.

### Tarea 11: Tarea programada diaria

**Archivos:** crear `tarea_programada.md` y la tarea `canal-reddit-diario` (con la herramienta de tareas programadas, todos los días a las 22:30).

- [ ] **Paso 1: redactar el prompt de `tarea_programada.md`.** Le dice a Claude que:
  1. Lea `historial.json` → `titulos_recientes(60)` para no repetir tema ni protagonista.
  2. Escriba `salida\<mañana>\historia.json` con la guía de estilo:
     - unas 3.000 palabras;
     - primera persona, español neutro;
     - secciones "Historia" y "Actualización N";
     - un giro en cada actualización;
     - título con 3 a 5 palabras en MAYÚSCULAS y la estructura "…, pero…", de 100 caracteres o menos;
     - un resumen en tercera persona con "OP";
     - de 10 a 15 tags;
     - el texto de la miniatura;
     - las palabras en rojo;
     - nada copiado de posts reales;
     - nada sexual explícito ni violencia gráfica (para que sea apto para anuncios).
  3. Ejecute `.venv\Scripts\python generar.py <carpeta>`. Si devuelve 0, ejecute `subir.py <carpeta>`.
  4. Mande el Telegram final: miniatura, título, URL y "se publica mañana a las 18:00, pásalo a privado si no te gusta".
- [ ] **Paso 2: crear la tarea programada** y lanzarla a mano una vez con `run_scheduled_task`. Al día siguiente, comprobar en Studio que el vídeo está programado.
- [ ] **Paso 3: actualizar la memoria y el README.** Crear `proyecto-canal-reddit.md` en la memoria, con las rutas, el hito, el modo revisión y la fecha en que acaba (21/12/2026). Añadir la tarea en el README.

---

## Pendiente para Victor (no lo hace el código)

- Comprobar en Studio el estado de la monetización (Programa de Partners) de LoMejorDeReddit.
- Iniciar sesión una vez en `subir.py --iniciar-sesion`.
- Elegir la voz entre las muestras.
- Más adelante: pedir la auditoría de la API de YouTube para `youtubeingresos`.
