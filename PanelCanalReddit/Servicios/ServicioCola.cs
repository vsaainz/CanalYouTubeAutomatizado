using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json;

namespace PanelCanalReddit.Servicios;

public enum EstadoCola { Parada, EnMarcha, Pausada }

public class HorarioPausa
{
    public bool bActivo { get; set; }
    /// <summary>0 = lunes ... 6 = domingo.</summary>
    public List<int> lstDias { get; set; } = new() { 0, 1, 2, 3, 4 };
    public string strDesde { get; set; } = "09:00";
    public string strHasta { get; set; } = "18:00";
}

/// <summary>
/// Parar y seguir la fábrica de vídeos (cola.py y todo lo que lanza: noche.py, ffmpeg, navegador de subida).
/// Pausar CONGELA los procesos (como el botón de pausa de un vídeo): dejan de usar el procesador al instante y,
/// al reanudar, siguen justo donde estaban, sin perder la voz que iba por la mitad. La memoria sigue ocupada.
/// La pausa se apunta en salida\procesos\pausa.json para que sobreviva a un reinicio del panel.
/// </summary>
public class ServicioCola
{
    private readonly ServicioCanal servicioCanal;
    private readonly ServicioProcesos servicioProcesos;
    private static readonly object objCandado = new();

    public ServicioCola(ServicioCanal servicioCanal, ServicioProcesos servicioProcesos)
    {
        this.servicioCanal = servicioCanal;
        this.servicioProcesos = servicioProcesos;
    }

    private string strRutaPid => Path.Combine(servicioCanal.strCarpetaSalida, "procesos", "cola.pid");
    private string strRutaPausa => Path.Combine(servicioCanal.strCarpetaSalida, "procesos", "pausa.json");

    public DateTime? dtPausadaDesde
    {
        get
        {
            try
            {
                return File.Exists(strRutaPausa)
                    ? JsonDocument.Parse(File.ReadAllText(strRutaPausa)).RootElement.GetProperty("desde").GetDateTime()
                    : null;
            }
            catch (Exception)
            {
                return null;
            }
        }
    }

    /// <summary>pid de cola.py si está vivo.</summary>
    private int? FuncionPidCola()
    {
        try
        {
            int iPid = int.Parse(File.ReadAllText(strRutaPid).Trim());
            using Process proceso = Process.GetProcessById(iPid);
            return !proceso.HasExited && proceso.ProcessName.StartsWith("python", StringComparison.OrdinalIgnoreCase) ? iPid : null;
        }
        catch (Exception)
        {
            return null;
        }
    }

    public EstadoCola FuncionEstado()
    {
        if (FuncionPidCola() == null)
        {
            if (File.Exists(strRutaPausa)) File.Delete(strRutaPausa); // pausa de una cola que ya no existe
            return EstadoCola.Parada;
        }
        return File.Exists(strRutaPausa) ? EstadoCola.Pausada : EstadoCola.EnMarcha;
    }

    public string FuncionPausar()
    {
        lock (objCandado)
        {
            int? iPid = FuncionPidCola();
            if (iPid == null) return "La fábrica no está en marcha.";
            List<int> lstPids = FuncionArbol(iPid.Value);
            foreach (DiaCanal dia in servicioCanal.FuncionDiasEnMarcha())
            {
                if (dia.Estado!.iPid > 0 && !lstPids.Contains(dia.Estado.iPid)) lstPids.AddRange(FuncionArbol(dia.Estado.iPid));
            }
            lstPids = lstPids.Distinct().ToList();
            int iCongelados = lstPids.Count(p => FuncionCambiar(p, bSuspender: true));
            File.WriteAllText(strRutaPausa, JsonSerializer.Serialize(new { desde = DateTime.Now, pids = lstPids, motivo = "manual" }));
            return $"Pausado: {iCongelados} procesos congelados.";
        }
    }

    public string FuncionReanudar()
    {
        lock (objCandado)
        {
            int? iPid = FuncionPidCola();
            List<int> lstPids = iPid != null ? FuncionArbol(iPid.Value) : new();
            try
            {
                if (File.Exists(strRutaPausa))
                {
                    lstPids.AddRange(JsonDocument.Parse(File.ReadAllText(strRutaPausa)).RootElement.GetProperty("pids")
                        .EnumerateArray().Select(e => e.GetInt32()));
                }
            }
            catch (Exception)
            {
                // archivo dañado: basta con el árbol actual
            }
            foreach (int iUno in lstPids.Distinct()) FuncionCambiar(iUno, bSuspender: false);
            // Reanudar a mano dentro del horario de trabajo: horario.py ya no la vuelve a pausar hoy.
            if (FuncionDentroDelHorario(DateTime.Now))
            {
                File.WriteAllText(Path.Combine(servicioCanal.strCarpetaSalida, "procesos", "horario_saltado.txt"),
                    DateTime.Today.ToString("yyyy-MM-dd"));
            }
            if (File.Exists(strRutaPausa)) File.Delete(strRutaPausa);
            return "Reanudado: sigue justo donde estaba.";
        }
    }

    public string FuncionIniciar()
    {
        if (FuncionPidCola() != null) return "Ya está en marcha.";
        return servicioProcesos.FuncionLanzar("cola", "cola.py")
            ? "Fábrica iniciada: empieza por el siguiente vídeo pendiente."
            : $"No se pudo iniciar: {servicioProcesos.strUltimoError}";
    }

    // ---------- vídeos a la vez (config.json → videos_en_paralelo; cola.py lo lee antes de lanzar cada vídeo) ----------

    public bool FuncionDosALaVez() => (servicioCanal.FuncionLeerConfig()["videos_en_paralelo"]?.GetValue<int>() ?? 1) >= 2;

    public void FuncionGuardarDosALaVez(bool bDos)
    {
        System.Text.Json.Nodes.JsonNode config = servicioCanal.FuncionLeerConfig();
        config["videos_en_paralelo"] = bDos ? 2 : 1;
        servicioCanal.FuncionGuardarConfig(config);
    }

    // ---------- horario (config.json → horario_pausa; lo aplica horario.py cada 5 min) ----------

    public HorarioPausa FuncionLeerHorario()
    {
        System.Text.Json.Nodes.JsonNode? nodo = servicioCanal.FuncionLeerConfig()["horario_pausa"];
        if (nodo == null) return new HorarioPausa();
        return new HorarioPausa
        {
            bActivo = nodo["activo"]?.GetValue<bool>() ?? false,
            lstDias = nodo["dias"]?.AsArray().Select(n => n!.GetValue<int>()).ToList() ?? new(),
            strDesde = nodo["desde"]?.GetValue<string>() ?? "09:00",
            strHasta = nodo["hasta"]?.GetValue<string>() ?? "18:00"
        };
    }

    public void FuncionGuardarHorario(HorarioPausa horario)
    {
        System.Text.Json.Nodes.JsonNode config = servicioCanal.FuncionLeerConfig();
        config["horario_pausa"] = new System.Text.Json.Nodes.JsonObject
        {
            ["activo"] = horario.bActivo,
            ["dias"] = new System.Text.Json.Nodes.JsonArray(horario.lstDias.OrderBy(d => d).Select(d => (System.Text.Json.Nodes.JsonNode)d).ToArray()),
            ["desde"] = horario.strDesde,
            ["hasta"] = horario.strHasta
        };
        servicioCanal.FuncionGuardarConfig(config);
    }

    /// <summary>Misma regla que debe_pausar de horario.py (0 = lunes; «hasta» no incluido; puede cruzar la medianoche).</summary>
    public bool FuncionDentroDelHorario(DateTime dtAhora)
    {
        HorarioPausa horario = FuncionLeerHorario();
        if (!horario.bActivo || !TimeSpan.TryParse(horario.strDesde, out TimeSpan tsDesde) || !TimeSpan.TryParse(horario.strHasta, out TimeSpan tsHasta)) return false;
        int iDia = ((int)dtAhora.DayOfWeek + 6) % 7;
        TimeSpan tsAhora = new(dtAhora.Hour, dtAhora.Minute, 0);
        if (!horario.lstDias.Contains(iDia))
        {
            return tsDesde > tsHasta && tsAhora < tsHasta && horario.lstDias.Contains((iDia + 6) % 7);
        }
        return tsDesde < tsHasta ? tsAhora >= tsDesde && tsAhora < tsHasta : tsAhora >= tsDesde || tsAhora < tsHasta;
    }

    public string? strMotivoPausa
    {
        get
        {
            try
            {
                return File.Exists(strRutaPausa) && JsonDocument.Parse(File.ReadAllText(strRutaPausa)).RootElement.TryGetProperty("motivo", out JsonElement e)
                    ? e.GetString() : null;
            }
            catch (Exception)
            {
                return null;
            }
        }
    }

    // ---------- procesos de Windows ----------

    /// <summary>El proceso y todos sus descendientes (hijos, nietos...).</summary>
    private static List<int> FuncionArbol(int iRaiz)
    {
        Dictionary<int, List<int>> dicHijos = new();
        foreach ((int iPid, int iPadre) in FuncionProcesos())
        {
            if (!dicHijos.TryGetValue(iPadre, out List<int>? lst)) dicHijos[iPadre] = lst = new();
            lst.Add(iPid);
        }
        List<int> lstArbol = new() { iRaiz };
        for (int i = 0; i < lstArbol.Count; i++)
        {
            if (dicHijos.TryGetValue(lstArbol[i], out List<int>? lstHijos))
            {
                lstArbol.AddRange(lstHijos.Where(h => h != lstArbol[i] && !lstArbol.Contains(h)));
            }
        }
        return lstArbol;
    }

    private static IEnumerable<(int iPid, int iPadre)> FuncionProcesos()
    {
        IntPtr hFoto = CreateToolhelp32Snapshot(0x2, 0);
        if (hFoto == new IntPtr(-1)) yield break;
        try
        {
            PROCESSENTRY32 entrada = new() { dwSize = (uint)Marshal.SizeOf<PROCESSENTRY32>() };
            if (!Process32First(hFoto, ref entrada)) yield break;
            do
            {
                yield return ((int)entrada.th32ProcessID, (int)entrada.th32ParentProcessID);
            } while (Process32Next(hFoto, ref entrada));
        }
        finally
        {
            CloseHandle(hFoto);
        }
    }

    private static bool FuncionCambiar(int iPid, bool bSuspender)
    {
        IntPtr hProceso = OpenProcess(0x0800 /* PROCESS_SUSPEND_RESUME */, false, iPid);
        if (hProceso == IntPtr.Zero) return false;
        try
        {
            return (bSuspender ? NtSuspendProcess(hProceso) : NtResumeProcess(hProceso)) == 0;
        }
        finally
        {
            CloseHandle(hProceso);
        }
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct PROCESSENTRY32
    {
        public uint dwSize, cntUsage, th32ProcessID;
        public IntPtr th32DefaultHeapID;
        public uint th32ModuleID, cntThreads, th32ParentProcessID;
        public int pcPriClassBase;
        public uint dwFlags;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)] public string szExeFile;
    }

    [DllImport("kernel32.dll", SetLastError = true)] private static extern IntPtr CreateToolhelp32Snapshot(uint dwFlags, uint th32ProcessID);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] private static extern bool Process32First(IntPtr hSnapshot, ref PROCESSENTRY32 lppe);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] private static extern bool Process32Next(IntPtr hSnapshot, ref PROCESSENTRY32 lppe);
    [DllImport("kernel32.dll", SetLastError = true)] private static extern IntPtr OpenProcess(uint dwDesiredAccess, bool bInheritHandle, int dwProcessId);
    [DllImport("kernel32.dll")] private static extern bool CloseHandle(IntPtr hObject);
    [DllImport("ntdll.dll")] private static extern int NtSuspendProcess(IntPtr hProcess);
    [DllImport("ntdll.dll")] private static extern int NtResumeProcess(IntPtr hProcess);
}
