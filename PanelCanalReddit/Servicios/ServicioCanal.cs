using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace PanelCanalReddit.Servicios;

/// <summary>Estado de un día leído de salida\AAAA-MM-DD\estado.json.</summary>
public class EstadoDia
{
    public string Fase { get; set; } = "";
    public double Porcentaje { get; set; }
    public string Detalle { get; set; } = "";
    public List<string> FasesHechas { get; set; } = new();
    public DateTime? Inicio { get; set; }
    public DateTime? InicioFase { get; set; }
    public DateTime? Actualizado { get; set; }
    public string? Error { get; set; }
    public string? FaseFallida { get; set; }
    public int iPid { get; set; }
}

/// <summary>Todo lo que se sabe de un día de publicación.</summary>
public class DiaCanal
{
    public DateOnly Fecha { get; set; }
    /// <summary>Nombre de la carpeta: «2026-12-16» (vídeo 1 del día) o «2026-12-16_2» (vídeo 2...).</summary>
    public string strId { get; set; } = "";
    public int iOrden { get; set; } = 1;
    public bool bDuracionEstimada { get; set; }
    public string strCarpeta { get; set; } = "";
    public EstadoDia? Estado { get; set; }
    public string Titulo { get; set; } = "";
    public string Descripcion { get; set; } = "";
    public List<string> Tags { get; set; } = new();
    public string Url { get; set; } = "";
    public string FechaPublicacion { get; set; } = "";
    public string Clip { get; set; } = "";
    public string MotorVoz { get; set; } = "";
    public double DuracionS { get; set; }
    public bool bTieneHistoria { get; set; }
    public bool bTieneVideo { get; set; }
    public bool bTieneVoz { get; set; }
    public bool bTieneMiniatura { get; set; }
    public bool bTieneCapturaError { get; set; }

    /// <summary>Texto corto del estado para el calendario.</summary>
    public string FuncionTextoEstado()
    {
        if (Estado == null) return bTieneHistoria ? "Historia lista" : "Sin vídeo";
        return Estado.Fase switch
        {
            "programado" => FuncionYaPublicado() ? "Publicado" : "Programado",
            "error" => "Error",
            _ => "En proceso"
        };
    }

    /// <summary>«16:18» si el vídeo ya está montado; «~19 min» si solo hay historia (a ~164 palabras/min).</summary>
    public string FuncionTextoDuracion()
    {
        if (DuracionS <= 0) return "";
        if (bDuracionEstimada) return $"~{Math.Round(DuracionS / 60)} min";
        TimeSpan ts = TimeSpan.FromSeconds(DuracionS);
        return ts.TotalHours >= 1 ? ts.ToString(@"h\:mm\:ss") : ts.ToString(@"m\:ss");
    }

    /// <summary>Hora de publicación («18:00») sacada de FechaPublicacion.</summary>
    public string FuncionHora() => FechaPublicacion.Length >= 16 ? FechaPublicacion[11..16] : "";

    /// <summary>Un vídeo programado se considera publicado cuando ya pasó su fecha y hora.</summary>
    public bool FuncionYaPublicado()
    {
        return DateTime.TryParseExact(FechaPublicacion, "yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture,
                   DateTimeStyles.None, out DateTime dtPublicacion)
               && dtPublicacion <= DateTime.Now
               && Estado?.Fase == "programado";
    }
}

/// <summary>Un clip de la biblioteca de gameplay.</summary>
public class ClipGameplay
{
    public string Archivo { get; set; } = "";
    public string Canal { get; set; } = "";
    public string Titulo { get; set; } = "";
    public string Url { get; set; } = "";
    public double dTamanoGB { get; set; }
    public double dDuracionMin { get; set; }
    public DateOnly? UltimoUso { get; set; }
    public bool bVetado { get; set; }
}

/// <summary>Una descarga de gameplay (gameplay\descargas.json).</summary>
public class DescargaGameplay
{
    public string Url { get; set; } = "";
    public string Estado { get; set; } = "";
    public double Porcentaje { get; set; }
    public string Titulo { get; set; } = "";
    public string Canal { get; set; } = "";
    public int DuracionS { get; set; }
    public string Archivo { get; set; } = "";
    public string Error { get; set; } = "";
    public string Anadido { get; set; } = "";
}

/// <summary>Aviso para la cabecera del panel.</summary>
public record AvisoPanel(string strNivel, string strTexto);

/// <summary>Lee y escribe los archivos de la carpeta CanalReddit. No guarda nada en memoria: siempre lee del disco.</summary>
public class ServicioCanal
{
    public static readonly string[] FASES = { "historia", "voz", "gameplay", "miniatura", "montaje", "comprobaciones", "subida", "programado" };
    public static readonly Dictionary<string, string> NOMBRES_FASES = new()
    {
        ["historia"] = "Historia", ["voz"] = "Voz", ["gameplay"] = "Gameplay", ["miniatura"] = "Miniatura",
        ["montaje"] = "Montaje", ["comprobaciones"] = "Comprobaciones", ["subida"] = "Subida", ["programado"] = "Programado"
    };

    public string strCarpeta { get; }
    public string strCarpetaSalida => Path.Combine(strCarpeta, "salida");
    public string strCarpetaGameplay => Path.Combine(strCarpeta, "gameplay");

    // Duraciones de clips ya medidas con ffprobe (no cambian, así que se guardan).
    private readonly Dictionary<string, double> dicDuraciones = new();

    public ServicioCanal(IConfiguration configuracion)
    {
        strCarpeta = configuracion["CarpetaCanal"] ?? throw new InvalidOperationException("Falta CarpetaCanal en appsettings.json");
    }

    // ---------- utilidades JSON ----------

    private static JsonNode? FuncionLeerJson(string strRuta)
    {
        if (!File.Exists(strRuta)) return null;
        try
        {
            // FileShare.ReadWrite: los scripts de Python pueden estar escribiendo a la vez.
            using FileStream flujo = new(strRuta, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            return JsonNode.Parse(flujo);
        }
        catch (Exception)
        {
            return null; // archivo a medio escribir: se leerá en el siguiente refresco
        }
    }

    private static void FuncionGuardarJson(string strRuta, JsonNode nodo)
    {
        string strTemporal = strRuta + ".tmp";
        File.WriteAllText(strTemporal, nodo.ToJsonString(new JsonSerializerOptions
        {
            WriteIndented = true,
            Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
        }));
        File.Move(strTemporal, strRuta, true);
    }

    private static DateTime? FuncionFecha(JsonNode? nodo)
    {
        string? strValor = nodo?.GetValue<string>();
        return DateTime.TryParse(strValor, CultureInfo.InvariantCulture, DateTimeStyles.None, out DateTime dtFecha) ? dtFecha : null;
    }

    // ---------- días ----------

    public EstadoDia? FuncionLeerEstado(string strCarpetaDia)
    {
        JsonNode? nodo = FuncionLeerJson(Path.Combine(strCarpetaDia, "estado.json"));
        if (nodo == null) return null;
        return new EstadoDia
        {
            Fase = nodo["fase"]?.GetValue<string>() ?? "",
            Porcentaje = nodo["porcentaje"]?.GetValue<double>() ?? 0,
            Detalle = nodo["detalle"]?.GetValue<string>() ?? "",
            FasesHechas = nodo["fases_hechas"]?.AsArray().Select(n => n!.GetValue<string>()).ToList() ?? new(),
            Inicio = FuncionFecha(nodo["inicio"]),
            InicioFase = FuncionFecha(nodo["inicio_fase"]),
            Actualizado = FuncionFecha(nodo["actualizado"]),
            Error = nodo["error"]?.GetValue<string>(),
            FaseFallida = nodo["fase_fallida"]?.GetValue<string>(),
            iPid = nodo["pid"]?.GetValue<int>() ?? 0
        };
    }

    private static readonly Regex regexId = new(@"^(\d{4}-\d{2}-\d{2})(?:_(\d+))?$");

    /// <summary>Separa «2026-12-16_2» en fecha y número de vídeo del día. False si no es una carpeta de día.</summary>
    public static bool FuncionPartesId(string strId, out DateOnly dtFecha, out int iOrden)
    {
        dtFecha = default;
        iOrden = 1;
        Match coincidencia = regexId.Match(strId ?? "");
        if (!coincidencia.Success || !DateOnly.TryParseExact(coincidencia.Groups[1].Value, "yyyy-MM-dd", out dtFecha)) return false;
        if (coincidencia.Groups[2].Success) iOrden = int.Parse(coincidencia.Groups[2].Value);
        return true;
    }

    public DiaCanal? FuncionLeerDia(DateOnly dtFecha) => FuncionLeerDia(dtFecha.ToString("yyyy-MM-dd"));

    public DiaCanal? FuncionLeerDia(string strId)
    {
        if (!FuncionPartesId(strId, out DateOnly dtFecha, out int iOrden)) return null;
        string strCarpetaDia = Path.Combine(strCarpetaSalida, strId);
        if (!Directory.Exists(strCarpetaDia)) return null;

        DiaCanal dia = new()
        {
            Fecha = dtFecha,
            strId = strId,
            iOrden = iOrden,
            strCarpeta = strCarpetaDia,
            Estado = FuncionLeerEstado(strCarpetaDia),
            bTieneHistoria = File.Exists(Path.Combine(strCarpetaDia, "historia.json")),
            bTieneVideo = File.Exists(Path.Combine(strCarpetaDia, "video.mp4")),
            bTieneVoz = File.Exists(Path.Combine(strCarpetaDia, "voz.wav")),
            bTieneMiniatura = File.Exists(Path.Combine(strCarpetaDia, "miniatura.jpg")),
            bTieneCapturaError = File.Exists(Path.Combine(strCarpetaDia, "error_subida.png"))
        };

        // metadatos.json (tras generar) manda; si no hay, se usa historia.json.
        JsonNode? meta = FuncionLeerJson(Path.Combine(strCarpetaDia, "metadatos.json"));
        if (meta != null)
        {
            dia.Titulo = meta["titulo"]?.GetValue<string>() ?? "";
            dia.Descripcion = meta["descripcion"]?.GetValue<string>() ?? "";
            dia.Tags = meta["tags"]?.AsArray().Select(n => n!.GetValue<string>()).ToList() ?? new();
            dia.FechaPublicacion = meta["fecha_publicacion"]?.GetValue<string>() ?? "";
            dia.Clip = meta["clip"]?.GetValue<string>() ?? "";
            dia.MotorVoz = meta["motor_voz"]?.GetValue<string>() ?? "";
            dia.DuracionS = meta["duracion_s"]?.GetValue<double>() ?? 0;
        }
        else
        {
            JsonNode? historia = FuncionLeerJson(Path.Combine(strCarpetaDia, "historia.json"));
            dia.Titulo = historia?["titulo"]?.GetValue<string>() ?? "";
            dia.Descripcion = historia?["resumen"]?.GetValue<string>() ?? "";
            dia.Tags = historia?["tags"]?.AsArray().Select(n => n!.GetValue<string>()).ToList() ?? new();
            if (historia?["secciones"] is JsonArray lstSecciones)
            {
                int iPalabras = lstSecciones.Sum(s => (s?["texto"]?.GetValue<string>() ?? "")
                    .Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Length);
                dia.DuracionS = iPalabras / 164.0 * 60;
                dia.bDuracionEstimada = true;
            }
        }

        string strUrl = Path.Combine(strCarpetaDia, "url.txt");
        if (File.Exists(strUrl)) dia.Url = File.ReadAllText(strUrl).Trim();
        return dia;
    }

    public List<DiaCanal> FuncionListarDias()
    {
        List<DiaCanal> lstDias = new();
        if (!Directory.Exists(strCarpetaSalida)) return lstDias;
        foreach (string strDir in Directory.GetDirectories(strCarpetaSalida))
        {
            string strId = Path.GetFileName(strDir);
            if (FuncionPartesId(strId, out _, out _))
            {
                DiaCanal? dia = FuncionLeerDia(strId);
                if (dia != null) lstDias.Add(dia);
            }
        }
        return lstDias.OrderBy(d => d.Fecha).ThenBy(d => d.iOrden).ToList();
    }

    /// <summary>El día "de esta noche": el que se actualizó más recientemente; si no hay, mañana.</summary>
    public DiaCanal? FuncionDiaActivo()
    {
        List<DiaCanal> lstDias = FuncionListarDias();
        DiaCanal? diaReciente = lstDias.Where(d => d.Estado?.Actualizado != null)
                                       .OrderByDescending(d => d.Estado!.Actualizado).FirstOrDefault();
        return diaReciente ?? lstDias.LastOrDefault();
    }

    /// <summary>Vídeos que se están haciendo ahora mismo (pueden ser dos si está activado «2 a la vez»), por fecha.</summary>
    public List<DiaCanal> FuncionDiasEnMarcha() =>
        FuncionListarDias().Where(d => FuncionEstaEnMarcha(d.Estado)).OrderBy(d => d.strId).ToList();

    /// <summary>
    /// En marcha = fase no terminal y el proceso de Python que escribió el estado sigue vivo.
    /// Si el estado no trae pid (versiones antiguas), se mira que se haya actualizado hace menos de 10 minutos.
    /// </summary>
    public static bool FuncionEstaEnMarcha(EstadoDia? estado)
    {
        if (estado == null || estado.Fase is "programado" or "error" || estado.Actualizado == null) return false;
        if (estado.Fase == "subida" && estado.Porcentaje == 0 && estado.Detalle == "Esperando a subir") return false;
        if (estado.iPid > 0)
        {
            try
            {
                using System.Diagnostics.Process proceso = System.Diagnostics.Process.GetProcessById(estado.iPid);
                return !proceso.HasExited && proceso.ProcessName.StartsWith("python", StringComparison.OrdinalIgnoreCase);
            }
            catch (ArgumentException)
            {
                return false; // ese proceso ya no existe
            }
        }
        return (DateTime.Now - estado.Actualizado.Value).TotalMinutes < 10;
    }

    /// <summary>Tiempo restante estimado de la fase actual a partir de lo que lleva y su porcentaje.</summary>
    public static TimeSpan? FuncionTiempoRestante(EstadoDia? estado)
    {
        if (estado?.InicioFase == null || estado.Porcentaje is <= 1 or >= 100) return null;
        double dSegundos = (DateTime.Now - estado.InicioFase.Value).TotalSeconds;
        return TimeSpan.FromSeconds(dSegundos * (100 - estado.Porcentaje) / estado.Porcentaje);
    }

    public List<string> FuncionUltimasLineasRegistro(string strId, int iLineas = 15)
    {
        if (!FuncionPartesId(strId, out _, out _)) return new();
        string strRuta = Path.Combine(strCarpetaSalida, strId, "registro.log");
        if (!File.Exists(strRuta)) return new();
        using FileStream flujo = new(strRuta, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using StreamReader lector = new(flujo);
        List<string> lstLineas = lector.ReadToEnd().Split('\n').Select(l => l.TrimEnd('\r')).Where(l => l.Length > 0).ToList();
        return lstLineas.Skip(Math.Max(0, lstLineas.Count - iLineas)).ToList();
    }

    public string FuncionLeerHistoriaCompleta(string strId)
    {
        if (!FuncionPartesId(strId, out _, out _)) return "";
        JsonNode? historia = FuncionLeerJson(Path.Combine(strCarpetaSalida, strId, "historia.json"));
        if (historia?["secciones"] is not JsonArray lstSecciones) return "";
        return string.Join("\n\n", lstSecciones.Select(s => $"── {s?["nombre"]} ──\n{s?["texto"]}"));
    }

    // ---------- gameplay ----------

    private double FuncionDuracionMinutos(string strRuta)
    {
        string strArchivo = Path.GetFileName(strRuta);
        if (dicDuraciones.TryGetValue(strArchivo, out double dMinutos)) return dMinutos;
        try
        {
            using System.Diagnostics.Process proceso = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo
            {
                FileName = "ffprobe",
                ArgumentList = { "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", strRuta },
                RedirectStandardOutput = true,
                UseShellExecute = false,
                CreateNoWindow = true
            })!;
            string strSalida = proceso.StandardOutput.ReadToEnd();
            proceso.WaitForExit(10000);
            dMinutos = double.Parse(strSalida.Trim(), CultureInfo.InvariantCulture) / 60;
        }
        catch (Exception)
        {
            dMinutos = 0;
        }
        dicDuraciones[strArchivo] = dMinutos;
        return dMinutos;
    }

    public List<ClipGameplay> FuncionListarClips()
    {
        List<ClipGameplay> lstClips = new();
        if (!Directory.Exists(strCarpetaGameplay)) return lstClips;
        JsonNode? fuentes = FuncionLeerJson(Path.Combine(strCarpetaGameplay, "fuentes.json"));
        JsonNode? historial = FuncionLeerJson(Path.Combine(strCarpeta, "historial.json"));
        HashSet<string> setVetados = historial?["vetados"]?.AsArray().Select(n => n!.GetValue<string>()).ToHashSet() ?? new();

        foreach (string strRuta in Directory.GetFiles(strCarpetaGameplay, "*.mp4"))
        {
            string strArchivo = Path.GetFileName(strRuta);
            string? strUso = historial?["clips"]?[strArchivo]?.GetValue<string>();
            lstClips.Add(new ClipGameplay
            {
                Archivo = strArchivo,
                Canal = fuentes?[strArchivo]?["canal"]?.GetValue<string>() ?? "",
                Titulo = fuentes?[strArchivo]?["titulo"]?.GetValue<string>() ?? "",
                Url = fuentes?[strArchivo]?["url"]?.GetValue<string>() ?? "",
                dTamanoGB = new FileInfo(strRuta).Length / 1024.0 / 1024 / 1024,
                dDuracionMin = FuncionDuracionMinutos(strRuta),
                UltimoUso = DateOnly.TryParse(strUso, CultureInfo.InvariantCulture, out DateOnly dtUso) ? dtUso : null,
                bVetado = setVetados.Contains(strArchivo)
            });
        }
        return lstClips.OrderBy(c => c.Canal).ThenBy(c => c.Archivo).ToList();
    }

    public void FuncionVetarClip(string strArchivo, bool bVetar)
    {
        string strRuta = Path.Combine(strCarpeta, "historial.json");
        JsonNode historial = FuncionLeerJson(strRuta) ?? new JsonObject { ["clips"] = new JsonObject(), ["titulos"] = new JsonArray() };
        JsonArray lstVetados = historial["vetados"] as JsonArray ?? new JsonArray();
        List<string> lstActuales = lstVetados.Select(n => n!.GetValue<string>()).Where(s => s != strArchivo).ToList();
        if (bVetar) lstActuales.Add(strArchivo);
        historial["vetados"] = new JsonArray(lstActuales.Select(s => (JsonNode)JsonValue.Create(s)!).ToArray());
        FuncionGuardarJson(strRuta, historial);
    }

    public List<DescargaGameplay> FuncionListarDescargas()
    {
        JsonNode? nodo = FuncionLeerJson(Path.Combine(strCarpetaGameplay, "descargas.json"));
        if (nodo == null) return new();
        List<DescargaGameplay> lstDescargas = nodo.Deserialize<List<DescargaGameplay>>(new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower
        }) ?? new();
        lstDescargas.Reverse(); // las más recientes arriba
        return lstDescargas;
    }

    /// <summary>Devuelve las URLs válidas (YouTube) añadidas a gameplay\cola.txt.</summary>
    public List<string> FuncionAnadirUrls(string strTexto)
    {
        List<string> lstUrls = Regex.Matches(strTexto, @"https?://(www\.|m\.)?(youtube\.com/(watch\?v=|shorts/|live/)|youtu\.be/)[\w\-?=&%.]+")
                                    .Select(m => m.Value).Distinct().ToList();
        if (lstUrls.Count == 0) return lstUrls;
        Directory.CreateDirectory(strCarpetaGameplay);
        File.AppendAllLines(Path.Combine(strCarpetaGameplay, "cola.txt"), lstUrls);
        return lstUrls;
    }

    // ---------- historial, config y avisos ----------

    public List<string> FuncionTitulos()
    {
        JsonNode? historial = FuncionLeerJson(Path.Combine(strCarpeta, "historial.json"));
        return historial?["titulos"]?.AsArray().Select(n => n!.GetValue<string>()).Reverse().ToList() ?? new();
    }

    public JsonNode FuncionLeerConfig() => FuncionLeerJson(Path.Combine(strCarpeta, "config.json")) ?? new JsonObject();

    public void FuncionGuardarConfig(JsonNode config) => FuncionGuardarJson(Path.Combine(strCarpeta, "config.json"), config);

    public List<string> FuncionVocesReferencia()
    {
        string strCarpetaVoz = Path.Combine(strCarpeta, "voz");
        if (!Directory.Exists(strCarpetaVoz)) return new();
        return Directory.GetFiles(strCarpetaVoz, "*.wav")
                        .Select(Path.GetFileName)
                        .Where(s => s!.StartsWith("referencia_") || s == "victor.wav")
                        .Select(s => "voz/" + s).ToList()!;
    }

    public double FuncionEspacioLibreGB()
    {
        DriveInfo unidad = new(Path.GetPathRoot(strCarpeta)!);
        return unidad.AvailableFreeSpace / 1024.0 / 1024 / 1024;
    }

    public bool FuncionHaySesionGoogle() => Directory.Exists(Path.Combine(strCarpeta, "perfil_chrome"));

    public List<AvisoPanel> FuncionAvisos()
    {
        List<AvisoPanel> lstAvisos = new();
        List<DiaCanal> lstDias = FuncionListarDias();
        DateOnly dtHoy = DateOnly.FromDateTime(DateTime.Today);

        if (!FuncionHaySesionGoogle())
            lstAvisos.Add(new("error", "Falta iniciar sesión en Google para poder subir (Ajustes → Iniciar sesión)."));

        foreach (DiaCanal dia in lstDias.Where(d => d.Fecha >= dtHoy.AddDays(-3) && d.Estado?.Fase == "error"))
            lstAvisos.Add(new("error", $"{dia.Fecha:dd/MM}: falló en «{dia.Estado!.FaseFallida}» — {dia.Estado.Error}"));

        DateOnly dtManana = dtHoy.AddDays(1);
        if (DateTime.Now.Hour >= 23 && !lstDias.Any(d => d.Fecha == dtManana && d.bTieneHistoria))
            lstAvisos.Add(new("warning", "Son más de las 23:00 y todavía no hay historia para mañana."));

        List<ClipGameplay> lstClips = FuncionListarClips();
        int iLibres = lstClips.Count(c => !c.bVetado && (c.UltimoUso == null || dtHoy.DayNumber - c.UltimoUso.Value.DayNumber >= 7));
        if (iLibres < 3)
            lstAvisos.Add(new("warning", $"Solo quedan {iLibres} clips de gameplay sin usar esta semana: añade más en Gameplay."));

        double dLibre = FuncionEspacioLibreGB();
        if (dLibre < 20)
            lstAvisos.Add(new("warning", $"Quedan {dLibre:0} GB libres en el disco."));
        return lstAvisos;
    }
}
