# Vérifie qu'un .exe est signé par le certificat QRN Systems épinglé dans app/updater.py
# (les mêmes règles que l'app applique avant d'installer une mise à jour).
# Usage : ci/verify-signature.ps1 -File chemin.exe
#         ci/verify-signature.ps1 -Pfx cert.pfx -Password ...   (vérifie le certificat avant de signer)
param([string]$File, [string]$Pfx, [string]$Password)
$ErrorActionPreference = "Stop"

$updater = Get-Content -Raw -Encoding utf8 (Join-Path $PSScriptRoot "..\app\updater.py")
$block = [regex]::Match($updater, "PINNED_THUMBPRINTS\s*=\s*\{([^}]*)\}").Groups[1].Value
$pinned = @([regex]::Matches($block, '"([0-9A-Fa-f]{40})"') | ForEach-Object { $_.Groups[1].Value.ToUpper() })
if (-not $pinned) { throw "Aucune empreinte épinglée trouvée dans app/updater.py" }

if ($Pfx) {
  $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($Pfx, $Password)
  $thumb = $cert.Thumbprint.ToUpper()
  Write-Host "Certificat fourni : $($cert.Subject) / $thumb / expire le $($cert.NotAfter)"
  if ($pinned -notcontains $thumb) {
    throw "Ce certificat n'est pas celui épinglé dans Boomsy ($($pinned -join ', ')). Les apps refuseraient la mise à jour."
  }
  if (-not $cert.HasPrivateKey) { throw "Le .pfx ne contient pas la clé privée" }
  exit 0
}

$s = Get-AuthenticodeSignature -LiteralPath $File
$c = $s.SignerCertificate
$thumb = if ($c) { $c.Thumbprint.ToUpper() } else { "" }
Write-Host "$File : statut $($s.Status), empreinte $thumb, horodatage : $(if ($s.TimeStamperCertificate) { 'oui' } else { 'non' })"
# Mêmes règles que verify_signature() dans app/updater.py
if ($s.Status -in @("HashMismatch", "NotSigned", "Incompatible") -or -not $thumb) { throw "Signature absente ou fichier modifié" }
if ($pinned -notcontains $thumb) { throw "Signé avec un autre certificat que celui épinglé dans Boomsy" }
if ($s.Status -notin @("Valid", "UnknownError", "NotTrusted")) { throw "Statut de signature refusé par Boomsy : $($s.Status)" }
Write-Host "OK : Boomsy acceptera ce fichier."
