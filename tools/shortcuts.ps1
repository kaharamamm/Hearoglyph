# Puts Hearoglyph, run from this folder, on the desktop and in the Start menu. -Remove takes them away.
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\pythonw.exe'
if (-not $Remove -and -not (Test-Path $py)) { throw "No Python environment in $root\.venv" }
$shell = New-Object -ComObject WScript.Shell
foreach ($place in 'Desktop', 'Programs') {
    $l = Join-Path ([Environment]::GetFolderPath($place)) 'Hearoglyph.lnk'
    if ($Remove) { if (Test-Path $l) { Remove-Item $l; "Removed $l" }; continue }
    $s = $shell.CreateShortcut($l)
    $s.TargetPath = $py; $s.Arguments = "`"$root\run.pyw`""; $s.WorkingDirectory = $root
    $s.IconLocation = "$root\assets\hearoglyph.ico"; $s.Description = 'Hearoglyph'; $s.Save()
    $l
}
