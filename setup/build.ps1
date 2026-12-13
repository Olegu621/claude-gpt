param([switch]$Preview)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$build=Join-Path $root 'build'
New-Item -ItemType Directory -Force $build | Out-Null
Add-Type -AssemblyName System.Drawing
$icon=Join-Path $build 'ClaudeGPT.ico'
$bitmap=[Drawing.Bitmap]::new(64,64)
$g=[Drawing.Graphics]::FromImage($bitmap)
$g.SmoothingMode=[Drawing.Drawing2D.SmoothingMode]::AntiAlias
$bg=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#103F33'))
$pen=[Drawing.Pen]::new([Drawing.ColorTranslator]::FromHtml('#B1F2C7'),5.5)
$pen.StartCap=$pen.EndCap=[Drawing.Drawing2D.LineCap]::Round
foreach($x in 2,36){foreach($y in 2,36){$g.FillEllipse($bg,$x,$y,26,26)}}
$g.FillRectangle($bg,15,2,34,60)
$g.FillRectangle($bg,2,15,60,34)
$g.DrawLine($pen,16,21,28,32)
$g.DrawLine($pen,28,32,16,43)
$g.DrawLine($pen,35,43,48,43)
$g.Dispose()
$icoObject=[Drawing.Icon]::FromHandle($bitmap.GetHicon())
$stream=[IO.File]::Create($icon)
try { $icoObject.Save($stream) } finally { $stream.Dispose();$icoObject.Dispose();$pen.Dispose();$bg.Dispose();$bitmap.Dispose() }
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
$name=if($Preview){'Preview.exe'}else{'ClaudeGPT-Setup.exe'}
[string[]]$flags=if($Preview){@('/target:exe','/define:PREVIEW')}else{@('/target:winexe')}
$out=Join-Path $build $name
$refs=@('System.Xaml.dll','System.IO.Compression.dll','System.IO.Compression.FileSystem.dll','Microsoft.CSharp.dll',
        'WPF\PresentationFramework.dll','WPF\WindowsBase.dll','WPF\PresentationCore.dll') | ForEach-Object { "/reference:$fx\$_" }
Push-Location $PSScriptRoot
try {
    & "$fx\csc.exe" /nologo /codepage:65001 /optimize+ /platform:x64 @flags @refs "/out:$out" "/resource:$zip,Payload.zip" "/win32icon:$icon" "/resource:$icon,ClaudeGPT.ico" /resource:Wizard.xaml,Wizard.xaml /win32manifest:manifest.xml Setup.cs Engine.cs Preview.cs
    if($LASTEXITCODE -ne 0){throw 'Compilation failed'}
} finally {Pop-Location}
if($Preview){
    & $out $build
    if($LASTEXITCODE -ne 0){throw 'Preview failed'}
}
Get-FileHash $out | Format-Table Hash
