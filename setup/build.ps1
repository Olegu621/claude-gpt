param([switch]$Preview)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$build=Join-Path $root 'build'
New-Item -ItemType Directory -Force $build | Out-Null
$icon=Join-Path $root 'app/chat/art/fox.ico'
$fox=Join-Path $root 'app/chat/art/fox.png'
$fx=Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319'
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.IO.Compression
$zip=Join-Path $build 'Payload.zip'
$archive=[IO.Compression.ZipArchive]::new([IO.File]::Open($zip,'Create'),[IO.Compression.ZipArchiveMode]::Create)
try {
    $files=@(
      'install.py','requirements.txt','templates/profile.json','setup/configure.py','setup/optional_aot.py',
      'tools/build-local.mjs','tools/patches.json',
      'app/chatgpt/auth_rotator.py','app/claude-gpt-dev/quota_refresh.py','app/claude-gpt-dev/status.cjs',
      'app/claude_gpt_quota.py','app/config.yaml','app/doctor.py','app/enroll.pyw','app/ensure_proxy.py','app/image_paste.py',
      'app/gpt-commands/.claude/skills/login/SKILL.md','app/gpt-commands/.claude/skills/persistent/SKILL.md',
      'app/gpt-commands/.claude/skills/focus/SKILL.md',
      'app/gpt-commands/.claude/skills/bookmarks/SKILL.md',
      'app/gpt-commands/.claude/skills/projects/SKILL.md',
      'app/gpt-commands/.claude/skills/plugins/SKILL.md',
      'app/gpt-commands/.claude/skills/gpt-plugins/SKILL.md',
      'app/gpt-commands/.claude/skills/settings/SKILL.md','bin/claude-gpt-settings.cmd',
      'app/panel.py','app/panel_fields.py','app/panel/index.html','app/panel/panel.css','app/panel/panel.js',
      'bin/opencodex.cmd','bin/opencodex-cli.cmd','app/features.py','app/engine/pi.mjs','app/engine/goal.mjs','app/engine/cwd.mjs',
      'app/chat/art/fox.ico','app/chat/art/fox.png','app/chat/art/aurora.webm','app/chat/art/orbit.webm',
      'app/chat/art/think.gif','app/chat/art/ask.gif','app/chat/art/done.gif',
      'app/engine.py','app/engine/package.json','app/engine/package-lock.json','app/engine/bridge.mjs','app/engine/extension.mjs','app/engine/example.mjs',
      'app/chat.py','app/chat/index.html','app/chat/chat.css','app/chat/chat.js','bin/claude-gpt-chat.cmd',
      'app/gpt_cache_optimizer.py','app/gpt_status.py','app/login_hook.py','app/proxy_runner.py',
      'app/start-litellm.ps1','bin/claude-bat.bat','bin/claude-gpt-login.cmd','bin/claude-gpt.cmd'
    )
    foreach($name in $files){
        $entry=$archive.CreateEntry($name)
        $entry.LastWriteTime=[DateTimeOffset]::Parse('2026-01-01T00:00:00Z')
        $sink=$entry.Open()
        try {
            $bytes=[IO.File]::ReadAllBytes((Join-Path $root $name))
            $sink.Write($bytes,0,$bytes.Length)
        } finally { $sink.Dispose() }
    }
} finally {$archive.Dispose()}
$name=if($Preview){'Preview.exe'}else{'OpenCodex-Setup.exe'}
[string[]]$flags=if($Preview){@('/target:exe','/define:PREVIEW')}else{@('/target:winexe')}
$out=Join-Path $build $name
$refs=@('System.Xaml.dll','System.IO.Compression.dll','System.IO.Compression.FileSystem.dll','Microsoft.CSharp.dll',
        'WPF\PresentationFramework.dll','WPF\WindowsBase.dll','WPF\PresentationCore.dll') | ForEach-Object { "/reference:$fx\$_" }
Push-Location $PSScriptRoot
try {
    & "$fx\csc.exe" /nologo /codepage:65001 /optimize+ /platform:x64 @flags @refs "/out:$out" "/resource:$zip,Payload.zip" "/win32icon:$icon" "/resource:$icon,ClaudeGPT.ico" "/resource:$fox,fox.png" /resource:Wizard.xaml,Wizard.xaml /win32manifest:manifest.xml Setup.cs Engine.cs Preview.cs
    if($LASTEXITCODE -ne 0){throw 'Compilation failed'}
} finally {Pop-Location}
if($Preview){
    & $out $build
    if($LASTEXITCODE -ne 0){throw 'Preview failed'}
}
if(-not $Preview){
    Copy-Item -LiteralPath $out -Destination (Join-Path $build 'ClaudeGPT-Setup.exe') -Force
    $sum=(Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash.ToLowerInvariant()
    @("$sum  OpenCodex-Setup.exe","$sum  ClaudeGPT-Setup.exe") | Set-Content -LiteralPath (Join-Path $build 'SHA256SUMS.txt') -Encoding Ascii
}
Get-FileHash $out | Format-Table Hash
