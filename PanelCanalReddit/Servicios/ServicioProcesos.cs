using System.Collections.Concurrent;
using System.Diagnostics;

namespace PanelCanalReddit.Servicios;

/// <summary>Lanza los scripts de Python del canal (con el .venv del proyecto) y recuerda cuáles siguen vivos.</summary>
public class ServicioProcesos
{
    private readonly ServicioCanal servicioCanal;
    private readonly ConcurrentDictionary<string, Process> dicProcesos = new();

    public ServicioProcesos(ServicioCanal servicioCanal)
    {
        this.servicioCanal = servicioCanal;
    }

    private string strPython => Path.Combine(servicioCanal.strCarpeta, ".venv", "Scripts", "python.exe");
    // Un archivo de registro por proceso: dos procesos no pueden escribir a la vez en el mismo archivo con cmd.
    private string strCarpetaRegistros => Path.Combine(servicioCanal.strCarpetaSalida, "procesos");

    /// <summary>True si el proceso con esa clave lo lanzó este panel y no ha terminado.</summary>
    public bool FuncionEnMarcha(string strClave)
    {
        return dicProcesos.TryGetValue(strClave, out Process? proceso) && !proceso.HasExited;
    }

    /// <summary>
    /// Lanza «python strScript args» en la carpeta del canal, desacoplado del panel: la salida va directamente
    /// a salida\procesos\AAAAMMDD_HHMMSS_clave.log (con cmd.exe), así el proceso sigue aunque se cierre el panel.
    /// Devuelve false si ya estaba en marcha.
    /// </summary>
    public bool FuncionLanzar(string strClave, string strScript, params string[] lstArgumentos)
    {
        if (FuncionEnMarcha(strClave)) return false;
        try
        {
            FuncionArrancar(strClave, strScript, lstArgumentos);
            strUltimoError = "";
            return true;
        }
        catch (Exception ex)
        {
            // Nunca se deja caer la página por un fallo al lanzar: se guarda el motivo para mostrarlo.
            strUltimoError = ex.Message;
            return false;
        }
    }

    /// <summary>Motivo del último fallo de FuncionLanzar (vacío si fue bien).</summary>
    public string strUltimoError { get; private set; } = "";

    private void FuncionArrancar(string strClave, string strScript, string[] lstArgumentos)
    {
        Directory.CreateDirectory(strCarpetaRegistros);
        string strRegistro = Path.Combine(strCarpetaRegistros, $"{DateTime.Now:yyyyMMdd_HHmmss}_{strClave}.log");
        File.WriteAllText(strRegistro, $"{DateTime.Now:dd/MM HH:mm:ss} python {strScript} {string.Join(" ", lstArgumentos)}{Environment.NewLine}");

        string strArgumentos = string.Join(" ", lstArgumentos.Select(a => $"\"{a}\""));
        ProcessStartInfo info = new()
        {
            FileName = "cmd.exe",
            // Las comillas exteriores extra son las que cmd /c quita al leer la línea.
            Arguments = $"/c \"\"{strPython}\" -W ignore {strScript} {strArgumentos} >> \"{strRegistro}\" 2>&1\"",
            WorkingDirectory = servicioCanal.strCarpeta,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        info.Environment["PYTHONIOENCODING"] = "utf-8";
        info.Environment["PYTHONUTF8"] = "1";
        info.Environment["TQDM_DISABLE"] = "1"; // sin barras de progreso de los modelos en el registro
        Process proceso = Process.Start(info)!;
        dicProcesos[strClave] = proceso;
    }

    /// <summary>Últimas líneas de los 3 registros de procesos más recientes, con el nombre de cada uno delante.</summary>
    public List<string> FuncionUltimasLineas(int iLineas = 12)
    {
        List<string> lstResultado = new();
        if (!Directory.Exists(strCarpetaRegistros)) return lstResultado;
        foreach (FileInfo archivo in new DirectoryInfo(strCarpetaRegistros).GetFiles("*.log")
                     .OrderByDescending(f => f.LastWriteTime).Take(3).Reverse())
        {
            using FileStream flujo = new(archivo.FullName, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
            using StreamReader lector = new(flujo);
            List<string> lstLineas = lector.ReadToEnd().Split('\n').Select(l => l.TrimEnd('\r')).Where(l => l.Length > 0).ToList();
            lstResultado.Add($"── {archivo.Name} ──");
            lstResultado.AddRange(lstLineas.Skip(Math.Max(0, lstLineas.Count - iLineas)));
        }
        return lstResultado;
    }
}
