# -*- coding: utf-8 -*-
"""Assistant VB-Cable : détection, téléchargement depuis le site officiel de VB-Audio et lancement de l'installation."""
from i18n import _
import logging
import os
import platform
import re
import subprocess
import tempfile
import zipfile

import requests

import winpaths

PAGE = "https://vb-audio.com/Cable/"
FALLBACK = "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack46.zip"
_RE = re.compile(r"https?://download\.vb-audio\.com/Download_CABLE/VBCABLE_Driver_Pack(\d+)\.zip", re.I)
_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Boomsy"}


def is_installed(output_device_names):
    return any("CABLE Input" in n or "VB-Audio Virtual" in n for n in output_device_names)


def latest_url():
    try:
        r = requests.get(PAGE, headers=_UA, timeout=15)
        r.raise_for_status()
        found = [(int(m.group(1)), m.group(0)) for m in _RE.finditer(r.text)]
        if found:
            return max(found)[1]
    except Exception as ex:
        logging.getLogger("boomsy").warning("Page VB-Cable illisible (%s) : lien de secours utilisé", ex)
    return FALLBACK


def download(progress=None):
    url = latest_url()
    folder = os.path.join(tempfile.gettempdir(), "Boomsy-vbcable")
    os.makedirs(folder, exist_ok=True)
    zpath = os.path.join(folder, os.path.basename(url))
    with requests.get(url, headers=_UA, stream=True, timeout=30) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        with open(zpath, "wb") as f:
            for c in r.iter_content(128 * 1024):
                f.write(c)
                got += len(c)
                if progress:
                    progress(got, total)
    out = os.path.join(folder, "pack")
    os.makedirs(out, exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            name = os.path.basename(info.filename)      # pas de sous-dossiers : aucun chemin piégé possible
            if not name or info.is_dir():
                continue
            with z.open(info) as src, open(os.path.join(out, name), "wb") as dst:
                dst.write(src.read())
    arch = platform.machine().lower()
    cands = ["VBCABLE_Setup_ARM64.exe"] if "arm" in arch else []
    cands += ["VBCABLE_Setup_x64.exe", "VBCABLE_Setup.exe"]
    for c in cands:
        p = os.path.join(out, c)
        if os.path.exists(p):
            return p
    raise RuntimeError(_("Programme d'installation VB-Cable introuvable dans le téléchargement."))


def verify(path):
    """Le programme doit être signé numériquement par un éditeur de confiance (Windows)."""
    ps = ("$s = Get-AuthenticodeSignature -LiteralPath $env:BOOMSY_FILE; "
          "Write-Output ($s.Status.ToString() + '|' + $(if ($s.SignerCertificate) { $s.SignerCertificate.Subject } else { '' }))")
    env = dict(os.environ, BOOMSY_FILE=path)
    r = subprocess.run([winpaths.powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       capture_output=True, text=True, timeout=60, env=env, creationflags=0x08000000)
    line = (r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else "|"
    status, subject = (line.split("|", 1) + [""])[:2]
    if status != "Valid" or not publisher_ok(subject):
        raise RuntimeError(_("La signature du programme VB-Cable n'est pas valide : installation annulée par sécurité."))
    return subject


# Éditeurs acceptés pour l'installateur VB-Cable (nom du certificat de signature de VB-Audio).
PUBLISHERS = ("vincent burel", "vb-audio")


def publisher_ok(subject):
    """Le certificat (déjà reconnu valide par Windows) doit être celui de VB-Audio, pas n'importe quel éditeur."""
    from updater import _dn_fields
    names = [v.lower() for k, v in _dn_fields(subject) if k in ("CN", "O")]
    return any(p in n for n in names for p in PUBLISHERS)


def launch(path):
    import ctypes
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", path, None, os.path.dirname(path), 1)
    if rc <= 32:
        raise RuntimeError(_("Installation annulée (autorisation administrateur refusée)."))
