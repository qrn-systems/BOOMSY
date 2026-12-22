# -*- coding: utf-8 -*-
"""Boomsy by QRN Systems — Soundboard MyInstants pour le chat vocal (Fluxer, TeamSpeak, jeux…), avec studio d'effets voix."""
import copy
import json
import logging
import os
import random
import re
import sys
import tempfile
import threading
import time
import traceback
import uuid
import webbrowser

import numpy as np

from PySide6.QtCore import Qt, QObject, Signal, QTimer, QSize, QRect, QRectF, QPoint, QPointF, QEvent, QPropertyAnimation, QEasingCurve, QProcess, QMimeData, QUrl
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QLinearGradient, QPixmap, QAction, QFontMetrics, QRadialGradient, QPen, QCursor, QShortcut, QKeySequence
from PySide6.QtWidgets import (QSystemTrayIcon, QProgressBar, QTextBrowser, QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame,
                               QStackedWidget, QScrollArea, QLineEdit, QComboBox, QSlider, QMenu, QFileDialog,
                               QInputDialog, QDialog, QGridLayout, QSizePolicy, QMessageBox, QButtonGroup,
                               QAbstractButton, QPushButton, QProgressDialog)

import engine as eng
import myinstants as mi
import boomsyfile
import backup as backup_mod
from i18n import _, LANG, SETUP_LANG
import theme as theme_mod
STARTUP_THEME = theme_mod.current_key()
from ui_tools import TrimDialog, RecordDialog, TTSDialog, VBCableDialog, LookDialog, BaseDialog
from setup_wizard import SetupWizard
from quick import CommandPalette, MiniPlayer, SoundWheel
import combos as combos_mod
import packs as packs_mod
import convert as convert_mod
import converter_page
import notify as notify_mod
import remote as remote_mod
import browserlink as browserlink_mod
import profiles as profiles_mod
import discord_rpc
import padinput
import uisounds
import updater
import applog
from applog import log
from dsp import PRESETS, DEFAULT_FX, merged_preset
from splash import Splash, paint_wordmark, paint_qrn_mark, spaced, BRAND, YEAR, draw_pix, wordmark_rect, paint_brand_text, asset
from widgets import (ACCENT_FG, FLUXER_BLUE, install_wheel_guard, load_fonts, mono_font, sentence, BG, SURFACE, SURFACE2, SURFACE3, BORDER, TEXT, MUTED, DIM, ACCENT, ACCENT2, OK, DANGER, WARN,
                     PAD_GRADIENTS, font, icon, icon_pixmap, Button, Toggle, Knob, Meter, Pad, FlowGrid, Chip, Scope,
                     FlowRow, Segmented, Toast, shadow, SideItem, FolderItem, ParamSlider, PresetTile, install_reset,
                     HoverAnim, mix, accent_border, value_anim, run_anim, animated_switch, crossfade, reveal, fade_window_in,
                     ANIM_MED)

try:
    import keyboard
except Exception:
    keyboard = None

APP_NAME = "Boomsy"
VERSION = "4.5.2"
# Page de Boomsy Clip sur le Chrome Web Store, une fois publiée (vide : installation en mode développeur).
EXTENSION_STORE_URL = ""
# Serveur Fluxer « Boomsy Community » (invitation permanente)
COMMUNITY_URL = "https://fluxer.gg/3VUMqnJb"
PAGE_CONVERT = 4

# ----------------------------------------------------------------------------- chemins
def resource(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


from paths import DATA_DIR, SOUNDS_DIR, CONFIG_PATH, CONFIG_BAK_PATH, CONFIG_BAD_PATH, OLD_DATA_DIR, read_json_dict

NONE = "(aucun)"          # valeur enregistrée dans la config (ne pas traduire)
NONE_LABEL = _("(aucun)")  # texte affiché dans les listes
DEFAULT_CFG = {
    "mic": None, "cable": None, "monitor": None,
    "sound_vol": 0.6, "monitor_vol": 0.5, "mic_vol": 1.0, "self_vol": 0.8,
    "mic_on": True, "hear_self": False, "fx_enabled": True, "normalize": True,
    "ui_sounds": True, "ui_sounds_vol": 0.75,
    "hover_preview": True, "tour_done": False, "mic_eq": None, "preset_folders": {},
    "fx": None, "fx_preset": "Naturelle", "user_presets": {},
    "hotkeys": {"stop": "ctrl+alt+s", "mute": "ctrl+alt+m", "fx": "ctrl+alt+e", "random": None,
                "mini": "ctrl+alt+o", "wheel": None, "replay": None, "ptt": None},
    "favorites": [],
    "onboarded": False,
    "buffer_ms": 40,
    "close_to_tray": True,
    "folders": ["Général"],
    "current_folder": "__all__",
    "preset_hotkeys": {},
    "duck_on": False,
    "duck_db": -10.0,
    "theme": "boomsy",
    "lang": None, "setup_lang": None,
    "auto_update": True,
    "skip_version": None,
    "tray_hint_shown": False,
    "pad_size": "m", "board_view": "grid",
    "studio_simple": False,
    "game_profiles": [],
    "combos": [],
    "remote_on": False,
    "remote_token": None,
    "remote_port": 8787, "remote_ip": None,
    "ext_on": True, "ext_token": None, "ext_edit": True, "ext_paired": False,
    "reactions": {"mute": None, "unmute": None, "game": None},
    "discord_presence": True,
    "convert_format": "mp3", "convert_quality": convert_mod.DEFAULT_QUALITY, "convert_dir": None,
    "pad_input": {"gamepad": True, "midi": True},
}

REACTION_EVENTS = ("mute", "unmute", "game")
PTT_TAIL_S = 0.15     # la voix reste ouverte un court instant après le relâchement (fin des mots)

PAD_SIZES = {"s": (132, 66), "m": (168, 104), "l": (220, 140)}   # largeur mini, hauteur des pads
RECENT_COUNT = 12
VIRTUAL_FOLDERS = ("__all__", "__pinned__", "__recent__")


# Résultat du dernier chargement : "ok", "new" (pas encore de config), "restored"
# (config abîmée, reprise depuis config.bak.json) ou "reset" (abîmée et pas de copie
# utilisable). Dans les deux derniers cas, l'ancien fichier est gardé dans CONFIG_ISSUE["bad"].
CONFIG_ISSUE = {"state": "new", "bad": None}
_backup_done = False


def _set_aside_bad_config():
    """Renomme une config illisible au lieu de la laisser écraser par la sauvegarde auto."""
    dst = CONFIG_BAD_PATH
    if os.path.exists(dst):
        root, ext = os.path.splitext(CONFIG_BAD_PATH)
        dst = f"{root}-{time.strftime('%Y%m%d-%H%M%S')}{ext}"
    try:
        os.replace(CONFIG_PATH, dst)
        return dst
    except OSError:
        return None


def _read_config_file():
    """Renvoie la config brute sur disque, en se rabattant sur config.bak.json si besoin."""
    global _backup_done
    CONFIG_ISSUE.update(state="new", bad=None)
    if not os.path.exists(CONFIG_PATH):
        return {}
    try:
        data = read_json_dict(CONFIG_PATH)
        CONFIG_ISSUE["state"] = "ok"
        return data
    except Exception:
        pass
    CONFIG_ISSUE["bad"] = _set_aside_bad_config()
    # La copie de secours ne doit pas être remplacée par une config de remplacement.
    _backup_done = True
    try:
        data = read_json_dict(CONFIG_BAK_PATH)
        CONFIG_ISSUE["state"] = "restored"
        return data
    except Exception:
        CONFIG_ISSUE["state"] = "reset"
        return {}


def load_config():
    cfg = copy.deepcopy(DEFAULT_CFG)
    cfg.update(_read_config_file())
    cfg["theme"] = theme_mod.key_from(cfg)
    fx = merged_preset("Naturelle")
    if isinstance(cfg.get("fx"), dict):
        for k, v in cfg["fx"].items():
            if k in fx and isinstance(v, dict):
                fx[k].update(v)
    cfg["fx"] = fx
    _sanitize_config(cfg)
    old_sounds = os.path.join(OLD_DATA_DIR, "sons")
    for f in cfg["favorites"]:
        if f.get("file") and f["file"].startswith(old_sounds):
            f["file"] = SOUNDS_DIR + f["file"][len(old_sounds):]
        f.setdefault("id", uuid.uuid4().hex[:10])
        f.setdefault("gain", 1.0)
        f.setdefault("hotkey", None)
    hk = dict(DEFAULT_CFG["hotkeys"]); hk.update(cfg.get("hotkeys") or {}); cfg["hotkeys"] = hk
    if not cfg.get("folders"):
        cfg["folders"] = ["Général"]
    for f in cfg["favorites"]:
        if not f.get("folder"):
            f["folder"] = cfg["folders"][0]
        if f["folder"] not in cfg["folders"]:
            cfg["folders"].append(f["folder"])
    if cfg.get("current_folder") not in cfg["folders"] + list(VIRTUAL_FOLDERS):
        cfg["current_folder"] = "__all__"
    return cfg


def _replace_with_retry(src, dst):
    # Sous Windows, un antivirus ou l'indexation peut bloquer le fichier un court instant.
    for i in range(5):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == 4:
                raise
            time.sleep(0.05 * (i + 1))


def _write_atomic(path, data):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    _replace_with_retry(tmp, path)


def _backup_config_once():
    """Au premier enregistrement de la session, garde la config du démarrage dans config.bak.json."""
    global _backup_done
    if _backup_done:
        return
    _backup_done = True
    if CONFIG_ISSUE["state"] != "ok":
        return
    try:
        with open(CONFIG_PATH, "rb") as f:
            data = f.read()
        json.loads(data.decode("utf-8"))  # on ne sauvegarde qu'un fichier encore lisible
        _write_atomic(CONFIG_BAK_PATH, data)
    except Exception:
        pass


def save_config(cfg):
    data = json.dumps(cfg, ensure_ascii=False, indent=2).encode("utf-8")
    _backup_config_once()
    _write_atomic(CONFIG_PATH, data)


# ----------------------------------------------------------------------------- style global
QSS = f"""
* {{ outline: none; }}
QMainWindow, QWidget#root {{ background: {BG}; }}
QWidget {{ color: {TEXT}; }}
QLabel {{ background: transparent; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
QScrollBar::handle:vertical {{ background: {SURFACE3}; border-radius: 3px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: #2a2e38; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}
QLineEdit {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 0 14px;
            color: {TEXT}; selection-background-color: {ACCENT}; min-height: 34px; }}
QLineEdit:focus {{ border: 1px solid #3a3f4a; background: {SURFACE2}; }}
QComboBox {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 0 12px;
            min-height: 36px; color: {TEXT}; }}
QComboBox:hover {{ border-color: #30343e; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url(__CHEVRON__); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{ background: {SURFACE2}; border: 1px solid {BORDER}; selection-background-color: {SURFACE3};
            color: {TEXT}; padding: 6px; outline: none; }}
QPushButton {{ border-radius: 8px; padding: 0 16px; font-weight: 600; }}
QPushButton[kind="ghost"] {{ background: {SURFACE2}; border: 1px solid {BORDER}; color: {TEXT}; }}
QPushButton[kind="ghost"]:hover {{ background: {SURFACE3}; border-color: #30343e; }}
QPushButton[kind="ghost"]:checked {{ background: {SURFACE3}; border: 1px solid #3a3f4a; }}
QPushButton[kind="primary"] {{ background: {ACCENT}; border: none; color: {ACCENT_FG}; }}
QPushButton[kind="primary"]:hover {{ background: {ACCENT}; border: 1px solid rgba(255,255,255,40); }}
QPushButton[kind="danger"] {{ background: #2a1117; border: 1px solid #5a1c2a; color: #ff5470; }}
QPushButton[kind="danger"]:hover {{ background: #3a1620; }}
QPushButton[kind="flat"] {{ background: transparent; border: none; color: {MUTED}; padding: 0 8px; }}
QPushButton[kind="flat"]:hover {{ color: {TEXT}; background: {SURFACE2}; }}
QPushButton:disabled {{ color: {DIM}; }}
QPushButton[kind="primary"]:disabled {{ background: {SURFACE3}; color: {MUTED}; }}
QSlider::groove:horizontal {{ height: 4px; background: {SURFACE3}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: white; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QSlider::handle:horizontal:hover {{ background: #e6e8ec; }}
QMenu {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px; }}
QMenu::item {{ padding: 8px 18px; border-radius: 6px; color: {TEXT}; }}
QMenu::item:selected {{ background: {SURFACE3}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 8px; }}
QToolTip {{ background: {SURFACE3}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px 8px; border-radius: 6px; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#titlebar {{ background: #0e0f13; border-bottom: 1px solid {BORDER}; }}
QWidget#root {{ border: 1px solid #1a1d24; }}
QFrame#player {{ background: {SURFACE}; border-top: 1px solid {BORDER}; }}
QFrame#sidebar {{ background: transparent; }}
QFrame#dlgfoot {{ background: #0a0b0e; border-top: 1px solid {BORDER}; }}
QDialog {{ background: {SURFACE}; }}
QProgressBar {{ background: {SURFACE3}; border: none; border-radius: 2px; height: 4px; max-height: 4px; color: transparent; }}
QProgressBar::chunk {{ border-radius: 2px; background: {ACCENT}; }}
QTextBrowser {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 10px 12px; color: {TEXT}; }}
QInputDialog QLabel {{ color: {TEXT}; }}
"""


def apply_app_style(app):
    """Police Manrope, style Fusion et feuille de style globale (style sobre)."""
    load_fonts()
    app.setStyle("Fusion")
    app.setFont(font(10))
    # menus, listes déroulantes et infobulles en fondu (au lieu d'apparaître d'un coup)
    for eff in (Qt.UI_AnimateMenu, Qt.UI_FadeMenu, Qt.UI_AnimateCombo, Qt.UI_AnimateTooltip, Qt.UI_FadeTooltip):
        try:
            QApplication.setEffectEnabled(eff, True)
        except Exception:
            pass
    chev = os.path.join(DATA_DIR, "chevron.svg")
    try:
        with open(chev, "w") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#8a909c" '
                    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>')
    except Exception:
        pass
    app.setStyleSheet(QSS.replace("__CHEVRON__", chev.replace("\\", "/")))


def _match_device(saved, opts):
    """Nom de périphérique correspondant à `saved` (les noms MME sont tronqués à 31 caractères)."""
    if not saved:
        return None
    for o in opts:
        if o == saved:
            return o
    for o in opts:
        if o.startswith(saved[:31]) or saved.startswith(o):
            return o
    return None


def _sanitize_config(cfg):
    """Remet les valeurs par défaut quand un réglage a un type inattendu (config éditée à la main,
    ancienne version…), au lieu de planter à chaque démarrage."""
    for k, dv in DEFAULT_CFG.items():
        v = cfg.get(k)
        if dv is None or k == "fx":
            continue
        if isinstance(dv, bool):
            ok = isinstance(v, bool)
        elif isinstance(dv, (int, float)):
            ok = isinstance(v, (int, float)) and not isinstance(v, bool) and v == v
        else:
            ok = isinstance(v, type(dv))
        if not ok:
            cfg[k] = copy.deepcopy(dv)
    for k in ("mic", "cable", "monitor", "lang", "setup_lang", "skip_version", "fx_preset", "convert_dir"):
        if cfg.get(k) is not None and not isinstance(cfg[k], str):
            cfg[k] = None
    favs = []
    for f in cfg["favorites"]:
        if not isinstance(f, dict):
            continue
        f["name"] = str(f.get("name") or _("Son"))
        if not isinstance(f.get("file"), str):
            f["file"] = None
        if not isinstance(f.get("url"), str):
            f["url"] = None
        if not isinstance(f.get("folder"), str):
            f["folder"] = None
        if not isinstance(f.get("hotkey"), str):
            f["hotkey"] = None
        if not isinstance(f.get("id"), str):
            f.pop("id", None)
        try:
            g = float(f.get("gain", 1.0))
            f["gain"] = max(0.0, min(3.0, g)) if g == g else 1.0
        except Exception:
            f["gain"] = 1.0
        f["trim"] = boomsyfile.clean_trim(f.get("trim"))
        if f["trim"] is None:
            f.pop("trim", None)
        boomsyfile.clean_look(f)
        f["pinned"] = f.get("pinned") is True
        try:
            f["plays"] = max(0, int(f.get("plays", 0)))
        except Exception:
            f["plays"] = 0
        lp = f.get("last_played")
        f["last_played"] = float(lp) if isinstance(lp, (int, float)) and not isinstance(lp, bool) and lp == lp else 0.0
        favs.append(f)
    cfg["favorites"] = favs
    cfg["folders"] = [str(x)[:30] for x in cfg["folders"] if isinstance(x, str) and x.strip()]
    if cfg["convert_format"] not in convert_mod.FORMATS:
        cfg["convert_format"] = "mp3"
    if cfg["convert_quality"] not in convert_mod.QUALITIES:
        cfg["convert_quality"] = convert_mod.DEFAULT_QUALITY
    cfg["ui_sounds_vol"] = max(0.05, min(1.0, cfg["ui_sounds_vol"]))
    if cfg.get("pad_size") not in PAD_SIZES:
        cfg["pad_size"] = "m"
    if cfg.get("board_view") not in ("grid", "list"):
        cfg["board_view"] = "grid"
    cfg["combos"] = [c for c in (combos_mod.clean_combo(x) for x in cfg["combos"]) if c]
    cfg["game_profiles"] = [g for g in (profiles_mod.clean_profile(x) for x in cfg["game_profiles"]) if g]
    if not isinstance(cfg.get("remote_token"), str) or len(cfg["remote_token"]) < 12:
        cfg["remote_token"] = None
    if not isinstance(cfg.get("ext_token"), str) or len(cfg["ext_token"]) < 16:
        cfg["ext_token"] = None
    if not isinstance(cfg.get("remote_port"), int) or not 1024 <= cfg["remote_port"] <= 65535:
        cfg["remote_port"] = 8787
    cfg["hotkeys"] = {k: v for k, v in cfg["hotkeys"].items() if isinstance(v, str) or v is None}
    rx = cfg.get("reactions") if isinstance(cfg.get("reactions"), dict) else {}
    cfg["reactions"] = {k: rx.get(k) if isinstance(rx.get(k), str) else None for k in REACTION_EVENTS}
    cfg["preset_hotkeys"] = {k: v for k, v in cfg["preset_hotkeys"].items() if isinstance(v, str)}
    cfg["user_presets"] = {k: v for k, v in cfg["user_presets"].items() if isinstance(v, dict)}


# ----------------------------------------------------------------------------- petits composants
PRESET_DESC = {
    "Naturelle": "Ta voix, sans effet", "Démon": "Grave, saturée, avec réverbe", "Grave": "Plus basse, plus posée",
    "Aiguë": "Plus haute", "Chipmunk": "Très aiguë et rapide", "Géant": "Énorme et caverneuse",
    "Robot": "Voix synthétique", "Chuchotement": "Murmure inquiétant", "Radio": "Talkie, bande étroite",
    "Téléphone": "Comme au téléphone", "Alien": "Modulée, venue d'ailleurs", "Auto-tune": "Justesse automatique",
    "Voix studio": "Propre, sans bruit de fond", "Cathédrale": "Grande réverbération", "Caverne": "Écho profond",
    "Mégaphone": "Forte et nasillarde",
}


def label(text, size=10, weight=QFont.Normal, color=TEXT, wrap=False):
    if size <= 8.5 and weight >= QFont.Bold and text and text == text.upper() and any(c.isalpha() for c in text):
        # petits intitulés en capitales espacées -> phrase simple (style sobre)
        text, size, weight = sentence(text), 9, QFont.DemiBold
        color = MUTED if color == DIM else color
    l = QLabel(text)
    l.setFont(font(size, weight))
    l.setStyleSheet(f"color:{color};")
    l.setWordWrap(wrap)
    return l


def card():
    f = QFrame()
    f.setObjectName("card")
    return f


class NavButton(HoverAnim, QAbstractButton):
    def __init__(self, text, icon_name, parent=None):
        super().__init__(parent)
        self.setText(text)
        self.icon_name = icon_name
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(44)
        self._init_hover()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0, 2, 0, -2)
        on = self.isChecked()
        if on or self._hv > 0.01:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(SURFACE3) if on else mix(BG, SURFACE2, self._hv))
            p.drawRoundedRect(r, 8, 8)
        if on:
            p.setBrush(QColor(ACCENT))
            p.drawRoundedRect(QRectF(r.left(), r.top() + 10, 3, r.height() - 20), 1.5, 1.5)
        col = TEXT if on else mix(MUTED, TEXT, self._hv).name()
        p.drawPixmap(int(r.left() + 16), int(r.center().y() - 10), icon_pixmap(self.icon_name, col, 20))
        p.setPen(QColor(col))
        p.setFont(font(10.5, QFont.DemiBold))
        p.drawText(r.adjusted(48, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class TopTab(HoverAnim, QAbstractButton):
    PAD, PAD_MIN = 28, 12         # marge autour du texte : resserrée quand la fenêtre est étroite
    moved = Signal()              # déplacé ou redimensionné par la barre

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self._f = font(10.5, QFont.DemiBold)
        self.text_w = QFontMetrics(self._f).horizontalAdvance(text)
        self.setFixedSize(self.text_w + self.PAD, 56)
        self._init_hover()
        self._on = 1.0 if self.isChecked() else 0.0
        self._on_anim = value_anim(self, self._set_on, ANIM_MED)
        self.toggled.connect(lambda on: run_anim(self._on_anim, self._on, 1.0 if on else 0.0)
                             if self.isVisible() else self._set_on(1.0 if on else 0.0))

    def _set_on(self, v):
        self._on = float(v); self.update()

    def moveEvent(self, e):
        super().moveEvent(e); self.moved.emit()

    def resizeEvent(self, e):
        super().resizeEvent(e); self.moved.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(self._f)
        p.setPen(mix(MUTED, TEXT, max(self._on, self._hv)))
        p.drawText(self.rect(), Qt.AlignCenter, self.text())


class TabIndicator(QWidget):
    """Soulignement de l'onglet actif : il glisse d'un onglet à l'autre au lieu de sauter."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.anim = QPropertyAnimation(self, b"geometry", self)
        self.anim.setDuration(ANIM_MED + 60)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

    def move_to(self, tab, animate=True):
        if tab is None:
            return
        g = tab.geometry()
        target = QRect(g.x() + (g.width() - tab.text_w) // 2, g.bottom() - 1, tab.text_w, 2)
        self.anim.stop()
        if animate and self.isVisible() and self.width() > 0:
            self.anim.setStartValue(self.geometry()); self.anim.setEndValue(target); self.anim.start()
        else:
            self.setGeometry(target)
        self.show(); self.raise_()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(QRectF(self.rect()), 1, 1)


class BrandLogo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(190, 56)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_pix(p, "logo_S.png", QRectF(4, 6, 44, 44))
        wr = wordmark_rect(54, 13, 19)
        draw_pix(p, "wordmark.png", wr)
        p.setPen(QColor(DIM))
        p.setFont(spaced("x", 6.5, QFont.Bold, 2.0))
        p.drawText(QRectF(55, 33, 160, 14), Qt.AlignLeft | Qt.AlignVCenter, "BY QRN SYSTEMS")


class WinButton(HoverAnim, QAbstractButton):
    def __init__(self, icon_name, danger=False):
        super().__init__()
        self.icon_name, self.danger = icon_name, danger
        self.setFixedSize(46, 56)
        self._init_hover(110)

    def setIconName(self, n):
        self.icon_name = n; self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hv = self._hv
        if hv > 0.01:
            c = QColor("#e81123") if self.danger else QColor(255, 255, 255, 20)
            c.setAlpha(round(c.alpha() * hv))
            p.fillRect(self.rect(), c)
        col = mix(MUTED, "#ffffff" if self.danger else TEXT, hv).name()
        p.drawPixmap(int(self.width() / 2 - 7), int(self.height() / 2 - 7), icon_pixmap(self.icon_name, col, 14))


class CommunityButton(HoverAnim, QAbstractButton):
    """Accès à la communauté dans la barre du haut : logo Fluxer + texte, ou logo seul si la place manque."""
    def __init__(self):
        super().__init__()
        self.setText(_("Communauté"))
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(_("Rejoindre la communauté Boomsy sur Fluxer"))
        self._f = font(9, QFont.DemiBold)
        self.full_w = QFontMetrics(self._f).horizontalAdvance(self.text()) + 48
        self.compact_w = 40
        self.compact = False
        self.setFixedSize(self.full_w, 56)
        self._init_hover()

    def set_compact(self, c):
        if c != self.compact:
            self.compact = c
            self.setFixedWidth(self.compact_w if c else self.full_w)
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(2.5, 13.5, self.width() - 5, 29)
        p.setPen(QPen(mix(BORDER, FLUXER_BLUE, self._hv), 1)); p.setBrush(mix(SURFACE2, SURFACE3, self._hv))
        p.drawRoundedRect(r, 8, 8)
        x = (self.width() - 16) // 2 if self.compact else 12
        p.drawPixmap(x, 20, icon_pixmap("fluxer", FLUXER_BLUE, 16))
        if not self.compact:
            p.setPen(QColor(TEXT)); p.setFont(self._f)
            p.drawText(QRectF(35, 0, self.width() - 35, 56), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class MiniStatus(HoverAnim, QWidget):
    """Pastille d'état compacte (barre de titre)."""
    def __init__(self, text):
        super().__init__()
        self.text, self.state = text, None
        self.compact = False
        self.on_click = None
        self.setFixedHeight(56)
        self.full_w = QFontMetrics(font(9, QFont.DemiBold)).horizontalAdvance(text) + 26
        self.setFixedWidth(self.full_w)
        self.setToolTip(text)
        self.setCursor(Qt.PointingHandCursor)
        self._init_hover()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.on_click:
            self.on_click()
        else:
            super().mousePressEvent(e)

    def set_compact(self, c):
        if c != self.compact:
            self.compact = c
            self.setFixedWidth(18 if c else self.full_w)
            self.update()

    def set(self, state, text=None):
        self.state = state
        if text:
            self.setToolTip(text + "\n" + _("Clique pour régler"))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor({True: OK, False: DANGER, None: DIM}[self.state])
        if self.compact:
            p.translate(0, 0)
        cy = self.height() / 2
        p.setPen(Qt.NoPen)
        if self.state is not None:
            halo = QColor(col); halo.setAlpha(50)
            p.setBrush(halo); p.drawEllipse(QRectF(1, cy - 6.5, 13, 13))
        p.setBrush(col); p.drawEllipse(QRectF(4, cy - 3.5, 7, 7))
        if not self.compact:
            p.setPen(mix(MUTED, TEXT, self._hv)); p.setFont(font(9, QFont.DemiBold))
            p.drawText(QRectF(20, 0, self.width() - 20, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text)


class UpdatePill(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.version = ""
        self.compact = False
        self.full_w = self.compact_w = 34
        self._t = 0.0
        self._timer = QTimer(self, interval=40, timeout=self._anim)
        self.setFixedHeight(56)
        self.hide()

    def set_version(self, v):
        self.version = v
        f = font(9, QFont.Bold)
        text = sentence(_("MISE À JOUR {v}", v=v))
        self.full_w = QFontMetrics(f).horizontalAdvance(text) + 44
        self.setFixedWidth(self.compact_w if self.compact else self.full_w)
        self.setToolTip(text)
        self.show()
        self._timer.start()
        if hasattr(self.parent(), "relayout_status"):
            self.parent().relayout_status()

    def set_compact(self, c):
        if c != self.compact:
            self.compact = c
            self.setFixedWidth(self.compact_w if c else self.full_w)
            self.update()

    def _anim(self):
        self._t += 0.04
        self.update()

    def paintEvent(self, e):
        import math as _m
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(2, 15, self.width() - 4, 26)
        glow = 0.5 + 0.5 * _m.sin(self._t * 3)
        c1 = QColor(ACCENT); c1.setAlpha(int(200 + 55 * glow))
        p.setPen(Qt.NoPen); p.setBrush(c1)
        p.drawRoundedRect(r, 8, 8)
        x = r.center().x() - 7 if self.compact else r.left() + 10
        p.drawPixmap(int(x), int(r.center().y() - 7), icon_pixmap("refresh", "#ffffff", 14))
        if self.compact:
            return
        p.setPen(QColor("#ffffff"))
        p.setFont(font(9, QFont.Bold))
        p.drawText(r.adjusted(28, 0, -8, 0), Qt.AlignVCenter | Qt.AlignLeft, sentence(_("MISE À JOUR {v}", v=self.version)))


class UpdateDialog(QDialog):
    def showEvent(self, e):
        super().showEvent(e)
        fade_window_in(self)

    def __init__(self, win, info):
        super().__init__(win, Qt.FramelessWindowHint | Qt.Dialog)
        self.win, self.info = win, info
        self.setModal(True)
        self.setFixedSize(600, 560)
        self._cancel = False
        self.busy = False
        lay = QVBoxLayout(self); lay.setContentsMargins(32, 26, 32, 24); lay.setSpacing(10)
        hr = QHBoxLayout(); hr.setSpacing(12)
        hdr = QWidget(); hdr.setFixedSize(40, 40)
        hdr.paintEvent = lambda e, w=hdr: self._paint_hdr(w)
        hr.addWidget(hdr)
        t = QLabel(sentence(_("MISE À JOUR DISPONIBLE"))); t.setFont(font(15, QFont.Bold)); t.setStyleSheet(f"color:{TEXT};")
        hr.addWidget(t); hr.addStretch(1)
        lay.addLayout(hr)
        date = "  •  " + _("publiée le {d}", d=f"{info['date'][8:10]}/{info['date'][5:7]}/{info['date'][:4]}") if len(info.get("date", "")) == 10 else ""
        lay.addWidget(label(_('{a0} <b>{a1}</b> est disponible — tu as la version {a2}{a3}', a0=(APP_NAME), a1=(info['version']), a2=(VERSION), a3=(date)), 10, color=MUTED, wrap=True))
        lay.addSpacing(4)
        lay.addWidget(label(sentence(_("NOUVEAUTÉS")), 9, QFont.DemiBold, MUTED))
        notes = QTextBrowser(); notes.setOpenExternalLinks(True)
        notes.setMarkdown(updater.notes_for(info["notes"], LANG) or _("Améliorations et corrections."))
        lay.addWidget(notes, 1)
        self.bar = QProgressBar(); self.bar.setRange(0, 1000); self.bar.setValue(0); self.bar.setTextVisible(False); self.bar.hide()
        lay.addWidget(self.bar)
        self.status = label(_("La mise à jour est signée par QRN Systems et vérifiée avant l'installation."), 9, color=MUTED, wrap=True)
        lay.addWidget(self.status)
        row = QHBoxLayout(); row.setSpacing(10)
        self.b_skip = Button(_("Ignorer cette version"), None, "ghost")
        self.b_later = Button(_("Plus tard"), None, "ghost")
        self.b_go = Button(_("Mettre à jour"), "refresh", "primary"); self.b_go.setMinimumWidth(170)
        self.b_skip.clicked.connect(self.skip)
        self.b_later.clicked.connect(self.later)
        self.b_go.clicked.connect(self.start)
        row.addWidget(self.b_skip); row.addStretch(1); row.addWidget(self.b_later); row.addWidget(self.b_go)
        lay.addLayout(row)
        br = win.bridge
        br.dl_progress.connect(self._progress)
        br.dl_done.connect(self._done)
        br.dl_failed.connect(self._failed)
        # Une fois fermée, cette fenêtre ne doit plus réagir aux téléchargements : sinon, après
        # « Plus tard » puis réouverture, l'installateur était lancé une fois par fenêtre ouverte.
        self.finished.connect(self._detach)

    def _detach(self, *_a):
        self._cancel = True
        br = self.win.bridge
        for sig, slot in ((br.dl_progress, self._progress), (br.dl_done, self._done), (br.dl_failed, self._failed)):
            try:
                sig.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def _paint_hdr(self, w):
        p = QPainter(w)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_pix(p, "logo_S.png", QRectF(w.rect()))

    def paintEvent(self, e):
        paint_dialog_bg(self)

    def skip(self):
        self.win.cfg["skip_version"] = self.info["version"]
        self.win.save_later()
        self.win.titlebar.upd.hide()
        self.reject()

    def later(self):
        if self.busy:
            self._cancel = True
            self.status.setText(_("Annulation…"))
            return
        self.reject()

    def start(self):
        self.busy = True
        self._cancel = False
        self.b_go.setEnabled(False); self.b_skip.setEnabled(False)
        self.b_later.setText(_("Annuler"))
        self.bar.show(); self.bar.setValue(0)
        self.status.setText(_("Téléchargement…"))
        info, br = self.info, self.win.bridge

        def job():
            try:
                path = updater.download(info, lambda a, b: br.dl_progress.emit(a, b), lambda: self._cancel)
                br.dl_progress.emit(-1, 0)
                if os.name == "nt":
                    updater.verify_signature(path)
                br.dl_done.emit(path)
            except Exception as ex:
                log.warning("Téléchargement de la mise à jour en erreur", exc_info=True)
                br.dl_failed.emit(str(ex))
        threading.Thread(target=job, daemon=True).start()

    def _progress(self, got, total):
        if got < 0:
            self.bar.setValue(1000)
            self.status.setText(_("Vérification de la signature QRN Systems…"))
            return
        if total:
            self.bar.setValue(int(1000 * got / total))
            self.status.setText(_('Téléchargement… {a0:.1f} Mo / {a1:.1f} Mo', a0=(got / 1048576), a1=(total / 1048576)))

    def _done(self, path):
        if getattr(self.win, "_installer_launched", False):
            return
        self.win._installer_launched = True
        self.status.setText(_('Installation de {a0} {a1}… {a2} va redémarrer tout seul.', a0=(APP_NAME), a1=(self.info['version']), a2=(APP_NAME)))
        self.b_later.setEnabled(False)
        try:
            updater.launch_installer(path)
        except Exception as ex:
            self.win._installer_launched = False
            self._failed(str(ex))
            return
        QTimer.singleShot(1200, self.win.quit_for_update)

    def _failed(self, msg):
        self.busy = False
        self.bar.hide()
        self.b_go.setEnabled(True); self.b_skip.setEnabled(True)
        self.b_later.setText(_("Plus tard"))
        self.status.setText(_("<span style='color:{a0}'>{a1}</span>", a0=(DANGER), a1=(msg)))


class ThemeSwatch(QAbstractButton):
    def __init__(self, key, th, selected):
        super().__init__()
        self.key, self.th, self.selected = key, th, selected
        self.setFixedSize(40, 40)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(_(th["name"]))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(4, 4, 32, 32)
        p.setPen(Qt.NoPen); p.setBrush(QColor(self.th["accent"])); p.drawEllipse(r)
        if self.selected:
            p.setPen(QPen(QColor("#ffffff"), 2)); p.setBrush(Qt.NoBrush); p.drawEllipse(QRectF(1, 1, 38, 38))


class DropOverlay(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(5, 6, 9, 210))
        r = QRectF(self.rect()).adjusted(30, 30, -30, -30)
        pen = QPen(QColor(ACCENT2), 2, Qt.DashLine)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 12, 12)
        p.drawPixmap(int(r.center().x() - 24), int(r.center().y() - 64), icon_pixmap("download", ACCENT2, 48))
        p.setPen(QColor(TEXT)); p.setFont(font(16, QFont.Bold))
        p.drawText(QRectF(r.left(), r.center().y() - 4, r.width(), 36), Qt.AlignCenter, sentence(_("DÉPOSE TES SONS ICI")))
        p.setPen(QColor(MUTED)); p.setFont(font(10))
        p.drawText(QRectF(r.left(), r.center().y() + 34, r.width(), 24), Qt.AlignCenter,
                   _("Son, vidéo à convertir ou board .boomsy"))


class TitleBar(QFrame):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("titlebar")
        self.setFixedHeight(56)
        h = QHBoxLayout(self); h.setContentsMargins(14, 0, 0, 0); h.setSpacing(0)
        h.addWidget(BrandLogo())
        h.addSpacing(18)
        self.group = QButtonGroup(self); self.group.setExclusive(True)
        # Convertir est la page 4 : les pages plus anciennes gardent leur numéro
        for i, t in ((0, _("Mon board")), (1, _("Explorer")), (2, _("Studio voix")), (PAGE_CONVERT, _("Convertir")), (3, _("Réglages"))):
            b = TopTab(t); self.group.addButton(b, i); h.addWidget(b)
        self.indicator = TabIndicator(self)
        self.indicator.hide()
        self.group.buttonToggled.connect(lambda b, on: on and self.indicator.move_to(b))
        for t in self.group.buttons():
            t.moved.connect(self._tab_moved)
        h.addStretch(1)
        self.upd = UpdatePill()
        self.upd.clicked.connect(win.open_update_dialog)
        h.addWidget(self.upd); h.addSpacing(12)
        self.dots = (MiniStatus(_("Vocal")), MiniStatus(_("Micro")), MiniStatus(_("Effets")))
        for d in self.dots:
            h.addWidget(d); h.addSpacing(8)
        h.addSpacing(6)
        self.comm = CommunityButton()
        self.comm.clicked.connect(lambda: webbrowser.open(COMMUNITY_URL))
        h.addWidget(self.comm)
        info = WinButton("info"); info.setToolTip(_('À propos de {a0}', a0=(APP_NAME)))
        info.clicked.connect(win.show_about)
        h.addWidget(info)
        sep = QFrame(); sep.setFixedSize(1, 22); sep.setStyleSheet(f"background:{BORDER};")
        h.addSpacing(6); h.addWidget(sep); h.addSpacing(6)
        self.b_min, self.b_max, self.b_close = WinButton("min"), WinButton("max"), WinButton("close", True)
        self.b_min.clicked.connect(win.showMinimized)
        self.b_max.clicked.connect(self.toggle_max)
        self.b_close.clicked.connect(win.close)
        for b in (self.b_min, self.b_max, self.b_close):
            h.addWidget(b)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.relayout_status()
        QTimer.singleShot(0, self._place_indicator)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._place_indicator)

    def relayout_status(self):
        """Réduit ce qu'il faut pour que rien ne soit coupé : les voyants, puis le bouton communauté, puis la mise à jour,
        et enfin l'espace entre les onglets."""
        if not hasattr(self, "b_close"):
            return
        gain_dots = sum(d.full_w - 18 for d in self.dots)
        gain_comm = self.comm.full_w - self.comm.compact_w
        upd = self.upd.full_w - self.upd.width() if not self.upd.isHidden() else 0
        tabs = self.group.buttons()
        full = (self.layout().sizeHint().width() + sum(t.text_w + t.PAD - t.width() for t in tabs)
                + sum(d.full_w - d.width() for d in self.dots) + self.comm.full_w - self.comm.width() + upd)
        for d in self.dots:
            d.set_compact(full > self.width())
        self.comm.set_compact(full - gain_dots > self.width())
        self.upd.set_compact(full - gain_dots - gain_comm > self.width())
        gain_upd = self.upd.full_w - self.upd.compact_w if not self.upd.isHidden() else 0
        missing = max(0, full - gain_dots - gain_comm - gain_upd - self.width())
        pad = max(TopTab.PAD_MIN, TopTab.PAD - -(-missing // len(tabs)))
        for t in tabs:
            t.setFixedWidth(t.text_w + pad)

    def _tab_moved(self):
        # l'onglet actif a été déplacé ou élargi (pastille de mise à jour, voyants…) : le soulignement suit
        if self.indicator.isVisible() and self.sender() is self.group.checkedButton():
            self._place_indicator()

    def _place_indicator(self):
        self.indicator.move_to(self.group.checkedButton(), animate=False)

    def toggle_max(self):
        if self.win.isMaximized():
            self.win.showNormal()
        else:
            self.win.showMaximized()

    def sync_max_icon(self):
        self.b_max.setIconName("restore" if self.win.isMaximized() else "max")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            wh = self.win.windowHandle()
            if wh is not None:
                wh.startSystemMove()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.toggle_max()


def dialog_footer(buttons_left=(), buttons_right=()):
    """Barre du bas des fenêtres : fond plus sombre, filet en haut, boutons à gauche et à droite."""
    f = QFrame(); f.setObjectName("dlgfoot")
    h = QHBoxLayout(f); h.setContentsMargins(24, 14, 24, 14); h.setSpacing(10)
    for b in buttons_left:
        h.addWidget(b)
    h.addStretch(1)
    for b in buttons_right:
        h.addWidget(b)
    return f


def paint_dialog_bg(w):
    p = QPainter(w)
    p.fillRect(w.rect(), QColor(SURFACE))
    p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(0.5, 0.5, w.width() - 1, w.height() - 1))


class AboutDialog(QDialog):
    def showEvent(self, e):
        super().showEvent(e)
        fade_window_in(self)

    def __init__(self, parent):
        super().__init__(parent, Qt.FramelessWindowHint | Qt.Dialog)
        self.setModal(True)
        self.setFixedSize(600, 610)
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        top = QWidget(); tl = QVBoxLayout(top); tl.setContentsMargins(32, 26, 32, 20); tl.setSpacing(6)
        hr = QHBoxLayout()
        hdr = QWidget(); hdr.setFixedSize(300, 72)
        hdr.paintEvent = lambda e, w=hdr: self._paint_hdr(w)
        hr.addWidget(hdr); hr.addStretch(1)
        x = Button("", "close", "ghost"); x.setFixedSize(32, 32); x.clicked.connect(self.accept)
        hr.addWidget(x, 0, Qt.AlignTop)
        tl.addLayout(hr)
        tl.addWidget(label(_('Version {a0}  •  Soundboard & studio voix pour le chat vocal', a0=(VERSION)), 9.5, color=MUTED))
        outer.addWidget(top)
        sep = QFrame(); sep.setFixedHeight(1); sep.setStyleSheet(f"background:{BORDER};")
        outer.addWidget(sep)
        body = QWidget(); lay = QVBoxLayout(body); lay.setContentsMargins(32, 20, 32, 20); lay.setSpacing(6)
        lay.addWidget(label(_('Conçu et développé par <b>{a0}</b>.', a0=(BRAND)), 10.5, wrap=True))
        lay.addWidget(label(_("Logo et identité visuelle Boomsy : QRN Systems."), 9.5, color=MUTED))
        lay.addWidget(label(_('© {a0} {a1}. Logiciel libre sous licence GNU GPL v3.', a0=(YEAR), a1=(BRAND)), 9.5, color=MUTED))
        lay.addWidget(label(_("Code source : github.com/qrn-systems/Boomsy"), 9.5, color=MUTED))
        lay.addSpacing(12)
        lay.addWidget(label(sentence(_("CRÉDITS")), 9, QFont.DemiBold, MUTED))
        credits = _("Sons : myinstants.com (propriété de leurs auteurs respectifs)<br>"
                    "Câble audio virtuel : VB-Cable par VB-Audio Software, www.vb-cable.com (donationware, installé séparément)<br>"
                    "Bibliothèques open source : Qt / PySide6 (LGPLv3), RNNoise (BSD), PortAudio, "
                    "libsndfile (LGPL), FFmpeg (GPL), NumPy, SciPy, Requests, keyboard")
        tbl = QFrame(); tbl.setObjectName("credits")
        tbl.setStyleSheet(f"QFrame#credits{{background:{SURFACE2}; border:1px solid {BORDER}; border-radius:8px;}}")
        tg = QVBoxLayout(tbl); tg.setContentsMargins(0, 0, 0, 0); tg.setSpacing(0)
        for i, line in enumerate(credits.split("<br>")):
            k, _sep, val = line.partition(" : ") if " : " in line else line.partition(": ")
            row = QFrame()
            if i:
                row.setStyleSheet(f"border-top:1px solid {BORDER};")
            rh = QHBoxLayout(row); rh.setContentsMargins(14, 10, 14, 10); rh.setSpacing(12)
            kl = label(k.strip(), 9, color=MUTED, wrap=True); kl.setFixedWidth(150); kl.setStyleSheet(f"color:{MUTED}; border:none;")
            vl = label(val.strip(), 9, wrap=True); vl.setStyleSheet(f"color:{TEXT}; border:none;")
            rh.addWidget(kl, 0, Qt.AlignTop); rh.addWidget(vl, 1)
            tg.addWidget(row)
        lay.addWidget(tbl)
        lay.addStretch(1)
        lay.addWidget(self._community_card())
        outer.addWidget(body, 1)
        chk = Button(_("Mise à jour"), "refresh", "ghost")
        chk.setToolTip(_("Rechercher des mises à jour"))
        chk.clicked.connect(lambda: (self.accept(), parent.updates_button()))
        ok = Button(_("Fermer"), None, "primary"); ok.setFixedWidth(130); ok.clicked.connect(self.accept)
        outer.addWidget(dialog_footer([chk], [ok]))

    def _community_card(self):
        """Encart « Rejoindre la communauté » : logo Fluxer, à quoi sert le serveur, bouton Rejoindre."""
        card = QFrame(); card.setObjectName("community")
        card.setStyleSheet(f"QFrame#community{{background:{SURFACE2}; border:1px solid {FLUXER_BLUE}; border-radius:8px;}}")
        h = QHBoxLayout(card); h.setContentsMargins(14, 12, 12, 12); h.setSpacing(12)
        ic = QLabel(); ic.setPixmap(icon_pixmap("fluxer", FLUXER_BLUE, 32)); ic.setFixedSize(32, 32)
        h.addWidget(ic)
        tx = QVBoxLayout(); tx.setSpacing(2)
        tx.addWidget(label(_("Rejoindre la communauté"), 10.5, QFont.DemiBold))
        tx.addWidget(label(_("Aide, presets et nouveautés sur Fluxer"), 9, color=MUTED))
        h.addLayout(tx, 1)
        self.b_community = Button(_("Rejoindre"), None, "ghost")
        self.b_community.setToolTip(_("Rejoindre la communauté Boomsy sur Fluxer"))
        self.b_community.clicked.connect(lambda: webbrowser.open(COMMUNITY_URL))
        h.addWidget(self.b_community)
        return card

    def _paint_hdr(self, w):
        p = QPainter(w)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_pix(p, "logo_S.png", QRectF(0, 0, 72, 72))
        draw_pix(p, "wordmark.png", wordmark_rect(80, 19, 34))

    def paintEvent(self, e):
        paint_dialog_bg(self)


class StatusDot(QWidget):
    def __init__(self, text):
        super().__init__()
        self.text, self.state = text, None
        self.setFixedHeight(24)

    def set(self, state, text=None):
        self.state = state
        if text:
            self.text = text
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = {True: OK, False: DANGER, None: DIM}[self.state]
        c = QColor(col)
        halo = QColor(col); halo.setAlpha(60)
        p.setPen(Qt.NoPen); p.setBrush(halo); p.drawEllipse(QRectF(2, 6, 12, 12))
        p.setBrush(c); p.drawEllipse(QRectF(5, 9, 6, 6))
        p.setPen(QColor(MUTED)); p.setFont(font(9))
        p.drawText(QRectF(22, 0, self.width() - 22, 24), Qt.AlignVCenter | Qt.AlignLeft, self.text)


class Bridge(QObject):
    upd_found = Signal(object, bool)
    upd_none = Signal(bool)
    upd_error = Signal(str, bool)
    dl_progress = Signal(int, int)
    dl_done = Signal(str)
    dl_failed = Signal(str)
    toast = Signal(str, bool)
    results = Signal(object)
    call = Signal(object)


class HotkeyDialog(QDialog):
    got = Signal(str)

    def showEvent(self, e):
        super().showEvent(e)
        fade_window_in(self)

    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedSize(420, 200)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        ic = QLabel(); ic.setPixmap(icon_pixmap("keyboard", ACCENT2, 36)); ic.setAlignment(Qt.AlignCenter)
        lay.addWidget(ic)
        t = label(_("Appuie sur ta combinaison de touches…"), 12, QFont.DemiBold); t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)
        s = label(_("Exemples : Ctrl+1, F9, Alt+B, pavé numérique.  Échap pour annuler."), 9, color=MUTED)
        s.setAlignment(Qt.AlignCenter)
        lay.addWidget(s)
        self.got.connect(self._done)
        self.result_key = None
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            hk = keyboard.read_hotkey(suppress=False)
        except Exception:
            log.warning("Capture du raccourci impossible", exc_info=True)
            hk = "esc"
        self.got.emit(hk)

    def _done(self, hk):
        self.result_key = None if hk in ("esc", "", None) else hk
        self.accept()


class QRWidget(QWidget):
    """QR code peint à la main (bibliothèque qrcode, sans image intermédiaire)."""

    def __init__(self):
        super().__init__()
        self.matrix = None

    def set_data(self, text):
        self.matrix = None
        if text:
            try:
                import qrcode
                q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
                q.add_data(text); q.make(fit=True)
                self.matrix = q.get_matrix()
            except Exception:
                log.warning("QR code impossible", exc_info=True)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        r = QRectF(self.rect())
        if not self.matrix:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(QColor(SURFACE2))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 12, 12)
            p.setPen(QColor(DIM)); p.setFont(font(9))
            p.drawText(r, Qt.AlignCenter, "QR")
            return
        n = len(self.matrix)
        cell = int(min(r.width(), r.height()) // n)
        off = (r.width() - cell * n) / 2
        p.fillRect(QRectF(off, off, cell * n, cell * n), QColor("#ffffff"))
        p.setPen(Qt.NoPen); p.setBrush(QColor("#000000"))
        for y, row in enumerate(self.matrix):
            for x, v in enumerate(row):
                if v:
                    p.drawRect(QRectF(off + x * cell, off + y * cell, cell, cell))


# ----------------------------------------------------------------------------- fenêtre principale
class MainWindow(QMainWindow):
    EDGE = 7

    def __init__(self, deferred=False):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self._edge_cursor = False
        self.setWindowTitle(_('{a0} — Soundboard & studio voix', a0=(APP_NAME)))
        self.resize(1280, 820)
        self.setMinimumSize(980, 640)
        self.cfg = load_config()
        if SETUP_LANG and self.cfg.get("setup_lang") != SETUP_LANG:
            # langue choisie dans le setup qui vient d'être lancé : on la garde comme langue de Boomsy
            self.cfg["lang"] = self.cfg["setup_lang"] = SETUP_LANG
            save_config(self.cfg)
        self.bridge = Bridge()
        self.bridge.toast.connect(self._toast)
        self.bridge.results.connect(self._on_results)
        self.bridge.call.connect(lambda fn: fn())
        self.engine = eng.AudioEngine()
        e, c = self.engine, self.cfg
        e.sound_vol, e.monitor_vol, e.mic_vol, e.self_monitor_vol = c["sound_vol"], c["monitor_vol"], c["mic_vol"], c["self_vol"]
        e.mic_on, e.hear_self, e.normalize = c["mic_on"], c["hear_self"], c["normalize"]
        e.fx.enabled = c["fx_enabled"]
        from dsp import clean_mic_eq
        c["mic_eq"] = clean_mic_eq(c.get("mic_eq"))
        e.mic_eq.set_params(c["mic_eq"])
        e.buffer_ms = int(c.get("buffer_ms", 40))
        e.duck_on, e.duck_db = bool(c.get("duck_on")), float(c.get("duck_db", -10.0))
        self.ui_sounds = uisounds.install(uisounds.UiSounds(e, c["ui_sounds"], c["ui_sounds_vol"]))
        self._glitch_seen = 0
        self._glitch_hint_done = False
        e.fx.set_params(c["fx"])
        self.hostapi = None
        self.board_pads = {}
        self.result_pads = {}
        self.search_state = {"mode": "trending", "query": "", "page": 1, "token": 0}
        self.combo_runner = combos_mod.ComboRunner(self)
        self.remote = None
        self.browserlink = None
        self._fg_exe = None
        self._ptt_until = 0.0
        self._active_profile = None
        self._save_timer = QTimer(self, singleShot=True, interval=500, timeout=lambda: save_config(self.cfg))
        self._session_plays = 0
        self.presence = discord_rpc.Presence()
        self.presence.set_enabled(self.cfg.get("discord_presence", True))
        self.update_presence()
        self.pad_input = padinput.PadInput(self._on_pad_input)
        self.pad_input.configure(self.cfg.get("pad_input") or {},
                                 start=any(f.get("pad_bind") for f in self.cfg["favorites"]))
        self._build()
        self.setAcceptDrops(True)
        self.drop_overlay = DropOverlay(self.centralWidget())
        self.toastw = Toast(self.centralWidget())
        self.refresh_board()
        if self.cfg.get("remote_on"):
            QTimer.singleShot(0, lambda: self.set_remote(True, quiet=True))
        if self.cfg.get("ext_on", True):
            QTimer.singleShot(0, lambda: self.set_browser_link(True))
        self.palette = CommandPalette(self)
        self.mini = MiniPlayer(self)
        self.wheel = SoundWheel(self)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.palette.open)
        self.profile_timer = QTimer(self, interval=2000, timeout=self._profile_tick)
        self.profile_timer.start()
        self.ui_timer = QTimer(self, interval=33, timeout=self._tick)
        self.ui_timer.start()
        self._watch = {"sig": None, "pending": None, "stall": 0, "fails": 0, "next": 0.0, "last": 0.0}
        self.audio_watch = QTimer(self, interval=self.AUDIO_WATCH_MS, timeout=self._audio_watch_tick)
        self.audio_watch.start()
        QApplication.instance().aboutToQuit.connect(self.audio_watch.stop)
        QApplication.instance().installEventFilter(self)
        self._really_quit = False
        self.update_info = None
        self._upd_dialog = None
        self.setup_tray()
        b = self.bridge
        b.upd_found.connect(self._on_update_found)
        b.upd_none.connect(self._on_update_none)
        b.upd_error.connect(self._on_update_error)
        self.upd_timer = QTimer(self, interval=6 * 3600 * 1000, timeout=lambda: self.check_updates(False))
        if not deferred:
            QTimer.singleShot(60, self.init_audio)
            QTimer.singleShot(250, lambda: self.load_results(reset=True))
            QTimer.singleShot(300, self.packs_panel.load)
            self.register_hotkeys()
            self.start_update_checks()
            threading.Thread(target=self._preload, daemon=True).start()

    # ------------------------------------------------------------------ zone de notification
    def setup_tray(self):
        self.tray = None
        self.ic_tray, self.ic_tray_muted = QIcon(), QIcon()
        for sz in (32, 64):
            self.ic_tray.addFile(asset(f"tray_{sz}.png"))
            self.ic_tray_muted.addFile(asset(f"tray_muted_{sz}.png"))
        m = QMenu()
        a = m.addAction(QIcon(asset("tray_32.png")), _('Ouvrir {a0}', a0=(APP_NAME)), self.show_from_tray)
        f = a.font(); f.setBold(True); a.setFont(f)
        m.addSeparator()
        m.addAction(icon("stop", DANGER, 16), _("Couper tous les sons"), self.stop_all)
        m.addAction(icon("grid", TEXT, 16), _("Mini-lecteur"), self.toggle_mini)
        self.act_mic = m.addAction(icon("mic", TEXT, 16), _("Micro actif"))
        self.act_mic.setCheckable(True)
        self.act_mic.triggered.connect(lambda on: (self.engine.mic_on != on) and self.toggle_mic())
        self.act_fx = m.addAction(icon("sparkles", TEXT, 16), _("Effets voix"))
        self.act_fx.setCheckable(True)
        self.act_fx.triggered.connect(lambda on: self.set_fx_enabled(on))
        self.menu_presets = m.addMenu(icon("mic", TEXT, 16), _("Preset voix"))
        self.menu_presets.aboutToShow.connect(self._fill_tray_presets)
        m.addSeparator()
        self.act_upd = m.addAction(icon("refresh", TEXT, 16), _("Rechercher des mises à jour"), self.updates_button)
        m.addAction(icon("power", TEXT, 16), _('Quitter {a0}', a0=(APP_NAME)), self.quit_app)
        self.tray_menu = m
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self.ic_tray, self)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(self._tray_activated)
        self.tray.messageClicked.connect(lambda: self.open_update_dialog() if self.update_info else self.show_from_tray())
        self.tray.show()
        self.update_tray()

    def _fill_tray_presets(self):
        mp = self.menu_presets
        mp.clear()
        cur = self.cfg.get("fx_preset")
        for name in list(PRESETS) + list(self.cfg["user_presets"]):
            act = mp.addAction(("★ " if name in self.cfg["user_presets"] else "") + name)
            act.setCheckable(True)
            act.setChecked(name == cur)
            if name in self.cfg["user_presets"]:
                act.triggered.connect(lambda _=False, n=name: self.apply_preset(n, self.cfg["user_presets"][n]))
            else:
                act.triggered.connect(lambda _=False, n=name: self.apply_preset(n))

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.isVisible() and not self.isMinimized() and self.isActiveWindow():
                self.hide()
            else:
                self.show_from_tray()

    def update_tray(self):
        if not hasattr(self, "act_mic"):
            return
        e = self.engine
        if getattr(self, "tray", None):
            self.tray.setIcon(self.ic_tray if e.mic_on else self.ic_tray_muted)
            p = self.cfg.get("fx_preset")
            fx = ((_(p) if p in PRESETS else p) if p else _("perso")) if e.fx.enabled else _("désactivés")
            self.tray.setToolTip(_('{a0} — micro {a1} • effets : {a2}', a0=(APP_NAME), a1=(_('actif') if e.mic_on else _('COUPÉ')), a2=(fx)))
        self.act_mic.setChecked(e.mic_on)
        self.act_mic.setText(_("Micro actif") if e.mic_on else _("Micro coupé"))
        self.act_fx.setChecked(e.fx.enabled)
        self.act_fx.setText(_('Effets voix : {a0}', a0=(_('activés') if e.fx.enabled else _('désactivés'))))

    def show_from_tray(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.setWindowOpacity(1.0)
        self.raise_()
        self.activateWindow()

    def quit_app(self):
        self._really_quit = True
        if self.remote is not None:
            self.remote.stop()
        if self.browserlink is not None:
            self.browserlink.stop()
        self.close()
        QApplication.instance().quit()

    # ------------------------------------------------------------------ mises à jour
    def start_update_checks(self):
        if self.cfg.get("auto_update", True):
            QTimer.singleShot(8000, lambda: self.check_updates(False))
            self.upd_timer.start()

    def check_updates(self, manual=True):
        if manual and hasattr(self, "upd_status"):
            self.upd_status.setText(_("Recherche en cours…"))

        def job():
            try:
                info = updater.check(VERSION)
            except Exception as ex:
                log.info("Vérification des mises à jour impossible : %s", ex)
                self.bridge.upd_error.emit(str(ex), manual)
                return
            if info:
                self.bridge.upd_found.emit(info, manual)
            else:
                self.bridge.upd_none.emit(manual)
        threading.Thread(target=job, daemon=True).start()

    def _stamp(self):
        import datetime
        return datetime.datetime.now().strftime("%d/%m/%Y à %H:%M")

    def _on_update_found(self, info, manual):
        self.update_info = info
        if hasattr(self, "upd_status"):
            self.upd_status.setText(_("<b style='color:{a0}'>Version {a1} disponible</b> — vérifié le {a2}", a0=(ACCENT2), a1=(info['version']), a2=(self._stamp())))
            self.upd_btn.setText(_('Installer la version {a0}', a0=(info['version'])))
        if not manual and self.cfg.get("skip_version") == info["version"]:
            return
        self.titlebar.upd.set_version(info["version"])
        if getattr(self, "act_upd", None):
            self.act_upd.setText(_('Installer la mise à jour {a0}', a0=(info['version'])))
        if manual or (self.isVisible() and self.isActiveWindow()):
            self.open_update_dialog()
        elif getattr(self, "tray", None):
            self._notif = notify_mod.notify(
                _('Mise à jour {a0} {a1} disponible', a0=(APP_NAME), a1=(info['version'])),
                _("Clique ici pour voir les nouveautés et mettre à jour."), "update",
                [(_("Voir les nouveautés"), self.open_update_dialog), (_("Plus tard"), None)], 12000,
                on_click=self.open_update_dialog)
        else:
            self.toast(_('Mise à jour {a0} disponible — clique sur le badge en haut', a0=(info['version'])))

    def _on_update_none(self, manual):
        if hasattr(self, "upd_status"):
            self.upd_status.setText(_("<span style='color:{a0}'>●</span> {a1} est à jour — vérifié le {a2}", a0=(OK), a1=(APP_NAME), a2=(self._stamp())))
        if manual:
            self.toast(_('{a0} {a1} est la dernière version ✓', a0=(APP_NAME), a1=(VERSION)))

    def _on_update_error(self, msg, manual):
        if hasattr(self, "upd_status"):
            self.upd_status.setText(_("<span style='color:{a0}'>●</span> Impossible de vérifier les mises à jour (connexion à GitHub)", a0=(WARN)))
        if manual:
            self.toast(_("Impossible de joindre GitHub pour vérifier les mises à jour"), True)

    def open_update_dialog(self):
        if not self.update_info:
            self.check_updates(True)
            return
        self.show_from_tray()
        if self._upd_dialog is not None and self._upd_dialog.isVisible():
            self._upd_dialog.raise_()
            return
        self._upd_dialog = UpdateDialog(self, self.update_info)
        self._upd_dialog.show()

    def updates_button(self):
        if self.update_info:
            self.open_update_dialog()
        else:
            self.check_updates(True)

    def set_auto_update(self, on):
        self.cfg["auto_update"] = on
        self.save_later()
        if on:
            self.upd_timer.start()
            self.check_updates(False)
        else:
            self.upd_timer.stop()

    def quit_for_update(self):
        try:
            save_config(self.cfg)
        except Exception:
            log.error("Sauvegarde de la config avant mise à jour impossible", exc_info=True)
        log.info("Fermeture pour installer la mise à jour")
        self.engine.stop_streams()
        if getattr(self, "tray", None):
            self.tray.hide()
        os._exit(0)

    # ------------------------------------------------------------------ démarrage avec Windows
    RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

    def autostart_enabled(self):
        if os.name != "nt":
            return False
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.RUN_KEY) as k:
                winreg.QueryValueEx(k, APP_NAME)
                return True
        except Exception:
            return False

    def set_autostart(self, on):
        if os.name != "nt":
            self.toast(_("Disponible seulement sous Windows"), True)
            return
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                if on:
                    winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, f'"{sys.executable}" --minimized')
                else:
                    try:
                        winreg.DeleteValue(k, APP_NAME)
                    except FileNotFoundError:
                        pass
            self.toast(_('{a0} se lancera au démarrage de Windows', a0=(APP_NAME)) if on else _("Lancement au démarrage désactivé"))
        except Exception as ex:
            self.toast(_('Impossible de modifier le démarrage : {a0}', a0=(ex)), True)

    def set_close_to_tray(self, on):
        self.cfg["close_to_tray"] = on
        self.save_later()

    # ------------------------------------------------------------------ fenêtre sans bordure
    def show_about(self):
        AboutDialog(self).exec()

    def changeEvent(self, e):
        if e.type() == QEvent.WindowStateChange and hasattr(self, "titlebar"):
            self.titlebar.sync_max_icon()
            m = 0 if (self.isMaximized() or self.isFullScreen()) else 1
            self._root_lay.setContentsMargins(m, m, m, m)
        super().changeEvent(e)

    def _edges_at(self, gp):
        ed = Qt.Edge(0)
        if self.isMaximized() or self.isFullScreen():
            return ed
        r = self.frameGeometry()
        E = self.EDGE
        if r.left() - 1 <= gp.x() <= r.left() + E: ed |= Qt.LeftEdge
        if r.right() - E <= gp.x() <= r.right() + 1: ed |= Qt.RightEdge
        if r.top() - 1 <= gp.y() <= r.top() + E: ed |= Qt.TopEdge
        if r.bottom() - E <= gp.y() <= r.bottom() + 1: ed |= Qt.BottomEdge
        return ed

    def _update_edge_cursor(self):
        if QApplication.mouseButtons() != Qt.NoButton or not self.isActiveWindow():
            return
        ed = self._edges_at(QCursor.pos())
        if ed:
            if (ed & Qt.LeftEdge and ed & Qt.TopEdge) or (ed & Qt.RightEdge and ed & Qt.BottomEdge):
                cur = Qt.SizeFDiagCursor
            elif (ed & Qt.RightEdge and ed & Qt.TopEdge) or (ed & Qt.LeftEdge and ed & Qt.BottomEdge):
                cur = Qt.SizeBDiagCursor
            elif ed & (Qt.LeftEdge | Qt.RightEdge):
                cur = Qt.SizeHorCursor
            else:
                cur = Qt.SizeVerCursor
            if self._edge_cursor:
                QApplication.changeOverrideCursor(cur)
            else:
                QApplication.setOverrideCursor(cur)
                self._edge_cursor = True
        elif self._edge_cursor:
            QApplication.restoreOverrideCursor()
            self._edge_cursor = False

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
            try:
                if isinstance(obj, QWidget) and obj.window() is self:
                    ed = self._edges_at(ev.globalPosition().toPoint())
                    if ed and self.windowHandle() is not None:
                        self.windowHandle().startSystemResize(ed)
                        return True
            except Exception:
                pass
        elif ev.type() == QEvent.KeyPress and isinstance(obj, QWidget) and obj.window() is self \
                and obj is QApplication.focusWidget() and hasattr(self, "board_grid"):
            # flèches / Entrée / Suppr dans le board, même si un bouton a le focus
            try:
                if self._board_key(ev):
                    return True
            except Exception:
                log.debug("Touche du board ignorée", exc_info=True)
        return False

    def fade_in(self):
        self.setWindowOpacity(0.0)
        self.show()
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(380)
        self._fade.setStartValue(0.0); self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.start()

    # ------------------------------------------------------------------ helpers
    def save_later(self):
        self._save_timer.start()

    def notify_config_issue(self, in_tray=False):
        """Prévient une seule fois si la config était abîmée au démarrage."""
        done = self.cfg.pop("backup_restored", None)
        if isinstance(done, dict):
            self.save_later()
            self._toast_restored(done)
        state = CONFIG_ISSUE.get("state")
        if state not in ("restored", "reset"):
            return
        CONFIG_ISSUE["state"] = "notified"
        bad = CONFIG_ISSUE.get("bad")
        if state == "restored":
            title = _("Configuration récupérée")
            msg = _("Le fichier de configuration était abîmé. {a0} a repris la dernière copie de sauvegarde : "
                    "tes sons et raccourcis ont été retrouvés, seules les dernières modifications peuvent manquer.",
                    a0=APP_NAME)
        else:
            title = _("Configuration réinitialisée")
            msg = _("Le fichier de configuration était abîmé et aucune copie de sauvegarde n'était utilisable. "
                    "{a0} repart avec les réglages par défaut. Tes fichiers son sont toujours dans le dossier « sons ».",
                    a0=APP_NAME)
        if bad:
            msg += "\n\n" + _("L'ancien fichier a été mis de côté ici :\n{a0}", a0=bad)
        if in_tray and self.tray is not None:
            self._notif = notify_mod.notify(title, msg.split("\n\n")[0], "warn", [(_("Ouvrir Boomsy"), self.show_from_tray)],
                                            15000, on_click=self.show_from_tray)
        else:
            QMessageBox.warning(self, title, msg)

    def toast(self, msg, err=False):
        if err:
            # Les erreurs montrées à l'utilisateur vont au journal, avec la trace si on est dans un except.
            log.warning("Message d'erreur affiché : %s", msg, exc_info=sys.exc_info()[0] is not None)
        self.bridge.toast.emit(msg, err)

    def _toast(self, msg, err):
        self.toastw.show_msg(msg, err)
        if err:
            uisounds.play("erreur")

    def ui(self, fn):
        self.bridge.call.emit(fn)

    def bg(self, fn, *a, **kw):
        threading.Thread(target=fn, args=a, kwargs=kw, daemon=True).start()

    # ------------------------------------------------------------------ construction
    def _build(self):
        root = QWidget(); root.setObjectName("root")
        self.setCentralWidget(root)
        h = QHBoxLayout(root); h.setContentsMargins(1, 1, 1, 1); h.setSpacing(0)
        # le contour de la fenêtre fait tout le tour (avant : caché derrière la barre de titre et la barre de lecture)
        self._root_lay = h

        self.titlebar = TitleBar(self)
        self.nav = self.titlebar.group
        self.nav.idClicked.connect(self.go)
        self.dot_discord, self.dot_mic, self.dot_fx = self.titlebar.dots
        for d, step in ((self.dot_discord, 0), (self.dot_mic, 1)):
            d.on_click = lambda st=step: self.open_setup(st)
            d.setCursor(Qt.PointingHandCursor)
        outer = QVBoxLayout(); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        outer.addWidget(self.titlebar)
        body = QWidget(); outer.addWidget(body, 1)
        h.addLayout(outer)
        h = QHBoxLayout(body); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(0)

        # --- zone principale
        main = QWidget()
        mv = QVBoxLayout(main); mv.setContentsMargins(0, 0, 0, 0); mv.setSpacing(0)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._page_board())
        self.stack.addWidget(self._page_explore())
        self.stack.addWidget(self._page_studio())
        self.stack.addWidget(self._page_settings())
        self.stack.addWidget(self._page_convert())
        mv.addWidget(self.stack, 1)
        mv.addWidget(self._player())
        h.addWidget(main, 1)
        self.nav.button(0).setChecked(True)

    def go(self, i):
        self.nav.button(i).setChecked(True)
        animated_switch(self.stack, i)

    # --- clavier dans le board : flèches pour choisir, Entrée pour jouer, Suppr pour retirer
    def keyPressEvent(self, e):
        if self._board_key(e):
            e.accept()
            return
        super().keyPressEvent(e)

    def _board_key(self, e):
        from PySide6.QtWidgets import QAbstractSpinBox, QTextEdit
        if self.stack.currentIndex() != 0 or e.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            return False
        fw = QApplication.focusWidget()
        if isinstance(fw, (QLineEdit, QComboBox, QAbstractSpinBox, QTextEdit)):
            return False
        items = [w for w in self.board_grid.items if isinstance(w, Pad) and w.isVisible()]
        if not items:
            return False
        k = e.key()
        cur = self._kb_sel if getattr(self, "_kb_sel", None) is not None and self._kb_sel < len(items) else None
        if k in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            if cur is None:
                nxt = 0
            elif k == Qt.Key_Left:
                nxt = max(0, cur - 1)
            elif k == Qt.Key_Right:
                nxt = min(len(items) - 1, cur + 1)
            else:
                g = items[cur].geometry()
                rows = [w for w in items if (w.geometry().top() > g.top() if k == Qt.Key_Down else w.geometry().top() < g.top())]
                if not rows:
                    return True
                ty = min(w.geometry().top() for w in rows) if k == Qt.Key_Down else max(w.geometry().top() for w in rows)
                row = [w for w in rows if w.geometry().top() == ty]
                best = min(row, key=lambda w: abs(w.geometry().center().x() - g.center().x()))
                nxt = items.index(best)
            self._select_pad(items, nxt)
            return True
        if cur is None:
            return False
        fid = next((i for i, p in self.board_pads.items() if p is items[cur]), None)
        fav = next((f for f in self.cfg["favorites"] if f["id"] == fid), None)
        if fav is None:
            return False
        if k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.click_fav(fav)
            return True
        if k in (Qt.Key_Delete, Qt.Key_Backspace):
            self.remove_fav(self.fav_index(fav["id"]))
            items = [w for w in self.board_grid.items if isinstance(w, Pad)]
            if items:
                self._select_pad(items, min(cur, len(items) - 1))
            return True
        if k == Qt.Key_Escape:
            self._select_pad(items, None)
            return True
        return False

    def _select_pad(self, items, i):
        for j, w in enumerate(items):
            w.setSelected(j == i)
        self._kb_sel = i
        if i is not None:
            sc = items[i].parentWidget()
            while sc is not None and not isinstance(sc, QScrollArea):
                sc = sc.parentWidget()
            if sc is not None:
                sc.ensureWidgetVisible(items[i], 20, 20)

    def _page(self, title, subtitle, right=None):
        page = QWidget()
        v = QVBoxLayout(page); v.setContentsMargins(36, 30, 36, 18); v.setSpacing(18)
        hd = QHBoxLayout(); hd.setSpacing(12)
        tv = QVBoxLayout(); tv.setSpacing(2)
        tl_ = QLabel(title); tl_.setFont(font(20, QFont.Bold)); tl_.setStyleSheet(f"color:{TEXT};")
        tv.addWidget(tl_)
        tv.addWidget(label(subtitle, 10, color=MUTED))
        hd.addLayout(tv); hd.addStretch(1)
        if right:
            for w in right:
                hd.addWidget(w)
        v.addLayout(hd)
        return page, v

    def _scroll(self, inner):
        sa = QScrollArea(); sa.setWidgetResizable(True); sa.setFrameShape(QFrame.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sa.setWidget(inner)
        return sa

    # --- board
    def _page_board(self):
        self.board_filter = QLineEdit(); self.board_filter.setPlaceholderText(_("Filtrer mes sons…"))
        self.board_filter.setToolTip(_("Ctrl+K : tout chercher (sons, voix, réglages)"))
        self.board_filter.setFixedSize(220, 36)
        self.board_filter.addAction(icon("search", MUTED, 16), QLineEdit.LeadingPosition)
        self.board_filter.textChanged.connect(lambda _t: (self.refresh_board(), self._board_to_top()))
        rec = Button(_("Enregistrer"), "mic", "ghost"); rec.clicked.connect(lambda: RecordDialog(self).exec())
        rec.setToolTip(_("Enregistrer ta voix ou capturer le son du PC"))
        tts_b = Button(_("Texte → voix"), "wave", "ghost"); tts_b.clicked.connect(lambda: TTSDialog(self).exec())
        dice = Button(_("Au hasard"), "dice", "ghost"); dice.setToolTip(_("Jouer un son au hasard"))
        dice.clicked.connect(self.play_random)
        more = Button(_("Importer"), "folder", "ghost"); more.setToolTip(_("Importer des sons, importer ou exporter un board"))
        more.clicked.connect(lambda: self._board_menu(more.mapToGlobal(more.rect().bottomLeft())))
        self.view_seg = Segmented([_("Grille"), _("Liste")], 0 if self.cfg["board_view"] == "grid" else 1,
                                  icons=["grid", "list"])
        self.view_seg.setToolTip(_("Affichage : grille ou liste"))
        self.view_seg.changed.connect(lambda i: self.set_board_view("grid" if i == 0 else "list"))
        page, v = self._page(_("Mon board"), _("Tes sons, prêts à partir dans le chat vocal"),
                             [self.board_filter, self.view_seg, rec, tts_b, dice, more])
        body = QHBoxLayout(); body.setSpacing(24)
        # dossiers (colonne de gauche)
        side = QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(200)
        sv = QVBoxLayout(side); sv.setContentsMargins(0, 0, 0, 0); sv.setSpacing(2)
        self.folder_list = QVBoxLayout(); self.folder_list.setSpacing(2)
        sv.addLayout(self.folder_list)
        sv.addStretch(1)
        sep = QFrame(); sep.setFixedHeight(1); sep.setStyleSheet(f"background:{BORDER};")
        sv.addWidget(sep)
        self.board_plays = label("", 9, color=MUTED); self.board_plays.setContentsMargins(10, 10, 0, 0)
        sv.addWidget(self.board_plays)
        st = QPushButton(_("Voir mes stats")); st.setCursor(Qt.PointingHandCursor); st.setFont(font(9, QFont.DemiBold))
        st.setStyleSheet(f"QPushButton{{color:{ACCENT}; background:transparent; border:none; padding:2px 10px; text-align:left;}}"
                         f"QPushButton:hover{{text-decoration:underline;}}")
        st.clicked.connect(lambda: profiles_mod.StatsDialog(self).exec())
        sv.addWidget(st, 0, Qt.AlignLeft)
        body.addWidget(side)
        # sons (colonne principale)
        main_col = QVBoxLayout(); main_col.setSpacing(10)
        hd = QHBoxLayout(); hd.setSpacing(10)
        self.board_title = label("", 11.5, QFont.Bold)
        self.board_count = label("", 9.5, color=MUTED)
        hd.addWidget(self.board_title); hd.addWidget(self.board_count); hd.addStretch(1)
        hd.addWidget(label(_("Clic pour jouer • Maj+clic pour écouter seul • clic droit pour les options"), 9, color=MUTED))
        main_col.addLayout(hd)
        wrap = QWidget(); wl = QVBoxLayout(wrap); wl.setContentsMargins(0, 0, 8, 8)
        self.board_grid = FlowGrid(*self._board_metrics(), gap=12 if self.cfg["board_view"] == "grid" else 6,
                                   reorderable=True)
        self.board_grid.reordered.connect(self.reorder_fav)
        wl.addWidget(self.board_grid); wl.addStretch(1)
        self.board_empty = QFrame(); self.board_empty.setObjectName("card")
        self.board_empty.setMinimumHeight(280)
        el = QVBoxLayout(self.board_empty); el.setAlignment(Qt.AlignCenter); el.setSpacing(10)
        el.setContentsMargins(32, 32, 32, 32)
        ic = QLabel(); ic.setPixmap(icon_pixmap("volume", ACCENT, 40)); ic.setAlignment(Qt.AlignCenter)
        el.addWidget(ic)
        self.empty_title = label(_("Ton board est vide"), 12, QFont.Bold); self.empty_title.setAlignment(Qt.AlignCenter); el.addWidget(self.empty_title)
        self.empty_sub = label(_("Trouve des sons dans « Explorer » et clique sur « Ajouter au board », ou glisse tes fichiers MP3 dans la fenêtre."), 10, color=MUTED)
        self.empty_sub.setAlignment(Qt.AlignCenter); el.addWidget(self.empty_sub)
        bh = QHBoxLayout(); bh.setSpacing(10); bh.addStretch(1)
        b = Button(_("Explorer les sons"), "search", "primary"); b.setMinimumWidth(180)
        b.clicked.connect(lambda: self.go(1))
        bh.addWidget(b)
        b2 = Button(_("Importer mes fichiers"), "plus", "ghost"); b2.setMinimumWidth(180)
        b2.clicked.connect(lambda: self.add_local_files())
        bh.addWidget(b2); bh.addStretch(1)
        el.addSpacing(6); el.addLayout(bh)
        wl.insertWidget(0, self.board_empty)
        self.board_scroll = self._scroll(wrap)
        main_col.addWidget(self.board_scroll, 1)
        body.addLayout(main_col, 1)
        v.addLayout(body, 1)
        return page

    def _board_metrics(self):
        if self.cfg.get("board_view") == "list":
            return 2000, 48
        w, h = PAD_SIZES[self.cfg["pad_size"]]
        return w + 40, h

    def set_board_view(self, view):
        def change():
            self.cfg["board_view"] = view
            self.board_grid.gap = 12 if view == "grid" else 6
            self.board_grid.set_metrics(*self._board_metrics())
            self.save_later(); self.refresh_board()
        if view != self.cfg.get("board_view"):
            crossfade(self.board_scroll, change, rise=8)
        else:
            change()

    def _board_menu(self, pos):
        m = QMenu(self)
        m.addAction(icon("plus", TEXT, 16), _("Importer des sons (MP3, WAV…)"), self.add_local_files)
        m.addAction(icon("folder", TEXT, 16), _("Importer un board (.boomsy)…"), self.import_board_dialog)
        m.addSeparator()
        m.addAction(icon("save", TEXT, 16), _("Exporter tout le board (.boomsy)…"), lambda: self.export_board(None))
        cur = self.cfg.get("current_folder")
        if cur and cur not in VIRTUAL_FOLDERS:
            m.addAction(icon("save", TEXT, 16), _("Exporter le dossier « {f} »…", f=cur), lambda: self.export_board(cur))
        m.addAction(icon("shield", TEXT, 16), _("Sauvegarder tout Boomsy (sons, board, réglages)…"), self.backup_all)
        m.addAction(icon("monitor", TEXT, 16), _("Capturer le son du PC…"), lambda: RecordDialog(self, 1).exec())
        m.addAction(icon("clock", TEXT, 16), _("Garder les 30 dernières secondes (replay)"), self.save_replay)
        m.addAction(icon("fire", TEXT, 16), _("Mes statistiques"), lambda: profiles_mod.StatsDialog(self).exec())
        m.addAction(icon("sparkles", TEXT, 16), _("Mon bilan Boomsy (image à partager)"), lambda: profiles_mod.RecapDialog(self).exec())
        m.addAction(icon("sparkles", TEXT, 16), _("Revoir la visite guidée"), lambda: self.start_tour(True))
        m.addSeparator()
        sm = m.addMenu(icon("grid", TEXT, 16), _("Taille des pads"))
        for k, t in (("s", _("Petits")), ("m", _("Moyens")), ("l", _("Grands"))):
            a = sm.addAction(t, lambda kk=k: self.set_pad_size(kk))
            a.setCheckable(True); a.setChecked(self.cfg["pad_size"] == k)
        m.exec(pos)

    def set_pad_size(self, k):
        self.cfg["pad_size"] = k
        self.board_grid.set_metrics(*self._board_metrics())
        self.save_later(); self.refresh_board()

    # --- explorer
    def _page_explore(self):
        page, v = self._page(_("Explorer"), _("Des milliers de sons • Maj+clic pour écouter dans ton casque seulement"))
        bar = QHBoxLayout(); bar.setSpacing(10)
        self.q = QLineEdit(); self.q.setPlaceholderText(_("Rechercher un son : bruh, vine boom, among us…"))
        self.q.setFixedHeight(44); self.q.setFont(font(10.5)); self.q.setStyleSheet("QLineEdit{min-height:42px;}")
        self.q.addAction(icon("search", MUTED, 18), QLineEdit.LeadingPosition)
        self.q.returnPressed.connect(self.do_search)
        bar.addWidget(self.q, 1)
        b1 = Button(_("Rechercher"), None, "primary"); b1.setFixedHeight(44); b1.setMinimumWidth(130)
        b1.clicked.connect(self.do_search)
        bar.addWidget(b1)
        v.addLayout(bar)
        # catégories : tendances, ou une recherche toute prête
        self.explore_chips = []
        cats = [(_("Tendances"), None), (_("Memes"), "meme"), (_("Gaming"), "gaming"),
                (_("Réactions"), "reaction"), (_("Musique"), "music"), (_("Discord"), "discord")]
        row = QHBoxLayout(); row.setSpacing(8)
        for i, (txt, query) in enumerate(cats):
            c = Chip(txt); c.setChecked(i == 0)
            c.clicked.connect(lambda _c=False, q=query, ch=c: self._explore_cat(q, ch))
            row.addWidget(c); self.explore_chips.append(c)
        row.addStretch(1)
        hl = label(_("Écoute au survol"), 9.5, color=MUTED)
        hl.setToolTip(_("Laisse la souris sur un son pour l'entendre dans ton casque, sans que tes amis l'entendent"))
        row.addWidget(hl)
        self.hover_toggle = Toggle(self.cfg.get("hover_preview", True))
        self.hover_toggle.setToolTip(hl.toolTip())
        self.hover_toggle.toggled.connect(self.set_hover_preview)
        row.addWidget(self.hover_toggle)
        v.addLayout(row)
        body = QHBoxLayout(); body.setSpacing(20)
        left = QVBoxLayout(); left.setSpacing(6)
        self.res_info = label("", 9, QFont.DemiBold, MUTED)
        left.addWidget(self.res_info)
        wrap = QWidget(); wl = QVBoxLayout(wrap); wl.setContentsMargins(0, 0, 8, 8); wl.setSpacing(16)
        self.res_grid = FlowGrid(min_w=2000, row_h=56, gap=6)
        wl.addWidget(self.res_grid)
        self.more_btn = Button(_("Charger plus de sons"), "plus", "ghost"); self.more_btn.setFixedWidth(240)
        self.more_btn.clicked.connect(lambda: self.load_results(reset=False))
        wl.addWidget(self.more_btn, 0, Qt.AlignHCenter)
        wl.addStretch(1)
        left.addWidget(self._scroll(wrap), 1)
        body.addLayout(left, 1)
        self.packs_panel = packs_mod.PacksPanel(self)
        body.addWidget(self.packs_panel, 0, Qt.AlignTop)
        v.addLayout(body, 1)
        return page

    def _explore_cat(self, query, chip):
        for c in self.explore_chips:
            c.setChecked(c is chip)
        if query is None:
            self.q.clear()
            self.do_trending()
        else:
            self.q.setText(query)
            self.do_search()

    # --- convertisseur
    def _page_convert(self):
        page, v = self._page(_("Convertir"), _("Change le format d'un son, ou garde seulement le son d'une vidéo"))
        self.converter = converter_page.ConverterPanel(self)
        v.addWidget(self.converter, 1)
        return page

    # --- studio voix
    def _page_studio(self):
        self.fx_toggle = Toggle(self.cfg["fx_enabled"])
        self.fx_toggle.toggled.connect(self.set_fx_enabled)
        self.hear_toggle = Toggle(self.cfg["hear_self"])
        self.hear_toggle.toggled.connect(self.set_hear_self)
        self.hear_toggle.setToolTip(_("Entendre ta propre voix traitée dans ton casque (utilise un casque, pas des enceintes !)"))

        def pair(txt, w):
            box = QWidget(); hl = QHBoxLayout(box); hl.setContentsMargins(12, 0, 4, 0); hl.setSpacing(8)
            hl.addWidget(label(txt, 9.5, QFont.DemiBold, MUTED)); hl.addWidget(w)
            return box
        self.studio_mode = Segmented([_("Simple"), _("Avancé")], 0 if self.cfg["studio_simple"] else 1)
        self.studio_mode.setFixedHeight(36)
        self.studio_mode.changed.connect(lambda i: self.set_studio_simple(i == 0))
        self.eq_btn = Button(_("Égaliseur"), "sliders", "ghost")
        self.eq_btn.setToolTip(_("Basses, médiums, aigus de ton micro"))
        self.eq_btn.clicked.connect(self.open_equalizer)
        self.update_eq_button()
        page, v = self._page(_("Studio voix"), _("Transforme ta voix en direct pour tes amis, sur Fluxer ou en jeu"),
                             [self.eq_btn, self.studio_mode, pair(_("M'écouter"), self.hear_toggle), pair(_("Effets"), self.fx_toggle)])
        body = QHBoxLayout(); body.setSpacing(24)
        # presets (colonne de gauche, mode avancé)
        self.preset_side = QFrame(); self.preset_side.setObjectName("sidebar"); self.preset_side.setFixedWidth(200)
        ps = QVBoxLayout(self.preset_side); ps.setContentsMargins(0, 0, 0, 0); ps.setSpacing(0)
        # en-tête cliquable : la liste des presets se déroule ou se replie
        phead = QWidget(); phead.setCursor(Qt.PointingHandCursor); phead.setToolTip(_("Afficher ou masquer les presets"))
        phl = QHBoxLayout(phead); phl.setContentsMargins(10, 0, 6, 6); phl.setSpacing(6)
        phl.addWidget(label(_("Presets"), 8.5, QFont.DemiBold, DIM)); phl.addStretch(1)
        self.preset_chev = QLabel(); phl.addWidget(self.preset_chev)
        ps.addWidget(phead)
        pw = QWidget(); self.preset_list = QVBoxLayout(pw); self.preset_list.setContentsMargins(0, 0, 6, 0)
        self.preset_list.setSpacing(2)
        self.preset_scroll = self._scroll(pw)
        ps.addWidget(self.preset_scroll, 1)
        self.preset_fill = QWidget(); ps.addWidget(self.preset_fill, 1)
        phead.mousePressEvent = lambda _e: self.set_presets_open(not self.preset_scroll.isVisible())
        self.set_presets_open(bool(self.cfg.get("presets_open", False)), save=False)
        body.addWidget(self.preset_side)
        inner = QWidget(); il = QVBoxLayout(inner); il.setContentsMargins(0, 0, 8, 12); il.setSpacing(14)

        # écran de contrôle : preset actif, voix avant/après, niveaux
        top = card(); tl = QHBoxLayout(top); tl.setContentsMargins(22, 18, 22, 16); tl.setSpacing(18)
        mon = QVBoxLayout(); mon.setSpacing(12)
        th = QHBoxLayout(); th.setSpacing(10)
        self.preset_title = label("", 16, QFont.Bold)
        self.preset_hint = label("", 9.5, color=MUTED)
        th.addWidget(self.preset_title); th.addWidget(self.preset_hint, 0, Qt.AlignBottom); th.addStretch(1)
        lg = label(f"<span style='color:{MUTED}'>━</span> " + _("Ta voix") + f" &nbsp; <span style='color:{ACCENT}'>━</span> "
                   + _("Après effets"), 8.5, color=MUTED)
        th.addWidget(lg)
        mon.addLayout(th)
        self.scope = Scope(); self.scope.setFixedHeight(92)
        self.scope.setToolTip(_("Ta voix en direct : avant les effets (gris) et après (couleur)"))
        mon.addWidget(self.scope)
        prow = QHBoxLayout(); prow.setSpacing(10)
        self.b_voice_preview = Button(_("Écouter sur ma voix"), "headphones", "ghost")
        self.b_voice_preview.setToolTip(_("Enregistre 4 secondes de ta voix une fois, puis écoute chaque preset dessus. Clic droit : réenregistrer."))
        self.b_voice_preview.clicked.connect(self.voice_preview)
        self.b_voice_preview.setContextMenuPolicy(Qt.CustomContextMenu)
        self.b_voice_preview.customContextMenuRequested.connect(lambda _p: self.voice_preview(rerecord=True))
        prow.addWidget(self.b_voice_preview)
        bs = Button(_("Enregistrer comme preset"), "save", "ghost"); bs.clicked.connect(self.save_user_preset)
        prow.addWidget(bs)
        prow.addStretch(1)
        self.fx_count = label("", 8.5, color=DIM)
        prow.addWidget(self.fx_count)
        mon.addLayout(prow)
        tl.addLayout(mon, 1)
        for attr, txt in (("m_in", _("Entrée")), ("m_out", _("Sortie"))):
            col = QVBoxLayout(); col.setSpacing(6)
            m = Meter(vertical=True); m.setFixedWidth(8); setattr(self, attr, m)
            col.addWidget(m, 1, Qt.AlignHCenter)
            col.addWidget(label(txt, 8, color=MUTED), 0, Qt.AlignHCenter)
            tl.addLayout(col)
        il.addWidget(top)

        # mode simple : les presets en tuiles
        self.preset_tiles = FlowGrid(min_w=200, row_h=66, gap=10)
        il.addWidget(self.preset_tiles)

        # mode avancé : la chaîne d'effets
        chain = QWidget(); cv = QVBoxLayout(chain); cv.setContentsMargins(0, 0, 0, 0); cv.setSpacing(8)
        ch = QHBoxLayout(); ch.setSpacing(10)
        ch.addWidget(label(_("Chaîne d'effets"), 11.5, QFont.Bold))
        ch.addWidget(label(_("Ta voix passe dans chaque effet actif, de haut en bas"), 9, color=MUTED), 0, Qt.AlignBottom)
        ch.addStretch(1)
        cv.addLayout(ch)
        self.knobs = {}
        self.mod_toggles = {}
        self.mod_summaries = {}
        self.mod_bodies = {}
        self.mod_state = {}
        P = self.cfg["fx"]
        open_mods = set(self.cfg.get("studio_open", ["voice"]))

        def module(key, title, ic, knobs, extra=None):
            c = QFrame(); c.setObjectName("card")
            cl = QVBoxLayout(c); cl.setContentsMargins(16, 4, 16, 4); cl.setSpacing(0)
            hd_w = QWidget(); hd_w.setCursor(Qt.PointingHandCursor); hd_w.setFixedHeight(48)
            hd = QHBoxLayout(hd_w); hd.setContentsMargins(0, 0, 0, 0); hd.setSpacing(12)
            il_ = QLabel(); il_.setPixmap(icon_pixmap(ic, MUTED, 18)); il_.setFixedWidth(20); hd.addWidget(il_)
            tt = label(title, 10.5, QFont.DemiBold); tt.setFixedWidth(200); hd.addWidget(tt)
            sm = label("", 9, color=MUTED); self.mod_summaries[key] = sm
            sm.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # un résumé plus long n'élargit pas la carte
            hd.addWidget(sm, 1)
            chev = QLabel(); hd.addWidget(chev)
            stl = label("", 9, QFont.DemiBold); stl.setFixedWidth(70); stl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            hd.addWidget(stl)
            self.mod_state[key] = (stl, il_, ic, c)
            tg = Toggle(P[key]["on"])
            tg.setToolTip(_("Activer ou désactiver cet effet"))
            tg.toggled.connect(lambda on, k=key: self.fx_set(k, "on", on))
            self.mod_toggles[key] = tg
            hd.addWidget(tg)
            cl.addWidget(hd_w)
            bw = QWidget(); bl = QGridLayout(bw); bl.setContentsMargins(32, 0, 0, 14)
            bl.setHorizontalSpacing(28); bl.setVerticalSpacing(6)
            col0 = 0
            if extra:
                bl.addWidget(extra, 0, 0, Qt.AlignLeft | Qt.AlignVCenter)
                col0 = 2
            for i, (param, lbl, vmin, vmax, fmt, step, log, scale) in enumerate(knobs):
                val = P[key][param] / scale
                kb = ParamSlider(lbl, vmin, vmax, val, fmt, default=DEFAULT_FX[key][param] / scale, step=step, log=log)
                kb.valueChanged.connect(lambda v_, k=key, pa=param, sc=scale: self.fx_set(k, pa, v_ * sc))
                kb.valueChanged.connect(lambda _v, k=key: self._update_mod_summary(k))
                self.knobs[(key, param)] = (kb, scale)
                r_, c_ = divmod(i + col0, 2)
                bl.addWidget(kb, r_, c_)
            cl.addWidget(bw)
            self.mod_bodies[key] = (bw, chev)

            def toggle_open(_e=None, k=key):
                self._set_mod_open(k, self.mod_bodies[k][0].isHidden())
            hd_w.mousePressEvent = toggle_open
            self._set_mod_open(key, key in open_mods, save=False)
            cv.addWidget(c)

        NOTES = [_(n) for n in ["Do","Do#","Ré","Ré#","Mi","Fa","Fa#","Sol","Sol#","La","La#","Si"]]
        self.voice_mode = Segmented([_("Normal"), _("Robot"), _("Chuchot")], int(P["voice"]["mode"]))
        install_reset(self.voice_mode, 0, lambda i: self.voice_mode.setIndex(i, emit=True), _("Normal"))
        self.voice_mode.changed.connect(lambda i: self.fx_set("voice", "mode", i))
        module("voice", _("Voix"), "mic", [
            ("pitch", _("Hauteur"), -12, 12, "{:+.1f} " + _("demi-t"), 0.5, False, 1),
            ("formant", _("Timbre"), -8, 8, "{:+.1f}", 0.5, False, 1),
        ], self.voice_mode)
        self.at_scale_seg = Segmented([_("Chroma"), _("Majeure"), _("Mineure")], int(P["autotune"]["scale"]))
        install_reset(self.at_scale_seg, 0, lambda i: self.at_scale_seg.setIndex(i, emit=True), _("Chroma"))
        self.at_scale_seg.changed.connect(lambda i: self.fx_set("autotune", "scale", i))
        module("autotune", _("Auto-tune"), "wave", [
            ("key", _("Tonalité"), 0, 11, lambda v: NOTES[int(round(v)) % 12], 1, False, 1),
            ("speed", _("Vitesse"), 0, 200, lambda v: _("instant") if v < 1 else f"{v:.0f} ms", 1, False, 1),
            ("strength", _("Force"), 0, 100, "{:.0f}%", 1, False, 0.01),
        ], self.at_scale_seg)
        self.den_seg = Segmented([_("Auto-silence"), _("Continu")], 0 if P["denoise"].get("vad", True) else 1)
        install_reset(self.den_seg, 0, lambda i: self.den_seg.setIndex(i, emit=True), _("Auto-silence"))
        self.den_seg.changed.connect(lambda i: self.fx_set("denoise", "vad", i == 0))
        self.den_seg.setToolTip(_("Auto-silence : coupe ton micro quand tu ne parles pas (clavier, souris…)"))
        module("denoise", _("Anti-bruit intelligent"), "ear", [
            ("strength", _("Intensité"), 0, 100, "{:.0f}%", 1, False, 0.01),
        ], self.den_seg)
        module("reverb", _("Réverbération"), "sparkles", [
            ("size", _("Taille"), 0, 100, "{:.0f}%", 1, False, 0.01),
            ("damping", _("Amorti"), 0, 100, "{:.0f}%", 1, False, 0.01),
            ("mix", _("Mix"), 0, 100, "{:.0f}%", 1, False, 0.01),
        ])
        module("echo", _("Écho"), "wave", [
            ("time", _("Temps"), 30, 1000, "{:.0f} ms", 1, True, 0.001),
            ("feedback", _("Répétitions"), 0, 90, "{:.0f}%", 1, False, 0.01),
            ("mix", _("Mix"), 0, 100, "{:.0f}%", 1, False, 0.01),
        ])
        module("chorus", _("Chorus"), "users", [
            ("rate", _("Vitesse"), 0.1, 8, "{:.1f} Hz", 0.1, True, 1),
            ("depth", _("Profondeur"), 0, 100, "{:.0f}%", 1, False, 0.01),
            ("mix", _("Mix"), 0, 100, "{:.0f}%", 1, False, 0.01),
        ])
        module("crunch", _("Distorsion"), "fire", [
            ("drive", _("Saturation"), 0, 40, "{:.0f} dB", 0.5, False, 1),
            ("bits", _("Bits"), 4, 16, "{:.0f} bits", 1, False, 1),
        ])
        module("filter", _("Filtre radio"), "volume", [
            ("low", _("Coupe graves"), 20, 2000, "{:.0f} Hz", 1, True, 1),
            ("high", _("Coupe aigus"), 1000, 20000, "{:.0f} Hz", 10, True, 1),
        ])
        module("ring", _("Modulateur alien"), "sparkles", [
            ("freq", _("Fréquence"), 5, 1000, "{:.0f} Hz", 1, True, 1),
            ("mix", _("Mix"), 0, 100, "{:.0f}%", 1, False, 0.01),
        ])
        module("gate", _("Gate (seuil)"), "ear", [
            ("threshold", _("Seuil"), -80, -10, "{:.0f} dB", 1, False, 1),
        ])
        module("dyn", _("Compresseur & volume"), "power", [
            ("comp", _("Compression"), 0, 100, "{:.0f}%", 1, False, 0.01),
            ("gain", _("Gain sortie"), -12, 12, "{:+.1f} dB", 0.5, False, 1),
        ])
        il.addWidget(chain)
        tip = label(_("Astuce : clique ou glisse sur une glissière pour régler, double-clic pour la remettre à zéro, "
                      "clic sur un effet pour l'ouvrir."), 9, color=DIM, wrap=True)
        il.addWidget(tip)
        self.studio_simple_hint = label(_("Mode simple : choisis un preset. Passe en « Avancé » pour régler chaque effet."),
                                        9.5, color=MUTED, wrap=True)
        il.addWidget(self.studio_simple_hint)
        self.studio_advanced = (chain, tip, self.preset_side)
        il.addStretch(1)
        self.studio_scroll = self._scroll(inner)
        body.addWidget(self.studio_scroll, 1)
        v.addLayout(body, 1)
        self.refresh_presets()
        self.update_knob_looks()
        self.set_studio_simple(self.cfg["studio_simple"], save=False)
        return page

    def open_equalizer(self):
        import eq as eq_mod
        d = eq_mod.EqualizerDialog(self)
        d.exec()
        self.update_eq_button()

    def update_eq_button(self):
        if not hasattr(self, "eq_btn"):
            return
        on = bool((self.cfg.get("mic_eq") or {}).get("on"))
        self.eq_btn.setText(_("Égaliseur · activé") if on else _("Égaliseur"))
        self.eq_btn.setIcon(icon("sliders", ACCENT if on else TEXT, 18))

    def _set_mod_open(self, key, on, save=True):
        bw, chev = self.mod_bodies[key]
        reveal(bw, on)
        chev.setPixmap(icon_pixmap("chevup" if on else "chevdown", MUTED, 16))
        if save:
            opened = set(self.cfg.get("studio_open", ["voice"]))
            (opened.add if on else opened.discard)(key)
            self.cfg["studio_open"] = sorted(opened)
            self.save_later()

    def _update_mod_summary(self, key):
        sm = self.mod_summaries.get(key)
        if sm is None:
            return
        parts = [f"{kb.label} {kb.text()}" for (k, _p), (kb, _s) in self.knobs.items() if k == key]
        sm.setText("  •  ".join(parts))

    def set_studio_simple(self, on, save=True):
        page = self.stack.widget(2) if hasattr(self, "stack") and self.stack.count() > 2 else None
        if page is not None and page.isVisible() and self.cfg.get("studio_simple") != on:
            top = max(0, self.studio_scroll.mapTo(page, QPoint(0, 0)).y() - 4)   # sous l'en-tête de la page
            crossfade(page, lambda: self._apply_studio_simple(on, save), rise=8, top=top)
        else:
            self._apply_studio_simple(on, save)

    def _apply_studio_simple(self, on, save):
        for w in self.studio_advanced:
            w.setVisible(not on)
        self.preset_tiles.setVisible(on)
        self.studio_simple_hint.setVisible(on)
        self.studio_mode.setIndex(0 if on else 1)
        self.cfg["studio_simple"] = on
        if save:
            self.save_later()

    def voice_preview(self, rerecord=False):
        """Aperçu du preset actif sur un échantillon de ta voix (dans ton casque seulement)."""
        e = self.engine
        if getattr(self, "_vp_recording", False):
            return
        sample = getattr(self, "_voice_sample", None)
        if sample is None or rerecord:
            if e.mic_stream is None:
                self.toast(_("Choisis ton micro dans Réglages"), True)
                return
            self._vp_recording = True
            e.start_recording(processed=False)
            left = [4]

            def tick():
                if left[0] > 0:
                    self.b_voice_preview.setText(_("Parle… {n}", n=left[0]))
                    left[0] -= 1
                    QTimer.singleShot(1000, tick)
                    return
                self._vp_recording = False
                self._voice_sample = e.stop_recording()
                self.b_voice_preview.setText(_("Écouter sur ma voix"))
                if len(self._voice_sample) < eng.SR // 2:
                    self._voice_sample = None
                    self.toast(_("Rien enregistré : vérifie ton micro"), True)
                    return
                self.voice_preview()
            tick()
            return
        params = copy.deepcopy(self.cfg["fx"])
        enabled = e.fx.enabled

        def job():
            from dsp import render
            y = render(sample, params) if enabled else sample
            st = np.repeat(np.clip(y, -1, 1).astype(np.float32)[:, None], 2, axis=1)
            e.stop_key("__vpreview", fade=False)
            e.play_array(st, 1.0, "__vpreview", monitor_only=True)
        self.bg(job)

    # --- réglages
    def _page_settings(self):
        page, v = self._page(_("Réglages"), _("Périphériques audio, raccourcis et configuration du chat vocal"))
        sec = {}         # section -> cartes

        class _Col:      # range chaque carte dans la section en cours
            cur = "audio"

            def addWidget(_s, w):
                sec.setdefault(_Col.cur, []).append(w)
        il = _Col()

        dev = card(); g = QGridLayout(dev); g.setContentsMargins(24, 20, 24, 22); g.setHorizontalSpacing(18); g.setVerticalSpacing(12)
        g.addWidget(label(_("Périphériques audio"), 12, QFont.Bold), 0, 0, 1, 3)
        self.cb_mic, self.cb_cable, self.cb_mon = QComboBox(), QComboBox(), QComboBox()
        rows = [("mic", _("Mon micro"), _("Ton vrai micro (ta voix)"), self.cb_mic),
                ("users", _("Sortie vers le chat vocal"), _("Choisis « CABLE Input (VB-Audio Virtual Cable) »"), self.cb_cable),
                ("headphones", _("Mon casque"), _("Là où toi tu entends les sons"), self.cb_mon)]
        for r, (ic, t, sub, cb) in enumerate(rows, start=1):
            il_ = QLabel(); il_.setPixmap(icon_pixmap(ic, ACCENT2, 20))
            g.addWidget(il_, r, 0)
            tv = QVBoxLayout(); tv.setSpacing(0)
            tv.addWidget(label(t, 10.5, QFont.DemiBold)); tv.addWidget(label(sub, 8.5, color=MUTED))
            w = QWidget(); w.setLayout(tv); w.setMinimumWidth(260)
            g.addWidget(w, r, 1)
            cb.setMinimumWidth(380)
            g.addWidget(cb, r, 2)
        br = QHBoxLayout(); br.setSpacing(10); br.addStretch(1)
        b_vb = Button(_("Installer VB-Cable"), "power", "ghost"); b_vb.clicked.connect(lambda: VBCableDialog(self).exec())
        b_ref = Button(_("Actualiser"), "refresh", "ghost"); b_ref.clicked.connect(lambda: self.reconnect_audio(manual=True))
        b_ref.setToolTip(_("Relit la liste des micros et casques (après en avoir branché un)"))
        b_app = Button(_("Appliquer"), None, "primary"); b_app.setFixedWidth(140); b_app.clicked.connect(lambda: self.apply_devices(False))
        br.insertWidget(0, b_vb); br.addWidget(b_ref); br.addWidget(b_app)
        g.addLayout(br, 4, 0, 1, 3)
        g.setColumnStretch(2, 1)
        il.addWidget(dev)

        q = card(); ql = QGridLayout(q); ql.setContentsMargins(24, 20, 24, 22); ql.setHorizontalSpacing(18); ql.setVerticalSpacing(10)
        ql.addWidget(label(_("Qualité audio"), 12, QFont.Bold), 0, 0, 1, 3)
        ql.addWidget(label(_("Tampon audio"), 10.5, QFont.DemiBold), 1, 0)
        self.cb_buf = QComboBox()
        self._buf_opts = [(20, _("20 ms — très réactif (PC puissant)")), (40, _("40 ms — recommandé")),
                          (80, _("80 ms — anti-craquements maximum")), (120, _("120 ms — PC très chargé"))]
        self.cb_buf.addItems([t for _v, t in self._buf_opts])
        cur = int(self.cfg.get("buffer_ms", 40))
        self.cb_buf.setCurrentIndex(next((i for i, (v, _t) in enumerate(self._buf_opts) if v == cur), 1))
        self.cb_buf.currentIndexChanged.connect(self.set_buffer)
        ql.addWidget(self.cb_buf, 1, 1)
        ql.addWidget(label(_("Si tes amis entendent des craquements ou des coupures, augmente le tampon."), 9, color=MUTED, wrap=True), 2, 0, 1, 3)
        self.diag_lbl = QLabel(); self.diag_lbl.setFont(font(9.5)); self.diag_lbl.setWordWrap(True)
        self.diag_lbl.setTextFormat(Qt.RichText)
        ql.addWidget(self.diag_lbl, 3, 0, 1, 3)
        b_log = Button(_("Ouvrir le journal d'erreurs"), "folder", "ghost")
        b_log.setToolTip(_("Si tu signales un bug, joins le fichier boomsy.log de ce dossier."))
        b_log.clicked.connect(lambda: self.open_folder(applog.LOG_DIR))
        lr = QHBoxLayout(); lr.addWidget(b_log); lr.addStretch(1)
        ql.addLayout(lr, 4, 0, 1, 3)
        ql.setColumnStretch(2, 1)
        il.addWidget(q)

        _Col.cur = "hotkeys"
        hk = card(); hg = QGridLayout(hk); hg.setContentsMargins(24, 20, 24, 22); hg.setVerticalSpacing(10); hg.setHorizontalSpacing(14)
        hg.addWidget(label(_("Raccourcis globaux"), 12, QFont.Bold), 0, 0, 1, 4)
        hg.addWidget(label(_("Marchent même quand tu es en jeu. Les raccourcis des sons se règlent par clic droit sur un pad."),
                           9, color=MUTED, wrap=True), 1, 0, 1, 4)
        self.hk_labels = {}
        for r, (k, t) in enumerate([("stop", _("Couper tous les sons")), ("mute", _("Couper / réactiver mon micro")),
                                     ("fx", _("Activer / désactiver les effets voix")),
                                     ("random", _("Jouer un son au hasard (dossier affiché)")),
                                     ("mini", _("Afficher / cacher le mini-lecteur")),
                                     ("wheel", _("Roue de sons (maintenir, viser, relâcher)")),
                                     ("replay", _("Garder les 30 dernières secondes (replay)")),
                                     ("ptt", _("Parler seulement en maintenant la touche (push-to-talk)"))], start=2):
            hg.addWidget(label(t, 10.5), r, 0)
            lb = QLabel(); lb.setFont(font(9.5, QFont.DemiBold, "Consolas"))
            lb.setStyleSheet(f"background:{SURFACE3}; border:1px solid {BORDER}; border-radius:8px; padding:6px 12px; color:{TEXT};")
            self.hk_labels[k] = lb
            hg.addWidget(lb, r, 1)
            b1 = Button(_("Changer"), "keyboard", "ghost"); b1.clicked.connect(lambda _=False, kk=k: self.change_global_hotkey(kk))
            b2 = Button("", "trash", "ghost"); b2.setFixedWidth(44); b2.setToolTip(_("Supprimer"))
            b2.clicked.connect(lambda _=False, kk=k: self.set_global_hotkey(kk, None))
            hg.addWidget(b1, r, 2); hg.addWidget(b2, r, 3)
        hg.setColumnStretch(0, 1)
        il.addWidget(hk)
        _Col.cur = "combos"
        il.addWidget(self._combos_card())
        _Col.cur = "auto"
        il.addWidget(self._reactions_card())
        il.addWidget(self._profiles_card())
        _Col.cur = "remote"
        il.addWidget(self._remote_card())
        il.addWidget(self._browser_card())
        self.update_hotkey_labels()
        _Col.cur = "updates"

        up = card(); ug = QGridLayout(up); ug.setContentsMargins(24, 20, 24, 20); ug.setVerticalSpacing(10)
        ug.addWidget(label(_("Mises à jour"), 12, QFont.Bold), 0, 0, 1, 2)
        ug.addWidget(label(_('Version installée : <b>{a0}</b>  •  source : github.com/{a1}', a0=(VERSION), a1=(updater.GITHUB_REPO)), 9.5, color=MUTED), 1, 0, 1, 2)
        self.upd_status = QLabel(_("Pas encore vérifié depuis le lancement")); self.upd_status.setFont(font(9.5))
        self.upd_status.setStyleSheet(f"color:{MUTED};"); self.upd_status.setTextFormat(Qt.RichText)
        ug.addWidget(self.upd_status, 2, 0)
        self.upd_btn = Button(_("Rechercher maintenant"), "refresh", "ghost"); self.upd_btn.clicked.connect(self.updates_button)
        ug.addWidget(self.upd_btn, 2, 1, Qt.AlignRight)
        tv_ = QVBoxLayout(); tv_.setSpacing(1)
        tv_.addWidget(label(_("Vérifier automatiquement"), 10.5, QFont.DemiBold))
        tv_.addWidget(label(_("Au démarrage puis toutes les 6 heures. Rien n'est installé sans ton accord."), 9, color=MUTED))
        w_ = QWidget(); w_.setLayout(tv_); ug.addWidget(w_, 3, 0)
        t_ = Toggle(self.cfg.get("auto_update", True)); t_.toggled.connect(self.set_auto_update)
        ug.addWidget(t_, 3, 1, Qt.AlignRight)
        ug.setColumnStretch(0, 1)
        il.addWidget(up)

        _Col.cur = "general"
        tr = card(); tg = QGridLayout(tr); tg.setContentsMargins(24, 20, 24, 20); tg.setVerticalSpacing(12)
        tg.addWidget(label(_("Windows"), 12, QFont.Bold), 0, 0, 1, 2)
        rows_ = [(_("Garder Boomsy actif près de l'horloge quand je ferme la fenêtre"),
                  _("Ta voix et tes raccourcis continuent de marcher. Clic droit sur l'icône pour quitter."),
                  self.cfg.get("close_to_tray", True), self.set_close_to_tray),
                 (_("Lancer Boomsy au démarrage de Windows"),
                  _("Démarre discrètement dans la zone de notification."),
                  self.autostart_enabled(), self.set_autostart)]
        if self.presence.supported:
            rows_.append((_("Afficher Boomsy dans mon statut Discord"),
                          _("Tes amis voient « Joue à Boomsy » sur ton profil, avec un bouton pour le télécharger. Aucun nom de son n'est affiché."),
                          self.cfg.get("discord_presence", True), self.set_discord_presence))
        for r_, (t_, sub_, val_, cb_) in enumerate(rows_, start=1):
            tv_ = QVBoxLayout(); tv_.setSpacing(1)
            tv_.addWidget(label(t_, 10.5, QFont.DemiBold)); tv_.addWidget(label(sub_, 9, color=MUTED, wrap=True))
            w_ = QWidget(); w_.setLayout(tv_)
            tg.addWidget(w_, r_, 0)
            tgl = Toggle(val_); tgl.toggled.connect(cb_)
            tg.addWidget(tgl, r_, 1, Qt.AlignRight)
        tg.setColumnStretch(0, 1)
        il.addWidget(tr)

        so = card(); sg = QGridLayout(so); sg.setContentsMargins(24, 20, 24, 20); sg.setVerticalSpacing(12)
        sg.addWidget(label(_("Sons"), 12, QFont.Bold), 0, 0, 1, 3)
        tv = QVBoxLayout(); tv.setSpacing(1)
        tv.addWidget(label(_("Volume des sons harmonisé"), 10.5, QFont.DemiBold))
        tv.addWidget(label(_("Les sons sont plus ou moins forts : cette option les met tous au même niveau."), 9, color=MUTED, wrap=True))
        w_ = QWidget(); w_.setLayout(tv); sg.addWidget(w_, 1, 0, 1, 2)
        self.norm_toggle = Toggle(self.cfg["normalize"])
        self.norm_toggle.toggled.connect(self.set_normalize)
        sg.addWidget(self.norm_toggle, 1, 2, Qt.AlignRight)
        tv = QVBoxLayout(); tv.setSpacing(1)
        tv.addWidget(label(_("Ducking : baisser les sons quand je parle"), 10.5, QFont.DemiBold))
        tv.addWidget(label(_("Ta voix passe toujours devant tes sons, sans que tu touches au volume."), 9, color=MUTED, wrap=True))
        w_ = QWidget(); w_.setLayout(tv); sg.addWidget(w_, 2, 0)
        dk = QHBoxLayout(); dk.setSpacing(8)
        self.duck_sl = QSlider(Qt.Horizontal); self.duck_sl.setRange(3, 30); self.duck_sl.setValue(int(-self.cfg.get("duck_db", -10)))
        install_reset(self.duck_sl, 10, text="-10 dB")
        self.duck_sl.setFixedWidth(140)
        self.duck_lbl = label(_('-{a0} dB', a0=(self.duck_sl.value())), 9, color=MUTED); self.duck_lbl.setFixedWidth(48)
        self.duck_sl.valueChanged.connect(self.set_duck_db)
        dk.addWidget(self.duck_sl); dk.addWidget(self.duck_lbl)
        dkw = QWidget(); dkw.setLayout(dk); sg.addWidget(dkw, 2, 1)
        self.duck_t = Toggle(self.cfg.get("duck_on", False)); self.duck_t.toggled.connect(self.set_duck)
        sg.addWidget(self.duck_t, 2, 2, Qt.AlignRight)
        sg.setColumnStretch(0, 1)
        il.addWidget(so)

        us = card(); ug_ = QGridLayout(us); ug_.setContentsMargins(24, 20, 24, 20); ug_.setVerticalSpacing(12)
        tv = QVBoxLayout(); tv.setSpacing(1)
        tv.addWidget(label(_("Sons de l'interface"), 12, QFont.Bold))
        tv.addWidget(label(_("Un petit son quand tu cliques, coupes ton micro ou enregistres. Dans ton casque seulement : "
                             "tes amis ne les entendent pas."), 9, color=MUTED, wrap=True))
        w_ = QWidget(); w_.setLayout(tv); ug_.addWidget(w_, 0, 0)
        uv = QHBoxLayout(); uv.setSpacing(8)
        self.ui_vol_sl = QSlider(Qt.Horizontal); self.ui_vol_sl.setRange(5, 100); self.ui_vol_sl.setFixedWidth(140)
        self.ui_vol_sl.setValue(int(round(self.cfg["ui_sounds_vol"] * 100)))
        self.ui_vol_sl.setToolTip(_("Volume des sons de l'interface"))
        install_reset(self.ui_vol_sl, 75, text="75%")
        self.ui_vol_sl.setEnabled(self.cfg["ui_sounds"])
        self.ui_vol_lbl = label(f"{self.ui_vol_sl.value()}%", 9, color=MUTED); self.ui_vol_lbl.setFixedWidth(48)
        self._ui_vol_timer = QTimer(self, singleShot=True, interval=250, timeout=lambda: uisounds.play("reussite"))
        self.ui_vol_sl.valueChanged.connect(self.set_ui_sounds_vol)
        uv.addWidget(self.ui_vol_sl); uv.addWidget(self.ui_vol_lbl)
        w_ = QWidget(); w_.setLayout(uv); ug_.addWidget(w_, 0, 1)
        self.ui_sounds_t = Toggle(self.cfg["ui_sounds"]); self.ui_sounds_t.toggled.connect(self.set_ui_sounds)
        ug_.addWidget(self.ui_sounds_t, 0, 2, Qt.AlignRight)
        ug_.setColumnStretch(0, 1)
        il.addWidget(us)

        bk = card(); bkl = QVBoxLayout(bk); bkl.setContentsMargins(24, 20, 24, 20); bkl.setSpacing(10)
        bkl.addWidget(label(_("Sauvegarde et transfert"), 12, QFont.Bold))
        bkl.addWidget(label(_("Un seul fichier avec tous tes sons, ton board, tes dossiers, tes presets, tes combos, "
                              "tes raccourcis et tes réglages. Pour passer sur un autre PC ou retrouver Boomsy "
                              "tel quel après une réinstallation de Windows."), 9.5, color=MUTED, wrap=True))
        bkb = QHBoxLayout(); bkb.setSpacing(10)
        b_bk = Button(_("Sauvegarder tout"), "save", "primary"); b_bk.clicked.connect(self.backup_all)
        b_rs = Button(_("Restaurer une sauvegarde"), "folder", "ghost"); b_rs.clicked.connect(self.restore_dialog)
        bkb.addWidget(b_bk); bkb.addWidget(b_rs); bkb.addStretch(1)
        bkl.addLayout(bkb)
        bkl.addWidget(label(_("Garde ce fichier sur une clé USB ou dans ton cloud (OneDrive, Google Drive…). "
                              "Le lien avec ton téléphone n'est pas copié : il suffira de rescanner le QR code."),
                            9, color=DIM, wrap=True))
        il.addWidget(bk)

        if self.pad_input.supported or os.environ.get("BOOMSY_SELFTEST"):
            pc_ = card(); pg = QGridLayout(pc_); pg.setContentsMargins(24, 20, 24, 20); pg.setVerticalSpacing(12)
            pg.addWidget(label(_("Manette et MIDI"), 12, QFont.Bold), 0, 0, 1, 2)
            pi_ = self.cfg.get("pad_input") or {}
            rows_ = [("gamepad", _("Manettes"), _("Xbox, PlayStation (via Steam), et toute manette compatible XInput.")),
                     ("midi", _("Contrôleurs MIDI"), _("Pads, claviers et surfaces de contrôle MIDI branchés en USB."))]
            for r_, (k_, t_, sub_) in enumerate(rows_, start=1):
                tv_ = QVBoxLayout(); tv_.setSpacing(1)
                tv_.addWidget(label(t_, 10.5, QFont.DemiBold)); tv_.addWidget(label(sub_, 9, color=MUTED, wrap=True))
                w_ = QWidget(); w_.setLayout(tv_); pg.addWidget(w_, r_, 0)
                tgl = Toggle(pi_.get(k_, True)); tgl.toggled.connect(lambda on, kk=k_: self.set_pad_input(kk, on))
                pg.addWidget(tgl, r_, 1, Qt.AlignRight)
            pg.addWidget(label(_("Clic droit sur un son → « Associer à une manette ou un pad MIDI… », puis appuie sur le bouton voulu."),
                               9, color=MUTED, wrap=True), 3, 0, 1, 2)
            pg.setColumnStretch(0, 1)
            il.addWidget(pc_)

        ap = card(); ag = QGridLayout(ap); ag.setContentsMargins(24, 20, 24, 20); ag.setVerticalSpacing(12)
        ag.addWidget(label(_("Apparence et langue"), 12, QFont.Bold), 0, 0, 1, 2)
        ag.addWidget(label(_("Couleur du thème"), 10.5, QFont.DemiBold), 1, 0)
        sw = QHBoxLayout(); sw.setSpacing(10)
        self.theme_btns = []
        for key, th in theme_mod.THEMES.items():
            b = ThemeSwatch(key, th, key == self.cfg.get("theme", "boomsy"))
            b.clicked.connect(lambda _c=False, k=key: self.set_theme(k))
            self.theme_btns.append(b); sw.addWidget(b)
        sw.addStretch(1)
        sww = QWidget(); sww.setLayout(sw); ag.addWidget(sww, 1, 1)
        ag.addWidget(label(_("Langue"), 10.5, QFont.DemiBold), 2, 0)
        self.lang_cb = QComboBox(); self.lang_cb.addItem("Français", "fr"); self.lang_cb.addItem("English", "en")
        self.lang_cb.setCurrentIndex(0 if LANG == "fr" else 1); self.lang_cb.setFixedWidth(200)
        self.lang_cb.currentIndexChanged.connect(lambda i: self.set_lang(self.lang_cb.itemData(i)))
        ag.addWidget(self.lang_cb, 2, 1, Qt.AlignLeft)
        self.restart_row = QWidget(); rr = QHBoxLayout(self.restart_row); rr.setContentsMargins(0, 0, 0, 0)
        rr.addWidget(label(_("Redémarre Boomsy pour appliquer les changements."), 9.5, color=WARN)); rr.addStretch(1)
        rb = Button(_("Redémarrer maintenant"), "refresh", "primary"); rb.clicked.connect(self.restart_app); rr.addWidget(rb)
        self.restart_row.hide()
        ag.addWidget(self.restart_row, 3, 0, 1, 2)
        ag.setColumnStretch(1, 1)
        il.addWidget(ap)

        _Col.cur = "discord"
        hp = card(); hl = QVBoxLayout(hp); hl.setContentsMargins(24, 20, 24, 22); hl.setSpacing(10)
        hl.addWidget(label(_("Configurer le chat vocal (une seule fois)"), 12, QFont.Bold))
        steps = [
            _("Installe <b>VB-Cable</b> (gratuit), puis redémarre ton PC. Dans Windows → Paramètres son → Plus de paramètres son, "
            "mets <b>CABLE Input</b> (Lecture) et <b>CABLE Output</b> (Enregistrement) en <b>48000 Hz</b> (onglet Avancé)."),
            _("Ici, « Sortie vers le chat vocal » = <b>CABLE Input</b>, et choisis ton vrai micro."),
            _("Dans ton chat vocal (Fluxer, TeamSpeak, Steam, un jeu…), choisis comme micro <b>CABLE Output (VB-Audio Virtual Cable)</b>, dans ses réglages voix."),
            _("<b>Le plus important</b> : dans ton chat vocal, mets la <b>suppression du bruit sur « Aucune »</b> (sur Fluxer : Voice processing → Custom), et désactive <b>l'annulation de l'écho</b> et <b>le contrôle automatique du gain</b>. Sinon il prend les sons pour du bruit et les massacre."),
            _("Sensibilité d'entrée : désactive le réglage automatique et mets le curseur assez bas. Le push-to-talk marche aussi."),
            _("Sur ton serveur, si tu peux, monte le <b>débit binaire</b> du salon vocal : un débit trop bas, c'est trop peu pour des sons."),
        ]
        for i, s in enumerate(steps, 1):
            row = QHBoxLayout(); row.setSpacing(12)
            n = QLabel(str(i)); n.setFixedSize(26, 26); n.setAlignment(Qt.AlignCenter); n.setFont(font(9, QFont.Bold))
            n.setStyleSheet(f"background:{SURFACE3}; border:1px solid #30343e; border-radius:13px; color:{TEXT};")
            row.addWidget(n, 0, Qt.AlignTop)
            t = QLabel(s); t.setWordWrap(True); t.setFont(font(10)); t.setStyleSheet(f"color:{TEXT};")
            row.addWidget(t, 1)
            hl.addLayout(row)
        bb = QHBoxLayout()
        b = Button(_("Lancer l'assistant"), "sparkles", "primary"); b.clicked.connect(lambda: self.open_setup(0))
        bt = Button(_("Tester : mes amis m'entendent ?"), "users", "ghost"); bt.clicked.connect(lambda: self.open_setup(3))
        bf = Button(_("Ouvrir le dossier des sons"), "folder", "ghost"); bf.clicked.connect(lambda: self.open_folder(SOUNDS_DIR))
        bb.addWidget(b); bb.addWidget(bt); bb.addWidget(bf); bb.addStretch(1)
        hl.addLayout(bb)
        il.addWidget(hp)
        # menu des sections à gauche, contenu à droite
        sections = [("audio", "volume", _("Audio"), _("Micro, sortie vers le chat vocal, casque et qualité")),
                    ("hotkeys", "keyboard", _("Raccourcis"), _("Des touches qui marchent même en jeu")),
                    ("combos", "layers", _("Combos"), _("Plusieurs actions sur un seul raccourci")),
                    ("auto", "sparkles", _("Automatismes"), _("Réactions automatiques et profils de jeu")),
                    ("remote", "phone", _("Télécommande et OBS"), _("Ton téléphone, Stream Deck, overlay et extension navigateur")),
                    ("general", "settings", _("Général"), _("Windows, sons, sauvegarde, apparence et langue")),
                    ("updates", "refresh", _("Mises à jour"), _("Version installée et vérification automatique")),
                    ("discord", "users", _("Chat vocal"), _("Configurer le chat vocal, une seule fois"))]
        body = QHBoxLayout(); body.setSpacing(24)
        side = QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(200)
        sv = QVBoxLayout(side); sv.setContentsMargins(0, 0, 0, 0); sv.setSpacing(2)
        self.settings_stack = QStackedWidget()
        self.settings_items = {}
        for i, (key, ic, title, sub) in enumerate(sections):
            inner = QWidget(); col = QVBoxLayout(inner); col.setContentsMargins(0, 0, 8, 12); col.setSpacing(14)
            hdv = QVBoxLayout(); hdv.setSpacing(2)
            hdv.addWidget(label(title, 14, QFont.Bold)); hdv.addWidget(label(sub, 9.5, color=MUTED))
            col.addLayout(hdv)
            for w_ in sec.get(key, []):
                col.addWidget(w_)
            col.addStretch(1)
            self.settings_stack.addWidget(self._scroll(inner))
            it = SideItem(title, ic)
            it.clicked.connect(lambda _c=False, k=i: self.settings_section(k))
            sv.addWidget(it)
            self.settings_items[key] = it
        sv.addStretch(1)
        sep = QFrame(); sep.setFixedHeight(1); sep.setStyleSheet(f"background:{BORDER};")
        sv.addWidget(sep)
        ver = label(f"{APP_NAME} {VERSION}", 9, color=MUTED); ver.setContentsMargins(10, 10, 0, 0)
        sv.addWidget(ver)
        ab = QPushButton(_("À propos")); ab.setCursor(Qt.PointingHandCursor); ab.setFont(font(9, QFont.DemiBold))
        ab.setStyleSheet(f"QPushButton{{color:{ACCENT}; background:transparent; border:none; padding:2px 10px; text-align:left;}}"
                         f"QPushButton:hover{{text-decoration:underline;}}")
        ab.clicked.connect(lambda: AboutDialog(self).exec())
        sv.addWidget(ab, 0, Qt.AlignLeft)
        body.addWidget(side)
        body.addWidget(self.settings_stack, 1)
        v.addLayout(body, 1)
        self.settings_section(0)
        return page

    def settings_section(self, i):
        animated_switch(self.settings_stack, i, rise=8)
        for j, it in enumerate(self.settings_items.values()):
            it.setChecked(j == i)

    # --- barre de lecture
    def _player(self):
        bar = QFrame(); bar.setObjectName("player"); bar.setFixedHeight(88)
        self.player_bar = bar
        h = QHBoxLayout(bar); h.setContentsMargins(24, 12, 24, 12); h.setSpacing(18)
        stop = Button("", "stop", "danger"); stop.setFixedSize(52, 52)
        stop.setStyleSheet("QPushButton{border-radius:26px; background:#2a1117; border:1px solid #5a1c2a;}"
                           "QPushButton:hover{background:#3a1620;}")
        stop.setIconSize(QSize(20, 20)); stop.setToolTip(_("Couper tous les sons"))
        stop.clicked.connect(self.stop_all)
        self.stop_btn = stop
        self._stop_active = None
        self._set_stop_active(False)
        h.addWidget(stop)
        nv = QVBoxLayout(); nv.setSpacing(2)
        self.np_title = label(_("Prêt"), 11, QFont.Bold)
        self.np_sub = label(_("Clique sur un son pour le jouer"), 9, color=MUTED)
        self.np_title.setFixedWidth(260); self.np_sub.setFixedWidth(260)
        nv.addWidget(self.np_title); nv.addWidget(self.np_sub)
        h.addLayout(nv)
        h.addStretch(1)

        def slider(ic, tip, val, cb, maxv=100, default=None):
            box = QWidget(); bl = QHBoxLayout(box); bl.setContentsMargins(0, 0, 0, 0); bl.setSpacing(8)
            il_ = QLabel(); il_.setPixmap(icon_pixmap(ic, MUTED, 18)); il_.setToolTip(tip)
            s = QSlider(Qt.Horizontal); s.setRange(0, maxv); s.setValue(int(val * 100)); s.setFixedWidth(130)
            s.setToolTip(tip)
            vl = label(f"{int(val * 100)}%", 8.5, color=MUTED); vl.setFixedWidth(36)
            s.valueChanged.connect(lambda x: (vl.setText(f"{x}%"), cb(x / 100)))
            if default is not None:
                install_reset(s, int(default * 100), text=f"{int(default * 100)}%")
            bl.addWidget(il_); bl.addWidget(s); bl.addWidget(vl)
            col = QVBoxLayout(); col.setSpacing(0)
            col.addWidget(label(sentence(tip), 8.5, QFont.DemiBold, MUTED)); col.addWidget(box)
            w = QWidget(); w.setLayout(col)
            return w
        h.addWidget(slider("users", _("SONS CHEZ MES AMIS"), self.cfg["sound_vol"], self._v_sound, default=DEFAULT_CFG["sound_vol"]))
        h.addWidget(slider("headphones", _("SONS DANS MON CASQUE"), self.cfg["monitor_vol"], self._v_mon, default=DEFAULT_CFG["monitor_vol"]))
        h.addWidget(slider("mic", _("VOLUME DE MA VOIX"), self.cfg["mic_vol"], self._v_mic, 200, default=DEFAULT_CFG["mic_vol"]))
        h.addSpacing(6)
        mv = QVBoxLayout(); mv.setSpacing(6)
        self.mic_btn = Button("", "mic", "ghost"); self.mic_btn.setFixedSize(46, 40)
        self.mic_btn.clicked.connect(self.toggle_mic)
        self.p_meter = Meter(); self.p_meter.setFixedWidth(46)
        mv.addWidget(self.mic_btn); mv.addWidget(self.p_meter)
        h.addLayout(mv)
        self.update_mic_btn()
        return bar

    # ------------------------------------------------------------------ audio
    def fill_devices(self):
        ins, outs, self.hostapi = eng.list_devices()
        self._dev_lists = {"mic": ins, "cable": outs, "monitor": outs}
        di, do = eng.default_names() if eng.sd else ("", "")
        for cb, opts in ((self.cb_mic, ins), (self.cb_cable, outs), (self.cb_mon, outs)):
            cb.blockSignals(True); cb.clear(); cb.addItems([NONE_LABEL] + opts); cb.blockSignals(False)

        def pick(saved, opts, guess):
            if saved == NONE:
                return NONE
            return _match_device(saved, opts) or guess
        cable_guess = next((o for o in outs if "CABLE Input" in o or ("VB-Audio" in o and "Output" not in o)), NONE)
        mon_guess = next((o for o in outs if do and (o == do or o.startswith(do[:31])) and "CABLE" not in o), None) or \
            next((o for o in outs if "CABLE" not in o), NONE)
        mic_guess = next((o for o in ins if di and (o == di or o.startswith(di[:31])) and "CABLE" not in o), None) or \
            next((o for o in ins if "CABLE" not in o), NONE)
        shown = lambda x: NONE_LABEL if x == NONE else x
        self.cb_cable.setCurrentText(shown(pick(self.cfg["cable"], outs, cable_guess)))
        self.cb_mon.setCurrentText(shown(pick(self.cfg["monitor"], outs, mon_guess)))
        self.cb_mic.setCurrentText(shown(pick(self.cfg["mic"], ins, mic_guess)))
        return cable_guess != NONE

    def init_audio(self, onboarding=True):
        has_cable = self.fill_devices()
        self.apply_devices(silent=True, keep_saved=True)
        self._needs_onboarding = not has_cable and (not self.cfg.get("onboarded") or self._installer_flag())
        if onboarding and self._needs_onboarding:
            self.onboarding()
        elif onboarding and not self.cfg.get("tour_done"):
            QTimer.singleShot(1500, self.start_tour)

    def _installer_flag(self):
        """L'installateur demande d'ouvrir l'assistant VB-Cable au premier lancement."""
        if os.name != "nt":
            return False
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\QRN Systems\Boomsy", 0,
                                winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
                v, _t = winreg.QueryValueEx(k, "OpenVBCable")
                winreg.DeleteValue(k, "OpenVBCable")
                return bool(v)
        except Exception:
            return False

    def apply_devices(self, silent=False, keep_saved=False):
        """keep_saved : choix automatique (démarrage, tampon). Un périphérique enregistré mais absent
        pour l'instant (casque USB débranché, VB-Cable pas encore prêt) reste dans la config,
        pour être repris dès qu'il revient. Seul le bouton « Appliquer » le remplace."""
        val = lambda cb: None if cb.currentIndex() <= 0 or cb.currentText() in ("", NONE) else cb.currentText()
        mic, cable, mon = val(self.cb_mic), val(self.cb_cable), val(self.cb_mon)
        if mic and "CABLE" in mic.upper() and cable:
            self.toast(_("Ne mets pas « CABLE Output » comme micro ici : choisis ton vrai micro."), True)
            return
        new = dict(mic=mic or NONE, cable=cable or NONE, monitor=mon or NONE)
        if keep_saved:
            lists = getattr(self, "_dev_lists", {})
            for k in new:
                saved = self.cfg.get(k)
                if saved and saved != NONE and not _match_device(saved, lists.get(k, [])):
                    new[k] = saved
        self.cfg.update(new)
        save_config(self.cfg)
        errs = self.engine.start(mic, cable, mon)
        self.dot_discord.set(bool(cable) and self.engine.cable_active(),
                             _("Vocal (câble)") if cable else _("Vocal : pas de câble"))
        self.dot_mic.set(self.engine.mic_stream is not None and self.engine.mic_on,
                         _("Micro") if self.engine.mic_on else _("Micro coupé"))
        self.update_fx_dot()
        self.update_diag()
        name, sr = self.engine.cable_info()
        if errs:
            self.toast(" • ".join(errs), True)
        elif name and sr and sr != 48000:
            self.toast(_('Ton câble VB-Cable est réglé à {a0} Hz : mets-le à 48000 Hz pour la meilleure qualité (voir Réglages)', a0=(sr)), True)
        elif not silent:
            self.toast(_("Audio configuré ✓"))

    def onboarding(self):
        self.cfg["onboarded"] = True
        self.save_later()
        self.open_setup(0)

    def open_setup(self, step=0):
        d = SetupWizard(self, step)
        d.setAttribute(Qt.WA_DeleteOnClose)
        if not self.cfg.get("tour_done"):
            d.finished.connect(lambda _r: QTimer.singleShot(600, self.start_tour))
        d.show()
        return d

    def start_tour(self, force=False):
        """Visite guidée : une fois au premier lancement, puis à la demande."""
        if not force and self.cfg.get("tour_done"):
            return
        if getattr(self, "_tour", None) is not None or not self.isVisible():
            return
        import tour as tour_mod
        self.go(0)
        self._tour = tour_mod.TourOverlay(self, tour_mod.board_tour_steps(self))

        def done():
            self._tour = None
            self.cfg["tour_done"] = True
            self.save_later()
        self._tour.finished.connect(done)
        self._tour.setFocus()

    def set_buffer(self, i):
        ms = self._buf_opts[i][0]
        self.cfg["buffer_ms"] = ms
        self.engine.buffer_ms = ms
        self.save_later()
        self.apply_devices(silent=True, keep_saved=True)
        self.toast(_('Tampon audio : {a0} ms', a0=(ms)))

    def update_diag(self):
        if not hasattr(self, "diag_lbl"):
            return
        name, sr = self.engine.cable_info()
        g = self.engine.glitches
        parts = []
        if name:
            col = OK if sr in (48000, 0) else WARN
            parts.append(f"<span style='color:{col}'>●</span> " + _("Câble : {n} — {sr} Hz", n=name, sr=sr or '?')
                         + ("" if sr in (48000, 0) else " <b>" + _("(mets-le à 48000 Hz)") + "</b>"))
        else:
            parts.append(f"<span style='color:{DANGER}'>●</span> " + _("Aucun câble vocal actif"))
        col = OK if g == 0 else (WARN if g < 20 else DANGER)
        parts.append(f"<span style='color:{col}'>●</span> " + _("Micro-coupures détectées depuis le lancement : <b>{g}</b>", g=g))
        self.diag_lbl.setText("<br>".join(parts))

    def _v_sound(self, v):
        self.engine.sound_vol = v; self.cfg["sound_vol"] = v; self.save_later()

    def _v_mon(self, v):
        self.engine.monitor_vol = v; self.cfg["monitor_vol"] = v; self.save_later()

    def _v_mic(self, v):
        self.engine.mic_vol = v; self.cfg["mic_vol"] = v; self.save_later()

    def toggle_mic(self):
        self.engine.mic_on = not self.engine.mic_on
        self.cfg["mic_on"] = self.engine.mic_on
        self.update_mic_btn(); self.save_later()
        self.dot_mic.set(self.engine.mic_stream is not None and self.engine.mic_on,
                         _("Micro") if self.engine.mic_on else _("Micro coupé"))
        self.toast(_("Micro activé") if self.engine.mic_on else _("Micro coupé"))
        self.update_tray()
        if not self.play_reaction("unmute" if self.engine.mic_on else "mute"):
            uisounds.play("micro-actif" if self.engine.mic_on else "micro-coupe")

    def _ptt_poll(self, pressed=None):
        """Ouvre la voix tant que la touche push-to-talk est enfoncée (+ PTT_TAIL_S après)."""
        if pressed is None:
            try:
                pressed = keyboard.is_pressed(self.cfg["hotkeys"]["ptt"])
            except Exception:
                pressed = False
        now = time.monotonic()
        if pressed:
            self._ptt_until = now + PTT_TAIL_S
        self.engine.ptt_open = now < self._ptt_until

    def update_mic_btn(self):
        on = self.engine.mic_on
        self.mic_btn.setIcon(icon("mic" if on else "micoff", TEXT if on else DANGER, 18))
        self.mic_btn.setToolTip(_("Couper mon micro") if on else _("Réactiver mon micro"))
        self.mic_btn.setStyleSheet("" if on else f"QPushButton{{border:1px solid {DANGER}; background:#2a0d14;}}")

    # ------------------------------------------------------------------ reconnexion audio automatique
    # PortAudio fige la liste des périphériques au démarrage : quand on branchait ou débranchait un micro,
    # un casque ou VB-Cable, la voix se coupait sans prévenir jusqu'au redémarrage de Boomsy.
    # Toutes les 2 s : 1) chaque flux reçoit-il encore des appels du pilote ? 2) la liste des
    # périphériques de Windows a-t-elle changé (lue sans PortAudio, quelques µs) ?
    AUDIO_WATCH_MS = 2000

    def _audio_watch_tick(self):
        w = self._watch
        if eng.sd is None or self.hostapi is None or self._really_quit:
            return          # audio pas encore démarré, ou Boomsy se ferme
        if not self.isVisible() and not (getattr(self, "tray", None) and self.tray.isVisible()):
            return          # fenêtre fermée sans icône près de l'horloge : Boomsy est en train de quitter
        now = time.monotonic()
        stalled = self.engine.stalled_streams()
        w["stall"] = w["stall"] + 1 if stalled else 0
        if not stalled and now - w["last"] > 30:
            w["fails"] = 0
        sig = eng.device_signature()
        if w["sig"] is None and sig is not None:
            # Premier contrôle : un périphérique enregistré a pu arriver juste après l'ouverture de l'audio
            # (Boomsy lancé avec Windows avant que le casque USB soit prêt).
            w["sig"] = sig
            why = self._device_change_reason(sig, sig)
            if why and why[0] == "back":
                self.reconnect_audio(why)
                return
        if w["stall"] >= 2:
            opened = self.engine.open_devices()
            names = [opened.get(k) or k for k in stalled]
            lists = {"mic": sig[0], "cable": sig[1], "monitor": sig[1]} if sig else None
            if lists and any(opened.get(k) and not eng.device_present(opened[k], lists[k]) for k in stalled):
                self.reconnect_audio(("gone", names))       # débranché : on bascule tout de suite
                return
            if now >= w["next"]:
                self.reconnect_audio(("stall", names))      # branché mais muet (pilote bloqué…)
                return
        if sig is None or sig == w["sig"]:
            w["pending"] = None
            return
        if w["pending"] != sig:
            w["pending"] = sig      # Windows ajoute un périphérique en plusieurs étapes : on attend 2 s de calme
            return
        prev, w["sig"], w["pending"] = w["sig"], sig, None
        why = self._device_change_reason(prev, sig)
        logging.getLogger("boomsy.audio").info("Périphériques modifiés (%s) — entrées %s, sorties %s",
                                              why or "aucun effet sur Boomsy", list(sig[0]), list(sig[1]))
        if why and not (self.engine.rec_on and why[0] == "back"):
            self.reconnect_audio(why)

    def _device_change_reason(self, prev, sig):
        """Pourquoi relancer l'audio après un changement de la liste de Windows, ou None."""
        lists = {"mic": sig[0], "cable": sig[1], "monitor": sig[1]}
        old = {"mic": prev[0], "cable": prev[1], "monitor": prev[1]}
        opened = self.engine.open_devices()
        for kind in ("mic", "cable", "monitor"):
            saved = self.cfg.get(kind)
            if saved == NONE or (kind == "monitor" and saved and saved == self.cfg.get("cable")):
                continue
            cur = opened.get(kind)
            if cur and not eng.device_present(cur, lists[kind]):
                return ("gone", cur)            # le périphérique utilisé a disparu
            if saved and not eng.same_device(saved, cur) and eng.device_present(saved, lists[kind]):
                return ("back", saved)          # le périphérique choisi par l'utilisateur est revenu
            if cur is None and set(lists[kind]) - set(old[kind]):
                return ("new", kind)            # rien d'ouvert pour ce rôle et un nouveau est apparu
        return None

    def reconnect_audio(self, reason=None, manual=False):
        """Ferme tout, relit la liste des périphériques et rouvre le micro, la sortie vers le chat vocal et le casque :
        ceux enregistrés dans les réglages s'ils sont là, sinon un remplaçant (la config n'est pas modifiée,
        le bon périphérique sera repris dès qu'il reviendra)."""
        lg = logging.getLogger("boomsy.audio")
        w, e = self._watch, self.engine
        now = time.monotonic()
        w["last"] = now
        before = e.open_devices()
        lg.info("Relance de l'audio : %s", "bouton Actualiser" if manual else reason)
        e.stop_streams()
        try:
            eng.rescan_devices()
        except Exception as ex:
            lg.error("Réinitialisation de PortAudio impossible", exc_info=True)
            w["fails"] += 1
            w["next"] = now + min(60, 2 ** w["fails"])
            self.toast(_("Audio indisponible : {e}", e=ex), True)
            return
        w["sig"], w["pending"], w["stall"] = eng.device_signature(), None, 0
        if isinstance(reason, tuple) and reason[0] == "stall":
            w["fails"] += 1                 # flux muet : si ça recommence, on espace les relances
            if w["fails"] > 1:
                w["next"] = now + min(60, 4 * 2 ** (w["fails"] - 2))
        self.fill_devices()
        val = lambda cb: None if cb.currentIndex() <= 0 else cb.currentText()
        mic, cable, mon = val(self.cb_mic), val(self.cb_cable), val(self.cb_mon)
        errs = e.start(mic, cable, mon)
        self.dot_discord.set(bool(cable) and e.cable_active(),
                             _("Vocal (câble)") if cable else _("Vocal : pas de câble"))
        self.dot_mic.set(e.mic_stream is not None and e.mic_on,
                         _("Micro") if e.mic_on else _("Micro coupé"))
        self.update_diag()
        after = e.open_devices()
        roles = {"mic": _("Micro"), "cable": _("Chat vocal"), "monitor": _("Casque")}
        parts, lost = [], False
        for k in ("mic", "cable", "monitor"):
            b, a = before.get(k), after.get(k)
            if a and a != b:
                parts.append(f"{roles[k]} : {a}")
            elif b and not a:
                parts.append(_("{a0} : débranché", a0=roles[k]))
                lost = True
        if errs:
            self.toast(" • ".join(errs), True)
        elif parts:
            self.toast(" • ".join(parts), lost)
        elif manual:
            self.toast(_("Liste des périphériques actualisée"))
        elif isinstance(reason, tuple) and reason[0] == "stall":
            self.toast(_("Son relancé : {a0} ne répondait plus", a0=", ".join(map(str, reason[1]))))
        lg.info("Après relance : %s (avant : %s)", after, before)

    def set_fx_enabled(self, on):
        self.engine.fx.enabled = on
        self.cfg["fx_enabled"] = on
        if not self.fx_toggle.isChecked() == on:
            self.fx_toggle.setCheckedSilent(on)
        self.update_fx_dot(); self.update_knob_looks(); self.save_later()
        self.update_tray()
        uisounds.play("inter-on" if on else "inter-off")

    def set_hear_self(self, on):
        self.engine.hear_self = on
        self.cfg["hear_self"] = on
        self.save_later()
        if on:
            self.toast(_("Tu t'entends dans ton casque (évite les enceintes : effet Larsen)"))

    def set_duck(self, on):
        self.engine.duck_on = on
        self.cfg["duck_on"] = on
        self.save_later()

    def set_duck_db(self, v):
        self.duck_lbl.setText(_('-{a0} dB', a0=(v)))
        self.engine.duck_db = -float(v)
        self.cfg["duck_db"] = -float(v)
        self.save_later()

    def set_theme(self, key):
        self.cfg["theme"] = key
        for b in self.theme_btns:
            b.selected = (b.key == key); b.update()
        save_config(self.cfg)
        self.restart_row.setVisible(key != STARTUP_THEME or (self.cfg.get("lang") or LANG) != LANG)

    def set_lang(self, lang):
        self.cfg["lang"] = lang
        save_config(self.cfg)
        self.restart_row.setVisible(lang != LANG or self.cfg.get("theme", "boomsy") != STARTUP_THEME)

    def restart_app(self):
        save_config(self.cfg)
        self.engine.stop_streams()
        if getattr(self, "tray", None):
            self.tray.hide()
        args = ["--restart"]
        if getattr(sys, "frozen", False):
            QProcess.startDetached(sys.executable, args)
        else:
            QProcess.startDetached(sys.executable, [os.path.abspath(sys.argv[0])] + args)
        os._exit(0)

    def set_normalize(self, on):
        self.engine.normalize = on
        self.cfg["normalize"] = on
        self.save_later()

    def set_ui_sounds(self, on):
        self.ui_sounds.enabled = self.cfg["ui_sounds"] = bool(on)
        self.ui_vol_sl.setEnabled(on)
        self.save_later()

    def set_ui_sounds_vol(self, v):
        self.ui_vol_lbl.setText(f"{v}%")
        self.ui_sounds.volume = self.cfg["ui_sounds_vol"] = v / 100
        self.save_later()
        self._ui_vol_timer.start()      # exemple au nouveau volume, une fois le curseur posé

    def stop_all(self):
        self.engine.stop_all()
        uisounds.play("tout-couper")
        self.np_title.setText(_("Stop")); self.np_sub.setText(_("Tous les sons sont coupés"))

    def _set_stop_active(self, on):
        """Bouton stop rouge seulement quand un son joue ; grisé sinon."""
        if on == self._stop_active:
            return
        self._stop_active = on
        b = self.stop_btn
        if on:
            b.setStyleSheet("QPushButton{border-radius:26px; background:#2a1117; border:1px solid #5a1c2a;}"
                            "QPushButton:hover{background:#3a1620;}")
            b.setIcon(icon("stop", DANGER, 20))
        else:
            b.setStyleSheet(f"QPushButton{{border-radius:26px; background:{SURFACE2}; border:1px solid {BORDER};}}")
            b.setIcon(icon("stop", DIM, 20))
        b.setEnabled(on)

    def _tick(self):
        self._tickn = getattr(self, "_tickn", 0) + 1
        self._update_edge_cursor()
        if self._tickn % 30 == 0:
            g = self.engine.glitches
            if g != self._glitch_seen:
                self.update_diag()
                if g - self._glitch_seen >= 5 and not self._glitch_hint_done and self.engine.buffer_ms < 80:
                    self._glitch_hint_done = True
                    self.toast(_("Des micro-coupures sont détectées : passe le tampon audio à 80 ms (Réglages → Qualité audio)"), True)
                self._glitch_seen = g
        playing = self.engine.playing()
        if hasattr(self, "stop_btn"):
            self._set_stop_active(bool(playing))
        mini = list(self.mini.pads.items()) if self.mini.isVisible() else []
        try:
            levels = self.engine.levels() if playing else {}
        except Exception:
            levels = {}
        for key, pad in list(self.board_pads.items()) + list(self.result_pads.items()) + mini:
            st = playing.get(key)
            if st is None:
                pad.level = None
                pad.setProgress(None)
            else:
                pad.level = levels.get(key)
                pad.setProgress(st[0], st[1], st[1] is None)
                pad.update()
        e = self.engine
        if e.ptt:
            self._ptt_poll()
        self.p_meter.setLevel(e.mic_out_peak if e.mic_on else 0)
        if self.stack.currentIndex() == 2:
            self.m_in.setLevel(e.mic_in_peak)
            self.m_out.setLevel(e.mic_out_peak)
            self.scope.set_data(e.scope_in if e.mic_stream is not None else None,
                                e.scope_out if e.mic_stream is not None and e.mic_on else None)

    # ------------------------------------------------------------------ effets
    def fx_set(self, key, param, value):
        P = self.cfg["fx"]
        if param == "on":
            P[key]["on"] = bool(value)
        else:
            P[key][param] = value
            if key in self.mod_toggles and not P[key]["on"]:
                P[key]["on"] = True
                self.mod_toggles[key].setCheckedSilent(True)
        self.engine.fx.set_params(P)
        self.cfg["fx_preset"] = None
        if not self.engine.fx.enabled and param != "on":
            self.set_fx_enabled(True)
        self._mark_preset(None)
        self.update_knob_looks(); self.update_fx_dot(); self.save_later()

    def apply_preset(self, name, params=None):
        fx = copy.deepcopy(params) if params else merged_preset(name)
        base = merged_preset("Naturelle")
        for k in base:
            base[k].update(fx.get(k, {}))
        self.cfg["fx"] = base
        self.cfg["fx_preset"] = name
        self.engine.fx.set_params(base)
        for (key, param), (kb, scale) in self.knobs.items():
            kb.setValue(base[key][param] / scale, emit=False)
        for key, tg in self.mod_toggles.items():
            tg.setCheckedSilent(base[key]["on"])
        self.voice_mode.setIndex(int(base["voice"]["mode"]))
        self.at_scale_seg.setIndex(int(base["autotune"]["scale"]))
        self.den_seg.setIndex(0 if base["denoise"].get("vad", True) else 1)
        if not self.engine.fx.enabled:
            self.set_fx_enabled(True)
        self.refresh_presets(select=name)
        self.update_knob_looks(); self.update_fx_dot(); self.save_later()
        self.update_tray()
        uisounds.play("effet-voix")

    def _mark_preset(self, select):
        """Change seulement le preset coché, sans reconstruire les listes (pas de saut pendant un réglage)."""
        for name, w_ in getattr(self, "_preset_widgets", []):
            if w_.isChecked() != (name == select):
                w_.setChecked(name == select)
        if select is None and hasattr(self, "preset_title"):
            self.preset_title.setText(_("Réglage perso"))
            self.preset_hint.setText(_("Réglage personnalisé — enregistre-le pour le garder"))

    def refresh_presets(self, select="__keep__"):
        if select == "__keep__":
            select = self.cfg.get("fx_preset")
        while self.preset_list.count():
            it = self.preset_list.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        self.preset_tiles.clear()
        hks = self.cfg.get("preset_hotkeys", {})
        all_names = list(PRESETS) + list(self.cfg["user_presets"])
        folders = self._preset_folders()
        filed = {n: f["name"] for f in folders for n in f["presets"]}
        side_items = {}
        self._preset_widgets = []
        for name in all_names:
            user = name in self.cfg["user_presets"]
            txt = name if user else _(name)
            desc = _("Ton preset perso") if user else _(PRESET_DESC.get(name, ""))
            if user:
                fn = (lambda _c=False, n=name: self.apply_preset(n, self.cfg["user_presets"][n]))
            else:
                fn = (lambda _c=False, n=name: self.apply_preset(n))
            for w_ in (SideItem(txt, None, hks[name].upper() if hks.get(name) else None),
                       PresetTile(txt, desc)):
                w_.setChecked(name == select)
                self._preset_widgets.append((name, w_))
                w_.clicked.connect(fn)
                w_.setContextMenuPolicy(Qt.CustomContextMenu)
                w_.customContextMenuRequested.connect(lambda pos, n=name, c=w_: self._preset_menu(n, c.mapToGlobal(pos)))
                w_.setToolTip(_("Clic droit : raccourci clavier"))
                if isinstance(w_, SideItem):
                    w_.dot = True
                    side_items[name] = w_
                else:
                    self.preset_tiles.add(w_)
        # colonne : presets sans dossier, puis chaque dossier (repliable), puis « + Nouveau dossier »
        for name in all_names:
            if name not in filed:
                self.preset_list.addWidget(side_items[name])
        for f in folders:
            names = [n for n in f["presets"] if n in side_items]
            hdr = SideItem(f["name"], "folder", len(names))
            hdr.setCheckable(False)
            hdr.setToolTip(_("Clic : ouvrir / fermer • clic droit : renommer, supprimer"))
            hdr.clicked.connect(lambda _c=False, fn=f["name"]: self._toggle_preset_folder(fn))
            hdr.setContextMenuPolicy(Qt.CustomContextMenu)
            hdr.customContextMenuRequested.connect(lambda pos, fn=f["name"], c=hdr: self._preset_folder_menu(fn, c.mapToGlobal(pos)))
            self.preset_list.addWidget(hdr)
            if f.get("open", True):
                for n in names:
                    box = QWidget(); bl = QHBoxLayout(box); bl.setContentsMargins(16, 0, 0, 0); bl.setSpacing(0)
                    bl.addWidget(side_items[n])
                    self.preset_list.addWidget(box)
        nf = SideItem(_("Nouveau dossier"), "plus", None); nf.setCheckable(False)
        nf.clicked.connect(lambda: self.new_preset_folder())
        self.preset_list.addWidget(nf)
        for n, w_ in side_items.items():
            if w_.parent() is None:
                w_.deleteLater()
        self.preset_list.addStretch(1)
        shown = (select if select in self.cfg["user_presets"] else _(select)) if select else None
        self.preset_title.setText(shown or _("Réglage perso"))
        if select in self.cfg["user_presets"]:
            self.preset_hint.setText(_("Ton preset perso"))
        elif select:
            self.preset_hint.setText(_(PRESET_DESC.get(select, "")))
        else:
            self.preset_hint.setText(_("Réglage personnalisé — enregistre-le pour le garder"))

    # --- dossiers de presets
    def _preset_folders(self):
        """Liste propre des dossiers de presets : [{"name", "presets", "open"}]."""
        raw = self.cfg.get("preset_folders")
        if not isinstance(raw, list):
            raw = []
        known = set(PRESETS) | set(self.cfg["user_presets"])
        out, seen = [], set()
        for f in raw:
            if not isinstance(f, dict) or not str(f.get("name", "")).strip():
                continue
            ps = [n for n in f.get("presets", []) if n in known and n not in seen]
            seen.update(ps)
            out.append({"name": str(f["name"])[:30], "presets": ps, "open": bool(f.get("open", True))})
        self.cfg["preset_folders"] = out
        return out

    def new_preset_folder(self, move=None):
        name, ok = QInputDialog.getText(self, _("Nouveau dossier"), _("Nom du dossier (ex : Trolls, Streaming, Persos) :"))
        name = (name or "").strip()[:30]
        if not ok or not name:
            return
        folders = self._preset_folders()
        if not any(f["name"] == name for f in folders):
            folders.append({"name": name, "presets": [], "open": True})
        if move:
            self.move_preset_to_folder(move, name)
            return
        self.save_later(); self.refresh_presets()

    def move_preset_to_folder(self, preset, folder):
        folders = self._preset_folders()
        for f in folders:
            if preset in f["presets"]:
                f["presets"].remove(preset)
        for f in folders:
            if f["name"] == folder:
                f["presets"].append(preset)
                f["open"] = True
        self.save_later(); self.refresh_presets()

    def _toggle_preset_folder(self, folder):
        for f in self._preset_folders():
            if f["name"] == folder:
                f["open"] = not f.get("open", True)
        self.save_later(); self.refresh_presets()

    def _preset_folder_menu(self, folder, pos):
        m = QMenu(self)
        m.addAction(_("Renommer…"), lambda: self.rename_preset_folder(folder))
        m.addAction(icon("trash", DANGER, 16), _("Supprimer le dossier (les presets restent)"),
                    lambda: self.delete_preset_folder(folder))
        m.exec(pos)

    def rename_preset_folder(self, folder):
        name, ok = QInputDialog.getText(self, _("Renommer le dossier"), _("Nouveau nom :"), text=folder)
        name = (name or "").strip()[:30]
        if ok and name:
            for f in self._preset_folders():
                if f["name"] == folder:
                    f["name"] = name
            self.save_later(); self.refresh_presets()

    def delete_preset_folder(self, folder):
        self.cfg["preset_folders"] = [f for f in self._preset_folders() if f["name"] != folder]
        self.save_later(); self.refresh_presets()

    def _preset_menu(self, name, pos):
        m = QMenu(self)
        m.addAction(icon("keyboard", TEXT, 16), _("Définir un raccourci…"), lambda: self.set_preset_hotkey(name))
        fm = m.addMenu(icon("folder", TEXT, 16), _("Ranger dans un dossier"))
        folders = self._preset_folders()
        cur = next((f["name"] for f in folders if name in f["presets"]), None)
        for f in folders:
            a = fm.addAction(f["name"], lambda fn=f["name"]: self.move_preset_to_folder(name, fn))
            a.setCheckable(True); a.setChecked(f["name"] == cur)
        if cur:
            fm.addAction(_("Sortir du dossier"), lambda: self.move_preset_to_folder(name, None))
        fm.addSeparator()
        fm.addAction("＋ " + _("Nouveau dossier…"), lambda: self.new_preset_folder(move=name))
        if self.cfg.get("preset_hotkeys", {}).get(name):
            m.addAction(_("Retirer le raccourci"), lambda: self._assign_preset_hotkey(name, None))
        if name in self.cfg["user_presets"]:
            m.addSeparator()
            m.addAction(icon("trash", DANGER, 16), _("Supprimer ce preset"), lambda: self.delete_user_preset(name))
        m.exec(pos)

    def delete_user_preset(self, name):
        self.cfg["user_presets"].pop(name, None)
        self.cfg.setdefault("preset_hotkeys", {}).pop(name, None)
        if self.cfg.get("fx_preset") == name:
            self.cfg["fx_preset"] = None      # les réglages restent, mais ne portent plus ce nom
        self.refresh_presets(); self.register_hotkeys(); self.update_fx_dot(); self.update_tray(); self.save_later()

    def set_preset_hotkey(self, name):
        hk = self.capture_hotkey(_("Raccourci du preset"))
        if hk:
            self._assign_preset_hotkey(name, hk)

    def _assign_preset_hotkey(self, name, hk):
        if hk and hk.lower() in [v.lower() for v in self.cfg["hotkeys"].values() if v]:
            self.toast(_("Ce raccourci est déjà utilisé par une fonction de Boomsy"), True)
            return
        ph = self.cfg.setdefault("preset_hotkeys", {})
        if hk:
            for k in [k for k, v in ph.items() if v == hk]:
                ph.pop(k)
            for f in self.cfg["favorites"]:
                if f.get("hotkey") == hk:
                    f["hotkey"] = None
            ph[name] = hk
        else:
            ph.pop(name, None)
        self.save_later(); self.refresh_presets(); self.refresh_board(); self.register_hotkeys()
        if hk:
            self.toast(_("{k} → voix « {p} »", k=hk.upper(), p=_(name)))

    def _hotkey_preset(self, name):
        if name in self.cfg["user_presets"]:
            self.apply_preset(name, self.cfg["user_presets"][name])
        elif name in PRESETS:
            self.apply_preset(name)
        else:
            return
        self.toast(_("Voix : {p}", p=_(name) if name in PRESETS else name))

    def save_user_preset(self):
        name, ok = QInputDialog.getText(self, _("Enregistrer le preset"), _("Nom du preset :"))
        name = (name or "").strip()
        if ok and name and (name in PRESETS or name.lower() in {_(p).lower() for p in PRESETS} | {p.lower() for p in PRESETS}):
            self.toast(_("« {a0} » est déjà un preset de Boomsy : choisis un autre nom", a0=name), True)
            return
        if ok and name:
            self.cfg["user_presets"][name] = copy.deepcopy(self.cfg["fx"])
            self.cfg["fx_preset"] = name
            self.refresh_presets(select=name); self.update_fx_dot(); self.save_later()
            self.toast(_('Preset « {a0} » enregistré', a0=(name)))

    def update_knob_looks(self):
        P = self.cfg["fx"]
        en = self.engine.fx.enabled
        for (key, param), (kb, _sc) in self.knobs.items():
            kb.enabledLook = en and P[key]["on"]
            kb.update()
        for key in getattr(self, "mod_summaries", {}):
            self._update_mod_summary(key)
        for key, (stl, il_, ic, card) in getattr(self, "mod_state", {}).items():
            on = bool(P[key]["on"]) and en
            stl.setText(_("Activé") if on else _("Désactivé"))
            stl.setStyleSheet(f"color:{ACCENT if on else DIM};")
            il_.setPixmap(icon_pixmap(ic, ACCENT if on else MUTED, 18))
            card.setStyleSheet(f"QFrame#card{{border:1px solid {accent_border() if on else BORDER};}}")
        if hasattr(self, "fx_count"):
            n = sum(1 for k in self.mod_toggles if P[k]["on"]) if en else 0
            self.fx_count.setText(_("{n} effet actif", n=n) if n <= 1 else _("{n} effets actifs", n=n))

    def update_fx_dot(self):
        if not self.engine.fx.enabled:
            self.dot_fx.set(None, _("Effets désactivés"))
        else:
            p = self.cfg.get("fx_preset")
            shown = (_(p) if p in PRESETS else p) if p else _("perso")
            self.dot_fx.set(True, _('Effets : {a0}', a0=shown))

    # ------------------------------------------------------------------ board
    # ------------------------------------------------------------------ dossiers
    def folder_names(self):
        return list(self.cfg["folders"])

    def fav_index(self, fid):
        return next((i for i, f in enumerate(self.cfg["favorites"]) if f.get("id") == fid), None)

    def visible_favs(self):
        """Sons affichés dans le board, dans l'ordre (dossier, filtre, épinglés, récents)."""
        flt = self.board_filter.text().strip().lower() if hasattr(self, "board_filter") else ""
        cur = self.cfg.get("current_folder", "__all__")
        favs = self.cfg["favorites"]
        if cur == "__recent__":
            favs = sorted((f for f in favs if f.get("last_played")), key=lambda f: -f["last_played"])[:RECENT_COUNT]
        elif cur == "__pinned__":
            favs = [f for f in favs if f.get("pinned")]
        elif cur != "__all__":
            favs = [f for f in favs if f.get("folder") == cur]
        if flt:
            favs = [f for f in favs if flt in f["name"].lower()]
        return favs

    def reorder_fav(self, fid, dst):
        """Range un son glissé à la position `dst` parmi les sons affichés."""
        if self.cfg.get("current_folder") == "__recent__":
            return          # les récents sont triés par date
        vis = [f["id"] for f in self.visible_favs()]
        if fid not in vis:
            return
        src = vis.index(fid)
        if dst in (src, src + 1):
            return
        favs = self.cfg["favorites"]
        fav = favs.pop(self.fav_index(fid))
        if dst >= len(vis):
            after = vis[-1]
            favs.insert(self.fav_index(after) + 1, fav)
        else:
            favs.insert(self.fav_index(vis[dst]), fav)
        self.save_later(); self.refresh_board()

    def _drop_to_folder(self, fid, name):
        i = self.fav_index(fid)
        if i is not None and self.cfg["favorites"][i].get("folder") != name:
            self._move_to_folder(i, name)

    def set_pinned(self, fid, on):
        i = self.fav_index(fid)
        if i is None:
            return
        self.cfg["favorites"][i]["pinned"] = on
        if not on and self.cfg.get("current_folder") == "__pinned__" and not any(f.get("pinned") for f in self.cfg["favorites"]):
            self.cfg["current_folder"] = "__all__"
        self.save_later(); self.refresh_board()
        self.toast(_("« {n} » épinglé", n=self.cfg["favorites"][i]["name"]) if on else _("« {n} » désépinglé", n=self.cfg["favorites"][i]["name"]))

    def fav_colors(self, fav, i=None):
        c = fav.get("color")
        if c is not None:
            return PAD_GRADIENTS[c % len(PAD_GRADIENTS)]
        if i is None:
            i = self.fav_index(fav.get("id")) or 0
        return PAD_GRADIENTS[i % len(PAD_GRADIENTS)]

    def play_random(self):
        pool = [f for f in self.visible_favs() if (f.get("file") and os.path.exists(f["file"])) or f.get("url")]
        if not pool:
            self.toast(_("Aucun son à jouer ici"), True)
            return
        self.play_fav(random.choice(pool))

    def current_folder_for_new(self):
        c = self.cfg.get("current_folder")
        return c if c in self.cfg["folders"] else self.cfg["folders"][0]

    def refresh_folders(self):
        if not hasattr(self, "folder_list"):
            return
        while self.folder_list.count():
            it = self.folder_list.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        favs = self.cfg["favorites"]
        cur = self.cfg.get("current_folder", "__all__")
        npin = sum(1 for f in favs if f.get("pinned"))

        def add(item):
            self.folder_list.addWidget(item)
            return item
        it = add(FolderItem(_("Tous les sons"), "grid", len(favs)))
        it.setChecked(cur == "__all__"); it.clicked.connect(lambda: self.set_folder("__all__"))
        it = add(FolderItem(_("Épinglés"), "pin", npin, drop_target=True))
        it.setChecked(cur == "__pinned__"); it.clicked.connect(lambda: self.set_folder("__pinned__"))
        it.padDropped.connect(lambda fid: self.set_pinned(fid, True))
        nrec = sum(1 for f in favs if f.get("last_played"))
        it = add(FolderItem(_("Récents"), "clock", None))
        it.setChecked(cur == "__recent__"); it.clicked.connect(lambda: self.set_folder("__recent__"))
        it.setEnabled(bool(nrec) or cur == "__recent__")
        hdr = label(_("Dossiers"), 8.5, QFont.DemiBold, DIM); hdr.setContentsMargins(10, 14, 0, 4)
        add(hdr)
        for name in self.cfg["folders"]:
            n = sum(1 for f in favs if f.get("folder") == name)
            c = add(FolderItem(name, "folder", n, drop_target=True)); c.setChecked(cur == name)
            c.padDropped.connect(lambda fid, nm=name: self._drop_to_folder(fid, nm))
            c.clicked.connect(lambda nm=name: self.set_folder(nm))
            c.setContextMenuPolicy(Qt.CustomContextMenu)
            c.customContextMenuRequested.connect(lambda pos, nm=name, w=c: self._folder_menu(nm, w.mapToGlobal(pos)))
        nf = add(FolderItem(_("Nouveau dossier"), "plus", None)); nf.setCheckable(False)
        nf.clicked.connect(lambda: self.new_folder())
        # titre de la liste + compteur de lectures
        titles = {"__all__": _("Tous les sons"), "__pinned__": _("Épinglés"), "__recent__": _("Récents")}
        if hasattr(self, "board_title"):
            self.board_title.setText(titles.get(cur, cur))
            n = len(self.board_grid.items)
            self.board_count.setText(_("{n} son", n=n) if n == 1 else _("{n} sons", n=n))
            plays = sum(int(f.get("plays", 0) or 0) for f in favs)
            self.board_plays.setText(f"<b style='color:{TEXT}'>{plays}</b> " + (_("lecture") if plays == 1 else _("lectures")))

    def set_folder(self, name):
        def change():
            self.cfg["current_folder"] = name
            self.save_later()
            self.refresh_board()
            self._board_to_top()
        if name != self.cfg.get("current_folder"):
            crossfade(self.board_scroll, change, rise=8)
        else:
            change()

    def set_presets_open(self, on, save=True):
        """Déroule ou replie la liste des presets du Studio voix (le choix est mémorisé)."""
        self.preset_scroll.setVisible(on); self.preset_fill.setVisible(not on)
        self.preset_chev.setPixmap(icon_pixmap("chevup" if on else "chevdown", MUTED, 16))
        if save:
            self.cfg["presets_open"] = bool(on); self.save_later()

    def _board_to_top(self):
        """Nouveau dossier affiché : on repart du haut de la liste. Sinon, en venant d'un long dossier fait
        défiler vers le bas, la vue pouvait rester plus bas que les sons du nouveau dossier (zone vide)."""
        sa = getattr(self, "board_scroll", None)
        if sa is None:
            return

        def top():
            self.board_grid._relayout()
            self.board_grid.updateGeometry()
            sa.verticalScrollBar().setValue(0)
        top()
        QTimer.singleShot(0, top)

    def new_folder(self, move_idx=None, switch=True, parent=None):
        name, ok = QInputDialog.getText(parent or self, _("Nouveau dossier"), _("Nom du dossier (ex : Memes, Rage, Musique) :"))
        name = (name or "").strip()[:30]
        if not ok or not name:
            return None
        if name not in self.cfg["folders"]:
            self.cfg["folders"].append(name)
        if move_idx is not None:
            self.cfg["favorites"][move_idx]["folder"] = name
        elif switch:
            self.cfg["current_folder"] = name
        self.save_later(); self.refresh_board()
        return name

    def _folder_menu(self, name, pos):
        m = QMenu(self)
        m.addAction(_("Renommer…"), lambda: self.rename_folder(name))
        if len(self.cfg["folders"]) > 1:
            m.addAction(icon("trash", DANGER, 16), _("Supprimer le dossier"), lambda: self.delete_folder(name))
        m.exec(pos)

    def rename_folder(self, name):
        new, ok = QInputDialog.getText(self, _("Renommer le dossier"), _("Nouveau nom :"), text=name)
        new = (new or "").strip()[:30]
        if not ok or not new or new == name:
            return
        if new in self.cfg["folders"]:
            self.toast(_("Ce dossier existe déjà"), True)
            return
        self.cfg["folders"] = [new if f == name else f for f in self.cfg["folders"]]
        for f in self.cfg["favorites"]:
            if f.get("folder") == name:
                f["folder"] = new
        if self.cfg.get("current_folder") == name:
            self.cfg["current_folder"] = new
        self.save_later(); self.refresh_board()

    def delete_folder(self, name):
        folders = [f for f in self.cfg["folders"] if f != name]
        dest = folders[0]
        n = sum(1 for f in self.cfg["favorites"] if f.get("folder") == name)
        if n and QMessageBox.question(self, _("Supprimer le dossier"),
                                      _("Le dossier « {f} » contient {n} son(s). Ils seront déplacés dans « {d} ». Continuer ?", f=name, n=n, d=dest)) != QMessageBox.Yes:
            return
        for f in self.cfg["favorites"]:
            if f.get("folder") == name:
                f["folder"] = dest
        self.cfg["folders"] = folders
        if self.cfg.get("current_folder") == name:
            self.cfg["current_folder"] = "__all__"
        self.save_later(); self.refresh_board()

    def refresh_board(self):
        self.board_grid.clear()
        self.board_pads = {}
        flt = self.board_filter.text().strip().lower() if hasattr(self, "board_filter") else ""
        cur = self.cfg.get("current_folder", "__all__")
        favs = self.cfg["favorites"]
        index = {f["id"]: i for i, f in enumerate(favs)}
        small = self.cfg["pad_size"] == "s"
        self.board_grid.reorderable = cur != "__recent__"
        shown = 0
        for fav in self.visible_favs():
            pad = Pad(fav["name"], self.fav_colors(fav, index.get(fav["id"], 0)), fav.get("hotkey"),
                      "row" if self.cfg.get("board_view") == "list" else "board")
            pad.compact = small
            pad.setMinimumHeight(40)
            pad.drag_id = fav["id"]
            pad.badges = ([("loop" if fav.get("loop") else None), {"overlap": "layers", "solo": "solo"}.get(fav.get("mode"))])
            pad.badges = [b for b in pad.badges if b]
            pad.clicked.connect(lambda f=fav: self.click_fav(f))
            pad.rightClicked.connect(lambda pos, fid=fav["id"]: self.fav_menu(self.fav_index(fid), pos))
            if fav.get("wf") and fav.get("wf_key") == self._wf_key(fav):
                pad.setPeaks([v / 99 for v in fav["wf"]])
            self.board_grid.add(pad)
            self.board_pads[fav["id"]] = pad
            shown += 1
        self._kb_sel = None
        self.board_empty.setVisible(shown == 0)
        self._queue_peaks()
        if hasattr(self, "empty_title"):
            if favs and cur == "__pinned__" and not flt:
                self.empty_title.setText(_("Aucun son épinglé"))
                self.empty_sub.setText(_("Clic droit sur un son → « Épingler », ou glisse-le sur « Épinglés »."))
            elif favs and cur != "__all__" and not flt:
                self.empty_title.setText(_("Ce dossier est vide"))
                self.empty_sub.setText(_("Clic droit sur un son → « Déplacer vers », ou glisse des fichiers MP3 ici."))
            elif favs and flt:
                self.empty_title.setText(_("Aucun son ne correspond"))
                self.empty_sub.setText(_("Essaie un autre mot."))
            else:
                self.empty_title.setText(_("Ton board est vide"))
                self.empty_sub.setText(_("Trouve des sons dans « Explorer » et clique sur « Ajouter au board », ou glisse tes fichiers MP3 dans la fenêtre."))
        self.refresh_folders()
        self.refresh_reactions()

    @staticmethod
    def _shift_held():
        return bool(QApplication.keyboardModifiers() & Qt.ShiftModifier)

    # --- vraies formes d'onde des pads (calculées en arrière-plan, gardées dans la config)
    @staticmethod
    def _wf_key(fav):
        p = fav.get("file") or ""
        try:
            mt = int(os.path.getmtime(p)) if p else 0
        except OSError:
            mt = 0
        return f"{p}|{mt}|{json.dumps(fav.get('trim'))}"

    def _queue_peaks(self):
        todo = [f for f in self.cfg["favorites"]
                if f.get("file") and os.path.exists(f["file"]) and f.get("wf_key") != self._wf_key(f)]
        if not todo or getattr(self, "_peaks_running", False):
            return
        self._peaks_running = True

        def job():
            done = []
            for fav in todo:
                try:
                    pk = self.engine.peaks(fav["file"], 96, fav.get("trim"))
                    done.append((fav, [int(round(v * 99)) for v in pk], self._wf_key(fav)))
                except Exception:
                    log.debug("Forme d'onde impossible pour %s", fav.get("file"), exc_info=True)
                    done.append((fav, None, self._wf_key(fav)))

            def apply():
                self._peaks_running = False
                for fav, wf, key in done:
                    fav["wf_key"] = key
                    if wf:
                        fav["wf"] = wf
                    else:
                        fav.pop("wf", None)
                    pad = self.board_pads.get(fav["id"])
                    if pad and wf:
                        pad.setPeaks([v / 99 for v in wf])
                self.save_later()
                self._queue_peaks()
            self.ui(apply)
        self.bg(job)

    def click_fav(self, fav):
        if self._shift_held():
            return self.play_fav(fav, preview=True)
        if fav["id"] in self.engine.progress() and fav.get("mode") != "overlap":
            self.engine.stop_key(fav["id"])
            return
        self.play_fav(fav)

    def _fav_play_args(self, fav, preview=False):
        return dict(gain=fav.get("gain", 1.0), key=fav["id"], trim=fav.get("trim"), loop=bool(fav.get("loop")),
                    mode=fav.get("mode", "restart"), monitor_only=preview, edits=fav.get("edits"))

    def update_presence(self):
        n = self._session_plays
        self.presence.update(_("Soundboard & studio voix pour le chat vocal"),
                             _("{n} sons joués", n=n) if n > 1 else (_("1 son joué") if n == 1 else _("Prépare son board")),
                             _("Télécharger Boomsy"))

    def set_discord_presence(self, on):
        self.cfg["discord_presence"] = bool(on)
        self.save_later()
        self.presence.set_enabled(on)

    def _count_play(self, fav):
        self._session_plays += 1
        self.update_presence()
        fav["plays"] = int(fav.get("plays", 0)) + 1
        first = not fav.get("last_played")
        fav["last_played"] = time.time()
        self.save_later()
        if first:
            self.refresh_folders()

    def play_fav(self, fav, preview=False):
        p = fav.get("file")
        if not preview:
            self._count_play(fav)
        if p and os.path.exists(p):
            self.bg(self._play_path, p, fav["name"], **self._fav_play_args(fav, preview))
        elif fav.get("url"):
            pad = self.board_pads.get(fav["id"])
            if pad:
                pad.setBusy(True)

            def job():
                try:
                    fav["file"] = mi.download(fav["url"], SOUNDS_DIR)
                    self.ui(self.save_later)
                    self._play_path(fav["file"], fav["name"], **self._fav_play_args(fav, preview))
                except Exception as ex:
                    self.toast(_('Téléchargement impossible : {a0}', a0=(ex)), True)
                finally:
                    if pad:
                        self.ui(lambda: pad.setBusy(False))
            self.bg(job)
        else:
            self.toast(_("Fichier introuvable"), True)

    def _play_path(self, path, name, gain=1.0, key=None, trim=None, loop=False, mode="restart", monitor_only=False,
                   edits=None):
        try:
            self.engine.play(path, gain, key, trim, monitor_only=monitor_only, loop=loop, mode=mode, edits=edits)
            if not self.engine.buses:
                self.toast(_("Aucune sortie audio : va dans Réglages"), True)
                return
            if monitor_only:
                sub = _("Pré-écoute dans ton casque seulement")
            elif self.engine.cable_active():
                sub = _("En lecture pour toi et tes amis")
            else:
                sub = _("En lecture (pas de câble vocal)")
            self.ui(lambda: (self.np_title.setText(name), self.np_sub.setText(sub)))
        except Exception as ex:
            self.toast(_('Lecture impossible : {a0}', a0=(ex)), True)

    def fav_menu(self, idx, pos):
        fav = self.cfg["favorites"][idx]
        m = QMenu(self)
        m.addAction(icon("play", TEXT, 16), _("Jouer"), lambda: self.play_fav(fav))
        m.addAction(icon("headphones", TEXT, 16), _("Écouter dans mon casque seulement"), lambda: self.play_fav(fav, preview=True))
        m.addSeparator()
        if fav.get("pinned"):
            m.addAction(icon("pin", TEXT, 16), _("Désépingler"), lambda: self.set_pinned(fav["id"], False))
        else:
            m.addAction(icon("pin", TEXT, 16), _("Épingler"), lambda: self.set_pinned(fav["id"], True))
        m.addAction(icon("palette", TEXT, 16), _("Couleur…"), lambda: self.edit_look(idx))
        pm = m.addMenu(icon("loop", TEXT, 16), _("Mode de lecture"))
        for k, t in (("restart", _("Relancer s'il joue déjà")), ("overlap", _("Superposer (le rejouer par-dessus)")),
                     ("solo", _("Couper les autres sons"))):
            a = pm.addAction(t, lambda kk=k: self._set_fav_opt(idx, "mode", kk))
            a.setCheckable(True); a.setChecked(fav.get("mode", "restart") == k)
        pm.addSeparator()
        a = pm.addAction(_("Jouer en boucle"), lambda: self._set_fav_opt(idx, "loop", not fav.get("loop")))
        a.setCheckable(True); a.setChecked(bool(fav.get("loop")))
        m.addSeparator()
        m.addAction(icon("keyboard", TEXT, 16), _("Définir un raccourci…"), lambda: self.set_fav_hotkey(idx))
        if self.remote is not None:
            m.addAction(icon("link", TEXT, 16), _("Copier le lien Stream Deck"),
                        lambda: (QApplication.clipboard().setText(self.remote_url_for("/api/play", id=fav["id"])),
                                 self.toast(_("Lien copié"))))
        if fav.get("hotkey"):
            m.addAction(_("Retirer le raccourci"), lambda: self._assign_fav_hotkey(idx, None))
        if self.pad_input.supported or os.environ.get("BOOMSY_SELFTEST"):
            m.addAction(icon("gamepad", TEXT, 16), _("Associer à une manette ou un pad MIDI…"), lambda: self.learn_pad_bind(fav))
            if fav.get("pad_bind"):
                m.addAction(_("Retirer ({b})", b=padinput.describe(fav["pad_bind"])),
                            lambda: (fav.pop("pad_bind", None), self.save_later(), self.toast(_("Association retirée"))))
        m.addAction(_("Renommer…"), lambda: self.rename_fav(idx))
        m.addAction(icon("copy", TEXT, 16), _("Copier pour Fluxer"), lambda: self.copy_for_discord(fav))
        if fav.get("file") and os.path.exists(fav["file"]):
            m.addAction(icon("wave", TEXT, 16), _("Éditer le son…") + ("  ✓" if fav.get("trim") or fav.get("edits") else ""),
                        lambda: self.trim_fav(idx))
        vm = m.addMenu(icon("volume", TEXT, 16), _("Volume du son ({v}%)", v=int(fav.get('gain', 1) * 100)))
        for g in (0.25, 0.5, 0.75, 1.0, 1.5, 2.0):
            a = vm.addAction(f"{int(g * 100)}%", lambda gg=g: self._set_gain(idx, gg))
            a.setCheckable(True); a.setChecked(abs(fav.get("gain", 1) - g) < 1e-3)
        fm = m.addMenu(icon("folder", TEXT, 16), _("Déplacer vers"))
        for name in self.cfg["folders"]:
            a = fm.addAction(name, lambda nm=name: self._move_to_folder(idx, nm))
            a.setCheckable(True); a.setChecked(fav.get("folder") == name)
        fm.addSeparator()
        fm.addAction("＋ " + _("Nouveau dossier…"), lambda: self.new_folder(move_idx=idx))
        m.addSeparator()
        m.addAction(icon("trash", DANGER, 16), _("Retirer du board"), lambda: self.remove_fav(idx))
        m.exec(pos)

    # --- manette / MIDI
    def _on_pad_input(self, ev):
        def run():
            for fav in self.cfg["favorites"]:
                if fav.get("pad_bind") == ev:
                    self.play_fav(fav)
                    return
        self.ui(run)

    def learn_pad_bind(self, fav):
        d = BaseDialog(self, _("Associer à une manette ou un pad MIDI"), 520, 250)
        d.lay.addWidget(label(_("Appuie sur un bouton de ta manette (Xbox, PlayStation…) ou sur une touche de ton contrôleur MIDI."),
                              10, color=MUTED, wrap=True))
        st = label(_("En attente d'un appui…"), 12, QFont.Bold)
        d.lay.addWidget(st); d.lay.addStretch(1)
        row = QHBoxLayout(); row.addStretch(1)
        cancel = Button(_("Annuler"), None, "ghost"); cancel.clicked.connect(d.reject); row.addWidget(cancel)
        d.lay.addLayout(row)

        def got(ev):
            def apply():
                if not d.isVisible():
                    return
                for f in self.cfg["favorites"]:
                    if f.get("pad_bind") == ev and f is not fav:
                        f.pop("pad_bind", None)
                fav["pad_bind"] = ev
                self.save_later()
                self.toast(_("« {n} » se joue avec {b}", n=fav.get("name", ""), b=padinput.describe(ev)))
                d.accept()
            self.ui(apply)
        self.pad_input.learn(got)
        d.exec()
        self.pad_input.cancel_learn()

    def set_pad_input(self, key, on):
        pi = self.cfg.setdefault("pad_input", {"gamepad": True, "midi": True})
        pi[key] = bool(on)
        self.pad_input.configure(pi, start=any(f.get("pad_bind") for f in self.cfg["favorites"]))
        self.save_later()

    def copy_for_discord(self, fav):
        """Copie le son (tel qu'il est édité) en fichier .mp3 : Ctrl+V dans un salon Fluxer pour l'envoyer."""
        def job():
            try:
                p = fav.get("file")
                if not (p and os.path.exists(p)):
                    if not fav.get("url"):
                        raise FileNotFoundError(_("Fichier introuvable"))
                    fav["file"] = p = mi.download(fav["url"], SOUNDS_DIR)
                    self.ui(self.save_later)
                out = os.path.join(tempfile.gettempdir(), "Boomsy", "discord")
                os.makedirs(out, exist_ok=True)
                for old_ in os.listdir(out):          # on ne garde que la dernière copie
                    try:
                        os.remove(os.path.join(out, old_))
                    except OSError:
                        pass
                base = "".join(c for c in (fav.get("name") or "son") if c not in '\\/:*?"<>|').strip()[:60] or "son"
                path = os.path.join(out, base + ".mp3")
                tr = fav.get("trim")
                eng.export_mp3(path, self.engine.load(p), tuple(tr) if tr else None, fav.get("edits"), fav.get("gain", 1.0))
            except Exception as ex:
                log.warning("Copie pour Fluxer impossible : %s", ex)
                self.toast(_("Copie impossible : {e}", e=ex), True)
                return

            def put():
                md = QMimeData()
                md.setUrls([QUrl.fromLocalFile(path)])
                QApplication.clipboard().setMimeData(md)
                self.toast(_("« {n} » copié : colle-le dans Fluxer avec Ctrl+V", n=fav.get("name") or base))
            self.ui(put)
        self.bg(job)

    def _set_fav_opt(self, idx, key, value):
        self.cfg["favorites"][idx][key] = value
        self.save_later(); self.refresh_board()

    def edit_look(self, idx):
        fav = self.cfg["favorites"][idx]
        auto = PAD_GRADIENTS[idx % len(PAD_GRADIENTS)]
        if LookDialog(self, fav, auto).exec():
            self.save_later(); self.refresh_board()

    def _move_to_folder(self, idx, name):
        self.cfg["favorites"][idx]["folder"] = name
        self.save_later(); self.refresh_board()
        self.toast(_("Déplacé dans « {f} »", f=name))

    def trim_fav(self, idx):
        fav = self.cfg["favorites"][idx]
        try:
            d = TrimDialog(self, fav)
        except Exception as ex:
            self.toast(_("Impossible d'ouvrir ce son : {e}", e=ex), True)
            return
        if d.exec():
            self.save_later()
            self.toast(_("Retouches enregistrées") if fav.get("trim") or fav.get("edits") else _("Son remis en entier"))

    def _set_gain(self, idx, g):
        self.cfg["favorites"][idx]["gain"] = g; self.save_later()

    def rename_fav(self, idx):
        fav = self.cfg["favorites"][idx]
        name, ok = QInputDialog.getText(self, _("Renommer"), _("Nouveau nom :"), text=fav["name"])
        if ok and name.strip():
            fav["name"] = name.strip(); self.save_later(); self.refresh_board()

    def move_fav(self, idx, d):
        favs = self.cfg["favorites"]; j = idx + d
        if 0 <= j < len(favs):
            favs[idx], favs[j] = favs[j], favs[idx]
            self.save_later(); self.refresh_board()

    def remove_fav(self, idx):
        fav = self.cfg["favorites"].pop(idx)
        self.save_later(); self.refresh_board(); self.register_hotkeys(); self.refresh_result_stars()

        def undo():
            favs = self.cfg["favorites"]
            if any(f["id"] == fav["id"] for f in favs):
                return
            favs.insert(min(idx, len(favs)), fav)
            self.save_later(); self.refresh_board(); self.register_hotkeys(); self.refresh_result_stars()
            self.toast(_('« {a0} » est revenu', a0=(fav['name'])))
        self.toastw.show_msg(_('« {a0} » supprimé', a0=(fav['name'])), False, (_("Annuler"), undo))

    def add_fav(self, name, url):
        if any(f.get("url") == url for f in self.cfg["favorites"]):
            self.toast(_('« {a0} » est déjà dans ton board', a0=(name)))
            return
        fav = {"id": uuid.uuid4().hex[:10], "name": name, "url": url, "file": None, "hotkey": None, "gain": 1.0}
        self.cfg["favorites"].append(fav)
        self.save_later(); self.refresh_board(); self.refresh_result_stars()
        self.toast(_('★ « {a0} » ajouté au board', a0=(name)))
        uisounds.play("reussite")

        def job():
            try:
                fav["file"] = mi.download(url, SOUNDS_DIR)
                self.engine.load(fav["file"])
                self.ui(self.save_later)
                self.ui(self._queue_peaks)
            except Exception as ex:
                self.toast(_('Téléchargement impossible : {a0}', a0=(ex)), True)
        self.bg(job)

    AUDIO_EXT = (".mp3", ".wav", ".ogg", ".flac")

    def add_local_sound(self, path, name=None, folder=None, quiet=False):
        """Ajoute un fichier audio au board (copié dans le dossier de Boomsy)."""
        import shutil
        try:
            src = os.path.abspath(path)
            if os.path.dirname(src) != os.path.abspath(SOUNDS_DIR):
                base = re.sub(r'[^\w.\- ]', "_", os.path.basename(src))
                dst = os.path.join(SOUNDS_DIR, f"{uuid.uuid4().hex[:6]}_{base}")
                with open(src, "rb") as fi, open(dst, "wb") as fo:
                    fo.write(fi.read())
            else:
                dst = src
            self.engine.load(dst)
        except Exception as ex:
            self.toast(_("{f} illisible : {e}", f=os.path.basename(path), e=ex), True)
            return False
        folder = folder or self.current_folder_for_new()
        if folder not in self.cfg["folders"]:
            self.cfg["folders"].append(folder)
        self.cfg["favorites"].append({"id": uuid.uuid4().hex[:10], "folder": folder,
                                      "name": name or os.path.splitext(os.path.basename(path))[0][:60],
                                      "url": None, "file": dst, "hotkey": None, "gain": 1.0})
        if not quiet:
            self.save_later(); self.refresh_board()
            self.toast(_("« {n} » ajouté au board", n=self.cfg["favorites"][-1]["name"]))
            uisounds.play("reussite")
        return True

    def add_local_files(self, paths=None):
        if paths is None:
            paths, _f = QFileDialog.getOpenFileNames(self, _("Importer des sons"), "", _("Sons") + _(" (*.mp3 *.wav *.ogg *.flac)"))
        n = sum(1 for p in paths if self.add_local_sound(p, quiet=True))
        if n:
            self.save_later(); self.refresh_board()
            self.toast(_("{n} son(s) ajouté(s) dans « {f} »", n=n, f=self.current_folder_for_new()))
            uisounds.play("reussite")

    def export_board(self, folder=None):
        favs = [f for f in self.cfg["favorites"] if folder is None or f.get("folder") == folder]
        if not favs:
            self.toast(_("Rien à exporter"), True)
            return
        default = os.path.join(os.path.expanduser("~"), "Desktop", f"{folder or _('Mon board')}{boomsyfile.EXT}")
        path, _f = QFileDialog.getSaveFileName(self, _("Exporter le board"), default, _("Board Boomsy") + " (*.boomsy)")
        if not path:
            return
        if not path.lower().endswith(boomsyfile.EXT):
            path += boomsyfile.EXT
        try:
            n = boomsyfile.export_board(path, favs, VERSION, folder or _("Mon board"))
            self.toast(_("{n} son(s) exporté(s) ✓ — envoie le fichier à tes potes !", n=n))
        except Exception as ex:
            self.toast(_("Export impossible : {e}", e=ex), True)

    def import_board_dialog(self):
        path, _f = QFileDialog.getOpenFileName(self, _("Importer un board"), "", _("Board Boomsy") + " (*.boomsy)")
        if path:
            self.import_board_file(path)

    def import_board_file(self, path):
        if path.lower().endswith(backup_mod.EXTS):
            self.restore_from(path)
            return
        try:
            new, skipped = boomsyfile.import_board(path, SOUNDS_DIR, self.cfg["favorites"], validate=self.engine.load)
        except Exception as ex:
            self.toast(_("Import impossible : {e}", e=ex), True)
            return
        for f in new:
            if not f["folder"]:
                f["folder"] = _("Importés")
            if f["folder"] not in self.cfg["folders"]:
                self.cfg["folders"].append(f["folder"])
        self.cfg["favorites"].extend(new)
        if new:
            self.cfg["current_folder"] = new[0]["folder"]
        self.save_later(); self.refresh_board(); self.go(0)
        msg = _("{n} son(s) importé(s)", n=len(new))
        if skipped:
            msg += " • " + _("{n} déjà présent(s) ou illisible(s)", n=skipped)
        self.toast(msg + " ✓")
        if new:
            uisounds.play("reussite")

    # ------------------------------------------------------------------ sauvegarde complète
    def _with_progress(self, title, job, on_done):
        """Lance job(progress) en arrière-plan avec une fenêtre de progression, puis on_done(résultat)."""
        dlg = QProgressDialog(self)
        dlg.setLabelText(title); dlg.setRange(0, 100); dlg.setCancelButton(None)
        dlg.setWindowTitle(APP_NAME)
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(300)
        dlg.setAutoClose(False); dlg.setAutoReset(False)
        dlg.setValue(0)
        last = [-1]

        def progress(x):
            pct = int(x * 100)
            if pct != last[0]:
                last[0] = pct
                self.ui(lambda: dlg.setValue(min(99, pct)))

        def run():
            try:
                res = job(progress)
            except Exception as ex:
                err = ex
                self.ui(lambda: (dlg.close(), on_done(None, err)))
                return
            self.ui(lambda: (dlg.close(), on_done(res, None)))
        self.bg(run)

    def backup_all(self):
        default = os.path.join(os.path.expanduser("~"), "Desktop", backup_mod.default_name())
        path, _f = QFileDialog.getSaveFileName(self, _("Sauvegarder tout Boomsy"), default,
                                               _("Sauvegarde Boomsy") + f" (*{backup_mod.EXT})")
        if not path:
            return
        if not path.lower().endswith(backup_mod.EXT):
            path += backup_mod.EXT
        cfg = copy.deepcopy(self.cfg)       # photo du board à cet instant, lue hors du fil de l'interface

        def done(res, err):
            if err is not None:
                log.error("Sauvegarde complète impossible", exc_info=err)
                self.toast(_("Sauvegarde impossible : {e}", e=err), True)
                return
            mb = res["bytes"] / (1024 * 1024)
            log.info("Sauvegarde complète : %s (%d sons, %.1f Mo)", path, res["sounds"], mb)
            self.toast(_("Sauvegarde prête ✓ — {n} son(s), {mb} Mo", n=res["sounds"], mb=f"{mb:.1f}"))
        self._with_progress(_("Sauvegarde de tes sons et réglages…"),
                            lambda prog: backup_mod.create_backup(path, cfg, SOUNDS_DIR, VERSION, prog), done)

    def restore_dialog(self):
        path, _f = QFileDialog.getOpenFileName(self, _("Restaurer une sauvegarde"), "",
                                               _("Sauvegarde Boomsy") + " (*.boomsybackup)")
        if path:
            self.restore_from(path)

    def restore_from(self, path):
        try:
            man = backup_mod.read_manifest(path)
        except Exception as ex:
            self.toast(_("Restauration impossible : {e}", e=ex), True)
            return
        self.show_from_tray()
        try:
            import datetime
            when = datetime.datetime.fromisoformat(man.get("created", "")).strftime("%d/%m/%Y %H:%M")
        except Exception:
            when = "?"
        msg = _("Sauvegarde du {d} : {n} son(s) dans le board.\n\n"
                "Ton board, tes presets et tes réglages actuels seront remplacés par ceux de la sauvegarde, "
                "puis Boomsy redémarrera. Aucun son n'est supprimé, et une copie de tes réglages actuels est gardée.\n\n"
                "Restaurer maintenant ?", d=when, n=man.get("favorites", "?"))
        if QMessageBox.question(self, _("Restaurer une sauvegarde"), msg) != QMessageBox.Yes:
            return
        current = copy.deepcopy(self.cfg)

        def done(res, err):
            if err is not None:
                log.error("Restauration impossible", exc_info=err)
                self.toast(_("Restauration impossible : {e}", e=err), True)
                return
            data, stats = res
            try:
                # copie des réglages d'avant, au cas où
                _write_atomic(os.path.join(DATA_DIR, "config.avant-restauration.json"),
                              json.dumps(current, ensure_ascii=False, indent=2).encode("utf-8"))
            except Exception:
                log.warning("Copie de la config avant restauration impossible", exc_info=True)
            log.info("Sauvegarde restaurée depuis %s : %s", path, stats)
            self._save_timer.stop()
            data["backup_restored"] = {"sounds": stats["written"] + stats["kept"], "missing": stats["missing"]}
            self.cfg = data
            self.restart_app()
        self._with_progress(_("Restauration de tes sons et réglages…"),
                            lambda prog: backup_mod.restore_backup(path, SOUNDS_DIR, current, prog), done)

    def _toast_restored(self, info):
        msg = _("Sauvegarde restaurée ✓ — {n} son(s)", n=info.get("sounds", 0))
        if info.get("missing"):
            msg += " • " + _("{n} son(s) introuvable(s) dans la sauvegarde", n=info["missing"])
        self.toast(msg)

    # glisser-déposer
    def _drop_paths(self, mime):
        """Fichiers déposés que Boomsy sait prendre : sons, boards, et tout ce que le convertisseur sait lire."""
        out = []
        for u in mime.urls():
            p = u.toLocalFile()
            if p and p.lower().endswith(convert_mod.INPUT_EXT + boomsyfile.EXTS + backup_mod.EXTS):
                out.append(p)
        return out

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and self._drop_paths(e.mimeData()):
            e.acceptProposedAction()
            self.drop_overlay.setGeometry(self.centralWidget().rect())
            self.drop_overlay.show(); self.drop_overlay.raise_()
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self.drop_overlay.hide()

    def dropEvent(self, e):
        self.drop_overlay.hide()
        paths = self._drop_paths(e.mimeData())
        boards = [p for p in paths if p.lower().endswith(boomsyfile.EXTS + backup_mod.EXTS)]
        audio = [p for p in paths if p.lower().endswith(self.AUDIO_EXT)]
        other = [p for p in paths if p not in boards and p not in audio]      # vidéo, M4A… : à convertir d'abord
        if self.stack.currentIndex() == PAGE_CONVERT:
            audio, other = [], audio + other
        e.acceptProposedAction()
        for b in boards:
            self.import_board_file(b)
        if audio:
            self.go(0)
            self.add_local_files(audio)
        if other:
            self.go(PAGE_CONVERT)
            self.converter.add_files(other)

    def _preload(self):
        for fav in list(self.cfg["favorites"]):
            p = fav.get("file")
            if p and os.path.exists(p):
                try:
                    self.engine.load(p)
                except Exception as ex:
                    log.warning("Son illisible au préchargement : %s (%s)", p, ex)

    # ------------------------------------------------------------------ raccourcis
    def register_hotkeys(self):
        # Push-to-talk : pas de rappel, la touche est lue en continu dans _tick (appui ET relâchement).
        self.engine.ptt = bool(self.cfg["hotkeys"].get("ptt")) and keyboard is not None
        self._ptt_until = 0.0
        if keyboard is None:
            return
        try:
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass        # normal au premier appel : la bibliothèque n'a encore aucun raccourci
        bad = []

        def reg(hk, fn):
            try:
                keyboard.add_hotkey(hk, fn)
            except Exception as ex:
                log.warning("Raccourci « %s » refusé : %s", hk, ex)
                bad.append(hk)
        hks = self.cfg["hotkeys"]
        if hks.get("stop"):
            reg(hks["stop"], lambda: self.ui(self.stop_all))
        if hks.get("mute"):
            reg(hks["mute"], lambda: self.ui(self.toggle_mic))
        if hks.get("fx"):
            reg(hks["fx"], lambda: self.ui(lambda: self.set_fx_enabled(not self.engine.fx.enabled)))
        if hks.get("random"):
            reg(hks["random"], lambda: self.ui(self.play_random))
        if hks.get("mini"):
            reg(hks["mini"], lambda: self.ui(self.toggle_mini))
        if hks.get("replay"):
            reg(hks["replay"], lambda: self.ui(self.save_replay))
        for c in self.cfg.get("combos", []):
            if c.get("hotkey"):
                reg(c["hotkey"], lambda cc=c: self.ui(lambda: self.combo_runner.run(cc)))
        if hks.get("wheel"):
            reg(hks["wheel"], lambda h=hks["wheel"]: self.ui(lambda: self.open_wheel(h)))
        for fav in self.cfg["favorites"]:
            if fav.get("hotkey"):
                reg(fav["hotkey"], lambda f=fav: self._hotkey_play(f))
        for name, hk in self.cfg.get("preset_hotkeys", {}).items():
            if hk:
                reg(hk, lambda n=name: self.ui(lambda: self._hotkey_preset(n)))
        if bad:
            self.toast(_("Raccourcis invalides : ") + ", ".join(bad), True)

    # ------------------------------------------------------------------ combos
    def _combos_card(self):
        cc = card(); v = QVBoxLayout(cc); v.setContentsMargins(24, 20, 24, 20); v.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(label(_("Combos"), 12, QFont.Bold)); top.addStretch(1)
        b = Button(_("Nouveau combo"), "plus", "ghost"); b.clicked.connect(lambda: self.edit_combo(None))
        top.addWidget(b)
        v.addLayout(top)
        v.addWidget(label(_("Un raccourci qui enchaîne plusieurs actions : changer de voix, jouer un son, couper le micro…"),
                          9, color=MUTED, wrap=True))
        self.combo_rows = QVBoxLayout(); self.combo_rows.setSpacing(8)
        v.addLayout(self.combo_rows)
        self.refresh_combos()
        return cc

    def refresh_combos(self):
        if not hasattr(self, "combo_rows"):
            return
        while self.combo_rows.count():
            it = self.combo_rows.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for c in self.cfg["combos"]:
            row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
            h.addWidget(label(c["name"], 10.5, QFont.DemiBold), 1)
            h.addWidget(label(_("{n} étape(s)", n=len(c["steps"])), 9, color=MUTED))
            hk = QLabel(c["hotkey"].upper() if c.get("hotkey") else "—"); hk.setFont(font(9.5, QFont.DemiBold, "Consolas"))
            hk.setStyleSheet(f"background:{SURFACE3}; border:1px solid {BORDER}; border-radius:8px; padding:6px 12px; color:{TEXT};")
            h.addWidget(hk)
            for ic, tip, fn in (("play", _("Essayer"), lambda cc=c: self.combo_runner.run(cc)),
                                ("keyboard", _("Raccourci"), lambda cid=c["id"]: self.set_combo_hotkey(cid)),
                                ("settings", _("Modifier"), lambda cid=c["id"]: self.edit_combo(cid)),
                                ("trash", _("Supprimer"), lambda cid=c["id"]: self.delete_combo(cid))):
                bb = Button("", ic, "ghost"); bb.setFixedWidth(44); bb.setToolTip(tip); bb.clicked.connect(fn)
                h.addWidget(bb)
            self.combo_rows.addWidget(row)

    def _combo(self, cid):
        return next((c for c in self.cfg["combos"] if c["id"] == cid), None)

    def edit_combo(self, cid):
        old = self._combo(cid) if cid else None
        d = combos_mod.ComboDialog(self, old)
        if not d.exec():
            return
        new = d.result_combo()
        if old:
            new["id"], new["hotkey"] = old["id"], old.get("hotkey")
            self.cfg["combos"][self.cfg["combos"].index(old)] = new
        else:
            self.cfg["combos"].append(new)
        self.save_later(); self.refresh_combos(); self.register_hotkeys()

    def delete_combo(self, cid):
        c = self._combo(cid)
        if c:
            self.combo_runner.cancel(cid)
            self.cfg["combos"].remove(c)
            self.save_later(); self.refresh_combos(); self.register_hotkeys()

    def all_hotkeys(self, exclude=None):
        used = [v for v in self.cfg["hotkeys"].values() if v]
        used += [f.get("hotkey") for f in self.cfg["favorites"] if f.get("hotkey")]
        used += [v for v in self.cfg.get("preset_hotkeys", {}).values() if v]
        used += [c.get("hotkey") for c in self.cfg.get("combos", []) if c.get("hotkey") and c is not exclude]
        return {u.lower() for u in used}

    def set_combo_hotkey(self, cid):
        c = self._combo(cid)
        if not c:
            return
        hk = self.capture_hotkey(_("Raccourci du combo"))
        if not hk:
            return
        if hk.lower() in self.all_hotkeys(exclude=c):
            self.toast(_("Ce raccourci est déjà utilisé (son, preset ou autre fonction)"), True)
            return
        c["hotkey"] = hk
        self.save_later(); self.refresh_combos(); self.register_hotkeys()
        self.toast(_('Raccourci {a0} assigné', a0=hk.upper()))

    # ------------------------------------------------------------------ réactions automatiques
    def play_reaction(self, event):
        fid = self.cfg.get("reactions", {}).get(event)
        i = self.fav_index(fid) if fid else None
        if i is None:
            return False
        fav = self.cfg["favorites"][i]
        if not fav.get("file") or not os.path.exists(fav["file"]):
            return False
        self._count_play(fav)
        self._play_path(fav["file"], fav["name"], **self._fav_play_args(fav))
        return True

    def _reactions_card(self):
        rc = card(); g = QGridLayout(rc); g.setContentsMargins(24, 20, 24, 20); g.setVerticalSpacing(10); g.setHorizontalSpacing(14)
        g.addWidget(label(_("Réactions automatiques"), 12, QFont.Bold), 0, 0, 1, 2)
        g.addWidget(label(_("Boomsy joue un son tout seul quand quelque chose se passe. Tes amis l'entendent dans le chat vocal."),
                          9, color=MUTED, wrap=True), 1, 0, 1, 2)
        self.reaction_boxes = {}
        for r, (ev, txt) in enumerate([("mute", _("Quand je coupe mon micro")),
                                       ("unmute", _("Quand je réactive mon micro")),
                                       ("game", _("Quand j'arrive dans un jeu de mes profils"))], start=2):
            g.addWidget(label(txt, 10.5), r, 0)
            cb = QComboBox(); cb.setMinimumWidth(240)
            cb.currentIndexChanged.connect(lambda _i, e=ev, c=cb: self.set_reaction(e, c.currentData()))
            self.reaction_boxes[ev] = cb
            g.addWidget(cb, r, 1)
        g.setColumnStretch(0, 1)
        self.refresh_reactions()
        return rc

    def refresh_reactions(self):
        for ev, cb in getattr(self, "reaction_boxes", {}).items():
            cb.blockSignals(True)
            cb.clear(); cb.addItem(_("(aucun son)"), None)
            for f in self.cfg["favorites"]:
                cb.addItem(f["name"], f["id"])
            cb.setCurrentIndex(max(0, cb.findData(self.cfg["reactions"].get(ev))))
            cb.blockSignals(False)

    def set_reaction(self, event, fid):
        self.cfg["reactions"][event] = fid
        self.save_later()

    # ------------------------------------------------------------------ packs communautaires
    def open_packs(self):
        packs_mod.PacksDialog(self).exec()

    def install_pack(self, pack, progress=None, done=None):
        """Télécharge les sons du pack en arrière-plan et les range dans un dossier à son nom."""
        folder = packs_mod._text(pack, "name")[:30] or _("Pack")
        known = {f.get("url") for f in self.cfg["favorites"] if f.get("url")}

        def job():
            added, failed = packs_mod.install(pack, lambda q: mi.search(q, 1), lambda u: mi.download(u, SOUNDS_DIR),
                                              known, progress)

            def finish():
                if added and folder not in self.cfg["folders"]:
                    self.cfg["folders"].append(folder)
                for name, url, path in added:
                    self.cfg["favorites"].append({"id": uuid.uuid4().hex[:10], "folder": folder, "name": name, "url": url,
                                                  "file": path, "hotkey": None, "gain": 1.0})
                self.save_later(); self.refresh_board()
                if added:
                    self.set_folder(folder)
                msg = _("{n} sons ajoutés dans « {f} »", n=len(added), f=folder)
                if failed:
                    msg += " • " + _("introuvables : {l}", l=", ".join(failed))
                self.toast(msg, bool(failed) and not added)
                if done:
                    done(added, failed)
            self.ui(finish)
        self.bg(job)

    # ------------------------------------------------------------------ profils par jeu
    def _profile_tick(self, exe=None):
        exe = exe or profiles_mod.foreground_exe()
        if not exe or exe == self._fg_exe:
            return
        self._fg_exe = exe
        prof = profiles_mod.pick_profile(self.cfg["game_profiles"], exe)
        if prof is None or prof is self._active_profile:
            return
        self._active_profile = prof
        self.play_reaction("game")
        if prof.get("folder") and prof["folder"] in self.cfg["folders"]:
            self.set_folder(prof["folder"])
        if prof.get("preset"):
            self._hotkey_preset(prof["preset"])
        self.toast(_("Profil « {g} » activé", g=prof["exe"]))

    def _profiles_card(self):
        pc = card(); v = QVBoxLayout(pc); v.setContentsMargins(24, 20, 24, 20); v.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(label(_("Profils par jeu"), 12, QFont.Bold)); top.addStretch(1)
        self.b_add_profile = Button(_("Ajouter le jeu ouvert"), "plus", "ghost")
        self.b_add_profile.setToolTip(_("Clique, puis va dans ton jeu : Boomsy le reconnaît au bout de 5 secondes"))
        self.b_add_profile.clicked.connect(self.capture_game)
        top.addWidget(self.b_add_profile)
        v.addLayout(top)
        v.addWidget(label(_("Quand tu passes sur un jeu, Boomsy affiche le dossier et met la voix que tu as choisis pour lui."),
                          9, color=MUTED, wrap=True))
        self.profile_rows = QVBoxLayout(); self.profile_rows.setSpacing(8)
        v.addLayout(self.profile_rows)
        self.refresh_profiles()
        return pc

    def refresh_profiles(self):
        if not hasattr(self, "profile_rows"):
            return
        while self.profile_rows.count():
            it = self.profile_rows.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for prof in self.cfg["game_profiles"]:
            row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8)
            h.addWidget(label(prof["exe"], 10.5, QFont.DemiBold), 1)
            fc = QComboBox(); fc.addItem(_("(dossier inchangé)"), None)
            for f in self.cfg["folders"]:
                fc.addItem(f, f)
            fc.setCurrentIndex(max(0, fc.findData(prof.get("folder"))))
            fc.currentIndexChanged.connect(lambda _i, pp=prof, c=fc: self._set_profile(pp, "folder", c.currentData()))
            pcb = QComboBox(); pcb.addItem(_("(voix inchangée)"), None)
            for n in list(PRESETS) + [n for n in self.cfg.get("user_presets", {}) if n not in PRESETS]:
                pcb.addItem(_(n) if n in PRESETS else n, n)
            pcb.setCurrentIndex(max(0, pcb.findData(prof.get("preset"))))
            pcb.currentIndexChanged.connect(lambda _i, pp=prof, c=pcb: self._set_profile(pp, "preset", c.currentData()))
            h.addWidget(fc); h.addWidget(pcb)
            bb = Button("", "trash", "ghost"); bb.setFixedWidth(44); bb.setToolTip(_("Supprimer"))
            bb.clicked.connect(lambda _c=False, pp=prof: self._delete_profile(pp))
            h.addWidget(bb)
            self.profile_rows.addWidget(row)

    def _set_profile(self, prof, key, value):
        prof[key] = value
        self._active_profile = None
        self.save_later()

    def _delete_profile(self, prof):
        if prof in self.cfg["game_profiles"]:
            self.cfg["game_profiles"].remove(prof)
        self._active_profile = None
        self.save_later(); self.refresh_profiles()

    def add_game_profile(self, exe):
        exe = (exe or "").lower()
        if not exe or exe in profiles_mod.IGNORED_EXES:
            self.toast(_("Aucun jeu reconnu : ouvre ton jeu pendant le compte à rebours"), True)
            return None
        prof = next((p for p in self.cfg["game_profiles"] if p["exe"] == exe), None)
        if prof is None:
            prof = {"exe": exe, "folder": None, "preset": None}
            self.cfg["game_profiles"].append(prof)
            self.save_later()
        self.refresh_profiles()
        self.toast(_("« {g} » ajouté : choisis son dossier et sa voix", g=exe))
        return prof

    def capture_game(self):
        if os.name != "nt":
            self.toast(_("Disponible uniquement sous Windows."), True)
            return
        left = [5]

        def tick():
            if left[0] > 0:
                self.b_add_profile.setText(_("Va dans ton jeu… {n}", n=left[0]))
                left[0] -= 1
                QTimer.singleShot(1000, tick)
                return
            self.b_add_profile.setText(_("Ajouter le jeu ouvert"))
            self.add_game_profile(profiles_mod.foreground_exe())
        tick()

    # ------------------------------------------------------------------ replay
    def save_replay(self, seconds=30):
        import soundfile as sf
        data = self.engine.replay.snapshot(seconds)
        if not len(data) or float(np.abs(data).max()) < 1e-4:
            self.toast(_("Rien à garder : aucun son n'est passé vers le chat vocal ces dernières secondes"), True)
            return None
        os.makedirs(SOUNDS_DIR, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = os.path.join(SOUNDS_DIR, f"replay_{stamp}.wav")
        try:
            sf.write(path, data, eng.SR, subtype="PCM_16")
        except Exception as ex:
            self.toast(_("Enregistrement impossible : {e}", e=ex), True)
            return None
        name = _("Replay {t}", t=time.strftime("%H:%M"))
        if self.add_local_sound(path, name=name, folder=_("Replays"), quiet=True):
            self.save_later(); self.refresh_board()
            self.toast(_("Replay ajouté au board (dossier « {f} ») : clic droit → Découper pour garder le meilleur", f=_("Replays")))
            uisounds.play("reussite")
        return path

    # ------------------------------------------------------------------ télécommande
    def call_ui(self, fn, timeout=2.0):
        """Exécute fn sur le fil de l'interface et attend son résultat (appelé depuis un autre fil)."""
        if threading.current_thread() is threading.main_thread():
            return fn()
        box, ev = {}, threading.Event()

        def run():
            try:
                box["r"] = fn()
            finally:
                ev.set()
        self.bridge.call.emit(run)
        ev.wait(timeout)
        return box.get("r")

    def remote_state(self):
        from dsp import PRESETS
        favs = self.cfg["favorites"]
        presets = [{"name": n, "label": _(n), "desc": _(PRESET_DESC.get(n, ""))} for n in PRESETS]
        presets += [{"name": n, "label": n, "desc": _("Ton preset perso")}
                    for n in self.cfg.get("user_presets", {}) if n not in PRESETS]
        return {
            "sounds": [{"id": f["id"], "name": f["name"], "emoji": f.get("emoji"), "color": f.get("color"), "index": i,
                        "folder": f.get("folder"), "pinned": bool(f.get("pinned"))} for i, f in enumerate(favs)],
            "folders": list(self.cfg["folders"]),
            "presets": presets,
            "preset": self.cfg.get("fx_preset") if self.engine.fx.enabled else None,
            "mic_on": bool(self.engine.mic_on),
            "playing": self.engine.progress(),
            "combos": [{"id": c["id"], "name": c["name"]} for c in self.cfg["combos"]],
            "labels": {"all": _("Tous"), "pinned": _("Épinglés"), "voices": _("Voix"), "empty": _("Ce dossier est vide"),
                       "ready": _("Prêt"), "connected": _("Connecté à Boomsy"), "stop": _("Stop"),
                       "voice": _("Voix : {p}", p="{p}"), "now": _("En cours")},
        }

    def _remote_actions(self):
        w = self

        class Actions:
            def state(self):
                return w.call_ui(w.remote_state)

            def play(self, fid):
                def go():
                    i = w.fav_index(fid)
                    if i is None:
                        return False
                    w.click_fav(w.cfg["favorites"][i])
                    return True
                return w.call_ui(go)

            def stop(self):
                w.call_ui(w.stop_all)

            def random(self):
                w.call_ui(w.play_random)

            def preset(self, name):
                from dsp import PRESETS
                if name not in PRESETS and name not in w.cfg.get("user_presets", {}):
                    return False
                w.call_ui(lambda: w._hotkey_preset(name))
                return True

            def mic(self):
                return w.call_ui(lambda: (w.toggle_mic(), w.engine.mic_on)[1])

            def combo(self, cid):
                return w.call_ui(lambda: (lambda c: c is not None and w.combo_runner.run(c))(w._combo(cid)))
        return Actions()

    def set_remote(self, on, quiet=False):
        if self.remote is not None:
            self.remote.stop()
            self.remote = None
        if on:
            if not self.cfg.get("remote_token"):
                self.cfg["remote_token"] = remote_mod.new_token()
            srv = remote_mod.RemoteServer(self._remote_actions(), self.cfg["remote_token"], self.cfg["remote_port"])
            ips = remote_mod.lan_ips()
            srv.ip = self.cfg.get("remote_ip") if self.cfg.get("remote_ip") in ips else ips[0]
            try:
                srv.start()
                self.remote = srv
            except OSError as ex:
                log.warning("Télécommande : port %s indisponible (%s)", self.cfg["remote_port"], ex)
                self.toast(_("Télécommande impossible : le port {p} est déjà utilisé", p=self.cfg["remote_port"]), True)
                on = False
        self.cfg["remote_on"] = on
        self.save_later()
        self.refresh_remote_card()
        if on and not quiet:
            self.toast(_("Télécommande activée : scanne le QR code avec ton téléphone"))

    def new_remote_link(self):
        self.cfg["remote_token"] = remote_mod.new_token()
        if self.remote is not None:
            self.set_remote(True, quiet=True)
        else:
            self.save_later(); self.refresh_remote_card()
        self.toast(_("Nouveau lien créé : l'ancien ne marche plus"))

    def _remote_card(self):
        rc = card(); h = QHBoxLayout(rc); h.setContentsMargins(24, 20, 24, 20); h.setSpacing(20)
        v = QVBoxLayout(); v.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(label(_("Télécommande, Stream Deck et OBS"), 12, QFont.Bold)); top.addStretch(1)
        self.remote_toggle = Toggle(bool(self.cfg.get("remote_on")))
        self.remote_toggle.toggled.connect(lambda on: self.set_remote(on))
        top.addWidget(self.remote_toggle)
        v.addLayout(top)
        v.addWidget(label(_("Scanne le QR code avec ton téléphone (même Wi-Fi que ce PC) : ton board s'affiche dessus. "
                            "Windows peut te demander d'autoriser Boomsy sur le réseau privé."), 9, color=MUTED, wrap=True))
        self.remote_url = QLabel("—"); self.remote_url.setFont(font(9, QFont.DemiBold, "Consolas"))
        self.remote_url.setTextInteractionFlags(Qt.TextSelectableByMouse); self.remote_url.setWordWrap(True)
        self.remote_url.setStyleSheet(f"color:{TEXT};")
        v.addWidget(self.remote_url)
        row = QHBoxLayout(); row.setSpacing(8)
        for t, path in ((_("Copier le lien"), "/"), (_("Lien pour OBS"), "/obs")):
            b = Button(t, "link", "ghost")
            b.clicked.connect(lambda _c=False, pp=path: self._copy_remote(pp))
            row.addWidget(b)
        b = Button(_("Nouveau lien"), "refresh", "ghost"); b.setToolTip(_("L'ancien lien et l'ancien QR code ne marcheront plus"))
        b.clicked.connect(self.new_remote_link)
        row.addWidget(b); row.addStretch(1)
        v.addLayout(row)
        # adresse réseau (si le PC en a plusieurs : VPN, machine virtuelle…) + aide
        ar = QHBoxLayout(); ar.setSpacing(8)
        ar.addWidget(label(_("Adresse du PC"), 9, QFont.DemiBold, MUTED))
        self.remote_ip_box = QComboBox(); self.remote_ip_box.setMinimumWidth(170)
        self.remote_ip_box.setToolTip(_("Si le téléphone n'arrive pas à ouvrir la page, essaie une autre adresse"))
        self.remote_ip_box.activated.connect(self._pick_remote_ip)
        ar.addWidget(self.remote_ip_box)
        tb = Button(_("Tester"), "wifi", "ghost"); tb.clicked.connect(self.test_remote)
        tb.setToolTip(_("Vérifie que la télécommande répond sur cette adresse"))
        ar.addWidget(tb)
        hb = Button(_("Ça ne s'ouvre pas ?"), "info", "flat"); hb.clicked.connect(self.remote_help)
        ar.addWidget(hb); ar.addStretch(1)
        v.addLayout(ar)
        sd = label(_("Stream Deck : action « Site Web » (ou une requête HTTP) avec le lien d'un son, à copier par clic droit sur "
                     "le son → « Copier le lien Stream Deck ». OBS : ajoute une source « Navigateur » avec le lien pour OBS "
                     "pour afficher le son en cours."), 8.5, color=DIM, wrap=True)
        v.addWidget(sd)
        h.addLayout(v, 1)
        self.remote_qr = QRWidget(); self.remote_qr.setFixedSize(150, 150)
        h.addWidget(self.remote_qr, 0, Qt.AlignTop)
        self.refresh_remote_card()
        return rc

    def remote_url_for(self, path="/", **params):
        if self.remote is None:
            return None
        u = self.remote.url(path)
        for k, val in params.items():
            from urllib.parse import quote
            u += f"&{k}={quote(str(val))}"
        return u

    def _copy_remote(self, path):
        u = self.remote_url_for(path)
        if not u:
            self.toast(_("Active d'abord la télécommande"), True)
            return
        QApplication.clipboard().setText(u)
        self.toast(_("Lien copié"))

    def _pick_remote_ip(self, i):
        ip = self.remote_ip_box.itemData(i)
        self.cfg["remote_ip"] = ip
        self.save_later()
        if self.remote is not None:
            self.remote.ip = ip
        self.refresh_remote_card()

    def test_remote(self):
        if self.remote is None:
            self.toast(_("Active d'abord la télécommande"), True)
            return
        srv = self.remote

        def job():
            ok = srv.self_test()
            if ok:
                self.toast(_("La télécommande répond sur {ip}. Si le téléphone ne l'ouvre pas, regarde « Ça ne s'ouvre pas ? »", ip=srv.ip))
            else:
                self.toast(_("Pas de réponse sur {ip} : essaie une autre adresse", ip=srv.ip), True)
        self.bg(job)

    def remote_help(self):
        d = BaseDialog(self, _("La page ne s'ouvre pas sur ton téléphone ?"), 600, 520)
        steps = [
            (_("Même Wi-Fi"), _("Le téléphone doit être sur le même Wi-Fi que ce PC, pas en 4G/5G ni sur un réseau « invité » "
                                "(ces réseaux isolent les appareils).")),
            (_("Pare-feu Windows"), _("Au premier lancement, Windows demande d'autoriser Boomsy. Si tu as refusé, ou si ton réseau "
                                      "est en « Public », la page ne peut pas s'ouvrir. Ouvre les autorisations ci-dessous et coche "
                                      "Boomsy pour « Privé » (et « Public » si ton Wi-Fi est classé public).")),
            (_("Bonne adresse"), _("Si ton PC a un VPN (Hamachi, Radmin…) ou une machine virtuelle, le QR code peut pointer "
                                   "sur la mauvaise carte réseau. Choisis une autre « Adresse du PC » puis rescanne.")),
            (_("Tape le lien"), _("Tu peux aussi taper le lien affiché à la main dans le navigateur du téléphone, en commençant "
                                  "par http:// (pas https).")),
        ]
        for i, (t, txt) in enumerate(steps, 1):
            row = QHBoxLayout(); row.setSpacing(12)
            n = label(str(i), 10, QFont.Bold, ACCENT); n.setFixedWidth(18); n.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
            row.addWidget(n, 0, Qt.AlignTop)
            col = QVBoxLayout(); col.setSpacing(2)
            col.addWidget(label(t, 10.5, QFont.DemiBold))
            col.addWidget(label(txt, 9.5, color=MUTED, wrap=True))
            row.addLayout(col, 1)
            d.lay.addLayout(row)
        d.lay.addStretch(1)
        br = QHBoxLayout(); br.addStretch(1)
        if os.name == "nt":
            fw = Button(_("Ouvrir les autorisations du pare-feu"), "shield", "primary")
            fw.clicked.connect(self.open_firewall_apps)
            br.addWidget(fw)
        ok = Button(_("Fermer"), None, "ghost"); ok.clicked.connect(d.accept)
        br.addWidget(ok)
        d.lay.addLayout(br)
        d.exec()

    def open_firewall_apps(self):
        """Ouvre la page Windows « Autoriser des applications via le pare-feu » (l'utilisateur coche Boomsy lui-même)."""
        try:
            import subprocess
            import winpaths
            subprocess.Popen([winpaths.control(), "/name", "Microsoft.WindowsFirewall", "/page", "pageConfigureApps"])
        except Exception:
            log.warning("Ouverture des réglages du pare-feu impossible", exc_info=True)
            self.toast(_("Ouvre « Pare-feu Windows Defender » dans le menu Démarrer"), True)

    # ------------------------------------------------------------------ extension navigateur
    CAPTURES_FOLDER = "Captures"

    def _browser_actions(self):
        w = self

        class Actions:
            def info(self):
                t = theme_mod.THEMES.get(w.cfg.get("theme"), theme_mod.THEMES[theme_mod.DEFAULT])
                return {"version": VERSION, "folder": _(w.CAPTURES_FOLDER), "edit": bool(w.cfg.get("ext_edit", True)),
                        "accent": t["accent"], "accent2": t["accent2"]}

            def pair(self, browser):
                return bool(w.call_ui(lambda: w.ask_browser_pair(browser), timeout=180))

            def add_clip(self, path, name, edit):
                return w.call_ui(lambda: w.add_browser_sound(path, name, edit), timeout=15)
        return Actions()

    def set_browser_link(self, on):
        if self.browserlink is not None:
            self.browserlink.stop()
            self.browserlink = None
        if on:
            if not self.cfg.get("ext_token"):
                self.cfg["ext_token"] = browserlink_mod.new_token()
            srv = browserlink_mod.BrowserLink(self._browser_actions(), self.cfg["ext_token"], SOUNDS_DIR)
            try:
                srv.start()
                self.browserlink = srv
            except OSError as ex:
                # le choix de l'utilisateur est gardé : on réessaiera au prochain démarrage
                log.warning("Extension navigateur : aucun port libre (%s)", ex)
        self.cfg["ext_on"] = on
        self.save_later()
        self.refresh_browser_card()

    def ask_browser_pair(self, browser):
        """Une extension demande à se connecter : c'est l'utilisateur qui décide."""
        self.show_from_tray()
        box = QMessageBox(self)
        box.setWindowTitle(_("Extension navigateur"))
        box.setIcon(QMessageBox.Question)
        box.setText(_("L'extension Boomsy Clip ({b}) veut envoyer des sons dans ton board.", b=browser or _("navigateur")))
        box.setInformativeText(_("Autorise-la seulement si c'est toi qui viens de cliquer sur « Connecter » dans ton navigateur."))
        ok = box.addButton(_("Autoriser"), QMessageBox.AcceptRole)
        box.addButton(_("Refuser"), QMessageBox.RejectRole)
        box.exec()
        allowed = box.clickedButton() is ok
        if allowed:
            self.cfg["ext_paired"] = True
            self.save_later(); self.refresh_browser_card()
            self.toast(_("Extension connectée : les sons captés arrivent dans « {f} »", f=_(self.CAPTURES_FOLDER)))
        return allowed

    def add_browser_sound(self, path, name, edit):
        """Son reçu de l'extension : rangé dans « Captures », puis ouvert dans l'éditeur si demandé."""
        folder = _(self.CAPTURES_FOLDER)
        if not self.add_local_sound(path, name=name, folder=folder, quiet=True):
            return None
        fav = self.cfg["favorites"][-1]
        self.save_later(); self.refresh_board()
        self.toast(_("« {n} » reçu du navigateur (dossier « {f} »)", n=fav["name"], f=folder))
        uisounds.play("reussite")
        if edit and self.cfg.get("ext_edit", True):
            def open_editor():
                i = self.fav_index(fav["id"])
                if i is not None:
                    self.show_from_tray()
                    self.trim_fav(i)
            QTimer.singleShot(150, open_editor)        # après la réponse à l'extension
        return fav["id"]

    def reset_browser_link(self):
        self.cfg["ext_token"] = browserlink_mod.new_token()
        self.cfg["ext_paired"] = False
        self.set_browser_link(bool(self.cfg.get("ext_on", True)))
        self.toast(_("Extensions déconnectées : il faudra les reconnecter"))

    def install_browser_extension(self):
        """Ouvre la page du Chrome Web Store ; avant sa publication, copie l'extension dans le dossier de Boomsy
        (chemin stable) et explique comment la charger en mode développeur."""
        if EXTENSION_STORE_URL:
            webbrowser.open(EXTENSION_STORE_URL)
            return
        import shutil
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        src = os.path.join(base, "extension")
        dst = os.path.join(DATA_DIR, "extension-navigateur")
        try:
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
        except Exception as ex:
            self.toast(_("Copie de l'extension impossible : {e}", e=ex), True)
            return
        QApplication.clipboard().setText(dst)
        box = QMessageBox(self)
        box.setWindowTitle(_("Installer l'extension"))
        box.setText(_("L'extension est prête dans le dossier de Boomsy (chemin copié)."))
        box.setInformativeText(_("Dans Chrome, Edge, Brave ou Opera :\n"
                                 "1. Ouvre la page des extensions (chrome://extensions ou edge://extensions)\n"
                                 "2. Active le « Mode développeur »\n"
                                 "3. Clique sur « Charger l'extension non empaquetée » et colle le chemin\n"
                                 "4. Épingle Boomsy Clip et clique sur « Connecter »"))
        box.addButton(_("Ouvrir le dossier"), QMessageBox.AcceptRole)
        box.addButton(_("Fermer"), QMessageBox.RejectRole)
        box.exec()
        if box.buttonRole(box.clickedButton()) == QMessageBox.AcceptRole:
            self.open_folder(dst)

    def _browser_card(self):
        bc = card(); v = QVBoxLayout(bc); v.setContentsMargins(24, 20, 24, 20); v.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(label(_("Extension navigateur"), 12, QFont.Bold))
        top.addStretch(1)
        self.ext_toggle = Toggle(bool(self.cfg.get("ext_on", True)))
        self.ext_toggle.toggled.connect(self.set_browser_link)
        top.addWidget(self.ext_toggle)
        v.addLayout(top)
        v.addWidget(label(_("Capte le son d'un onglet (YouTube, TikTok, Twitch…) sans les voix du chat vocal. Le rewind garde les 30 dernières secondes : clique sur « Garder » juste après le moment drôle, le son arrive tout seul dans le dossier « Captures »."), 9, color=MUTED, wrap=True))
        self.ext_status = label("—", 9.5, QFont.DemiBold)
        v.addWidget(self.ext_status)
        er = QHBoxLayout(); er.setSpacing(10)
        er.addWidget(label(_("Ouvrir chaque capture dans l'éditeur"), 9.5))
        self.ext_edit_t = Toggle(bool(self.cfg.get("ext_edit", True)))
        self.ext_edit_t.toggled.connect(lambda on: (self.cfg.__setitem__("ext_edit", on), self.save_later()))
        er.addWidget(self.ext_edit_t); er.addStretch(1)
        v.addLayout(er)
        row = QHBoxLayout(); row.setSpacing(8)
        b = Button(_("Installer l'extension"), "download", "ghost"); b.clicked.connect(self.install_browser_extension)
        row.addWidget(b)
        b = Button(_("Déconnecter les extensions"), "refresh", "ghost")
        b.setToolTip(_("Les extensions déjà connectées devront redemander l'autorisation"))
        b.clicked.connect(self.reset_browser_link)
        row.addWidget(b); row.addStretch(1)
        v.addLayout(row)
        self.refresh_browser_card()
        return bc

    def refresh_browser_card(self):
        if not hasattr(self, "ext_status"):
            return
        on = self.browserlink is not None
        self.ext_toggle.setCheckedSilent(bool(self.cfg.get("ext_on", True)))
        if not on and self.cfg.get("ext_on", True):
            txt, col = _("Indisponible : les ports {a} à {b} sont déjà utilisés",
                         a=browserlink_mod.PORTS[0], b=browserlink_mod.PORTS[-1]), WARN
        elif not on:
            txt, col = _("Désactivée"), MUTED
        elif self.cfg.get("ext_paired"):
            txt, col = _("✓ Extension connectée (port {p})", p=self.browserlink.port), OK
        else:
            txt, col = _("En attente de l'extension (port {p})", p=self.browserlink.port), MUTED
        self.ext_status.setText(txt)
        self.ext_status.setStyleSheet(f"color:{col};")

    def refresh_remote_card(self):
        if not hasattr(self, "remote_url"):
            return
        on = self.remote is not None
        self.remote_toggle.setCheckedSilent(on)
        ips = remote_mod.lan_ips()
        cur = self.remote.ip if on else (self.cfg.get("remote_ip") if self.cfg.get("remote_ip") in ips else ips[0])
        self.remote_ip_box.blockSignals(True)
        self.remote_ip_box.clear()
        for ip in ips:
            self.remote_ip_box.addItem(ip + ("  " + _("(conseillée)") if ip == ips[0] and len(ips) > 1 else ""), ip)
        self.remote_ip_box.setCurrentIndex(max(0, self.remote_ip_box.findData(cur)))
        self.remote_ip_box.blockSignals(False)
        u = self.remote_url_for("/")
        self.remote_url.setText(u or _("Désactivée"))
        self.remote_qr.set_data(u)

    def toggle_mini(self):
        self.mini.toggle()

    def open_wheel(self, hk):
        if self.wheel.isVisible():
            return          # la touche maintenue se répète : la roue est déjà ouverte

        def held():
            try:
                return keyboard.is_pressed(hk)
            except Exception:
                return False
        self.wheel.open(held)

    def _hotkey_play(self, fav):
        p = fav.get("file")
        if p and os.path.exists(p):
            self.ui(lambda: self._count_play(fav))
            self._play_path(p, fav["name"], **self._fav_play_args(fav))

    def capture_hotkey(self, title):
        if keyboard is None:
            self.toast(_("Raccourcis indisponibles sur ce système"), True)
            return None
        try:
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        d = HotkeyDialog(self, title)
        d.exec()
        self.register_hotkeys()
        return d.result_key

    def set_fav_hotkey(self, idx):
        hk = self.capture_hotkey(_("Raccourci du son"))
        if hk:
            self._assign_fav_hotkey(idx, hk)

    def _assign_fav_hotkey(self, idx, hk):
        if hk and hk.lower() in [v.lower() for v in self.cfg["hotkeys"].values() if v]:
            self.toast(_("Ce raccourci est déjà utilisé par une fonction de Boomsy"), True)
            return
        for i, f in enumerate(self.cfg["favorites"]):
            if hk and f.get("hotkey") == hk and i != idx:
                f["hotkey"] = None
        if hk:
            ph = self.cfg.setdefault("preset_hotkeys", {})
            for k in [k for k, v in ph.items() if v == hk]:
                ph.pop(k)
            if hasattr(self, "preset_list"):
                self.refresh_presets()
        self.cfg["favorites"][idx]["hotkey"] = hk
        self.save_later(); self.refresh_board(); self.register_hotkeys()
        if hk:
            self.toast(_('Raccourci {a0} assigné', a0=(hk.upper())))

    def change_global_hotkey(self, key):
        hk = self.capture_hotkey(_("Raccourci global"))
        if hk:
            self.set_global_hotkey(key, hk)

    def set_global_hotkey(self, key, hk):
        if hk:
            low = hk.lower()
            used = [v for k, v in self.cfg["hotkeys"].items() if k != key and v]
            used += [f.get("hotkey") for f in self.cfg["favorites"] if f.get("hotkey")]
            used += [v for v in self.cfg.get("preset_hotkeys", {}).values() if v]
            if low in [u.lower() for u in used]:
                self.toast(_("Ce raccourci est déjà utilisé (son, preset ou autre fonction)"), True)
                return
        self.cfg["hotkeys"][key] = hk
        self.update_hotkey_labels(); self.save_later(); self.register_hotkeys()

    def update_hotkey_labels(self):
        for k, lb in self.hk_labels.items():
            v = self.cfg["hotkeys"].get(k)
            lb.setText(v.upper() if v else "—")

    # ------------------------------------------------------------------ recherche
    def do_search(self):
        q = self.q.text().strip()
        if not q:
            return self.do_trending()
        self.search_state.update(mode="search", query=q)
        self.load_results(reset=True)

    def do_trending(self):
        self.search_state.update(mode="trending", query="")
        self.load_results(reset=True)

    def load_results(self, reset):
        st = self.search_state
        st["token"] += 1
        if reset:
            st["page"] = 1
            self.res_grid.clear(); self.result_pads = {}
        else:
            st["page"] += 1
        lbl = _("Résultats pour « {q} »", q=st['query']) if st["mode"] == "search" else _("Tendances du monde entier")
        self.res_info.setText(_('{a0} — chargement…', a0=(lbl)))
        self.more_btn.setEnabled(False)
        token, mode, q, page = st["token"], st["mode"], st["query"], st["page"]

        def job():
            try:
                res = mi.search(q, page) if mode == "search" else mi.trending(page)
                err = None
            except Exception as ex:
                res, err = [], ex
            self.bridge.results.emit((token, lbl, res, err))
        self.bg(job)

    def _on_results(self, payload):
        token, lbl, res, err = payload
        if token != self.search_state["token"]:
            return
        if err:
            self.res_info.setText(_('{a0} — connexion à la banque de sons impossible ({a1})', a0=(lbl), a1=(err)))
            self.more_btn.setEnabled(True)
            return
        favurls = {f.get("url") for f in self.cfg["favorites"]}
        for name, url in res:
            if url in self.result_pads:
                continue
            i = len(self.res_grid.items)
            pad = Pad(name, PAD_GRADIENTS[i % len(PAD_GRADIENTS)], None, "result", starred=url in favurls)
            pad.clicked.connect(lambda n=name, u=url, pd=pad: self._result_clicked(n, u, pd))
            pad.hoverChanged.connect(lambda on, n=name, u=url: self._result_hover(n, u, on))
            pad.starClicked.connect(lambda n=name, u=url: self.add_fav(n, u))
            pad.rightClicked.connect(lambda pos, n=name, u=url: self._result_menu(n, u, pos))
            self.res_grid.add(pad)
            self.result_pads[url] = pad
        n = len(self.res_grid.items)
        self.res_info.setText(_('{a0} — {a1} son{a2}', a0=(lbl), a1=(n), a2=('s' if n > 1 else '')) + ("" if res else _(" • fin des résultats")))
        self.more_btn.setEnabled(bool(res))

    def _result_menu(self, name, url, pos):
        m = QMenu(self)
        m.addAction(icon("play", TEXT, 16), _("Jouer"), lambda: self.click_result(name, url, self.result_pads.get(url), False))
        m.addAction(icon("headphones", TEXT, 16), _("Écouter dans mon casque seulement"),
                    lambda: self.click_result(name, url, self.result_pads.get(url), True))
        m.addAction(icon("star", TEXT, 16), _("Ajouter au board"), lambda: self.add_fav(name, url))
        m.addAction(icon("link", TEXT, 16), _("Copier le lien du son"), lambda: QApplication.clipboard().setText(url))
        m.exec(pos)

    def refresh_result_stars(self):
        favurls = {f.get("url") for f in self.cfg["favorites"]}
        for url, pad in self.result_pads.items():
            pad.starred = url in favurls
            pad.update()

    # --- écoute au survol (dans le casque seulement)
    def _result_hover(self, name, url, on):
        if not hasattr(self, "_hover_timer"):
            self._hover_timer = QTimer(self, singleShot=True, interval=650, timeout=self._hover_fire)
            self._hover_target = None
            self._hover_preview = None
        if on:
            if not self.cfg.get("hover_preview", True):
                return
            self._hover_target = (name, url)
            self._hover_timer.start()
        else:
            self._hover_timer.stop()
            if self._hover_target and self._hover_target[1] == url:
                self._hover_target = None
            if self._hover_preview == url:
                self._hover_preview = None
                self.engine.stop_key(url)

    def _hover_fire(self):
        if not self._hover_target or self.stack.currentIndex() != 1:
            return
        name, url = self._hover_target
        if url in self.engine.progress():
            return
        self._hover_preview = url

        def job():
            try:
                path = mi.download(url, SOUNDS_DIR)
            except Exception:
                log.debug("Aperçu impossible pour %s", url, exc_info=True)
                return
            if self._hover_preview == url:      # toujours survolé une fois téléchargé
                self._play_path(path, name, 1.0, url, monitor_only=True)
        self.bg(job)

    def _result_clicked(self, name, url, pad):
        if getattr(self, "_hover_preview", None) == url:
            # on écoutait l'aperçu : un clic lance le vrai son (pour les amis aussi)
            self._hover_preview = None
            self.engine.stop_key(url, fade=False)
            return self.click_result(name, url, pad, self._shift_held())
        self.click_result(name, url, pad)

    def set_hover_preview(self, on):
        self.cfg["hover_preview"] = bool(on)
        self.save_later()
        if not on and getattr(self, "_hover_preview", None):
            self.engine.stop_key(self._hover_preview)
            self._hover_preview = None

    def click_result(self, name, url, pad, preview=None):
        if preview is None:
            preview = self._shift_held()
        if url in self.engine.progress():
            self.engine.stop_key(url)
            return
        if pad:
            pad.setBusy(True)

        def job():
            try:
                path = mi.download(url, SOUNDS_DIR)
                self._play_path(path, name, 1.0, url, monitor_only=preview)
            except Exception as ex:
                self.toast(_('Téléchargement impossible : {a0}', a0=(ex)), True)
            finally:
                if pad:
                    self.ui(lambda: pad.setBusy(False))
        self.bg(job)

    # ------------------------------------------------------------------ divers
    def open_folder(self, path):
        try:
            if os.name == "nt":
                os.startfile(path)
            else:
                webbrowser.open("file://" + path)
        except Exception:
            log.warning("Ouverture du dossier %s impossible", path, exc_info=True)

    def showEvent(self, e):
        super().showEvent(e)

    def closeEvent(self, e):
        if not self._really_quit and self.cfg.get("close_to_tray", True) and getattr(self, "tray", None):
            e.ignore()
            self.hide()
            save_config(self.cfg)
            if not self.cfg.get("tray_hint_shown"):
                self.cfg["tray_hint_shown"] = True
                self.save_later()
                self._notif = notify_mod.notify(_('{a0} reste actif', a0=(APP_NAME)),
                                                _("Ta voix, tes effets et tes raccourcis continuent de marcher. "
                                                  "Clique sur l'icône près de l'horloge pour rouvrir Boomsy."),
                                                "info", (), 6000, on_click=self.show_from_tray)
            return
        self.converter.shutdown()
        if getattr(self, "tray", None):
            self.tray.hide()
        try:
            save_config(self.cfg)
        except Exception:
            pass
        self.engine.stop_streams()
        if keyboard is not None:
            try:
                keyboard.unhook_all_hotkeys()
            except Exception:
                pass
        super().closeEvent(e)
        # Sans icône près de l'horloge, fermer la fenêtre doit quitter Boomsy : sinon le processus
        # resterait en vie, invisible et sans son (setQuitOnLastWindowClosed est désactivé).
        QApplication.instance().quit()


def dark_titlebar(win):
    if os.name != "nt":
        return
    try:
        import ctypes
        hwnd = int(win.winId())
        val = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), 4) == 0:
                break
        col = QColor(SURFACE)
        bgr = ctypes.c_int(col.red() | (col.green() << 8) | (col.blue() << 16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(bgr), 4)
    except Exception:
        pass


def main():
    applog.setup(VERSION)
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("QRNSystems.Boomsy")
        except Exception:
            pass
        # Texte lissé comme dans un navigateur : moteur DirectWrite au lieu de GDI (qui pixelise les petites tailles)
        if not os.environ.get("QT_QPA_PLATFORM"):
            os.environ["QT_QPA_PLATFORM"] = "windows:fontengine=directwrite"
    from PySide6.QtCore import qInstallMessageHandler
    qInstallMessageHandler(applog.qt_message_handler)
    app = QApplication(sys.argv)
    install_wheel_guard(app)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    # instance unique : si Boomsy tourne déjà, on lui transmet la demande (afficher / ouvrir un .boomsy)
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    srv_name = "QRNSystems-Boomsy-instance"
    open_files = [a for a in sys.argv[1:] if a.lower().endswith(boomsyfile.EXTS + backup_mod.EXTS) and os.path.isfile(a)]
    restarting = "--restart" in sys.argv
    deadline = __import__("time").time() + (6 if restarting else 0)
    while True:
        sock = QLocalSocket()
        sock.connectToServer(srv_name)
        if not sock.waitForConnected(400):
            break
        if restarting and __import__("time").time() < deadline:
            sock.abort()
            __import__("time").sleep(0.25)       # l'ancienne instance est en train de se fermer
            continue
        msg = ("open:" + os.path.abspath(open_files[0])) if open_files else "show"
        sock.write(msg.encode("utf-8"))
        sock.flush()
        sock.waitForBytesWritten(800)
        os._exit(0)
    QLocalServer.removeServer(srv_name)
    server = QLocalServer()
    server.listen(srv_name)
    minimized = "--minimized" in sys.argv
    apply_app_style(app)
    ic = resource("icon.png")
    if os.path.exists(ic):
        app.setWindowIcon(QIcon(ic))
    pyi_splash = None
    if "_PYI_SPLASH_IPC" in os.environ:  # image affichée par le .exe pendant la décompression
        try:
            import pyi_splash
        except Exception:
            pyi_splash = None
    sp = Splash(VERSION)
    if not minimized:
        sp.show()
    app.processEvents()
    if pyi_splash is not None:
        try:
            pyi_splash.close()
        except Exception:
            pass
    st = {"w": None, "t0": __import__("time").perf_counter()}

    def _other_instance():
        c = server.nextPendingConnection()
        msg = ""
        if c is not None:
            c.waitForReadyRead(500)
            msg = bytes(c.readAll()).decode("utf-8", "ignore")
            c.close()
        w_ = st["w"]
        if msg == "quit":
            # demandé par le setup / la désinstallation : on ferme proprement (réglages enregistrés)
            if w_ is not None:
                w_.quit_app()
            else:
                os._exit(0)
            return
        if w_ is not None:
            w_.show_from_tray()
            if msg.startswith("open:"):
                w_.import_board_file(msg[5:])
    server.newConnection.connect(_other_instance)
    shot = os.environ.get("BOOMSY_SELFTEST")

    def fail():
        tb = traceback.format_exc()
        log.critical("Erreur au démarrage :\n%s", tb)
        with open(os.path.join(DATA_DIR, "erreur.log"), "w", encoding="utf-8") as f:
            f.write(tb)
        sp.close()
        QMessageBox.critical(None, APP_NAME, _("Erreur au démarrage :\n\n") + tb[-1500:])
        os._exit(1)

    def s1():
        try:
            sp.set_step(_("Création de l'interface…"), 0.30)
            app.processEvents()
            st["w"] = MainWindow(deferred=True)
            sp.set_step(_("Détection des périphériques audio…"), 0.55)
            QTimer.singleShot(120, s2)
        except Exception:
            fail()

    def s2():
        try:
            st["w"].init_audio(onboarding=False)
            sp.set_step(_("Démarrage du moteur audio et des effets voix…"), 0.72)
            QTimer.singleShot(120, s3)
        except Exception:
            fail()

    def s3():
        w = st["w"]
        w.register_hotkeys()
        w.start_update_checks()
        threading.Thread(target=w._preload, daemon=True).start()
        sp.set_step(_("Connexion à la banque de sons…"), 0.88)
        w.load_results(reset=True)
        w.packs_panel.load()
        QTimer.singleShot(220, s4)

    def s4():
        sp.set_step(_("Prêt"), 1.0)
        el = __import__("time").perf_counter() - st["t0"]
        if minimized:
            sp.close()
            QTimer.singleShot(50, s5)
            return
        QTimer.singleShot(int(max(450, 2600 - el * 1000)), lambda: sp.fade_out(s5))

    def s5():
        w = st["w"]
        if minimized and w.tray is not None:
            w.notify_config_issue(in_tray=True)
            return
        w.fade_in()
        QTimer.singleShot(600, w.notify_config_issue)
        for f in open_files:
            QTimer.singleShot(700, lambda f=f: w.import_board_file(f))
        if getattr(w, "_needs_onboarding", False):
            QTimer.singleShot(500, w.onboarding)
        elif not w.cfg.get("tour_done"):
            QTimer.singleShot(700, w.start_tour)     # visite guidée dès l'arrivée sur l'interface
        if os.environ.get("BOOMSY_SELFTEST_UPDATE"):
            def _auto_update():
                d = w._upd_dialog
                if d is not None:
                    d.start()
                else:
                    QTimer.singleShot(500, _auto_update)
            QTimer.singleShot(1500, lambda: (w.check_updates(True), QTimer.singleShot(500, _auto_update)))
            return
        if shot:
            def _selftest():
                for i, n in enumerate(["board", "explore", "studio", "settings", "convert"]):
                    w.go(i)
                    app.processEvents()
                    w.grab().save(f"{shot}_{n}.png")
                d = AboutDialog(w); d.show(); app.processEvents(); d.grab().save(f"{shot}_about.png"); d.close()
                w.act_mic.setChecked(True); w.act_fx.setChecked(True)
                w.tray_menu.popup(w.mapToGlobal(w.rect().center())); app.processEvents()
                w.tray_menu.grab().save(f"{shot}_traymenu.png"); w.tray_menu.close()
                # la capture du son du PC doit être embarquée dans l'exe (librairie chargée dans un fil, comme en vrai)
                box = {}

                def _imp():
                    try:
                        import soundcard
                    except Exception as ex:
                        box["import"] = repr(ex)
                        return
                    box["imported"] = True
                    try:
                        box["speakers"] = len(soundcard.all_speakers())
                    except Exception as ex:        # machine sans carte son (CI) : sans gravité
                        box["speakers"] = repr(ex)
                try:
                    if sys.platform == "win32":
                        t_ = threading.Thread(target=_imp, daemon=True); t_.start(); t_.join(20)
                        if t_.is_alive() and not box.get("imported"):
                            box["import"] = "import bloqué plus de 20 s"
                        if "import" in box:
                            raise RuntimeError("capture du son du PC absente de l'exe : " + box["import"])
                    # le convertisseur (FFmpeg) doit être embarqué dans l'exe : une vraie conversion dans chaque format
                    import soundfile as sf
                    with tempfile.TemporaryDirectory() as td:
                        wav = os.path.join(td, "a.wav")
                        sf.write(wav, np.zeros((48000, 2), np.float32), 48000)
                        for fmt in convert_mod.FORMATS:
                            convert_mod.convert(wav, os.path.join(td, "b." + fmt), fmt)
                    d = RecordDialog(w, 1); d.show(); app.processEvents(); d.grab().save(f"{shot}_capture.png"); d.reject()
                except Exception:
                    with open(os.path.join(DATA_DIR, "erreur.log"), "w", encoding="utf-8") as f:
                        f.write(traceback.format_exc())
                    os._exit(1)
                with open(f"{shot}_ok.txt", "w") as f:
                    f.write(f"buses={[b.kind for b in w.engine.buses]} mic={w.engine.mic_stream is not None} pccapture={box}")
                os._exit(0)
            QTimer.singleShot(1500, _selftest)

    sp.set_step(_("Chargement de la configuration…"), 0.12)
    if shot:
        def _splash_shot():
            sp.grab().save(f"{shot}_splash.png")
        QTimer.singleShot(1200, _splash_shot)
    QTimer.singleShot(250, s1)
    code = app.exec()
    try:
        if st["w"] is not None:
            save_config(st["w"].cfg)
            st["w"].pad_input.close()
    except Exception:
        log.error("Sauvegarde de la config à la fermeture impossible", exc_info=True)
    log.info("—— fermeture (code %s)", code)
    os._exit(code)  # évite les plantages de fin de programme dans les librairies audio natives


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        log.critical("Plantage", exc_info=True)
        with open(os.path.join(DATA_DIR, "erreur.log"), "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        raise
