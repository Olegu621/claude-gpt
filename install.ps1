param([switch]$NoPath)
$ErrorActionPreference = 'Stop'
foreach ($name in 'py','node','git') {
    if (!(Get-Command $name -ErrorAction SilentlyContinue)) { throw "Required command missing: $name" }
}
if (!(Get-Command claude,clawgod -ErrorAction SilentlyContinue)) {
    throw 'Install Claude Code before running this installer.'
}
& py -3.13 -I (Join-Path $PSScriptRoot 'install.py')
if ($LASTEXITCODE -ne 0) { throw 'Installation did not complete.' }
$bin = Join-Path $env:USERPROFILE '.local\bin'
if (!$NoPath) {
    $current = [string][Environment]::GetEnvironmentVariable('Path', 'User')
    if ($bin -notin ($current -split ';')) {
        $updated = if ($current) { $current.TrimEnd(';') + ';' + $bin } else { $bin }
        [Environment]::SetEnvironmentVariable('Path', $updated, 'User')
    }
}
if ($bin -notin ($env:Path -split ';')) { $env:Path += ';' + $bin }
Write-Host 'Ready. Run claude-gpt-login, then opencodex or opencodex-cli.'
