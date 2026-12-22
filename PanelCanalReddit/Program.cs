using System.Text.RegularExpressions;
using MudBlazor.Services;
using PanelCanalReddit.Components;
using PanelCanalReddit.Servicios;

// Panel del canal LoMejorDeReddit: lee las carpetas de CanalReddit (salida, gameplay, config) y lanza sus scripts.
var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorComponents().AddInteractiveServerComponents();
builder.Services.AddMudServices();
builder.Services.AddSingleton<ServicioCanal>();
builder.Services.AddSingleton<ServicioProcesos>();
builder.Services.AddSingleton<ServicioVisitas>();
builder.Services.AddSingleton<ServicioEstadisticas>();
builder.Services.AddSingleton<ServicioCompetidores>();
builder.Services.AddSingleton<ServicioCola>();
builder.Services.AddSingleton<ServicioColaVideos>();
builder.Services.AddHostedService(proveedor => proveedor.GetRequiredService<ServicioVisitas>());

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error");
}

app.UseAntiforgery();
app.MapStaticAssets();

// Archivos de cada día (vídeo, voz, miniatura...). Solo se sirven nombres de una lista fija para no exponer otras rutas.
string[] lstArchivosPermitidos = { "video.mp4", "voz.wav", "miniatura.jpg", "fondo.png", "error_subida.png", "subtitulos.srt" };
app.MapGet("/media/{strFecha}/{strArchivo}", (string strFecha, string strArchivo, ServicioCanal servicioCanal) =>
{
    if (!Regex.IsMatch(strFecha, @"^\d{4}-\d{2}-\d{2}(_\d+)?$") || !lstArchivosPermitidos.Contains(strArchivo))
    {
        return Results.NotFound();
    }
    string strRuta = Path.Combine(servicioCanal.strCarpetaSalida, strFecha, strArchivo);
    if (!File.Exists(strRuta))
    {
        return Results.NotFound();
    }
    string strTipo = Path.GetExtension(strArchivo) switch
    {
        ".mp4" => "video/mp4",
        ".wav" => "audio/wav",
        ".jpg" => "image/jpeg",
        ".png" => "image/png",
        _ => "text/plain; charset=utf-8"
    };
    return Results.File(strRuta, strTipo, enableRangeProcessing: true);
});

// Muestras de voz para escucharlas en Ajustes.
app.MapGet("/muestras/{strArchivo}", (string strArchivo, ServicioCanal servicioCanal) =>
{
    if (!Regex.IsMatch(strArchivo, @"^muestra_[\w\-]+\.wav$")) return Results.NotFound();
    string strRuta = Path.Combine(servicioCanal.strCarpeta, "voz", strArchivo);
    return File.Exists(strRuta) ? Results.File(strRuta, "audio/wav", enableRangeProcessing: true) : Results.NotFound();
});

app.MapRazorComponents<App>().AddInteractiveServerRenderMode();

app.Run();
