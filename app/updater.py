# -*- coding: utf-8 -*-
"""Mises à jour de Boomsy via GitHub Releases (qrn-systems/Boomsy).

Sécurité :
- le Setup téléchargé doit être signé par le certificat QRN Systems (empreinte épinglée) : le nom
  « QRN Systems » seul ne suffit pas, une autre société peut porter le même nom ;
- sous Windows, le fichier est verrouillé (plus de modification ni de remplacement possible) avant la
  vérification, et le reste jusqu'au lancement de l'installation ;
- si GitHub fournit l'empreinte SHA-256 du fichier, elle est vérifiée aussi ;
- la taille doit correspondre exactement.
"""
from i18n import _
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

import requests

import winpaths

# Dépôt PUBLIC des Releases. Les Boomsy déjà installés interrogent ce nom : il doit rester public,
# c'est aussi là qu'est publié le code open source (voir docs/DEPOT-PRIVE.md).
GITHUB_REPO = "qrn-systems/Boomsy"
API_LATEST = os.environ.get("BOOMSY_UPDATE_API") or f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{GITHUB_REPO}/releases/latest"
# Setup de Boomsy joint à la Release
ASSET_RE = re.compile(r"^Boomsy-Setup-.*\.exe$", re.I)

# Empreintes SHA-1 des certificats de signature QRN Systems autorisés
PINNED_THUMBPRINTS = {
    "1E3D27ACFFA1ABE1D35247DEBB393CC8A3870186",   # QRN Systems (auto-signé, expire 12/2031)
}

_HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "Boomsy-Updater"}


class UpdateError(Exception):
    pass


def parse_version(v):
    """'v3.2.0' -> (3, 2, 0). Les suffixes (-rc…) sont ignorés."""
    nums = re.findall(r"\d+", (v or "").split("-")[0])
    t = tuple(int(n) for n in nums[:4]) or (0,)
    return t + (0,) * (3 - len(t)) if len(t) < 3 else t


def is_newer(remote, local):
    return parse_version(remote) > parse_version(local)


FR_MARK = "<!-- boomsy:fr -->"


def notes_for(body, lang):
    """Nouveautés dans la langue de l'app : la Release contient l'anglais, puis le français après FR_MARK
    (dans un bloc <details> repliable sur GitHub). Une ancienne Release sans repère est montrée telle quelle."""
    body = (body or "").strip()
    if FR_MARK not in body:
        return body
    en, fr = body.split(FR_MARK, 1)
    en = en.rstrip()
    i = en.rfind("<details>")
    if i >= 0:
        en = en[:i].rstrip()
    fr = fr.replace("</details>", "").strip()
    return (fr if lang == "fr" else en) or body


def check(current_version, timeout=10):
    """Retourne None si à jour, sinon un dict décrivant la mise à jour."""
    r = requests.get(API_LATEST, headers=_HEADERS, timeout=timeout)
    if r.status_code == 404:
        return None  # pas encore de release publiée
    r.raise_for_status()
    rel = r.json()
    if rel.get("draft") or rel.get("prerelease"):
        return None
    tag = rel.get("tag_name") or rel.get("name") or ""
    if not is_newer(tag, current_version):
        return None
    asset = next((a for a in rel.get("assets", []) if ASSET_RE.match(a.get("name", ""))), None)
    if asset is None:
        return None
    digest = asset.get("digest") or ""
    sha = digest.split(":", 1)[1].lower() if digest.lower().startswith("sha256:") else None
    return {
        "version": ".".join(str(x) for x in parse_version(tag)),
        "tag": tag,
        "title": rel.get("name") or tag,
        "notes": (rel.get("body") or "").strip(),
        "url": asset.get("browser_download_url"),
        "name": asset.get("name"),
        "size": int(asset.get("size") or 0),
        "sha256": sha,
        "page": rel.get("html_url") or RELEASES_PAGE,
        "date": (rel.get("published_at") or "")[:10],
    }


def download(info, progress=None, cancelled=lambda: False):
    """Télécharge le Setup dans %TEMP%\\Boomsy-update. progress(reçu, total)."""
    folder = os.path.join(tempfile.gettempdir(), "Boomsy-update")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, os.path.basename(info["name"]))
    part = path + ".part"
    h = hashlib.sha256()
    got = 0
    with requests.get(info["url"], headers={"User-Agent": "Boomsy-Updater"}, stream=True, timeout=30) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length") or info.get("size") or 0)
        with open(part, "wb") as f:
            for chunk in r.iter_content(256 * 1024):
                if cancelled():
                    raise UpdateError(_("Téléchargement annulé"))
                if not chunk:
                    continue
                f.write(chunk)
                h.update(chunk)
                got += len(chunk)
                if progress:
                    progress(got, total)
    if info.get("size") and got != info["size"]:
        os.remove(part)
        raise UpdateError(_("Fichier incomplet (taille incorrecte). Réessaie plus tard."))
    if info.get("sha256") and h.hexdigest().lower() != info["sha256"]:
        os.remove(part)
        raise UpdateError(_("Le fichier téléchargé est corrompu (empreinte SHA-256 différente)."))
    os.replace(part, path)
    return path


def _authenticode(path):
    """(statut, empreinte, sujet) via PowerShell Get-AuthenticodeSignature."""
    ps = ("$s = Get-AuthenticodeSignature -LiteralPath $env:BOOMSY_FILE; "
          "$c = $s.SignerCertificate; "
          "Write-Output ($s.Status.ToString() + '|' + $(if ($c) { $c.Thumbprint } else { '' }) + '|' + $(if ($c) { $c.Subject } else { '' }))")
    env = dict(os.environ, BOOMSY_FILE=path)
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    out = subprocess.run([winpaths.powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                         capture_output=True, text=True, timeout=60, env=env, creationflags=flags)
    line = (out.stdout or "").strip().splitlines()[-1] if out.stdout.strip() else ""
    parts = (line.split("|") + ["", "", ""])[:3]
    return parts[0], parts[1].upper(), parts[2]


def _dn_fields(subject):
    """'CN=A, O="B, Inc.", C=FR' -> [('CN', 'A'), ('O', 'B, Inc.'), ('C', 'FR')]."""
    fields, cur, quoted = [], "", False
    for ch in subject or "":
        if ch == '"':
            quoted = not quoted
            cur += ch
        elif ch in ",+" and not quoted:
            fields.append(cur)
            cur = ""
        else:
            cur += ch
    fields.append(cur)
    out = []
    for f in fields:
        if "=" in f:
            k, v = f.split("=", 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] == '"':
                v = v[1:-1].replace('""', '"')
            out.append((k.strip().upper(), v))
    return out



_LOCKS = {}     # chemin -> handle Windows qui empêche de modifier le Setup vérifié


def _lock_file(path):
    """Ouvre le fichier en interdisant aux autres programmes de l'écrire, le renommer ou le supprimer
    (même son dossier ne peut plus être renommé). Garde le handle jusqu'à la fin de Boomsy."""
    if os.name != "nt" or path in _LOCKS:
        return
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING = 0x80000000, 0x00000001, 3
    h = k32.CreateFileW(os.path.abspath(path), GENERIC_READ, FILE_SHARE_READ, None, OPEN_EXISTING, 0, None)
    if h in (None, wintypes.HANDLE(-1).value):
        raise UpdateError(_("Impossible de vérifier la signature du fichier ({a0}).",
                            a0=("verrou %d" % ctypes.get_last_error())))
    _LOCKS[path] = h


def verify_signature(path, checker=_authenticode):
    """Vérifie que le Setup est signé par QRN Systems et non modifié. Lève UpdateError sinon.
    Sous Windows, le fichier reste verrouillé après la vérification : launch_installer lance bien ce fichier-là."""
    _lock_file(path)
    try:
        return _check(path, checker)
    except BaseException:
        _unlock_file(path)          # fichier refusé : il pourra être supprimé ou retéléchargé
        raise


def _unlock_file(path):
    h = _LOCKS.pop(path, None)
    if h is not None:
        import ctypes
        ctypes.windll.kernel32.CloseHandle(h)


def _check(path, checker):
    try:
        status, thumb, subject = checker(path)
    except Exception as ex:
        raise UpdateError(_('Impossible de vérifier la signature du fichier ({a0}).', a0=(ex)))
    if status in ("HashMismatch", "NotSigned", "Incompatible", "") or not thumb:
        raise UpdateError(_("Le fichier téléchargé n'est pas signé par QRN Systems ou a été modifié. "
                          "Mise à jour bloquée par sécurité."))
    if thumb in PINNED_THUMBPRINTS and status in ("Valid", "UnknownError", "NotTrusted"):
        return True
    raise UpdateError(_("Le fichier téléchargé n'est pas signé par QRN Systems. Mise à jour bloquée par sécurité."))


def launch_installer(path):
    """Lance le Setup (demande les droits admin) en mode mise à jour silencieuse + relance de Boomsy."""
    args = "/S /RELAUNCH"
    if os.name == "nt":
        if path not in _LOCKS:          # jamais vérifié (ou plus verrouillé) : on vérifie maintenant
            verify_signature(path)
        import ctypes
        rc = ctypes.windll.shell32.ShellExecuteW(None, "open", path, args, os.path.dirname(path), 1)
        if rc <= 32:
            if rc == 5:
                raise UpdateError(_("Installation annulée (autorisation administrateur refusée)."))
            raise UpdateError(_("Impossible de lancer l'installation (code {a0}).", a0=(rc)))
    else:
        subprocess.Popen([path] + args.split())
