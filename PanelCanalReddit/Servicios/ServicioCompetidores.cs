using System.Text.Json;
using System.Text.Json.Nodes;

namespace PanelCanalReddit.Servicios;

public class CanalCompetidor
{
    public string strId { get; set; } = "";
    public string strNombre { get; set; } = "";
    public string strUrl { get; set; } = "";
    public long lSuscriptores { get; set; }
    public int iVideos { get; set; }
    public string strActualizado { get; set; } = "";
}

public class VideoCompetidor
{
    public string strId { get; set; } = "";
    public string strTitulo { get; set; } = "";
    public long lVisitas { get; set; }
    public int iDuracionS { get; set; }
    public string strUrl => $"https://www.youtube.com/watch?v={strId}";
    public string strMiniatura => $"https://i.ytimg.com/vi/{strId}/mqdefault.jpg";
}

/// <summary>
/// Zona de competidores: canales (competencia\competidores.json, los rellena competidores.py), sus vídeos
/// (competencia\canales\ID.json) y los encargos que Victor marca con «+» (competencia\encargos.json).
/// Un encargo se da por hecho cuando alguna salida\*\historia.json lleva "inspirado_en" con ese vídeo.
/// </summary>
public class ServicioCompetidores
{
    private readonly ServicioCanal servicioCanal;
    private static readonly object objCandado = new();

    public ServicioCompetidores(ServicioCanal servicioCanal)
    {
        this.servicioCanal = servicioCanal;
    }

    private string strCarpeta => Path.Combine(servicioCanal.strCarpeta, "competencia");
    private string strRutaEncargos => Path.Combine(strCarpeta, "encargos.json");

    private static JsonNode? FuncionLeer(string strRuta)
    {
        if (!File.Exists(strRuta)) return null;
        try
        {
            using FileStream flujo = new(strRuta, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            return JsonNode.Parse(flujo);
        }
        catch (Exception)
        {
            return null;
        }
    }

    public List<CanalCompetidor> FuncionListarCanales()
    {
        if (FuncionLeer(Path.Combine(strCarpeta, "competidores.json")) is not JsonArray lstCanales) return new();
        return lstCanales.Where(c => c != null).Select(c => new CanalCompetidor
        {
            strId = c!["id"]?.GetValue<string>() ?? "",
            strNombre = c["nombre"]?.GetValue<string>() ?? "",
            strUrl = c["url"]?.GetValue<string>() ?? "",
            lSuscriptores = c["suscriptores"]?.GetValue<long>() ?? 0,
            iVideos = c["num_videos"]?.GetValue<int>() ?? 0,
            strActualizado = c["actualizado"]?.GetValue<string>() ?? ""
        }).OrderBy(c => c.strNombre).ToList();
    }

    public List<VideoCompetidor> FuncionVideos(string strIdCanal)
    {
        if (strIdCanal.Any(ch => !char.IsLetterOrDigit(ch) && ch != '-' && ch != '_')) return new();
        if (FuncionLeer(Path.Combine(strCarpeta, "canales", strIdCanal + ".json"))?["videos"] is not JsonArray lstVideos) return new();
        return lstVideos.Where(v => v != null).Select(v => new VideoCompetidor
        {
            strId = v!["id"]?.GetValue<string>() ?? "",
            strTitulo = v["titulo"]?.GetValue<string>() ?? "",
            lVisitas = v["visitas"]?.GetValue<long>() ?? 0,
            iDuracionS = v["duracion"]?.GetValue<int>() ?? 0
        }).ToList();
    }

    public void FuncionQuitarCanal(string strIdCanal)
    {
        lock (objCandado)
        {
            string strRuta = Path.Combine(strCarpeta, "competidores.json");
            if (FuncionLeer(strRuta) is not JsonArray lstCanales) return;
            JsonArray lstNueva = new(lstCanales.Where(c => c?["id"]?.GetValue<string>() != strIdCanal).Select(c => c!.DeepClone()).ToArray());
            FuncionGuardar(strRuta, lstNueva);
        }
    }

    /// <summary>Id de vídeo → carpeta de la historia inspirada en él (tick verde).</summary>
    public Dictionary<string, string> FuncionHechos()
    {
        Dictionary<string, string> dicHechos = new();
        if (!Directory.Exists(servicioCanal.strCarpetaSalida)) return dicHechos;
        foreach (string strDir in Directory.GetDirectories(servicioCanal.strCarpetaSalida))
        {
            string? strVideo = FuncionLeer(Path.Combine(strDir, "historia.json"))?["inspirado_en"]?.GetValue<string>();
            if (!string.IsNullOrEmpty(strVideo)) dicHechos[strVideo] = Path.GetFileName(strDir);
        }
        return dicHechos;
    }

    /// <summary>Ids de vídeo encargados con «+» (estén ya escritos o no).</summary>
    public HashSet<string> FuncionEncargados()
    {
        if (FuncionLeer(strRutaEncargos) is not JsonArray lstEncargos) return new();
        return lstEncargos.Select(e => e?["video"]?.GetValue<string>() ?? "").Where(s => s.Length > 0).ToHashSet();
    }

    public void FuncionEncargar(VideoCompetidor video, CanalCompetidor canal)
    {
        lock (objCandado)
        {
            JsonArray lstEncargos = FuncionLeer(strRutaEncargos) as JsonArray ?? new JsonArray();
            if (lstEncargos.Any(e => e?["video"]?.GetValue<string>() == video.strId)) return;
            lstEncargos.Add(new JsonObject
            {
                ["video"] = video.strId,
                ["titulo"] = video.strTitulo,
                ["canal"] = canal.strNombre,
                ["visitas"] = video.lVisitas,
                ["duracion"] = video.iDuracionS,
                ["anadido"] = DateTime.Now.ToString("s")
            });
            FuncionGuardar(strRutaEncargos, lstEncargos);
        }
    }

    public void FuncionCancelarEncargo(string strIdVideo)
    {
        lock (objCandado)
        {
            if (FuncionLeer(strRutaEncargos) is not JsonArray lstEncargos) return;
            JsonArray lstNueva = new(lstEncargos.Where(e => e?["video"]?.GetValue<string>() != strIdVideo).Select(e => e!.DeepClone()).ToArray());
            FuncionGuardar(strRutaEncargos, lstNueva);
        }
    }

    private static void FuncionGuardar(string strRuta, JsonNode nodo)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(strRuta)!);
        File.WriteAllText(strRuta + ".tmp", nodo.ToJsonString(new JsonSerializerOptions
        {
            WriteIndented = true,
            Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
        }));
        File.Move(strRuta + ".tmp", strRuta, true);
    }
}
