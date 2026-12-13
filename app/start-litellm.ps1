$ErrorActionPreference = "Stop"

$Conf = Join-Path $env:USERPROFILE ".config\litellm"
$EnvFile = Join-Path $Conf "litellm.env"
$Litellm = Join-Path $Conf ".venv\Scripts\litellm.exe"

if (-not (Test-Path -LiteralPath $EnvFile)) {
    throw "Missing env file: $EnvFile"
}
if (-not (Test-Path -LiteralPath $Litellm)) {
    throw "LiteLLM not found: $Litellm (create the venv and install litellm[proxy]==1.111.0 first)"
}

Get-Content -LiteralPath $EnvFile | ForEach-Object {
    $line = $_.Trim()
    if ($line -eq "" -or $line.StartsWith("#")) { return }
    $i = $line.IndexOf("=")
    if ($i -lt 1) { return }
    $name = $line.Substring(0, $i).Trim()
    $value = $line.Substring($i + 1).Trim().Trim('"').Trim("'")
    [Environment]::SetEnvironmentVariable($name, $value, "Process")
}

$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONPATH = $Conf + $(if ($env:PYTHONPATH) { ";" + $env:PYTHONPATH } else { "" })

& (Join-Path $Conf ".venv\Scripts\python.exe") -I (Join-Path $Conf "proxy_runner.py")
exit $LASTEXITCODE