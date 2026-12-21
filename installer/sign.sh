#!/bin/bash
# Signe un .exe en place avec le certificat QRN Systems (Authenticode SHA-256)
# Usage : sign.sh fichier.exe    (PFX et mot de passe : variables QRN_PFX / QRN_PASS, sinon dossier cert/)
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
PFX="${QRN_PFX:-$DIR/cert/qrn-systems.pfx}"
PASS="${QRN_PASS:-$(cat "$DIR/cert/mot-de-passe.txt")}"
F="$1"
osslsigncode sign -pkcs12 "$PFX" -pass "$PASS" -h sha256 -n "Boomsy" -i "https://github.com/qrn-systems/Boomsy" \
  ${QRN_TSA:+-ts "$QRN_TSA"} -in "$F" -out "$F.signed" >/dev/null
mv -f "$F.signed" "$F"
