# -*- coding: utf-8 -*-
"""Traduction de l'interface (français par défaut, anglais disponible)."""
import locale
import os

from paths import read_raw_config


def _system_lang():
    try:
        if os.name == "nt":
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "fr" if (lid & 0x3FF) == 0x0C else "en"
        lang = (locale.getlocale()[0] or os.environ.get("LANG", "")).lower()
        return "fr" if lang.startswith("fr") else "en"
    except Exception:
        return "fr"


def _installer_lang():
    """Langue choisie dans le setup Windows (HKLM\\Software\\QRN Systems\\Boomsy\\Language)."""
    if os.name != "nt":
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"Software\QRN Systems\Boomsy") as k:
            v = winreg.QueryValueEx(k, "Language")[0]
        return v if v in ("fr", "en") else None
    except Exception:
        return None


def _pick_lang(cfg, setup_lang, system_lang):
    """Une langue choisie dans un nouveau setup l'emporte ; sinon le choix des Réglages, puis Windows."""
    if setup_lang and cfg.get("setup_lang") != setup_lang:
        return setup_lang
    return cfg.get("lang") or setup_lang or system_lang


SETUP_LANG = _installer_lang()
LANG = _pick_lang(read_raw_config(), SETUP_LANG, _system_lang())
if LANG not in ("fr", "en"):
    LANG = "fr"

EN = {}


def _(text, **kw):
    t = EN.get(text, text) if LANG == "en" else text
    if kw:
        try:
            return t.format(**kw)
        except Exception:
            return text.format(**kw)
    return t


def load():
    from i18n_en import EN as _EN
    EN.update(_EN)


try:
    load()
except Exception:
    pass
