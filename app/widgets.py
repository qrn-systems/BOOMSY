# -*- coding: utf-8 -*-
"""Widgets sur mesure (peints à la main) pour une interface premium."""
import math

import numpy as np

from PySide6.QtCore import (Qt, QRectF, QPointF, QSize, Signal, QPropertyAnimation, QEasingCurve,
                            Property, QTimer, QByteArray, QRect, QMimeData, QPoint, QObject, QEvent,
                            QVariantAnimation, QParallelAnimationGroup)
from PySide6.QtGui import (QPainter, QColor, QLinearGradient, QConicalGradient, QPen, QBrush, QFont,
                           QPainterPath, QIcon, QPixmap, QFontMetrics, QRadialGradient, QDrag, QRegion)
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import (QWidget, QAbstractButton, QSizePolicy, QLabel, QGraphicsOpacityEffect,
                               QHBoxLayout, QPushButton, QGraphicsDropShadowEffect, QComboBox, QAbstractSpinBox,
                               QAbstractSlider, QAbstractScrollArea, QScrollBar)
from PySide6.QtSvg import QSvgRenderer

import uisounds


def ui_click(*_a):
    uisounds.play("clic")


# ------------------------------------------------------------------ palette
BG = "#0c0d11"
SURFACE = "#111318"
SURFACE2 = "#181b21"
SURFACE3 = "#22252d"
BORDER = "#23262e"
TEXT = "#f2f4f8"
MUTED = "#8a909c"
DIM = "#555b66"
try:
    import theme as _theme
    _T = _theme.current()
except Exception:
    _T = {"accent": "#0a84ff", "accent2": "#38d5ff"}
ACCENT = _T["accent"]


def _fg_on(hex_color):
    """Texte lisible sur une couleur : foncé sur une couleur claire (vert Boomsy), blanc sinon."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#0f1208" if lum > 0.36 else "#ffffff"


ACCENT_FG = _fg_on(ACCENT)       # texte et icônes posés sur l'accent (boutons principaux…)
# style sobre : une seule couleur d'accent, sans dégradé
ACCENT2 = ACCENT
OK = "#2fe0a0"
DANGER = "#ff3b5c"
WARN = "#ffb020"

PAD_GRADIENTS = [
    ("#0a84ff", "#38d5ff"), ("#6d28d9", "#0a84ff"), ("#0f766e", "#2fe0a0"), ("#be123c", "#ff6b3d"),
    ("#1d4ed8", "#7c3aed"), ("#0369a1", "#06b6d4"), ("#b45309", "#facc15"), ("#9d174d", "#a855f7"),
    ("#15803d", "#84cc16"), ("#334155", "#64748b"),
]


UI_FAMILIES = ["Manrope", "Segoe UI Variable Display", "Segoe UI", "Inter", "Noto Sans", "Arial"]
MONO_FAMILIES = ["Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Courier New"]
_fonts_loaded = False


def load_fonts():
    """Enregistre la police Manrope livrée avec l'app (dossier fonts/)."""
    global _fonts_loaded
    if _fonts_loaded:
        return
    _fonts_loaded = True
    import os
    import sys
    from PySide6.QtGui import QFontDatabase
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    d = os.path.join(base, "fonts")
    try:
        for n in sorted(os.listdir(d)):
            if n.lower().endswith(".ttf"):
                QFontDatabase.addApplicationFont(os.path.join(d, n))
    except OSError:
        pass


def font(size=10, weight=QFont.Normal, family=None):
    f = QFont()
    f.setFamilies([family] if family else UI_FAMILIES)
    f.setPointSizeF(size)
    f.setWeight(weight)
    f.setHintingPreference(QFont.PreferNoHinting)
    f.setStyleStrategy(QFont.PreferAntialias)
    return f


_KEEP_CASE = {"Boomsy", "QRN", "OBS", "DISCORD", "VB-CABLE", "VB-AUDIO", "TTS", "PC", "USB", "VST", "MP3", "WAV", "URL", "QR", "ID"}


def sentence(text):
    """« MISE À JOUR DISPONIBLE » -> « Mise à jour disponible » (garde Boomsy, OBS, Discord…)."""
    if not text or text != text.upper():
        return text
    out = []
    for i, word in enumerate(text.split(" ")):
        bare = word.strip(".,:;!?()«»\"'")
        if bare.upper() in _KEEP_CASE:
            out.append(word if bare != "DISCORD" else word.replace("DISCORD", "Discord"))
        elif any(ch.isdigit() for ch in bare) or not bare:
            out.append(word)
        else:
            low = word.lower()
            out.append(low[:1].upper() + low[1:] if i == 0 else low)
    return " ".join(out)


def mono_font(size=9, weight=QFont.DemiBold):
    f = QFont()
    f.setFamilies(MONO_FAMILIES)
    f.setPointSizeF(size)
    f.setWeight(weight)
    return f


def emoji_font(size=18):
    f = QFont()
    f.setFamilies(["Segoe UI Emoji", "Noto Color Emoji", "Apple Color Emoji", "Segoe UI Symbol"])
    f.setPointSizeF(size)
    return f


PAD_MIME = "application/x-boomsy-pad"


def _tr_add_board():
    from i18n import _
    return _("Ajouter au board")


def _tr_pad_tip():
    from i18n import _
    return _("Clic : jouer • Maj+clic : écouter seul • Clic droit : options")


def _tr_in_board():
    from i18n import _
    return _("Dans ton board")


def fmt_secs(t):
    t = max(0, int(round(t)))
    return f"{t // 60}:{t % 60:02d}"


# ------------------------------------------------------------------ icônes (SVG maison, trait 2px)
ICONS = {
    "gamepad": '<path d="M7 7h10a5 5 0 0 1 4.6 6.9l-1.2 3A2.5 2.5 0 0 1 16 17.5l-1.5-2h-5L8 17.5a2.5 2.5 0 0 1-4.4-.6l-1.2-3A5 5 0 0 1 7 7z"/><path d="M8 10v3M6.5 11.5h3"/><circle cx="15.5" cy="10.5" r=".7" fill="currentColor"/><circle cx="17.5" cy="12.5" r=".7" fill="currentColor"/>',
    "undo": '<path d="M9 14L4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
    "redo": '<path d="M15 14l5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2.5"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/>',
    "grid": '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
    "micoff": '<path d="M9 9V6a3 3 0 0 1 5.6-1.5M15 10v1a3 3 0 0 1-4.5 2.6M5 11a7 7 0 0 0 11.5 5.4M19 11a7 7 0 0 1-.6 2.8M12 18v3M3 3l18 18"/>',
    "settings": '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    "play": '<path d="M7 4.5v15l12-7.5z" fill="currentColor"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2.5" fill="currentColor"/>',
    "star": '<path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.8z"/>',
    "starf": '<path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.8z" fill="currentColor"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "headphones": '<path d="M4 15v-3a8 8 0 0 1 16 0v3"/><rect x="3" y="14" width="5" height="7" rx="2"/><rect x="16" y="14" width="5" height="7" rx="2"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.5a6.5 6.5 0 0 1 3.5 5.5"/>',
    "wave": '<path d="M3 12h2M7 8v8M11 5v14M15 9v6M19 7v10M21 12h0"/>',
    "fire": '<path d="M12 3c1 4 5 5.5 5 10a5 5 0 0 1-10 0c0-2.5 1.5-3.5 2-5 .8 1.4 1.5 2 2.5 2C11 8 11 5.5 12 3z"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "save": '<path d="M5 3h11l3 3v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M8 3v5h7V3M7 21v-7h10v7"/>',
    "sparkles": '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
    "volume": '<path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/>',
    "power": '<path d="M12 3v8"/><path d="M6.3 6.3a8 8 0 1 0 11.4 0"/>',
    "ear": '<path d="M7 9a5 5 0 0 1 10 0c0 3-3 4-3 7a3 3 0 0 1-6 0"/><path d="M10 10a2 2 0 0 1 4 0"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    "min": '<path d="M5 12h14"/>',
    "max": '<rect x="5" y="5" width="14" height="14" rx="1.5"/>',
    "restore": '<rect x="5" y="8" width="11" height="11" rx="1.5"/><path d="M8 8V5h11v11h-3"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "loop": '<path d="M17 2l3 3-3 3"/><path d="M4 11V9a4 4 0 0 1 4-4h12"/><path d="M7 22l-3-3 3-3"/><path d="M20 13v2a4 4 0 0 1-4 4H4"/>',
    "layers": '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
    "solo": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3" fill="currentColor"/>',
    "dice": '<rect x="4" y="4" width="16" height="16" rx="3.5"/><circle cx="9" cy="9" r="1.3" fill="currentColor"/><circle cx="15" cy="9" r="1.3" fill="currentColor"/><circle cx="9" cy="15" r="1.3" fill="currentColor"/><circle cx="15" cy="15" r="1.3" fill="currentColor"/>',
    "pin": '<path d="M9 3h6l-1 6 3 3H7l3-3z"/><path d="M12 12v9"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c1.4 0 2-1 1.6-2.2-.4-1.2.4-2.3 1.7-2.3H18a3 3 0 0 0 3-3c0-5.5-4-10.5-9-10.5z"/><circle cx="7.5" cy="11" r="1.2" fill="currentColor"/><circle cx="10.5" cy="7" r="1.2" fill="currentColor"/><circle cx="15" cy="7.5" r="1.2" fill="currentColor"/>',
    "chevup": '<path d="M6 15l6-6 6 6"/>',
    "chevdown": '<path d="M6 9l6 6 6-6"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',
    "more": '<circle cx="5" cy="12" r="1.3" fill="currentColor"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/><circle cx="19" cy="12" r="1.3" fill="currentColor"/>',
    "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    "alert": '<path d="M12 3.5l9.5 16.5h-19z"/><path d="M12 10v4.5M12 17.5h.01"/>',
    "download": '<path d="M12 4v11M7 10.5l5 5 5-5M5 20h14"/>',
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    "monitor": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/>',
    "sliders": '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    "shield": '<path d="M12 3l7.5 3v5.5c0 4.5-3.2 8-7.5 9.5-4.3-1.5-7.5-5-7.5-9.5V6z"/>',
    "brush": '<path d="M14.5 4.5l5 5L11 18l-5-5z"/><path d="M6 13l-2.5 6.5L10 17"/>',
    "windows": '<rect x="3.5" y="3.5" width="7.5" height="7.5" rx="1"/><rect x="13" y="3.5" width="7.5" height="7.5" rx="1"/><rect x="3.5" y="13" width="7.5" height="7.5" rx="1"/><rect x="13" y="13" width="7.5" height="7.5" rx="1"/>',
    "wifi": '<path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0M8.5 16a5 5 0 0 1 7 0M12 19.5h.01"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.6-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.6 4.5L20 16M20 20v-4h-4"/>',
}


# Logos pleins (pas en trait). Symbole Fluxer : kit de presse officiel (fluxer.com/press), qui autorise
# son usage pour renvoyer vers Fluxer et la recoloration de la version une couleur.
FLUXER_BLUE = "#4641D9"
FILL_ICONS = {
    "fluxer": ("0 0 512 512", '<path d="M256 0C397.385 0 512 114.615 512 256C512 397.385 397.385 512 256 512C114.615 512 0 397.385 0 256C0 114.615 114.615 0 256 0ZM187.53 266.057C171.987 266.057 157.206 269.562 143.187 276.571C129.321 283.581 118.044 294.781 109.359 310.171C103.743 320.3 100.041 332.574 98.2529 346.993C96.5986 360.334 107.829 371.2 121.271 371.2C135.049 371.2 145.336 359.626 148.673 346.259C150.564 338.68 153.612 332.67 157.815 328.229C165.891 319.695 176.101 315.429 188.444 315.429C196.673 315.429 204.216 317.486 211.073 321.6C217.93 325.562 226.844 332.343 237.815 341.943C254.577 356.724 269.359 367.467 282.159 374.171C294.959 380.724 309.13 384 324.673 384C340.216 384 354.997 380.495 369.016 373.486C383.035 366.476 394.387 355.276 403.073 339.886C408.811 329.718 412.521 317.389 414.202 302.899C415.745 289.597 404.498 278.857 391.106 278.857C377.243 278.858 366.904 290.561 363.218 303.927C361.421 310.442 358.706 315.952 355.073 320.457C347.454 329.905 337.016 334.629 323.759 334.629C315.53 334.629 308.063 332.647 301.359 328.686C294.806 324.571 285.816 317.714 274.387 308.114C257.473 293.943 242.615 283.429 229.815 276.571C217.168 269.562 203.073 266.057 187.53 266.057ZM187.53 128C171.987 128 157.206 131.505 143.187 138.514C129.321 145.524 118.044 156.724 109.359 172.114C103.743 182.243 100.041 194.517 98.2529 208.935C96.5985 222.276 107.829 233.142 121.271 233.143C135.049 233.143 145.336 221.569 148.673 208.202C150.564 200.623 153.612 194.613 157.815 190.171C165.891 181.638 176.101 177.371 188.444 177.371C196.673 177.371 204.216 179.429 211.073 183.543C217.93 187.505 226.844 194.286 237.815 203.886C254.577 218.667 269.359 229.41 282.159 236.114C294.959 242.667 309.13 245.943 324.673 245.943C340.216 245.943 354.997 242.438 369.016 235.429C383.035 228.419 394.387 217.219 403.073 201.829C408.811 191.661 412.521 179.332 414.202 164.842C415.745 151.539 404.498 140.8 391.106 140.8C377.243 140.8 366.904 152.504 363.218 165.87C361.421 172.385 358.706 177.895 355.073 182.4C347.454 191.848 337.016 196.571 323.759 196.571C315.53 196.571 308.063 194.59 301.359 190.629C294.806 186.514 285.816 179.657 274.387 170.057C257.473 155.886 242.615 145.371 229.815 138.514C217.168 131.505 203.073 128 187.53 128Z"/>'),
}


def icon_pixmap(name, color=TEXT, size=20, dpr=2.0):
    if name in FILL_ICONS:
        vb, body = FILL_ICONS[name]
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" fill="{color}">{body}</svg>'
    else:
        body = ICONS[name].replace("currentColor", color)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
               f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
    r = QSvgRenderer(QByteArray(svg.encode()))
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def icon(name, color=TEXT, size=20):
    return QIcon(icon_pixmap(name, color, size))


def shadow(widget, blur=30, y=8, color="#000000", alpha=140):
    eff = QGraphicsDropShadowEffect(widget)
    c = QColor(color); c.setAlpha(alpha)
    eff.setColor(c); eff.setBlurRadius(blur); eff.setOffset(0, y)
    widget.setGraphicsEffect(eff)
    return eff


# ------------------------------------------------------------------ animations
# Durées communes : toutes les transitions de l'interface partagent le même rythme.
ANIM_FAST = 140      # survols, sélections
ANIM_MED = 200       # changement de page, ouverture d'un panneau
ANIM_SLOW = 260      # notifications, fenêtres


def mix(a, b, t):
    """Couleur entre a (t=0) et b (t=1)."""
    a, b = QColor(a), QColor(b)
    t = max(0.0, min(1.0, float(t)))
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t), round(a.alpha() + (b.alpha() - a.alpha()) * t))


def accent_border(alpha=0.45):
    """Bordure teintée de la couleur d'accent du thème (au lieu d'un bleu codé en dur)."""
    return mix(BORDER, ACCENT, alpha).name()


def value_anim(parent, on_value, duration=ANIM_FAST, curve=QEasingCurve.OutCubic):
    a = QVariantAnimation(parent)
    a.setDuration(duration)
    a.setEasingCurve(curve)
    a.valueChanged.connect(on_value)
    return a


def run_anim(anim, start, end):
    anim.stop()
    anim.setStartValue(float(start))
    anim.setEndValue(float(end))
    anim.start()


class HoverAnim:
    """Survol animé : self._hv glisse de 0 à 1 (au lieu de passer d'un coup d'une couleur à l'autre).
    self._hover reste le booléen d'état ; le dessin utilise self._hv avec mix()."""

    def _init_hover(self, duration=ANIM_FAST):
        self._hover = False
        self._hv = 0.0
        self._hv_anim = value_anim(self, self._set_hv, duration)
        if isinstance(self, QAbstractButton):
            self.clicked.connect(ui_click)

    def _set_hv(self, v):
        self._hv = float(v)
        self.update()

    def _hover_to(self, on):
        self._hover = bool(on)
        if not self.isVisible():
            self._hv_anim.stop(); self._hv = 1.0 if on else 0.0; self.update()
            return
        run_anim(self._hv_anim, self._hv, 1.0 if on else 0.0)

    def enterEvent(self, e):
        self._hover_to(True)

    def leaveEvent(self, e):
        self._hover_to(False)


class _Transition(QWidget):
    """Fondu enchaîné entre deux captures : l'ancienne page s'efface pendant que la nouvelle monte en place."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.old = self.new = None
        self.t = 1.0
        self.anim = value_anim(self, self._step, ANIM_MED)
        self.anim.finished.connect(self.hide)
        self.hide()

    def _step(self, v):
        self.t = float(v)
        self.update()

    def play(self, old, new, rise=10, rect=None):
        self.old, self.new, self.rise = old, new, rise
        self.setGeometry(rect if rect is not None else self.parent().rect())
        self.t = 0.0
        self.show(); self.raise_()
        run_anim(self.anim, 0.0, 1.0)

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(BG))
        t = self.t
        if self.old is not None:
            p.setOpacity(max(0.0, 1.0 - t * 1.6))
            p.drawPixmap(0, 0, self.old)
        if self.new is not None:
            p.setOpacity(t)
            p.drawPixmap(0, round(self.rise * (1.0 - t)), self.new)


def snapshot(w, rect=None):
    """Capture opaque (fond de l'app) d'un widget ou d'une zone, nette sur les écrans haute densité."""
    rect = rect if rect is not None else w.rect()
    dpr = w.devicePixelRatioF()
    pm = QPixmap(rect.size() * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(QColor(BG))
    # sans DrawWindowBackground : sinon Qt peint le gris clair de la palette Fusion derrière les pages
    w.render(pm, QPoint(), QRegion(rect), QWidget.RenderFlag.DrawChildren)
    return pm


def crossfade(container, change, rise=10, top=0):
    """Applique `change()` à l'intérieur de `container` avec un fondu enchaîné : l'ancienne image s'efface
    pendant que la nouvelle monte en place. Le changement lui-même est immédiat (rien n'est retardé).
    top : le fondu ne couvre que la zone sous cette hauteur (l'en-tête garde ses propres animations)."""
    if not container.isVisible() or container.width() < 2 or container.height() < 2:
        change()
        return
    tr = getattr(container, "_boomsy_tr", None)
    if tr is None:
        tr = container._boomsy_tr = _Transition(container)
    tr.hide()                       # ne pas se capturer soi-même si une transition est en cours
    rect = QRect(0, top, container.width(), container.height() - top)
    old = snapshot(container, rect)
    change()
    lay = container.layout()
    if lay is not None:
        lay.activate()
    QApplication.sendPostedEvents(None, QEvent.LayoutRequest)   # mises en page en attente, avant la capture
    tr.play(old, snapshot(container, rect), rise, rect)


def animated_switch(stack, i, rise=10):
    """Change la page d'un QStackedWidget avec un fondu enchaîné."""
    if i == stack.currentIndex() or not (0 <= i < stack.count()):
        stack.setCurrentIndex(i)
        return

    def change():
        stack.setCurrentIndex(i)
        w = stack.currentWidget()
        w.setGeometry(stack.rect())
        if w.layout() is not None:
            w.layout().activate()
    crossfade(stack, change, rise)


def fade_window_in(w, duration=ANIM_MED):
    """Apparition en fondu d'une fenêtre (boîtes de dialogue, panneaux flottants)."""
    if QApplication.platformName() in ("offscreen", "minimal"):
        return
    a = getattr(w, "_boomsy_fade", None)
    if a is None:
        a = w._boomsy_fade = QPropertyAnimation(w, b"windowOpacity", w)
        a.setEasingCurve(QEasingCurve.OutCubic)
    a.setDuration(duration)
    a.stop()
    w.setWindowOpacity(0.0)
    a.setStartValue(0.0); a.setEndValue(1.0)
    a.start()


def reveal(w, show, duration=ANIM_MED, done=None):
    """Déplie (show=True) ou replie un bloc en animant sa hauteur, au lieu de le faire apparaître d'un coup."""
    a = getattr(w, "_boomsy_reveal", None)
    if a is None:
        a = w._boomsy_reveal = QPropertyAnimation(w, b"maximumHeight", w)
        a.setEasingCurve(QEasingCurve.OutCubic)

        def _end():
            if w._boomsy_reveal_target:
                w.setMaximumHeight(16777215)
            else:
                w.hide(); w.setMaximumHeight(16777215)
            cb = getattr(w, "_boomsy_reveal_done", None)
            if cb:
                cb()
        a.finished.connect(_end)
    a.stop()
    w._boomsy_reveal_target = show
    w._boomsy_reveal_done = done
    win = w.window()
    if not (win is not None and win.isVisible()):
        w.setVisible(show); w.setMaximumHeight(16777215)
        if done:
            done()
        return
    if show:
        start = 0 if w.isHidden() else w.height()
        w.setMaximumHeight(start); w.show()
        end = max(1, w.sizeHint().height())
    else:
        if w.isHidden():
            if done:
                done()
            return
        start, end = w.height(), 0
    a.setDuration(duration)
    a.setStartValue(start); a.setEndValue(end)
    a.start()


# ------------------------------------------------------------------ bouton générique
class Button(QPushButton):
    def __init__(self, text="", icon_name=None, kind="ghost", parent=None, size=10):
        super().__init__(text, parent)
        self.kind = kind
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(font(size, QFont.DemiBold))
        if icon_name:
            col = ACCENT_FG if kind == "primary" else ("#ff5470" if kind == "danger" else TEXT)
            self.setIcon(icon(icon_name, col, 18))
            self.setIconSize(QSize(18, 18))
        self.setProperty("kind", kind)
        self.setMinimumHeight(36)
        self.clicked.connect(ui_click)


# ------------------------------------------------------------------ interrupteur animé
class Toggle(QAbstractButton):
    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(44, 24)
        self._pos = 1.0 if checked else 0.0
        # Propriété « knob » et pas « pos » : sinon l'animation peut viser QWidget.pos et déplacer
        # l'interrupteur en haut à gauche de son conteneur.
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._animate)
        self.clicked.connect(lambda on: uisounds.play("inter-on" if on else "inter-off"))

    def _animate(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def setCheckedSilent(self, on):
        self.blockSignals(True)
        self.setChecked(on)
        self.blockSignals(False)
        self._pos = 1.0 if on else 0.0
        self.update()

    def getPos(self):
        return self._pos

    def setPos(self, v):
        self._pos = v
        self.update()

    knob = Property(float, getPos, setPos)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        off, on1, on2 = QColor(SURFACE3), QColor(ACCENT), QColor(ACCENT2)
        if self._pos > 0:
            g = QLinearGradient(r.topLeft(), r.topRight())
            a = int(255 * self._pos)
            c1, c2 = QColor(on1), QColor(on2); c1.setAlpha(a); c2.setAlpha(a)
            g.setColorAt(0, c1); g.setColorAt(1, c2)
            p.setPen(Qt.NoPen); p.setBrush(off); p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
            p.setBrush(g); p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        else:
            p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(off)
            p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        x = r.left() + 3 + (r.width() - d - 6) * self._pos
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))


# ------------------------------------------------------------------ potard
class WheelGuard(QObject):
    """Filtre global : la molette ne change plus une liste déroulante, un compteur ou un curseur
    survolé pendant qu'on fait défiler une page ; elle fait défiler la page."""

    def eventFilter(self, obj, ev):
        if ev.type() != QEvent.Wheel or not isinstance(obj, QWidget):
            return False
        target = obj
        while target is not None and not isinstance(target, (QComboBox, QAbstractSpinBox, QAbstractSlider)):
            if isinstance(target, QAbstractScrollArea) or target.isWindow():
                return False                      # liste ouverte d'un menu déroulant, autre fenêtre…
            target = target.parentWidget()        # le champ texte d'un compteur, par exemple
        if target is None or isinstance(target, QScrollBar):
            return False
        if isinstance(target, QAbstractSlider) and target.hasFocus():
            return False
        area = target.parentWidget()
        while area is not None and not isinstance(area, QAbstractScrollArea):
            area = area.parentWidget()
        if isinstance(target, QAbstractSlider) and area is None:
            return False                          # curseurs de volume hors page défilante : molette permise
        if area is not None:
            QApplication.sendEvent(area.verticalScrollBar(), ev)
        return True


def install_wheel_guard(app):
    app._wheel_guard = WheelGuard(app)
    app.installEventFilter(app._wheel_guard)
    return app._wheel_guard


def reset_menu(widget, pos, default_text, do_reset):
    """Menu du clic droit sur un réglage : « Remettre par défaut (valeur) »."""
    from PySide6.QtWidgets import QMenu
    from i18n import _
    m = QMenu(widget)
    m.addAction(icon("refresh", TEXT, 16), _("Remettre par défaut ({v})", v=default_text), do_reset)
    m.exec(pos)


def install_reset(widget, default, setter=None, text=None):
    """Clic droit sur un QSlider, un Segmented… pour revenir à la valeur par défaut."""
    widget.setContextMenuPolicy(Qt.CustomContextMenu)
    setter = setter or widget.setValue
    widget.customContextMenuRequested.connect(
        lambda pt: reset_menu(widget, widget.mapToGlobal(pt), text if text is not None else str(default),
                              lambda: setter(default)))
    return widget


class Knob(QWidget):
    valueChanged = Signal(float)

    def __init__(self, label, vmin, vmax, value, fmt="{:.0f}", default=None, step=None, log=False, parent=None):
        super().__init__(parent)
        self.label, self.vmin, self.vmax, self.fmt = label, vmin, vmax, fmt
        self.default = value if default is None else default
        self.step, self.log = step, log
        self._value = value
        self._drag = None
        self._hover = False
        self.enabledLook = True
        self.setFixedSize(84, 104)
        self.setCursor(Qt.SizeVerCursor)
        self.setToolTip("Glisser ↑↓ ou molette • double-clic = valeur par défaut")

    def _to_norm(self, v):
        if self.log:
            return (math.log(v) - math.log(self.vmin)) / (math.log(self.vmax) - math.log(self.vmin))
        return (v - self.vmin) / (self.vmax - self.vmin)

    def _from_norm(self, n):
        n = min(1.0, max(0.0, n))
        if self.log:
            v = math.exp(math.log(self.vmin) + n * (math.log(self.vmax) - math.log(self.vmin)))
        else:
            v = self.vmin + n * (self.vmax - self.vmin)
        if self.step:
            v = round(v / self.step) * self.step
        return min(self.vmax, max(self.vmin, v))

    def value(self):
        return self._value

    def setValue(self, v, emit=True):
        v = min(self.vmax, max(self.vmin, v))
        if abs(v - self._value) < 1e-9:
            return
        self._value = v
        self.update()
        if emit:
            self.valueChanged.emit(v)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = (e.position().y(), self._to_norm(self._value))

    def mouseMoveEvent(self, e):
        if self._drag:
            y0, n0 = self._drag
            sens = 0.0015 if e.modifiers() & Qt.ShiftModifier else 0.006
            self.setValue(self._from_norm(n0 + (y0 - e.position().y()) * sens))

    def mouseReleaseEvent(self, e):
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        self.setValue(self.default)

    def contextMenuEvent(self, e):
        txt = self.fmt(self.default) if callable(self.fmt) else self.fmt.format(self.default)
        reset_menu(self, e.globalPos(), txt, lambda: self.setValue(self.default))

    def wheelEvent(self, e):
        # La molette fait défiler la page : tourner un bouton en passant dessus activait l'effet.
        e.ignore()

    def enterEvent(self, e):
        self._hover = True; self.update()

    def leaveEvent(self, e):
        self._hover = False; self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        size = 56
        rect = QRectF((w - size) / 2, 6, size, size)
        start, span = 225, -270
        n = self._to_norm(self._value)
        # piste
        pen = QPen(QColor(SURFACE3), 5, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, start * 16, span * 16)
        # valeur (depuis 0 si la plage est bipolaire)
        bip = self.vmin < 0 < self.vmax and not self.log
        n0 = self._to_norm(0) if bip else 0.0
        a0 = start + span * n0
        a1 = start + span * n
        g = QConicalGradient(rect.center(), -90)
        c1, c2 = QColor(ACCENT), QColor(ACCENT2)
        if not self.enabledLook:
            c1, c2 = QColor(DIM), QColor(DIM)
        g.setColorAt(0.0, c2); g.setColorAt(0.5, c1); g.setColorAt(1.0, c2)
        pen = QPen(QBrush(g), 5, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        if abs(a1 - a0) > 0.5:
            p.drawArc(rect, int(a0 * 16), int((a1 - a0) * 16))
        # corps
        inner = rect.adjusted(10, 10, -10, -10)
        rg = QRadialGradient(inner.center() - QPointF(0, 6), inner.width())
        rg.setColorAt(0, QColor("#2e2e3c" if self._hover else "#272733"))
        rg.setColorAt(1, QColor("#16161e"))
        p.setPen(QPen(QColor("#33334a"), 1))
        p.setBrush(rg)
        p.drawEllipse(inner)
        # index
        ang = math.radians(start + span * n)
        c = inner.center()
        r1, r2 = inner.width() / 2 - 12, inner.width() / 2 - 4
        p.setPen(QPen(QColor("#ffffff" if self.enabledLook else MUTED), 2.4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(c.x() + r1 * math.cos(ang), c.y() - r1 * math.sin(ang)),
                   QPointF(c.x() + r2 * math.cos(ang), c.y() - r2 * math.sin(ang)))
        # textes
        p.setPen(QColor(TEXT if self.enabledLook else MUTED))
        p.setFont(font(9.5, QFont.DemiBold))
        txt = self.fmt(self._value) if callable(self.fmt) else self.fmt.format(self._value)
        p.drawText(QRectF(0, 64, w, 18), Qt.AlignCenter, txt)
        p.setPen(QColor(MUTED))
        p.setFont(font(8.5))
        p.drawText(QRectF(0, 82, w, 18), Qt.AlignCenter, self.label)


class ParamSlider(Knob):
    """Réglage en ligne : nom, glissière, valeur (même interface que Knob)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setFixedSize(QSize(330, 30))
        self.setMinimumWidth(240)
        self.setMaximumWidth(16777215)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("")
        self.label_w = 96

    def text(self):
        return self.fmt(self._value) if callable(self.fmt) else self.fmt.format(self._value)

    def _track(self):
        return QRectF(self.label_w, self.height() / 2 - 2, max(40, self.width() - self.label_w - 96), 4)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = True
            self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag:
            t = self._track()
            self.setValue(self._from_norm((e.position().x() - t.left()) / t.width()))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.enabledLook
        p.setFont(font(9.5))
        p.setPen(QColor(MUTED))
        p.drawText(QRectF(0, 0, self.label_w - 4, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.label)
        t = self._track()
        p.setPen(Qt.NoPen); p.setBrush(QColor(SURFACE3))
        p.drawRoundedRect(t, 2, 2)
        n = self._to_norm(self._value)
        bip = self.vmin < 0 < self.vmax and not self.log
        n0 = self._to_norm(0) if bip else 0.0
        x0, x1 = t.left() + t.width() * min(n0, n), t.left() + t.width() * max(n0, n)
        p.setBrush(QColor(ACCENT if on else DIM))
        p.drawRoundedRect(QRectF(x0, t.top(), max(0.0, x1 - x0), t.height()), 2, 2)
        cx = t.left() + t.width() * n
        p.setBrush(QColor("#ffffff" if on else MUTED))
        p.drawEllipse(QPointF(cx, t.center().y()), 7 if self._hover else 6.5, 7 if self._hover else 6.5)
        p.setPen(QColor(TEXT if on else MUTED))
        p.setFont(font(9.5, QFont.DemiBold))
        p.drawText(QRectF(t.right() + 14, 0, 82, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class PresetTile(HoverAnim, QAbstractButton):
    """Tuile de preset (mode simple du studio)."""

    def __init__(self, name, desc="", parent=None):
        super().__init__(parent)
        self.setText(name)
        self.desc = desc
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(66)
        self._init_hover()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        on = self.isChecked()
        hv = 1.0 if on else self._hv
        p.setPen(QPen(QColor(ACCENT) if on else mix(BORDER, "#30343e", hv), 1))
        p.setBrush(mix(SURFACE, "#161920", hv))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(QColor(TEXT)); p.setFont(font(10.5, QFont.DemiBold))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(16, 12, r.width() - 28, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(self.text(), Qt.ElideRight, int(r.width() - 28)))
        p.setPen(QColor(MUTED)); p.setFont(font(9))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(16, 34, r.width() - 28, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(self.desc, Qt.ElideRight, int(r.width() - 28)))


# ------------------------------------------------------------------ vumètre
class Meter(QWidget):
    def __init__(self, vertical=False, parent=None):
        super().__init__(parent)
        self.vertical = vertical
        self._v = 0.0
        self._peak = 0.0
        self._peak_t = 0
        if vertical:
            self.setFixedWidth(8)
        else:
            self.setFixedHeight(6)

    def setLevel(self, lin):
        db = 20 * math.log10(max(lin, 1e-5))
        v = min(1.0, max(0.0, (db + 60) / 60))
        self._v = max(v, self._v * 0.75)
        if v >= self._peak:
            self._peak, self._peak_t = v, 25
        else:
            self._peak_t -= 1
            if self._peak_t <= 0:
                self._peak = max(0.0, self._peak - 0.02)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        rad = (r.width() if self.vertical else r.height()) / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(SURFACE3))
        p.drawRoundedRect(r, rad, rad)
        if self.vertical:
            g = QLinearGradient(r.bottomLeft(), r.topLeft())
        else:
            g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, QColor(OK)); g.setColorAt(0.72, QColor(OK)); g.setColorAt(0.9, QColor(WARN)); g.setColorAt(1, QColor(DANGER))
        p.setBrush(g)
        if self.vertical:
            h = r.height() * self._v
            p.setClipRect(QRectF(r.left(), r.bottom() - h, r.width(), h))
        else:
            p.setClipRect(QRectF(r.left(), r.top(), r.width() * self._v, r.height()))
        p.drawRoundedRect(r, rad, rad)
        p.setClipping(False)
        if self._peak > 0.02:
            p.setBrush(QColor("#ffffff"))
            if self.vertical:
                y = r.bottom() - r.height() * self._peak
                p.drawRect(QRectF(r.left(), y, r.width(), 2))
            else:
                x = r.left() + r.width() * self._peak
                p.drawRect(QRectF(x - 1, r.top(), 2, r.height()))


# ------------------------------------------------------------------ pad de son
class Scope(QWidget):
    """Ta voix en direct, en barres comme les pads : avant effets (gris) et après effets (couleur).
    Les barres défilent de droite à gauche."""
    STEP = 5

    def __init__(self, parent=None):
        super().__init__(parent)
        import collections
        self.hist_a = collections.deque([0.0] * 400, maxlen=400)
        self.hist_b = collections.deque([0.0] * 400, maxlen=400)
        self.setMinimumHeight(70)

    @staticmethod
    def _lvl(data):
        if data is None or len(data) < 2:
            return 0.0
        return min(1.0, float(np.abs(data).max()) * 2.2)

    def set_data(self, before, after):
        self.hist_a.append(self._lvl(before))
        self.hist_b.append(self._lvl(after))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor("#1d2027"), 1)); p.setBrush(QColor("#0d0f13"))
        p.drawRoundedRect(r, 8, 8)
        mid = r.center().y()
        hmax = r.height() / 2 - 8
        n = int((r.width() - 20) // self.STEP)
        A, B = list(self.hist_a)[-n:], list(self.hist_b)[-n:]
        p.setPen(Qt.NoPen)
        x0 = r.right() - 10 - len(A) * self.STEP
        ghost, acc = QColor(255, 255, 255, 38), QColor(ACCENT)
        for i, (va, vb) in enumerate(zip(A, B)):
            x = x0 + i * self.STEP
            ha = max(1.5, va * hmax)
            p.setBrush(ghost); p.drawRoundedRect(QRectF(x - 0.5, mid - ha, 3, 2 * ha), 1.5, 1.5)
            hb = max(1.5, vb * hmax)
            p.setBrush(acc if vb > 0.01 else QColor(255, 255, 255, 30))
            p.drawRoundedRect(QRectF(x, mid - hb, 2, 2 * hb), 1, 1)


class Pad(QWidget):
    clicked = Signal()
    rightClicked = Signal(object)
    starClicked = Signal()
    hoverChanged = Signal(bool)

    def __init__(self, name, colors, hotkey=None, mode="board", starred=False, parent=None):
        super().__init__(parent)
        self.name, self.colors, self.hotkey, self.mode, self.starred = name, colors, hotkey, mode, starred
        self.progress = None
        self.remaining = None       # secondes restantes pendant la lecture (None : inconnu ou en boucle)
        self.looping = False
        self.emoji = None
        self.badges = []            # icônes du mode de lecture (« loop », « layers », « solo », « pin »)
        self.compact = False
        self.drag_id = None         # identifiant transmis quand on glisse le pad (None : pas de glisser)
        self._press_pos = None
        self._hover = 0.0
        self._press = False
        self._busy = False
        self.peaks = None           # vraie forme d'onde du son (liste 0..1), sinon empreinte tirée du nom
        self.level = None           # volume du son en ce moment (0..1) pendant la lecture
        self.selected = False       # sélection au clavier
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(96 if mode == "board" else 36)
        self.setMouseTracking(True)
        self._anim = QPropertyAnimation(self, b"hover", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._star_rect = QRectF()
        if mode in ("board", "row"):
            self.setToolTip(_tr_pad_tip())

    def getHover(self):
        return self._hover

    def setHover(self, v):
        self._hover = v
        self.update()

    hover = Property(float, getHover, setHover)

    def setBusy(self, b):
        self._busy = b
        self.update()

    def setProgress(self, v, remaining=None, looping=False):
        if v != self.progress or remaining != self.remaining:
            self.progress, self.remaining, self.looping = v, remaining, looping
            self.update()

    def enterEvent(self, e):
        self._anim.stop(); self._anim.setStartValue(self._hover); self._anim.setEndValue(1.0); self._anim.start()
        self.hoverChanged.emit(True)

    def leaveEvent(self, e):
        self._anim.stop(); self._anim.setStartValue(self._hover); self._anim.setEndValue(0.0); self._anim.start()
        self.hoverChanged.emit(False)

    def setPeaks(self, peaks):
        self.peaks = list(peaks) if peaks else None
        self._bars_key = None
        self.update()

    def setSelected(self, on):
        if on != self.selected:
            self.selected = on
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = True
            self._press_pos = e.position().toPoint()
            self.update()
        elif e.button() == Qt.RightButton:
            self.rightClicked.emit(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if (self._press and self.drag_id and self._press_pos is not None and e.buttons() & Qt.LeftButton
                and (e.position().toPoint() - self._press_pos).manhattanLength() >= QApplication.startDragDistance()):
            self._press = False
            self.update()
            md = QMimeData()
            md.setData(PAD_MIME, self.drag_id.encode("utf-8"))
            drag = QDrag(self)
            drag.setMimeData(md)
            pm = self.grab()
            pm.setDevicePixelRatio(max(1.0, pm.devicePixelRatio()) * 1.25)
            drag.setPixmap(pm)
            drag.setHotSpot(QPoint(int(self._press_pos.x() / 1.25), int(self._press_pos.y() / 1.25)))
            drag.exec(Qt.MoveAction)
            self._press_pos = None

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._press:
            self._press = False
            self.update()
            if self.rect().contains(e.position().toPoint()):
                if self.mode == "result" and self._star_rect.contains(e.position()):
                    self.starClicked.emit()
                else:
                    self.clicked.emit()

    # --- style sobre : fond sombre, pastille de couleur, forme d'onde
    def _accent(self):
        return QColor(self.colors[1] if len(self.colors) > 1 else self.colors[0])

    def _bars(self, n):
        """Hauteurs (0..1) des barres : la vraie forme d'onde si on l'a, sinon une empreinte tirée du nom."""
        key = (self.name, n, id(self.peaks))
        if getattr(self, "_bars_key", None) != key and self.peaks:
            pk, m = self.peaks, len(self.peaks)
            out = []
            for i in range(n):
                a, b = int(i * m / n), max(int(i * m / n) + 1, int((i + 1) * m / n))
                out.append(min(1.0, max(0.08, max(pk[a:b]))))
            self._bars_key, self._bars_val = key, out
        elif getattr(self, "_bars_key", None) != key:
            h = 2166136261
            for ch in self.name or "?":
                h = ((h ^ ord(ch)) * 16777619) & 0xffffffff
            out = []
            for i in range(n):
                h = (h * 1103515245 + 12345) & 0x7fffffff
                base = 0.28 + 0.5 * (0.5 + 0.5 * math.sin(i * 0.55 + (h % 7)))
                out.append(min(1.0, max(0.15, base * (0.55 + (h % 1000) / 1600))))
            self._bars_key, self._bars_val = key, out
        return self._bars_val

    def _draw_wave(self, p, rect, col, n=None):
        """Forme d'onde en barres. Pendant la lecture, les barres bougent et se colorent jusqu'à la position."""
        import time as _t
        step = 5.0
        n = n or max(6, int(rect.width() // step))
        bars = self._bars(n)
        playing = self.progress is not None
        t = _t.monotonic()
        lv = self.level
        for i, hb in enumerate(bars):
            if playing and lv is not None:
                # les barres suivent le volume réel du son, avec un léger frémissement
                hb = max(0.1, min(1.0, hb * (0.3 + 0.85 * lv) * (0.9 + 0.1 * math.sin(t * 11.0 + i * 1.3))))
            elif playing:
                hb = max(0.12, min(1.0, hb * (0.55 + 0.45 * abs(math.sin(t * 7.0 + i * 0.7)))))
            h = max(2.0, rect.height() * hb)
            x = rect.left() + i * step
            done = playing and (i / n) <= (self.progress or 0)
            if done or (playing and self.looping):
                c = QColor(col)
            else:
                c = QColor(255, 255, 255, 40 if not playing else 55)
            p.setPen(Qt.NoPen); p.setBrush(c)
            p.drawRoundedRect(QRectF(x, rect.center().y() - h / 2, 2, h), 1, 1)

    def _keycap(self, p, x, y, txt, right=False):
        p.setFont(mono_font(7.5, QFont.Bold))
        fm = QFontMetrics(p.font())
        bw = fm.horizontalAdvance(txt) + 12
        br = QRectF(x - bw if right else x, y, bw, 18)
        p.setPen(QPen(QColor(255, 255, 255, 22), 1)); p.setBrush(QColor(255, 255, 255, 13))
        p.drawRoundedRect(br, 5, 5)
        p.setPen(QColor("#aab0bb"))
        p.drawText(br, Qt.AlignCenter, txt)
        return br

    def _play_button(self, p, c, col):
        playing = self.progress is not None
        if not playing and self._hover > 0.5:
            # au survol : bouton plein, pour bien montrer qu'un clic lance le son
            p.setPen(Qt.NoPen); p.setBrush(QColor(ACCENT))
            p.drawEllipse(c)
            sz = 12
            p.drawPixmap(int(c.center().x() - sz / 2 + 1), int(c.center().y() - sz / 2),
                         icon_pixmap("play", "#ffffff", sz))
            return
        p.setPen(QPen(QColor(col) if playing else QColor(255, 255, 255, 28), 1.2))
        p.setBrush(QColor(255, 255, 255, 10 + int(12 * self._hover)))
        p.drawEllipse(c)
        ic = "stop" if playing else "play"
        sz = 12
        p.drawPixmap(int(c.center().x() - sz / 2 + (0 if playing else 1)), int(c.center().y() - sz / 2),
                     icon_pixmap(ic, QColor(col).name() if playing else TEXT, sz))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._press:
            r = r.adjusted(1, 1, -1, -1)
        col = self._accent()
        playing = self.progress is not None
        small = self.compact
        if self.mode in ("result", "row"):
            self._paint_row(p, r, col)
            return
        rad = 8 if small else 10
        bg = QColor("#111318") if self._hover < 0.5 else QColor("#161920")
        p.setPen(QPen(col if playing else QColor("#23262e" if self._hover < 0.5 else "#30343e"), 1))
        p.setBrush(bg)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), rad, rad)
        if playing:
            path = QPainterPath(); path.addRoundedRect(r, rad, rad)
            p.save(); p.setClipPath(path)
            tint = QColor(col); tint.setAlpha(22)
            p.setPen(Qt.NoPen); p.setBrush(tint)
            p.drawRect(QRectF(r.left(), r.top(), r.width() * (1.0 if self.looping else self.progress), r.height()))
            p.restore()
        pad_x = 12 if small else 14
        top = r.top() + (10 if small else 13)
        # raccourci (en haut à droite)
        kr = QRectF()
        if self.hotkey and not small:
            kr = self._keycap(p, r.right() - 10, top - 1, self.hotkey.upper(), right=True)
        # pastille + nom
        p.setPen(Qt.NoPen); p.setBrush(col)
        p.drawEllipse(QRectF(r.left() + pad_x, top + 5, 7, 7))
        p.setPen(QColor("#e9ecf2"))
        p.setFont(font(9 if small else 10.5, QFont.DemiBold))
        right = (kr.width() + 8) if not kr.isNull() else 0
        tr = QRectF(r.left() + pad_x + 14, top - 2, r.width() - pad_x - 24 - right, r.height() * 0.5)
        lines = 1 if small or r.height() < 90 else 2
        p.drawText(tr, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap,
                   self._elide(self.name, tr, lines, 9 if small else 10.5))
        # forme d'onde en bas
        if not small or r.height() > 60:
            wh = 12 if small else min(20.0, r.height() * 0.2)
            wr = QRectF(r.left() + pad_x, r.bottom() - wh - (9 if small else 14),
                        r.width() - pad_x * 2 - (84 if playing and not small else 26), wh)
            self._draw_wave(p, wr, col)
        # mode de lecture (boucle, superposition…) / temps restant / bouton
        bx = r.right() - 12
        by = r.bottom() - (22 if small else 27)
        if self._hover > 0.05 or playing:
            ps = 22 if small else 28
            pr = QRectF(r.right() - ps - (6 if small else 10), r.bottom() - ps - (4 if small else 10), ps, ps)
            self._play_button(p, pr, col)
            if playing and not small:
                txt = "∞" if self.looping else (fmt_secs(self.remaining) if self.remaining is not None else "")
                if txt:
                    p.setFont(font(8.5, QFont.DemiBold)); p.setPen(QColor(MUTED))
                    p.drawText(QRectF(pr.left() - 50, pr.top(), 44, pr.height()), Qt.AlignRight | Qt.AlignVCenter, txt)
        elif self.badges:
            x = bx
            for b in reversed(self.badges):
                x -= 14
                p.drawPixmap(int(x), int(by + 4), icon_pixmap(b, "#8a909c", 13))
                x -= 4
        if self._busy:
            p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 90)); p.drawRoundedRect(r, rad, rad)
        if playing and not self.looping:
            self._draw_progress(p, r, rad, col, col)
        if self.selected:
            p.setPen(QPen(QColor(ACCENT), 2)); p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), rad, rad)

    def _paint_row(self, p, r, col):
        """Ligne de liste (Explorer, et Mon board en vue liste)."""
        playing = self.progress is not None
        hov = self._hover
        # même carte grise que les pads de Mon board
        rr = r.adjusted(0.5, 0.5, -0.5, -0.5)
        bg = QColor("#161920") if (hov >= 0.5 or playing) else QColor("#111318")
        border = QColor("#30343e") if hov >= 0.5 else QColor("#23262e")
        p.setPen(QPen(border, 1)); p.setBrush(bg); p.drawRoundedRect(rr, 8, 8)
        cy = r.center().y()
        x = r.left() + 10
        if self.mode in ("row", "result"):
            # pastille de couleur, comme les sons de Mon board
            p.setPen(Qt.NoPen); p.setBrush(col)
            p.drawEllipse(QRectF(x, cy - 3.5, 7, 7))
            x += 17
        if not self.compact:
            pb = QRectF(x, cy - 15, 30, 30)
            self._play_button(p, pb, col)
            x = pb.right() + 14
        # zone droite : bouton (Explorer) ou raccourci + badges (board)
        right_w = 0
        if self.mode == "result":
            txt = _tr_in_board() if self.starred else _tr_add_board()
            p.setFont(font(9.5, QFont.DemiBold))
            fm = QFontMetrics(p.font())
            bw = fm.horizontalAdvance(txt) + 42
            br = QRectF(r.right() - bw - 8, cy - 16, bw, 32)
            self._star_rect = br
            if self.starred:
                p.setPen(QColor(MUTED))
                p.drawPixmap(int(br.left() + 12), int(cy - 7), icon_pixmap("check", MUTED, 14))
            else:
                p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(QColor(SURFACE2))
                p.drawRoundedRect(br, 8, 8)
                p.drawPixmap(int(br.left() + 12), int(cy - 7), icon_pixmap("plus", TEXT, 14))
                p.setPen(QColor(TEXT))
            p.drawText(br.adjusted(32, 0, -8, 0), Qt.AlignVCenter | Qt.AlignLeft, txt)
            right_w = max(bw + 20, 190)
        else:
            xr = r.right() - 10
            for b in reversed(self.badges):
                xr -= 14
                p.drawPixmap(int(xr), int(cy - 7), icon_pixmap(b, "#8a909c", 13))
                xr -= 6
            if self.hotkey:
                kr = self._keycap(p, xr - 4, cy - 9, self.hotkey.upper(), right=True)
                xr = kr.left() - 6
            if playing:
                txt = "∞" if self.looping else (fmt_secs(self.remaining) if self.remaining is not None else "")
                if txt:
                    p.setFont(font(8.5, QFont.DemiBold)); p.setPen(QColor(MUTED))
                    p.drawText(QRectF(xr - 50, cy - 10, 44, 20), Qt.AlignRight | Qt.AlignVCenter, txt)
                    xr -= 50
            right_w = max(r.right() - xr + 10, 40 if self.compact else 150)
        # forme d'onde
        ww = min(110.0, max(0.0, r.width() * 0.22))
        wave_ok = not self.compact and r.width() - right_w - (x - r.left()) > 280
        if wave_ok:
            wr = QRectF(r.right() - right_w - ww - 10, cy - 10, ww, 20)
            self._draw_wave(p, wr, col)
            right_w += ww + 20
        # nom (+ source)
        tw = r.right() - right_w - x - 8
        p.setPen(QColor(TEXT)); p.setFont(font(10, QFont.DemiBold))
        fm = QFontMetrics(p.font())
        name = fm.elidedText(self.name, Qt.ElideRight, int(max(20, tw)))
        p.drawText(QRectF(x, cy - 10, tw, 20), Qt.AlignLeft | Qt.AlignVCenter, name)
        if self._busy:
            p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 90)); p.drawRoundedRect(r, 8, 8)
        if playing and not self.looping:
            self._draw_progress(p, r, 8, col, col)
        if self.selected:
            p.setPen(QPen(QColor(ACCENT), 2)); p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 8, 8)

    def _draw_progress(self, p, r, rad, c1, c2):
        path = QPainterPath(); path.addRoundedRect(r, rad, rad)
        p.save(); p.setClipPath(path)
        bar = QRectF(r.left(), r.bottom() - 2, r.width() * self.progress, 2)
        p.setPen(Qt.NoPen); p.setBrush(QColor(c1))
        p.drawRect(bar)
        p.restore()

    def _elide(self, text, rect, lines, size=10.5):
        fm = QFontMetrics(font(size, QFont.DemiBold))
        maxw = rect.width() * lines - 10
        if fm.horizontalAdvance(text) <= maxw:
            return text
        return fm.elidedText(text, Qt.ElideRight, int(maxw))


# ------------------------------------------------------------------ grille fluide
class FlowGrid(QWidget):
    """Grille fluide. Avec reorderable=True, on peut y glisser ses pads pour les ranger :
    `reordered(id du pad, position d'arrivée)` est émis au lâcher."""
    reordered = Signal(str, int)

    def __init__(self, min_w=170, row_h=100, gap=12, parent=None, reorderable=False):
        super().__init__(parent)
        self.min_w, self.row_h, self.gap = min_w, row_h, gap
        self.items = []
        self.reorderable = reorderable
        self._drop_idx = None
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setAcceptDrops(reorderable)

    def set_metrics(self, min_w, row_h):
        if (min_w, row_h) != (self.min_w, self.row_h):
            self.min_w, self.row_h = min_w, row_h
            self._relayout()

    def _cols(self):
        W = max(1, self.width())
        cols = max(1, (W + self.gap) // (self.min_w + self.gap))
        return cols, (W - (cols - 1) * self.gap) / cols

    def index_at(self, pos):
        """Position d'insertion (0..len) la plus proche du point `pos`."""
        cols, tw = self._cols()
        row = max(0, int(pos.y() // (self.row_h + self.gap)))
        col = max(0, min(cols, int((pos.x() + (tw + self.gap) / 2) // (tw + self.gap))))
        return max(0, min(len(self.items), row * cols + col))

    def _slot_rect(self, idx):
        cols, tw = self._cols()
        r, c = divmod(idx, cols)
        if c == 0 and idx == len(self.items) and idx > 0:
            r, c = divmod(idx - 1, cols); c += 1
        x = c * (tw + self.gap) - self.gap / 2 - 2
        return QRectF(max(0.0, x), r * (self.row_h + self.gap), 4, self.row_h)

    def _accepts(self, e):
        return self.reorderable and e.mimeData().hasFormat(PAD_MIME)

    def dragEnterEvent(self, e):
        if self._accepts(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if not self._accepts(e):
            e.ignore(); return
        e.acceptProposedAction()
        i = self.index_at(e.position())
        if i != self._drop_idx:
            self._drop_idx = i
            self.update()

    def dragLeaveEvent(self, e):
        self._drop_idx = None
        self.update()

    def dropEvent(self, e):
        if not self._accepts(e):
            e.ignore(); return
        e.acceptProposedAction()
        i = self.index_at(e.position())
        self._drop_idx = None
        self.update()
        self.reordered.emit(bytes(e.mimeData().data(PAD_MIME)).decode("utf-8"), i)

    def paintEvent(self, e):
        if self._drop_idx is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(ACCENT2))
        p.drawRoundedRect(self._slot_rect(self._drop_idx), 2, 2)

    def add(self, w):
        w.setParent(self)
        w.show()
        self.items.append(w)
        self._relayout()

    def clear(self):
        for w in self.items:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        self.items = []
        self._relayout()

    def resizeEvent(self, e):
        self._relayout()

    def _relayout(self):
        cols, tw = self._cols()
        for i, w in enumerate(self.items):
            r, c = divmod(i, cols)
            w.setGeometry(int(c * (tw + self.gap)), int(r * (self.row_h + self.gap)), int(tw), self.row_h)
        rows = (len(self.items) + cols - 1) // cols
        h = max(0, rows * (self.row_h + self.gap) - self.gap) + 4
        if h != self.minimumHeight():
            self.setMinimumHeight(h)
            self.updateGeometry()

    def sizeHint(self):
        return QSize(self.width(), self.minimumHeight())


# ------------------------------------------------------------------ chips (presets)
class Chip(HoverAnim, QAbstractButton):
    padDropped = Signal(str)        # un pad lâché sur ce chip (ex. : le ranger dans ce dossier)

    def __init__(self, text, parent=None, drop_target=False):
        super().__init__(parent)
        self.setAcceptDrops(drop_target)
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(font(9.5, QFont.DemiBold))
        fm = QFontMetrics(self.font())
        self.setFixedSize(fm.horizontalAdvance(text) + 30, 32)
        self._init_hover()
        # sélection animée : le fond clair apparaît en fondu
        self._on = 1.0 if self.isChecked() else 0.0
        self._on_anim = value_anim(self, self._set_on)
        self.toggled.connect(lambda on: run_anim(self._on_anim, self._on, 1.0 if on else 0.0)
                             if self.isVisible() else self._set_on(1.0 if on else 0.0))

    def _set_on(self, v):
        self._on = float(v); self.update()

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(PAD_MIME):
            e.acceptProposedAction(); self._hover_to(True)
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self._hover_to(False)

    def dropEvent(self, e):
        self._hover_to(False)
        if e.mimeData().hasFormat(PAD_MIME):
            e.acceptProposedAction()
            self.padDropped.emit(bytes(e.mimeData().data(PAD_MIME)).decode("utf-8"))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        hv, on = self._hv, self._on
        p.setPen(QPen(mix(mix(BORDER, "#30343e", hv), "#eef0f4", on), 1))
        p.setBrush(mix(mix(SURFACE2, SURFACE3, hv), "#eef0f4", on))
        p.drawRoundedRect(r, 8, 8)
        p.setPen(mix(TEXT, "#0b0c10", on))
        p.setFont(self.font())
        p.drawText(r, Qt.AlignCenter, self.text())


class SideItem(HoverAnim, QAbstractButton):
    """Élément de colonne latérale (dossiers, préréglages, sections des réglages)."""
    padDropped = Signal(str)

    def __init__(self, text, icon_name=None, count=None, parent=None, drop_target=False, sub=None):
        super().__init__(parent)
        self.setText(text)
        self.icon_name, self.count, self.sub = icon_name, count, sub
        self.setCheckable(True)
        self.setAutoExclusive(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(48 if sub else 36)
        self.setAcceptDrops(drop_target)
        self._init_hover()

    def setCount(self, n):
        self.count = n; self.update()

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(PAD_MIME):
            e.acceptProposedAction(); self._hover_to(True)
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self._hover_to(False)

    def dropEvent(self, e):
        self._hover_to(False)
        if e.mimeData().hasFormat(PAD_MIME):
            e.acceptProposedAction()
            self.padDropped.emit(bytes(e.mimeData().data(PAD_MIME)).decode("utf-8"))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        on = self.isChecked()
        if on:
            p.setPen(QPen(QColor("#2a2e37"), 1)); p.setBrush(QColor(SURFACE2))
            p.drawRoundedRect(r, 8, 8)
        elif self._hv > 0.01 and self.isEnabled():
            p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, round(8 * self._hv)))
            p.drawRoundedRect(r, 8, 8)
        x = 10
        col = TEXT if on else (MUTED if self.isEnabled() else DIM)
        if self.icon_name:
            p.drawPixmap(int(x), int(r.center().y() - 8), icon_pixmap(self.icon_name, ACCENT if on else col, 16))
            x += 26
        elif getattr(self, "dot", False):
            p.setPen(Qt.NoPen); p.setBrush(QColor(ACCENT if on else DIM))
            p.drawEllipse(QRectF(x + 2, r.center().y() - 2.5, 5, 5))
            x += 16
        right = r.right() - 10
        if self.count is not None:
            p.setFont(font(8.5, QFont.DemiBold)); p.setPen(QColor(DIM if not on else MUTED))
            fm = QFontMetrics(p.font())
            t = str(self.count)
            p.drawText(QRectF(right - fm.horizontalAdvance(t), r.top(), fm.horizontalAdvance(t), r.height()),
                       Qt.AlignVCenter | Qt.AlignRight, t)
            right -= fm.horizontalAdvance(t) + 8
        p.setFont(font(10, QFont.DemiBold if on else QFont.Medium))
        p.setPen(QColor(TEXT) if on else (mix(col, TEXT, self._hv) if self.isEnabled() else QColor(col)))
        fm = QFontMetrics(p.font())
        if self.sub:
            p.drawText(QRectF(x, r.top() + 6, right - x, 20), Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(self.text(), Qt.ElideRight, int(right - x)))
            p.setFont(font(8.5)); p.setPen(QColor(DIM))
            p.drawText(QRectF(x, r.top() + 24, right - x, 16), Qt.AlignVCenter | Qt.AlignLeft,
                       QFontMetrics(p.font()).elidedText(self.sub, Qt.ElideRight, int(right - x)))
        else:
            p.drawText(QRectF(x, r.top(), right - x, r.height()), Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(self.text(), Qt.ElideRight, int(right - x)))


FolderItem = SideItem


class FlowRow(QWidget):
    """Rangée qui passe à la ligne (pour les chips)."""
    def __init__(self, gap=8, parent=None):
        super().__init__(parent)
        self.gap = gap
        self.items = []

    def add(self, w):
        w.setParent(self); w.show(); self.items.append(w); self._relayout()

    def clear(self):
        for w in self.items:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        self.items = []
        self._relayout()

    def resizeEvent(self, e):
        self._relayout()

    def _relayout(self):
        x = y = 0
        rowh = 0
        W = max(1, self.width())
        for w in self.items:
            sw, sh = w.width(), w.height()
            if x > 0 and x + sw > W:
                x = 0; y += rowh + self.gap; rowh = 0
            w.move(x, y)
            x += sw + self.gap
            rowh = max(rowh, sh)
        self.setMinimumHeight(y + rowh)


# ------------------------------------------------------------------ segmented control
class Segmented(QWidget):
    changed = Signal(int)

    def __init__(self, options, index=0, parent=None, icons=None):
        super().__init__(parent)
        self.options = options
        self.icons = icons          # noms d'icônes : segments carrés sans texte (options = infobulles)
        self.index = index
        self._pos = float(index)          # position affichée de la sélection (glisse d'un segment à l'autre)
        self._pos_anim = value_anim(self, self._set_pos, ANIM_MED)
        self.setFixedHeight(32)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(font(9, QFont.DemiBold))
        fm = QFontMetrics(self.font())
        if icons:
            self.setFixedSize(len(icons) * 34 + 6, 36)
            self.setToolTip(" / ".join(options))
        else:
            # segments de largeur égale : chacun doit pouvoir contenir la plus longue option
            self.setMinimumWidth(len(options) * (max(fm.horizontalAdvance(o) for o in options) + 20) + 6)

    def _set_pos(self, v):
        self._pos = float(v); self.update()

    def setIndex(self, i, emit=False):
        self.index = i
        if self.isVisible() and abs(self._pos - i) > 1e-3:
            run_anim(self._pos_anim, self._pos, i)
        else:
            self._pos_anim.stop(); self._pos = float(i)
        self.update()
        if emit:
            self.changed.emit(i)

    def mousePressEvent(self, e):
        n = len(self.options)
        i = int(e.position().x() / (self.width() / n))
        ui_click()
        self.setIndex(max(0, min(n - 1, i)), emit=True)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(QColor(SURFACE2))
        p.drawRoundedRect(r, 8, 8)
        n = len(self.options)
        w = (r.width() - 6) / n
        sel = QRectF(r.left() + 3 + w * self._pos, r.top() + 3, w, r.height() - 6)
        p.setPen(QPen(QColor("#3a3f4a"), 1)); p.setBrush(QColor(SURFACE3))
        p.drawRoundedRect(sel.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        p.setFont(self.font())
        for i, o in enumerate(self.options):
            cell = QRectF(r.left() + 3 + w * i, r.top(), w, r.height())
            # le texte s'éclaire à mesure que la sélection arrive sur son segment
            near = max(0.0, 1.0 - abs(self._pos - i))
            col = mix(MUTED, TEXT, near).name()
            if self.icons:
                p.drawPixmap(int(cell.center().x() - 8), int(cell.center().y() - 8), icon_pixmap(self.icons[i], col, 16))
            else:
                p.setPen(QColor(col))
                p.drawText(cell, Qt.AlignCenter, o)


# ------------------------------------------------------------------ toast
class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setFont(font(9.5, QFont.DemiBold))
        self._error = False
        self._style()
        self.eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.eff)
        self.eff.setOpacity(0)
        self.anim = QPropertyAnimation(self.eff, b"opacity", self)
        self.anim.setDuration(ANIM_SLOW)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.slide = QPropertyAnimation(self, b"pos", self)
        self.slide.setDuration(ANIM_SLOW)
        self.slide.setEasingCurve(QEasingCurve.OutCubic)
        # Une fois effacée, la notification doit être cachée pour de bon : invisible mais encore affichée,
        # elle captait les clics sur les sons placés dessous.
        self.anim.finished.connect(lambda: self.hide() if self.eff.opacity() < 0.01 else None)
        self.timer = QTimer(self, singleShot=True, timeout=self._hide)
        self.hide()

    def show_msg(self, text, error=False, action=None):
        """action : (libellé, fonction) pour un bouton dans la notification, par exemple « Annuler »."""
        par = self.parent()
        if not par.window().isVisible() or par.window().windowOpacity() < 0.99:
            QTimer.singleShot(700, lambda: self.show_msg(text, error, action))
            return
        self._error = error
        self._action = action
        self._style()
        self.setCursor(Qt.PointingHandCursor if action else Qt.ArrowCursor)
        self.setText(text)
        self.adjustSize()
        par = self.parent()
        end = QPoint(par.width() - self.width() - 24, par.height() - self.height() - 104)
        was_shown = self.isVisible() and self.eff.opacity() > 0.5
        self.slide.stop()
        if was_shown:
            self.move(end)
        else:
            self.slide.setStartValue(end + QPoint(0, 12)); self.slide.setEndValue(end)
            self.move(end + QPoint(0, 12))
            self.slide.start()
        self.show(); self.raise_()
        self.anim.stop(); self.anim.setStartValue(self.eff.opacity()); self.anim.setEndValue(1.0); self.anim.start()
        self.timer.start(5500 if action else (3800 if error else 2200))

    def _style(self):
        act = getattr(self, "_action", None)
        rp = 16 + (QFontMetrics(font(9.5, QFont.Bold)).horizontalAdvance(act[0]) + 28 if act else 0)
        self.setStyleSheet(f"QLabel{{background:{SURFACE2}; color:{TEXT}; border:1px solid #30343e;"
                           f"border-radius:8px; padding:11px {rp}px 11px 44px;}}")

    def mousePressEvent(self, e):
        act = getattr(self, "_action", None)
        if act and e.button() == Qt.LeftButton:
            self._action = None
            self.timer.stop(); self._hide()
            act[1]()
        else:
            super().mousePressEvent(e)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor(DANGER if self._error else OK)
        c = QRectF(13, self.height() / 2 - 11, 22, 22)
        tint = QColor(col); tint.setAlpha(40)
        p.setPen(Qt.NoPen); p.setBrush(tint); p.drawEllipse(c)
        p.drawPixmap(int(c.left() + 4), int(c.top() + 4), icon_pixmap("alert" if self._error else "check", col.name(), 14))
        act = getattr(self, "_action", None)
        if act:
            p.setFont(font(9.5, QFont.Bold)); p.setPen(QColor(ACCENT))
            fm = QFontMetrics(p.font())
            w = fm.horizontalAdvance(act[0])
            p.drawText(QRectF(self.width() - w - 16, 0, w, self.height()), Qt.AlignVCenter | Qt.AlignLeft, act[0])
            p.setPen(QPen(QColor("#30343e"), 1))
            x = self.width() - w - 30
            p.drawLine(QPointF(x, 10), QPointF(x, self.height() - 10))

    def _hide(self):
        self.anim.stop(); self.anim.setStartValue(self.eff.opacity()); self.anim.setEndValue(0.0); self.anim.start()
        self.slide.stop(); self.slide.setStartValue(self.pos()); self.slide.setEndValue(self.pos() + QPoint(0, 6))
        self.slide.start()
