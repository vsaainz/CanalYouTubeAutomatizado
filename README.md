# CanalReddit: vídeo diario para LoMejorDeReddit

![Portada del panel: el vídeo que se está haciendo, con una barra de color por fase, y la cuenta atrás hasta el siguiente](docs/img/inicio.png)

| Calendario | Cola |
|---|---|
| ![Calendario del mes con las miniaturas](docs/img/calendario.png) | ![Vídeos en cola y huecos sin historia](docs/img/cola.png) |

| Un vídeo por dentro | Estadísticas |
|---|---|
| ![Ficha de un vídeo publicado](docs/img/dia.png) | ![Horas de ordenador de cada vídeo](docs/img/estadisticas.png) |

<p>
  <img src="docs/img/movil.png" width="260" alt="Portada en el móvil">
  <img src="docs/img/movil_calendario.png" width="260" alt="Calendario en el móvil">
</p>

*Las historias, miniaturas y cifras de las capturas son inventadas. Para ver el panel así, ejecuta `python crear_demo.py` y pon la carpeta `demo` en `CarpetaCanal` (`PanelCanalReddit\appsettings.json`).*


Genera y publica cada día un vídeo de unos 20 minutos para el canal
[LoMejorDeReddit](https://www.youtube.com/@LoMejorDeRedditES) (cuenta de marca de promo4yt). Cada vídeo es una
historia original con formato Reddit, narrada con voz sintética sobre un gameplay de Minecraft.

Diseño y plan: `docs\2026-12-07-canal-reddit-diseno.md`, `docs\2026-12-07-canal-reddit-plan.md`.
Registro de avance y decisiones: `docs\progreso.md`.

## Cómo funciona cada día (tarea programada `canal-reddit-diario`, 8:00)

1. Claude escribe `salida\<mañana>\historia.json` siguiendo `tarea_programada.md`.
2. `generar.py salida\<mañana>` crea los siguientes archivos:
   - `voz.wav`, `subtitulos.srt`;
   - `miniatura.jpg`, `video.mp4`;
   - `metadatos.json`, `registro.log`.
3. `subir.py salida\<mañana>` sube el vídeo a Studio y lo programa para el día siguiente a las 18:00.
4. Telegram avisa a Victor con la miniatura, el título y el enlace. Si algo falla, avisa con el error.

## Shorts (tarea de Windows `CanalReddit shorts`, 22:30)

`shorts.py` crea en Studio un Short de cada vídeo ya publicado, desde «Clips y Shorts → Crear clip o Short → Nuevo Short»: el Short lo recorta y procesa YouTube.
- Modo en `config.json → shorts.modo` (se cambia en el panel, sección Shorts): `sugerido` (primer recorte que propone YouTube, con su título) o `principio` (hasta el final de la frase antes de 58 s).
- Quita los subtítulos automáticos de YouTube (los vídeos ya llevan los suyos), salvo `shorts.subtitulos_youtube: true`.
- Como mucho `shorts.max_por_ejecucion` por noche, del más antiguo al más nuevo. Si el vídeo ya tenía un Short en Studio, se salta.
- Estado en `salida/shorts.json`; registro en `salida/procesos/shorts.log`; capturas de error en `salida/procesos/shorts/`. Avisa por Telegram.
- `python shorts.py <dia>` hace uno ya; `python shorts.py --terminar <dia> <id_short>` publica un Short que quedó como borrador.
- Comparte el candado de subida con `subir.py`: si la cola está subiendo, espera.

## Comandos

```powershell
.venv\Scripts\python.exe generar.py salida\2026-12-08
.venv\Scripts\python.exe subir.py --iniciar-sesion           # una vez: iniciar sesión con promo4yt en Brave
.venv\Scripts\python.exe subir.py salida\2026-12-08 --privado # subida de prueba
.venv\Scripts\python.exe muestras_voz.py                       # muestras de voz en voz\
.venv\Scripts\python.exe descargar_gameplay.py <url> ...       # añadir gameplay a la biblioteca
.venv\Scripts\pytest.exe                                       # tests rápidos
.venv\Scripts\pytest.exe -m "lento or not lento"               # todos (voz, ffmpeg)
```

## Piezas

- **Voz.** Chatterbox multilingüe (licencia MIT) en CPU. Clona una voz de referencia generada con
  Kokoro, o `voz\victor.wav` si existe. Si falla, se usa Kokoro (Apache 2.0).
  - XTTS v2 no se usa porque su licencia no permite uso comercial.
  - En la GPU (GTX 970, 4 GB) Chatterbox no cabe: tarda 27 veces lo que dura el audio. En la CPU tarda unas 5,6 veces, así que un vídeo de 20 minutos tarda unas 2 horas.
  - La voz elegida se cambia en `config.json`, dentro de `voz`.
- **Ritmo.** Unas 164 palabras por minuto, así que un guion de 5.500 a 6.200 palabras da entre 34 y 38 minutos (desde el 8/12; antes eran 3.300-3.700, unos 20 min).
- **Gameplay.** En `gameplay\*.mp4` (solo vídeo, 1080p), con el origen de cada uno en `gameplay\fuentes.json`. Son canales "No Copyright".
  - Un clip no se repite en 7 días.
  - Si un clip recibe una reclamación de Content ID, se veta añadiéndolo a `vetados` en `historial.json`.
- **Miniatura.** Tarjeta de post sobre un fotograma difuminado del gameplay, con las fuentes Anton y
  Montserrat (licencia OFL) de `plantilla_miniatura\`.
- **Subida.** Playwright con Brave y el perfil persistente `perfil_chrome\`.
  - Ese perfil guarda la sesión de Google: no copiarlo ni compartirlo.
  - Si la sesión caduca, llega un aviso: hay que volver a ejecutar `--iniciar-sesion`.
  - Los subtítulos y el idioma no se suben todavía. El idioma por defecto se pone una vez en
    Studio, en Configuración > Valores predeterminados de subida.
- **Limpieza.** Los `.mp4` y `.wav` de `salida\` se borran a los 14 días.

## Panel (PanelCanalReddit, http://localhost:5130)

Blazor Server + MudBlazor en `PanelCanalReddit\`. Se abre desde MisApps (entrada `canalreddit`) o con
`dotnet run --launch-profile PanelCanalReddit` dentro de esa carpeta.

Varios vídeos el mismo día: crea `salida\AAAA-MM-DD_2` (y `_3`...) con su `historia.json` y lanza
`noche.py salida\AAAA-MM-DD_2`. Se publican a las horas de `horas_publicacion` en `config.json`
(vídeo 1 a las 18:00, vídeo 2 a las 21:00...). El calendario los muestra todos con hora y duración.

- **En directo:** el vídeo en marcha, con la fase, el % y el tiempo restante (lee `salida\<día>\estado.json`), el registro y el resumen del mes.
- **Calendario:** el mes con miniaturas y estados (publicado, programado, en proceso, error) y visitas.
- **Día (`/dia/AAAA-MM-DD`):** vídeo, miniatura, metadatos y botones Generar y subir / Solo generar / Subir programado / Subir en privado.
- **Gameplay y descargas:** pega URLs de YouTube, que van a `gameplay\cola.txt` y las descarga `descargar_gameplay.py --cola` (progreso en `gameplay\descargas.json`). Biblioteca con interruptor de veto.
- **Historias:** buscador de títulos ya hechos.
- **Ajustes:** voz, hora y duración (`config.json`), muestras de voz, iniciar sesión en Google y actualizar visitas (cada 3 h con yt-dlp, en `salida\visitas.json`).

Los procesos que lanza el panel van desacoplados (cmd con `>>`) y escriben en `salida\procesos\AAAAMMDD_HHMMSS_<clave>.log`, así que siguen aunque se cierre el panel.

## Producción continua

- `cola.py`: proceso que genera y sube, uno tras otro, los vídeos con historia y sin `url.txt`, por orden de publicación. Solo corre una a la vez (`salida\procesos\cola.pid`), registro en `salida\procesos\cola.log`.
- `huecos.py [N]`: qué historias faltan hasta `producir_hasta` (`videos_por_dia` por día) con su voz y narrador.
- La tarea programada `canal-reddit-diario` (cada día a las 8:00) escribe como máximo 2 historias y relanza la cola si hace falta.
