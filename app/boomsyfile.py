# -*- coding: utf-8 -*-
"""Fichiers .boomsy : un board partageable (sons + noms + dossiers + volumes + découpes)."""
from i18n import _
import hashlib
import json
import os
import re
import uuid
import zipfile

FORMAT = "boomsy-board"
EXT = ".boomsy"
EXTS = (EXT,)
MAX_TOTAL = 400 * 1024 * 1024     # 400 Mo
MAX_FILE = 60 * 1024 * 1024       # 60 Mo par son
AUDIO_EXT = (".mp3", ".wav", ".ogg", ".flac", ".m4a")


def _safe(name):
    name = re.sub(r'[^\w.\- ]', "_", name)[:80]
    return name or "son"


def clean_trim(trim):
    """[début, fin] en secondes (fin peut être None), ou None si la valeur est inutilisable."""
    if not isinstance(trim, (list, tuple)) or len(trim) != 2:
        return None
    a, b = trim
    if isinstance(a, bool) or not isinstance(a, (int, float)) or a != a or a < 0 or a > 3600:
        return None
    if b is not None:
        if isinstance(b, bool) or not isinstance(b, (int, float)) or b != b or b <= a or b > 3600:
            return None
        b = float(b)
    return [float(a), b]


def clean_gain(g):
    try:
        g = float(g)
    except Exception:
        return 1.0
    if g != g:          # NaN
        return 1.0
    return max(0.0, min(3.0, g))


PLAY_MODES = ("restart", "overlap", "solo")
N_COLORS = 10       # nombre de dégradés de pads (widgets.PAD_GRADIENTS)


def clean_look(f):
    """Nettoie sur place l'apparence et le mode de lecture d'un son (config ou fichier .boomsy)."""
    e = f.get("emoji")
    f["emoji"] = e.strip()[:8] if isinstance(e, str) and e.strip() else None
    c = f.get("color")
    f["color"] = c if isinstance(c, int) and not isinstance(c, bool) and 0 <= c < N_COLORS else None
    f["mode"] = f.get("mode") if f.get("mode") in PLAY_MODES else "restart"
    f["loop"] = f.get("loop") is True
    ed = clean_edits(f.get("edits"))
    if ed:
        f["edits"] = ed
    else:
        f.pop("edits", None)
    return f


EDIT_SPEEDS = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
EDIT_FX = ("echo", "reverb", "hall", "phone", "radio", "bass", "earrape")       # mêmes listes que engine.py
EDIT_REPEAT = ("stutter", 2, 3, 4)


def _num(v, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        return None
    return max(lo, min(hi, float(v)))


def clean_edits(ed):
    """Retouches d'un son (fondus, vitesse, inversion, effet voix) ; None si aucune."""
    if not isinstance(ed, dict):
        return None
    out = {}
    for k, hi in (("fade_in", 5.0), ("fade_out", 10.0)):
        v = _num(ed.get(k), 0.0, hi)
        if v:
            out[k] = round(v, 3)
    sp = _num(ed.get("speed"), 0.5, 2.0)
    if sp and sp in EDIT_SPEEDS and sp != 1.0:
        out["speed"] = sp
    if ed.get("reverse") is True:
        out["reverse"] = True
    if isinstance(ed.get("voice"), str) and ed["voice"].strip():
        out["voice"] = ed["voice"][:40]
    st = _num(ed.get("pitch"), -12, 12)
    if st and round(st) != 0:
        out["pitch"] = int(round(st))
    g = _num(ed.get("gain_db"), -24, 12)
    if g and abs(g) >= 0.1:
        out["gain_db"] = round(g, 1)
    if ed.get("normalize") is True:
        out["normalize"] = True
    if ed.get("fx") in EDIT_FX:
        out["fx"] = ed["fx"]
    rp = ed.get("repeat")
    if rp in EDIT_REPEAT and rp != 1:
        out["repeat"] = rp
    return out or None


def export_board(path, favorites, app_version, board_name="Mon board"):
    used = {}
    by_src = {}         # un même fichier (ex. deux découpes d'un son) n'est mis qu'une fois dans le .boomsy
    sounds = []
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for fav in favorites:
            f = fav.get("file")
            if not f or not os.path.exists(f):
                continue
            src = os.path.normcase(os.path.abspath(f))
            arc = by_src.get(src)
            if arc is None:
                base = _safe(os.path.basename(f))
                arc = f"sons/{base}"
                n = 1
                while arc in used:
                    n += 1
                    arc = f"sons/{n}_{base}"
                used[arc] = True
                by_src[src] = arc
                z.write(f, arc)
            sounds.append({"name": fav.get("name", base), "folder": fav.get("folder") or "",
                           "gain": fav.get("gain", 1.0), "trim": fav.get("trim"), "url": fav.get("url"),
                           "emoji": fav.get("emoji"), "color": fav.get("color"),
                           "mode": fav.get("mode", "restart"), "loop": bool(fav.get("loop")),
                           "edits": fav.get("edits"),
                           "file": arc})
        z.writestr("board.json", json.dumps({"format": FORMAT, "version": 1, "app": f"Boomsy {app_version}",
                                             "name": board_name, "sounds": sounds}, ensure_ascii=False, indent=2))
    return len(sounds)


def _sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def import_board(path, sounds_dir, existing, validate=None):
    """Retourne (nouveaux_favoris, nb_ignorés). `existing` = favoris actuels (pour éviter les doublons).

    Un son est ignoré seulement s'il est déjà dans le board avec la même découpe : deux découpes
    d'un même fichier sont bien importées toutes les deux (et partagent le fichier)."""
    files = {}          # empreinte -> chemin local déjà présent
    have = set()        # (empreinte, découpe) déjà dans le board
    for f in existing:
        p = f.get("file")
        if p and os.path.exists(p):
            try:
                h = _sha1(p)
            except Exception:
                continue
            files.setdefault(h, p)
            have.add((h, json.dumps(clean_trim(f.get("trim")))))
    out, skipped = [], 0
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise ValueError(_("Ce fichier n'est pas un board Boomsy valide."))
    with z:
        try:
            meta = json.loads(z.read("board.json").decode("utf-8"))
        except Exception:
            raise ValueError(_("Ce fichier n'est pas un board Boomsy valide."))
        if not isinstance(meta, dict) or meta.get("format") != FORMAT or not isinstance(meta.get("sounds", []), list):
            raise ValueError(_("Ce fichier n'est pas un board Boomsy valide."))
        total = sum(i.file_size for i in z.infolist())
        if total > MAX_TOTAL:
            raise ValueError(_("Ce board est trop gros (plus de 400 Mo)."))
        names = set(z.namelist())
        read = {}       # nom dans le zip -> (empreinte, chemin local) pour ce board
        for s in meta.get("sounds", []):
            if not isinstance(s, dict):
                skipped += 1
                continue
            arc = s.get("file", "")
            if not isinstance(arc, str) or arc not in names or not arc.lower().endswith(AUDIO_EXT):
                skipped += 1
                continue
            trim = clean_trim(s.get("trim"))
            if arc in read:
                h, dst = read[arc]
            else:
                info = z.getinfo(arc)
                if info.file_size > MAX_FILE:
                    skipped += 1
                    continue
                try:
                    data = z.read(arc)
                except Exception:
                    skipped += 1
                    continue
                h = hashlib.sha1(data).hexdigest()
                dst = files.get(h)
                if dst is None:
                    ext = os.path.splitext(arc)[1].lower()
                    dst = os.path.join(sounds_dir, f"imp_{h[:10]}{ext}")
                    with open(dst, "wb") as fo:
                        fo.write(data)
                    if validate:
                        try:
                            validate(dst)
                        except Exception:
                            os.remove(dst)
                            skipped += 1
                            continue
                    files[h] = dst
                read[arc] = (h, dst)
            key = (h, json.dumps(trim))
            if key in have:
                skipped += 1
                continue
            have.add(key)
            gain = clean_gain(s.get("gain", 1.0))
            out.append({"id": uuid.uuid4().hex[:10], "name": str(s.get("name") or "Son")[:80],
                        "folder": (s.get("folder") if isinstance(s.get("folder"), str) else "")[:40], "url": s.get("url") if isinstance(s.get("url"), str) else None,
                        "file": dst, "hotkey": None, "gain": gain, "trim": trim,
                        **clean_look({k: s.get(k) for k in ("emoji", "color", "mode", "loop", "edits")})})
    return out, skipped
