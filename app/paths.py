# -*- coding: utf-8 -*-
"""Emplacements des données de Boomsy (et reprise des données de SoundDeck, son ancien nom)."""
import json
import os
import shutil

APP_NAME = "Boomsy"
if os.name == "nt":
    _ROOT = os.environ.get("APPDATA", os.path.expanduser("~"))
    DATA_DIR = os.path.join(_ROOT, APP_NAME)
    OLD_DATA_DIR = os.path.join(_ROOT, "SoundDeck")
else:
    DATA_DIR = os.path.join(os.path.expanduser("~"), ".boomsy")
    OLD_DATA_DIR = os.path.join(os.path.expanduser("~"), ".sounddeck")
SOUNDS_DIR = os.path.join(DATA_DIR, "sons")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
CONFIG_BAK_PATH = os.path.join(DATA_DIR, "config.bak.json")   # copie de la dernière config saine
CONFIG_BAD_PATH = os.path.join(DATA_DIR, "config.bad.json")   # config illisible mise de côté


def _copy_tree(src_dir):
    for root, dirs, files in os.walk(src_dir):
        rel = os.path.relpath(root, src_dir)
        dst = os.path.normpath(os.path.join(DATA_DIR, rel))
        os.makedirs(dst, exist_ok=True)
        for fn in files:
            if fn.endswith((".tmp", ".part")):
                continue
            try:
                with open(os.path.join(root, fn), "rb") as fi, open(os.path.join(dst, fn), "wb") as fo:
                    fo.write(fi.read())
            except Exception:
                pass


def _migrate_old_data():
    """Premier lancement de Boomsy : reprend les sons et réglages de SoundDeck (copiés)."""
    if os.path.isdir(OLD_DATA_DIR):
        _copy_tree(OLD_DATA_DIR)


if not os.path.exists(DATA_DIR):
    try:
        _migrate_old_data()
    except Exception:
        pass
os.makedirs(SOUNDS_DIR, exist_ok=True)


def read_json_dict(path):
    """Lit un fichier JSON qui doit contenir un objet. Lève une exception sinon."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("la configuration n'est pas un objet JSON")
    return data


def read_raw_config():
    """Lecture rapide (thème, langue) avant le chargement complet : ne modifie aucun fichier."""
    if not os.path.exists(CONFIG_PATH):
        return {}
    for path in (CONFIG_PATH, CONFIG_BAK_PATH):
        try:
            return read_json_dict(path)
        except Exception:
            continue
    return {}
