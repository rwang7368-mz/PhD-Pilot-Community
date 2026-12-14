$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$compiler="$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
New-Item -ItemType Directory -Force dist | Out-Null
git archive --format=zip -o dist/project.zip HEAD app LICENSE licenses THIRD_PARTY_NOTICES.md PRIVACY.md portable/windows.lock
if ($LASTEXITCODE) { throw 'git archive failed' }
& $compiler /nologo /target:exe /platform:x64 /optimize+ /debug- /win32icon:app\10-rocket.ico /resource:dist\project.zip,project /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll /reference:System.Windows.Forms.dll /out:dist\PhD-Pilot-Community.exe portable\Launcher.cs
if ($LASTEXITCODE) { throw 'compile failed' }
Get-FileHash dist\PhD-Pilot-Community.exe
