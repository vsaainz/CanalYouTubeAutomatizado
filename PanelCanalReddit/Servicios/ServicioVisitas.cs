using System.Collections.Concurrent;
using System.Diagnostics;
using System.Globalization;
using System.Text.Json;

namespace PanelCanalReddit.Servicios;

/// <summary>Visitas, likes y comentarios públicos de un vídeo, leídos con yt-dlp.</summary>
public record VisitasVideo(long lVisitas, long lLikes, long lComentarios, DateTime dtLeido);

/// <summary>Cada 3 horas lee con yt-dlp las visitas de los vídeos ya subidos y las guarda en salida\visitas.json.</summary>
public class ServicioVisitas : BackgroundService
{
    private readonly ServicioCanal servicioCanal;
    private readonly ILogger<ServicioVisitas> registro;
    private readonly ConcurrentDictionary<string, VisitasVideo> dicVisitas = new();
    private string strArchivo => Path.Combine(servicioCanal.strCarpetaSalida, "visitas.json");

    public ServicioVisitas(ServicioCanal servicioCanal, ILogger<ServicioVisitas> registro)
    {
        this.servicioCanal = servicioCanal;
        this.registro = registro;
        if (File.Exists(strArchivo))
        {
            try
            {
                var dicGuardado = JsonSerializer.Deserialize<Dictionary<string, VisitasVideo>>(File.ReadAllText(strArchivo));
                foreach (var par in dicGuardado ?? new()) dicVisitas[par.Key] = par.Value;
            }
            catch (Exception) { /* si el archivo está roto se vuelve a leer todo */ }
        }
    }

    public VisitasVideo? FuncionVisitas(string strUrl) => dicVisitas.TryGetValue(strUrl, out VisitasVideo? v) ? v : null;

    public long FuncionTotalVisitas() => dicVisitas.Values.Sum(v => v.lVisitas);

    protected override async Task ExecuteAsync(CancellationToken cancelacion)
    {
        while (!cancelacion.IsCancellationRequested)
        {
            await FuncionActualizarAsync(cancelacion);
            await Task.Delay(TimeSpan.FromHours(3), cancelacion);
        }
    }

    public async Task FuncionActualizarAsync(CancellationToken cancelacion = default)
    {
        string strYtDlp = Path.Combine(servicioCanal.strCarpeta, ".venv", "Scripts", "yt-dlp.exe");
        foreach (DiaCanal dia in servicioCanal.FuncionListarDias().Where(d => d.Url.Length > 0 && d.FuncionYaPublicado()))
        {
            try
            {
                ProcessStartInfo info = new()
                {
                    FileName = strYtDlp,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true
                };
                foreach (string strArg in new[] { "--skip-download", "--print", "%(view_count)s|%(like_count)s|%(comment_count)s", dia.Url })
                    info.ArgumentList.Add(strArg);
                using Process proceso = Process.Start(info)!;
                string strSalida = await proceso.StandardOutput.ReadToEndAsync(cancelacion);
                await proceso.WaitForExitAsync(cancelacion);
                string[] lstPartes = strSalida.Trim().Split('|');
                if (lstPartes.Length == 3 && long.TryParse(lstPartes[0], out long lVisitas))
                {
                    long.TryParse(lstPartes[1], NumberStyles.Any, CultureInfo.InvariantCulture, out long lLikes);
                    long.TryParse(lstPartes[2], NumberStyles.Any, CultureInfo.InvariantCulture, out long lComentarios);
                    dicVisitas[dia.Url] = new VisitasVideo(lVisitas, lLikes, lComentarios, DateTime.Now);
                }
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                registro.LogWarning("No se pudieron leer las visitas de {Url}: {Error}", dia.Url, ex.Message);
            }
        }
        Directory.CreateDirectory(servicioCanal.strCarpetaSalida);
        await File.WriteAllTextAsync(strArchivo, JsonSerializer.Serialize(dicVisitas), cancelacion);
    }
}
