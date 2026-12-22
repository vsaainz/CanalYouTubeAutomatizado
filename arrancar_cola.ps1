# Arranca la cola de vídeos SIN ventana (19/12/2026: Victor cerró la ventana negra y eso mató la cola).
# La usa la tarea «CanalReddit cola al iniciar». Si la cola ya está en marcha, cola.py no arranca otra.
$strCarpeta = $PSScriptRoot
$strLog = Join-Path $strCarpeta ("salida\procesos\cola_" + (Get-Date -Format 'yyyyMMdd_HHmmss') + ".log")
$strPython = Join-Path $strCarpeta ".venv\Scripts\python.exe"
$oInicio = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
$strComando = "cmd /c `"set PYTHONIOENCODING=utf-8&& set PYTHONUTF8=1&& `"$strPython`" -W ignore cola.py >> `"$strLog`" 2>&1`""
Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine = $strComando; CurrentDirectory = $strCarpeta; ProcessStartupInformation = $oInicio } | Out-Null
