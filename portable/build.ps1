param([string]$Inputs, [string]$Python="python")
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$compiler="$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
New-Item -ItemType Directory -Force dist | Out-Null
if ($Inputs) {
    & $Python -B portable/bundle.py $Inputs
    if ($LASTEXITCODE) {throw 'Offline runtime build failed'}
}
if (!(Test-Path dist/offline.zip)) { throw 'Supply the verified offline inputs with -Inputs.' }
$hash=(Get-FileHash dist/offline.zip).Hash
if ($hash -ne 'A6E12C4AE055C0B3FB2BE6D109F162454135452A4219EE21F1A55515D97F2F1E') {throw 'Unverified offline archive'}
('static class Bundle { public const string Sha="'+$hash+'"; }') | Set-Content dist/Bundle.cs -Encoding ascii
git archive --format=zip -o dist/project.zip HEAD app LICENSE licenses THIRD_PARTY_NOTICES.md PRIVACY.md portable/windows.lock
if ($LASTEXITCODE) { throw 'git archive failed' }
& $compiler /nologo /target:winexe /platform:x64 /optimize+ /debug- /win32icon:app\10-rocket.ico /resource:dist\project.zip,project /resource:dist\offline.zip,offline /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll /out:dist\PhD-Pilot-Community-Portable.exe portable\Launcher.cs dist\Bundle.cs
if ($LASTEXITCODE) { throw 'compile failed' }
Get-FileHash dist/PhD-Pilot-Community-Portable.exe
