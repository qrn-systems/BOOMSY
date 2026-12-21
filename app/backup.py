# -*- coding: utf-8 -*-
"""Sauvegarde complète de Boomsy dans un seul fichier, et restauration sur ce PC ou un autre.

Le fichier .boomsybackup est un zip qui contient :
  - manifest.json : format, version, date ;
  - config.json   : tout le board, les dossiers, presets, combos, raccourcis et réglages ;
  - sons/...      : tout le dossier des sons, plus les sons du board rangés ailleurs.

Les chemins des sons sont écrits relatifs à l'archive (« sons/xxx.mp3 ») : à la restauration,
ils sont remis sur le dossier des sons du PC, quel que soit le nom d'utilisateur Windows.
"""
from i18n import _
import datetime
import hashlib
import json
import os
import posixpath
import re
import shutil
import zipfile

FORMAT = "boomsy-backup"
VERSION = 1
EXT = ".boomsybackup"
EXTS = (EXT,)
AUDIO_EXT = (".mp3", ".wav", ".ogg", ".flac", ".m4a", ".opus", ".aac")
SKIP_SUFFIX = (".tmp", ".part")
# Propres à ce PC : ni copiés dans la sauvegarde, ni écrasés à la restauration.
# (le jeton de la télécommande donne accès au board depuis le réseau, celui de l'extension Boomsy Clip
#  permet d'envoyer des sons sans passer par « Autoriser » : ils ne quittent pas le PC)
LOCAL_KEYS = ("remote_token", "remote_ip", "ext_token", "ext_paired")
MAX_TOTAL = 8 * 1024 ** 3          # 8 Go de sons au plus
MAX_FILE = 500 * 1024 ** 2         # 500 Mo par son au plus


def _safe(name):
    name = re.sub(r'[^\w.\- ]', "_", name)[:80].strip()
    return name or "son"


def _key(path):
    return os.path.normcase(os.path.abspath(path))


def _audio_files(sounds_dir):
    """Tous les sons du dossier des sons : [(chemin, chemin relatif avec des /)]."""
    out = []
    for root, dirs, files in os.walk(sounds_dir):
        dirs.sort()
        for fn in sorted(files):
            if fn.endswith(SKIP_SUFFIX) or not fn.lower().endswith(AUDIO_EXT):
                continue
            p = os.path.join(root, fn)
            out.append((p, os.path.relpath(p, sounds_dir).replace(os.sep, "/")))
    return out


def plan_backup(cfg, sounds_dir):
    """Prépare la sauvegarde sans rien écrire : (fichiers [(chemin, nom dans le zip)], config à écrire)."""
    files = []
    arc_of = {}         # chemin normalisé -> nom dans le zip
    used = set()
    for p, rel in _audio_files(sounds_dir):
        arc = "sons/" + rel
        arc_of[_key(p)] = arc
        used.add(arc.lower())
        files.append((p, arc))
    data = json.loads(json.dumps(cfg, ensure_ascii=False))      # copie profonde, sérialisable
    for k in LOCAL_KEYS:
        data.pop(k, None)
    for fav in data.get("favorites") or []:
        if not isinstance(fav, dict):
            continue
        p = fav.get("file")
        if not isinstance(p, str) or not p or not os.path.isfile(p):
            fav["file"] = None          # le son sera re-téléchargé depuis son lien s'il en a un
            continue
        k = _key(p)
        arc = arc_of.get(k)
        if arc is None:                 # son du board rangé hors du dossier des sons
            base = _safe(os.path.basename(p))
            arc, n = "sons/externes/" + base, 1
            while arc.lower() in used:
                n += 1
                arc = f"sons/externes/{n}_{base}"
            used.add(arc.lower())
            arc_of[k] = arc
            files.append((p, arc))
        fav["file"] = arc
    return files, data


def create_backup(path, cfg, sounds_dir, app_version, progress=None):
    """Écrit la sauvegarde dans `path`. Retourne {"sounds": n, "favorites": n, "bytes": taille}.

    Le fichier est d'abord écrit à côté (.part) : une sauvegarde interrompue n'écrase pas l'ancienne."""
    files, data = plan_backup(cfg, sounds_dir)
    total = sum(os.path.getsize(p) for p, _a in files) or 1
    done = 0
    manifest = {"format": FORMAT, "version": VERSION, "app": f"Boomsy {app_version}",
                "created": datetime.datetime.now().isoformat(timespec="seconds"),
                "sounds": len(files), "favorites": len(data.get("favorites") or [])}
    tmp = path + ".part"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            z.writestr("config.json", json.dumps(data, ensure_ascii=False, indent=2))
            for p, arc in files:
                # les sons sont déjà compressés (MP3…) : on les range tels quels, c'est bien plus rapide
                z.write(p, arc, compress_type=zipfile.ZIP_STORED)
                done += os.path.getsize(p)
                if progress:
                    progress(done / total)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return {"sounds": len(files), "favorites": manifest["favorites"], "bytes": os.path.getsize(path)}


def _invalid():
    return ValueError(_("Ce fichier n'est pas une sauvegarde Boomsy valide."))


def _clean_arc(name):
    """Nom d'un son dans le zip -> chemin relatif sûr sous « sons/ », ou None."""
    if not isinstance(name, str) or "\\" in name or ":" in name or "\x00" in name:
        return None
    norm = posixpath.normpath(name)
    if norm != name or not norm.startswith("sons/") or norm.startswith("/"):
        return None
    parts = norm.split("/")[1:]
    if not parts or any(p in ("", ".", "..") for p in parts):
        return None
    if not norm.lower().endswith(AUDIO_EXT):
        return None
    return "/".join(parts)


def read_manifest(path):
    """Vérifie le fichier et renvoie son manifeste (pour l'afficher avant de restaurer)."""
    try:
        with zipfile.ZipFile(path) as z:
            manifest = json.loads(z.read("manifest.json").decode("utf-8"))
            if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:
                raise _invalid()
            if not isinstance(manifest.get("version"), int) or manifest["version"] > VERSION:
                raise ValueError(_("Cette sauvegarde vient d'une version plus récente de Boomsy : mets Boomsy à jour pour la restaurer."))
            return manifest
    except (zipfile.BadZipFile, OSError, KeyError, UnicodeDecodeError, json.JSONDecodeError):
        raise _invalid()


def _sha1_file(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _extract(z, info, dst):
    tmp = dst + ".part"
    h = hashlib.sha1()
    with z.open(info) as fi, open(tmp, "wb") as fo:
        for c in iter(lambda: fi.read(1 << 20), b""):
            h.update(c)
            fo.write(c)
    os.replace(tmp, dst)
    return h.hexdigest()


def _zip_sha1(z, info):
    h = hashlib.sha1()
    with z.open(info) as fi:
        for c in iter(lambda: fi.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def restore_backup(path, sounds_dir, current_cfg=None, progress=None):
    """Remet les sons dans `sounds_dir` et renvoie (config restaurée, statistiques).

    Les sons déjà présents à l'identique ne sont pas recopiés ; un son différent qui porte le même
    nom est rangé à côté sous un autre nom. Rien n'est supprimé du dossier des sons.
    La config n'est pas écrite ici : c'est à l'app de l'enregistrer puis de redémarrer."""
    read_manifest(path)
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise _invalid()
    stats = {"written": 0, "kept": 0, "missing": 0}
    with z:
        try:
            data = json.loads(z.read("config.json").decode("utf-8"))
        except Exception:
            raise _invalid()
        if not isinstance(data, dict) or not isinstance(data.get("favorites", []), list):
            raise _invalid()
        members = []
        for info in z.infolist():
            if info.is_dir() or not info.filename.startswith("sons/"):
                continue
            rel = _clean_arc(info.filename)
            if rel is None or info.file_size > MAX_FILE:
                continue
            members.append((info, rel))
        need = sum(i.file_size for i, _r in members)
        if need > MAX_TOTAL:
            raise ValueError(_("Cette sauvegarde est trop grosse pour être restaurée."))
        os.makedirs(sounds_dir, exist_ok=True)
        try:
            free = shutil.disk_usage(sounds_dir).free
        except OSError:
            free = None
        if free is not None and need > free:
            raise ValueError(_("Pas assez de place sur le disque pour restaurer tes sons."))
        dest = {}           # nom dans le zip -> chemin sur ce PC
        total = need or 1
        done = 0
        for info, rel in members:
            dst = os.path.join(sounds_dir, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.isfile(dst):
                if os.path.getsize(dst) == info.file_size and _sha1_file(dst) == _zip_sha1(z, info):
                    stats["kept"] += 1
                    dest[info.filename] = dst
                    done += info.file_size
                    if progress:
                        progress(done / total)
                    continue
                root, ext = os.path.splitext(dst)
                n = 2
                while os.path.exists(f"{root}-{n}{ext}"):
                    n += 1
                dst = f"{root}-{n}{ext}"
            _extract(z, info, dst)
            stats["written"] += 1
            dest[info.filename] = dst
            done += info.file_size
            if progress:
                progress(done / total)
    for fav in data.get("favorites") or []:
        if not isinstance(fav, dict):
            continue
        arc = fav.get("file")
        fav["file"] = dest.get(arc) if isinstance(arc, str) else None
        if fav["file"] is None and not fav.get("url"):
            stats["missing"] += 1       # ni fichier ni lien pour le re-télécharger
    for k in LOCAL_KEYS:
        data.pop(k, None)
        if current_cfg and k in current_cfg:
            data[k] = current_cfg[k]
    return data, stats


def default_name():
    return f"Boomsy-{_('sauvegarde')}-{datetime.date.today().isoformat()}{EXT}"
