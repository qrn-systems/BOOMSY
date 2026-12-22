# Lance Boomsy.exe en mode autotest (BOOMSY_SELFTEST) sans écran, attend la fin et vérifie le résultat.
# Usage : ci/smoke-exe.ps1 -Exe chemin\Boomsy.exe -Out dossier-captures [-Platform offscreen] [-Timeout 120]
param(
  [Parameter(Mandatory = $true)][string]$Exe,
  [Parameter(Mandatory = $true)][string]$Out,
  [string]$Platform = "offscreen",
  [int]$Timeout = 120
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$prefix = Join-Path (Resolve-Path $Out) "shot"
$ok = "${prefix}_ok.txt"
Remove-Item -ErrorAction SilentlyContinue $ok
$errLog = Join-Path $env:APPDATA "Boomsy\erreur.log"
Remove-Item -ErrorAction SilentlyContinue $errLog

$env:BOOMSY_SELFTEST = $prefix
$env:QT_QPA_PLATFORM = $Platform
Write-Host "Lancement : $Exe (QT_QPA_PLATFORM=$Platform)"
$p = Start-Process -FilePath $Exe -PassThru
if (-not $p.WaitForExit($Timeout * 1000)) {
  Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
  Write-Host "::error::Boomsy n'a pas terminé son autotest en $Timeout s"
}
Remove-Item Env:BOOMSY_SELFTEST, Env:QT_QPA_PLATFORM

Get-ChildItem $Out | Format-Table Name, Length -AutoSize | Out-String | Write-Host
if (Test-Path $errLog) {
  Write-Host "---- $errLog ----"
  Get-Content $errLog | Write-Host
}
if (-not (Test-Path $ok)) {
  Write-Host "::error::Autotest échoué : $ok absent (code de sortie : $($p.ExitCode))"
  exit 1
}
Write-Host "Autotest OK : $(Get-Content $ok)"
foreach ($n in "splash", "board", "explore", "studio", "settings", "convert", "about") {
  if (-not (Test-Path "${prefix}_$n.png")) { Write-Host "::error::Capture manquante : $n"; exit 1 }
}
exit 0
