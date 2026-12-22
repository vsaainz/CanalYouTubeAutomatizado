using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace PanelCanalReddit.Servicios;

/// <summary>Un vídeo con historia que espera su turno en cola.py.</summary>
public class VideoEnCola
{
    public DiaCanal Dia { get; set; } = new();
    public DateTime dtPublicacion { get; set; }
    public string strNarrador { get; set; } = "";
    public string strInspiradoEn { get; set; } = "";
    public int iPalabras { get; set; }
}

/// <summary>Un hueco de publicación que todavía no tiene historia.</summary>
public record HuecoSinHistoria(string strId, DateTime dtPublicacion, string strVoz, string strNarrador);

/// <summary>
/// Lo que va a hacer la fábrica de vídeos, con las mismas reglas que los scripts de Python:
/// orden de cola.py (siguiente_pendiente) y huecos de huecos.py.
/// </summary>
public class ServicioColaVideos
{
    private readonly ServicioCanal servicioCanal;

    public ServicioColaVideos(ServicioCanal servicioCanal) => this.servicioCanal = servicioCanal;

    /// <summary>Hora del vídeo N del día: la N de horas_publicacion o, si no hay, hora_publicacion (generar.py).</summary>
    public static DateTime FuncionMomentoPublicacion(DateOnly dtFecha, int iOrden, JsonNode config)
    {
        string strHora = config["horas_publicacion"] is JsonArray lstHoras && iOrden <= lstHoras.Count
            ? lstHoras[iOrden - 1]!.GetValue<string>()
            : config["hora_publicacion"]?.GetValue<string>() ?? "18:00";
        TimeOnly hora = TimeOnly.ParseExact(strHora, "HH:mm", CultureInfo.InvariantCulture);
        return dtFecha.ToDateTime(hora);
    }

    /// <summary>Con historia, sin url.txt y aún por publicar, de la que se publica antes a la que más tarde (cola.py).</summary>
    public List<VideoEnCola> FuncionPendientes(DateTime dtAhora)
    {
        JsonNode config = servicioCanal.FuncionLeerConfig();
        List<VideoEnCola> lstCola = new();
        foreach (DiaCanal dia in servicioCanal.FuncionListarDias())
        {
            if (!dia.bTieneHistoria || dia.Url.Length > 0) continue;
            DateTime dtPublicacion = FuncionMomentoPublicacion(dia.Fecha, dia.iOrden, config);
            if (dtPublicacion <= dtAhora) continue;
            VideoEnCola video = new() { Dia = dia, dtPublicacion = dtPublicacion };
            try
            {
                using FileStream flujo = new(Path.Combine(dia.strCarpeta, "historia.json"), FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
                JsonNode? historia = JsonNode.Parse(flujo);
                video.strNarrador = historia?["narrador"]?.GetValue<string>() ?? "";
                video.strInspiradoEn = historia?["inspirado_en"]?.GetValue<string>() ?? "";
                if (historia?["secciones"] is JsonArray lstSecciones)
                {
                    video.iPalabras = lstSecciones.Sum(s => (s?["texto"]?.GetValue<string>() ?? "")
                        .Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Length);
                }
            }
            catch (Exception)
            {
                // historia a medio escribir: se muestra sin esos datos
            }
            lstCola.Add(video);
        }
        return lstCola.OrderBy(v => v.dtPublicacion).ToList();
    }

    /// <summary>Huecos de mañana a producir_hasta sin historia.json (huecos.py), con la voz que les toca.</summary>
    public List<HuecoSinHistoria> FuncionHuecos(DateOnly dtHoy)
    {
        JsonNode config = servicioCanal.FuncionLeerConfig();
        List<HuecoSinHistoria> lstHuecos = new();
        if (!DateOnly.TryParse(config["producir_hasta"]?.GetValue<string>(), CultureInfo.InvariantCulture, out DateOnly dtFin)) return lstHuecos;
        int iVideosPorDia = config["videos_por_dia"]?.GetValue<int>() ?? 1;
        for (DateOnly dtDia = dtHoy.AddDays(1); dtDia <= dtFin; dtDia = dtDia.AddDays(1))
        {
            for (int iOrden = 1; iOrden <= iVideosPorDia; iOrden++)
            {
                string strId = dtDia.ToString("yyyy-MM-dd") + (iOrden == 1 ? "" : $"_{iOrden}");
                if (File.Exists(Path.Combine(servicioCanal.strCarpetaSalida, strId, "historia.json"))) continue;
                (string strVoz, string strNarrador) = FuncionVozDelDia(config, dtDia);
                lstHuecos.Add(new HuecoSinHistoria(strId, FuncionMomentoPublicacion(dtDia, iOrden, config), strVoz, strNarrador));
            }
        }
        return lstHuecos;
    }

    /// <summary>Misma rotación que voz_del_dia de canalreddit/voz.py.</summary>
    private static (string, string) FuncionVozDelDia(JsonNode config, DateOnly dtFecha)
    {
        if (config["rotacion_voces"] is not JsonArray lstVoces || lstVoces.Count == 0
            || !DateOnly.TryParse(config["inicio_rotacion"]?.GetValue<string>(), CultureInfo.InvariantCulture, out DateOnly dtInicio)) return ("", "");
        int iDiasPorVoz = config["dias_por_voz"]?.GetValue<int>() ?? 3;
        int iDias = dtFecha.DayNumber - dtInicio.DayNumber;
        int iIndice = (int)(((long)Math.Floor(iDias / (double)iDiasPorVoz) % lstVoces.Count + lstVoces.Count) % lstVoces.Count);
        JsonNode voz = lstVoces[iIndice]!;
        return (voz["nombre"]?.GetValue<string>() ?? "", voz["narrador"]?.GetValue<string>() ?? "");
    }

    /// <summary>Encargos de competidores (competencia\encargos.json) sin ninguna historia inspirada en ellos.</summary>
    public int FuncionEncargosPendientes()
    {
        try
        {
            JsonArray? lstEncargos = JsonNode.Parse(File.ReadAllText(Path.Combine(servicioCanal.strCarpeta, "competencia", "encargos.json")))?.AsArray();
            if (lstEncargos == null) return 0;
            HashSet<string> setHechos = new();
            foreach (string strHistoria in Directory.GetFiles(servicioCanal.strCarpetaSalida, "historia.json", SearchOption.AllDirectories))
            {
                try
                {
                    string? strVideo = JsonNode.Parse(File.ReadAllText(strHistoria))?["inspirado_en"]?.GetValue<string>();
                    if (!string.IsNullOrEmpty(strVideo)) setHechos.Add(strVideo);
                }
                catch (Exception)
                {
                    // una historia rota no cuenta
                }
            }
            return lstEncargos.Count(e => !setHechos.Contains(e?["video"]?.GetValue<string>() ?? ""));
        }
        catch (Exception)
        {
            return 0;
        }
    }
}
