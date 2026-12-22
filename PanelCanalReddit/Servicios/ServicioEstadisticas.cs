using System.Globalization;
using System.Text.RegularExpressions;

namespace PanelCanalReddit.Servicios;

/// <summary>Cuánto tardó el ordenador en hacer un vídeo y cuánto dura.</summary>
public class EstadisticaVideo
{
    public DiaCanal Dia { get; set; } = new();
    /// <summary>Tiempo de generar la voz (la primera vez; las reutilizaciones no cuentan).</summary>
    public TimeSpan? TiempoVoz { get; set; }
    /// <summary>Gameplay + montaje del último montaje hecho.</summary>
    public TimeSpan? TiempoMontaje { get; set; }
    public bool bVozEnCurso { get; set; }
    public int iPalabras { get; set; }
    public int iVecesMontado { get; set; }
    public TimeSpan? TiempoTotal => TiempoVoz.HasValue || TiempoMontaje.HasValue
        ? (TiempoVoz ?? TimeSpan.Zero) + (TiempoMontaje ?? TimeSpan.Zero) : null;
    /// <summary>Minutos de ordenador por cada minuto de vídeo.</summary>
    public double? dRatio => TiempoTotal.HasValue && Dia.DuracionS > 0 && !Dia.bDuracionEstimada
        ? TiempoTotal.Value.TotalSeconds / Dia.DuracionS : null;
}

/// <summary>Lee salida\*\registro.log y saca los tiempos de cada fase.</summary>
public class ServicioEstadisticas
{
    private static readonly Regex regexLinea = new(@"^(\d{2}):(\d{2}):(\d{2}) (.*)$");
    private readonly ServicioCanal servicioCanal;

    public ServicioEstadisticas(ServicioCanal servicioCanal)
    {
        this.servicioCanal = servicioCanal;
    }

    public List<EstadisticaVideo> FuncionListar()
    {
        List<EstadisticaVideo> lstResultado = new();
        foreach (DiaCanal dia in servicioCanal.FuncionListarDias())
        {
            if (!dia.bTieneHistoria) continue;
            EstadisticaVideo estadistica = new() { Dia = dia };
            if (dia.bDuracionEstimada) estadistica.iPalabras = (int)Math.Round(dia.DuracionS / 60 * 164);
            FuncionLeerRegistro(Path.Combine(dia.strCarpeta, "registro.log"), estadistica);
            lstResultado.Add(estadistica);
        }
        return lstResultado;
    }

    /// <summary>
    /// El registro solo trae la hora: cada «Historia:» abre una ejecución, y si una hora es menor que la
    /// anterior se ha pasado la medianoche.
    /// </summary>
    public static void FuncionLeerRegistro(string strRuta, EstadisticaVideo estadistica)
    {
        if (!File.Exists(strRuta)) return;
        string strTexto;
        using (FileStream flujo = new(strRuta, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
        using (StreamReader lector = new(flujo))
        {
            strTexto = lector.ReadToEnd();
        }

        List<List<(TimeSpan ts, string strTexto)>> lstEjecuciones = new();
        TimeSpan tsAnterior = TimeSpan.Zero, tsDias = TimeSpan.Zero;
        foreach (string strLinea in strTexto.Split('\n').Select(l => l.TrimEnd('\r')))
        {
            Match m = regexLinea.Match(strLinea);
            if (!m.Success) continue;
            TimeSpan ts = new(int.Parse(m.Groups[1].Value), int.Parse(m.Groups[2].Value), int.Parse(m.Groups[3].Value));
            if (ts + tsDias < tsAnterior) tsDias += TimeSpan.FromDays(1);
            ts += tsDias;
            tsAnterior = ts;
            string strResto = m.Groups[4].Value;
            if (strResto.StartsWith("Historia:") || lstEjecuciones.Count == 0) lstEjecuciones.Add(new());
            lstEjecuciones[^1].Add((ts, strResto));
        }

        for (int i = 0; i < lstEjecuciones.Count; i++)
        {
            List<(TimeSpan ts, string strTexto)> lstLineas = lstEjecuciones[i];
            TimeSpan tsInicio = lstLineas[0].ts;
            bool bReutiliza = lstLineas.Any(l => l.strTexto.StartsWith("Se reutiliza la voz"));
            var vozLista = lstLineas.FirstOrDefault(l => l.strTexto.StartsWith("Voz lista"));
            if (!bReutiliza && vozLista.strTexto != null && estadistica.TiempoVoz == null)
            {
                estadistica.TiempoVoz = vozLista.ts - tsInicio;
            }
            else if (!bReutiliza && vozLista.strTexto == null && i == lstEjecuciones.Count - 1
                     && !lstLineas.Any(l => l.strTexto.StartsWith("FALLO")))
            {
                estadistica.bVozEnCurso = true;
            }

            var gameplay = lstLineas.FirstOrDefault(l => l.strTexto.StartsWith("Gameplay:"));
            var montado = lstLineas.FirstOrDefault(l => l.strTexto.StartsWith("Montado"));
            if (gameplay.strTexto != null && montado.strTexto != null)
            {
                estadistica.TiempoMontaje = montado.ts - gameplay.ts;
                estadistica.iVecesMontado++;
            }
        }
    }

    public static string FuncionTexto(TimeSpan? ts)
    {
        if (ts == null) return "—";
        return ts.Value.TotalHours >= 1 ? $"{(int)ts.Value.TotalHours} h {ts.Value.Minutes:00} min" : $"{ts.Value.Minutes} min";
    }

    public static string FuncionTextoDuracion(double dSegundos) =>
        dSegundos <= 0 ? "—" : TimeSpan.FromSeconds(dSegundos).ToString(dSegundos >= 3600 ? @"h\:mm\:ss" : @"m\:ss", CultureInfo.InvariantCulture);
}
