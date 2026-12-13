# Optional Windows x64 build for the pinned Claude Code and ClawGod revisions.
param(
    [Parameter(Mandatory=$true)][string]$Binary,
    [Parameter(Mandatory=$true)][string]$ClawGodSource
)
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:USERPROFILE '.config\litellm'
$output = Join-Path $root 'aot'
if (!(Test-Path -LiteralPath (Join-Path $root '.claude-gpt-managed'))) {
    throw 'Install claude-gpt first.'
}
if (Test-Path -LiteralPath $output) { throw "Already exists: $output" }
function Assert-FileDigest([string]$File, [string]$Digest) {
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $Digest) {
        throw "Unexpected SHA-256 for $File"
    }
}
function Invoke-NodeBuild {
    & node @args
    if ($LASTEXITCODE -ne 0) { throw 'ClawGod build failed.' }
}
$bin = (Resolve-Path -LiteralPath $Binary).Path
$source = Join-Path $ClawGodSource 'src\shared'
$extract = Join-Path $source 'extract-natives.mjs'
$patcher = Join-Path $source 'aot-patches.mjs'
Assert-FileDigest $bin '04BB534359956E47BD24441143FA86687B55054B6FC4ED7951AE7428589A655A'
Assert-FileDigest $extract 'DEC4018EFC8FFDD58C7CAD8B1C50D4F69458BFCC7A907976C42C4AC14846DBBF'
Assert-FileDigest $patcher '7322AD1B4BFC9FD4301D0C27E1E5C2C3A43EE9C45A58D76D5AE871AD27A24675'
$stage = Join-Path $root ('build-' + [guid]::NewGuid().ToString())
Invoke-NodeBuild $extract $bin $stage
Copy-Item -LiteralPath $patcher, (Join-Path $PSScriptRoot 'build-local.mjs'), (Join-Path $PSScriptRoot 'patches.json') -Destination $stage
$builder = Join-Path $stage 'build-local.mjs'
Invoke-NodeBuild $builder --capture
Invoke-NodeBuild $builder
Invoke-NodeBuild $builder --verify
$target = Join-Path $stage 'claude.aot.exe'
Assert-FileDigest $target '1B75D9B3D5C7EEFF1731D210947476C82907F335EE79151F6B62B553514B6297'
& $target --version
if ($LASTEXITCODE -ne 0) { throw 'The test launch failed.' }
[IO.Directory]::Move($stage, $output)
Write-Host "Ready: $output"
