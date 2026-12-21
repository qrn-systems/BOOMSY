# -*- coding: utf-8 -*-
"""Thèmes de couleurs (appliqués au démarrage)."""
from paths import read_raw_config

THEMES = {
    "boomsy": {"name": "Vert Boomsy", "accent": "#a3d63a", "accent2": "#c6ff3d"},
    "bleu":   {"name": "Bleu", "accent": "#0a84ff", "accent2": "#38d5ff"},
    "rouge":  {"name": "Rouge",      "accent": "#ff2d55", "accent2": "#ff8a5c"},
    "violet": {"name": "Violet",     "accent": "#8b5cf6", "accent2": "#e879f9"},
    "vert":   {"name": "Vert",       "accent": "#10b981", "accent2": "#a3e635"},
    "orange": {"name": "Orange",     "accent": "#f97316", "accent2": "#fde047"},
}
DEFAULT = "boomsy"


def key_from(cfg):
    """Thème enregistré (vert Boomsy par défaut)."""
    k = cfg.get("theme") or DEFAULT
    return k if k in THEMES else DEFAULT


def current_key():
    return key_from(read_raw_config())


def current():
    return THEMES[current_key()]
