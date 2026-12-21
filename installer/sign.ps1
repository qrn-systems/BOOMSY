# Signe un .exe en place avec le certificat QRN Systems (Authenticode SHA-256), sous Windows avec signtool.
# Équivalent Windows de sign.sh, utilisé par le workflow de publication (.github/workflows/release.yml).
# Usage : sign.ps1 fichier.exe
# Variables : QRN_PFX (chemin du .pfx), QRN_PASS (mot de passe), QRN_TSA (serveur d'horodatage, facultatif)
param([Parameter(Mandatory = $true)][string]$File)
$ErrorActionPreference = "Stop"

if (-not $env:QRN_PFX -or -not (Test-Path $env:QRN_PFX)) { throw "Certificat introuvable (variable QRN_PFX)" }
if (-not $env:QRN_PASS) { throw "Mot de passe du certificat absent (variable QRN_PASS)" }

$signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
  Sort-Object { [version]$_.Directory.Parent.Name } -Descending | Select-Object -First 1
if (-not $signtool) { throw "signtool.exe introuvable (Windows SDK)" }

$sargs = @("sign", "/fd", "sha256", "/f", $env:QRN_PFX, "/p", $env:QRN_PASS,
          "/d", "Boomsy", "/du", "https://github.com/qrn-systems/Boomsy")
if ($env:QRN_TSA) { $sargs += @("/tr", $env:QRN_TSA, "/td", "sha256") }
$sargs += $File

# Le serveur d'horodatage est parfois indisponible quelques secondes : on réessaie.
for ($i = 1; $i -le 4; $i++) {
  & $signtool.FullName @sargs
  if ($LASTEXITCODE -eq 0) { Write-Host "Signé : $File"; exit 0 }
  Write-Host "Échec de la signature (essai $i), nouvel essai…"
  Start-Sleep -Seconds (5 * $i)
}
throw "Impossible de signer $File"
