# -*- coding: utf-8 -*-
"""Fenêtres outils : découpe, enregistreur, texte -> voix, assistant VB-Cable."""
import logging
import os
import threading
import time
import uuid
import webbrowser

import numpy as np
import soundfile as sf

from PySide6.QtCore import Qt, QObject, Signal, QTimer, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QLinearGradient, QRadialGradient, QPen, QFont
from PySide6.QtWidgets import (QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox, QSlider,
                               QTextEdit, QProgressBar, QGridLayout, QAbstractButton, QFrame)

import uisounds
from i18n import _
from widgets import (SURFACE, SURFACE2, SURFACE3, BORDER, TEXT, MUTED, DIM, ACCENT, ACCENT2, OK, DANGER, WARN,
                     PAD_GRADIENTS, font, emoji_font, sentence, icon, icon_pixmap, Button, Toggle, Meter, Pad,
                     ParamSlider, Segmented, install_reset, fade_window_in)
from splash import draw_pix, wordmark_rect, spaced

SR = 48000


class Sig(QObject):
    done = Signal(object)
    fail = Signal(str)
    prog = Signal(int, int)


def lbl(text, size=10, weight=QFont.Normal, color=TEXT, wrap=False):
    if size <= 8.5 and weight >= QFont.Bold and text and text == text.upper() and any(c.isalpha() for c in text):
        # petits intitulés en capitales espacées -> phrase simple (style sobre)
        text, size, weight = sentence(text), 9, QFont.DemiBold
        color = MUTED if color == DIM else color
    l = QLabel(text)
    l.setFont(font(size, weight))
    l.setStyleSheet(f"color:{color};")
    l.setWordWrap(wrap)
    return l


class BaseDialog(QDialog):
    """Fenêtre sans bordure aux couleurs de Boomsy, avec en-tête logo + titre."""

    def __init__(self, parent, title, w=600, h=480, header=True):
        super().__init__(parent, Qt.FramelessWindowHint | Qt.Dialog)
        self.setModal(True)
        self.setFixedSize(w, h)
        self.lay = QVBoxLayout(self)
        self._drag = None
        if not header:
            self.lay.setContentsMargins(0, 0, 0, 0)
            self.lay.setSpacing(0)
            return
        self.lay.setContentsMargins(32, 24, 32, 22)
        self.lay.setSpacing(10)
        top = QHBoxLayout()
        t = QLabel(sentence(title)); t.setFont(font(13.5, QFont.Bold)); t.setStyleSheet(f"color:{TEXT};")
        top.addWidget(t); top.addStretch(1)
        x = Button("", "close", "ghost"); x.setFixedSize(32, 32); x.clicked.connect(self.reject)
        top.addWidget(x)
        self.lay.addLayout(top)
        self._drag = None

    def showEvent(self, e):
        super().showEvent(e)
        fade_window_in(self)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(SURFACE))
        p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < 70 and self.windowHandle():
            self.windowHandle().startSystemMove()


# ---------------------------------------------------------------------------- forme d'onde
class Waveform(QWidget):
    """Forme d'onde en barres (style des pads).

    - éditeur : poignées début / fin, fondus dessinés, inversion animée, et une piste « Résultat »
      qui s'étire ou se rétracte selon la vitesse ;
    - enregistreur : set_live() ajoute les barres au fil de la voix."""
    changed = Signal()

    PAD = 14           # marge intérieure gauche/droite
    RULER = 22         # hauteur de la règle de temps
    LANE = 48          # hauteur de la piste « Résultat »

    def __init__(self, data=None, parent=None, result_lane=False):
        super().__init__(parent)
        self.result_lane = result_lane
        self.setMinimumHeight(170 + (self.LANE + 10 if result_lane else 0))
        self.setMouseTracking(True)
        self.setCursor(Qt.SizeHorCursor)
        self.data = np.zeros(1, np.float32)
        self._env = None
        self.dur = 0.0
        self.a, self.b = 0.0, 1.0      # sélection (fractions)
        self.play_pos = None           # position dans l'original (fraction)
        self.out_pos = None            # position dans le résultat (fraction)
        self._drag = None
        self.editable = True
        self.live = None               # niveaux reçus pendant un enregistrement
        # retouches : valeur visée et valeur affichée (animée)
        self.target = {"fi": 0.0, "fo": 0.0, "speed": 1.0, "flip": 1.0, "gain": 1.0, "rep": 1.0}
        self.v0, self.v1 = 0.0, 1.0     # zoom : partie visible (fractions)
        self.shown = dict(self.target)
        self._anim = QTimer(self, interval=16, timeout=self._step)
        if data is not None:
            self.set_data(data)

    # --- données
    def set_data(self, mono):
        self.live = None
        self.data = mono.astype(np.float32) if len(mono) else np.zeros(1, np.float32)
        self.dur = len(self.data) / SR
        self._env = None
        self.update()

    def set_live(self, levels):
        self.live = list(levels)
        self.update()

    def set_edits(self, fade_in=0.0, fade_out=0.0, speed=1.0, reverse=False, animate=True, gain=1.0, repeat=1.0):
        self.target = {"fi": float(fade_in), "fo": float(fade_out), "speed": float(speed) or 1.0,
                       "flip": -1.0 if reverse else 1.0, "gain": float(gain), "rep": float(repeat)}
        if animate and self.isVisible():
            self._anim.start()
        else:
            self.shown = dict(self.target)
            self.update()

    def _step(self):
        done = True
        for k, v in self.target.items():
            cur = self.shown[k]
            nv = cur + (v - cur) * 0.22
            if abs(v - nv) < 0.004:
                nv = v
            else:
                done = False
            self.shown[k] = nv
        if done:
            self._anim.stop()
        self.update()

    def _envelope(self, n, view=None):
        """Crête par colonne, rapportée au maximum de tout le son. view=(v0, v1) : seulement cette partie."""
        if view is not None and view != (0.0, 1.0):
            L = len(self.data)
            i0, i1 = int(view[0] * L), max(int(view[0] * L) + n, int(view[1] * L))
            d = np.abs(self.data[i0:i1])
            if len(d) < n:
                d = np.pad(d, (0, n - len(d)))
            k = len(d) // n
            m = float(np.abs(self.data).max()) or 1.0
            return d[:k * n].reshape(n, k).max(axis=1) / m
        if self._env is not None and len(self._env) == n:
            return self._env
        d = np.abs(self.data)
        L = len(d)
        if L < n:
            d = np.pad(d, (0, n - L))
            L = n
        k = L // n
        env = d[:k * n].reshape(n, k).max(axis=1)
        m = env.max() or 1.0
        self._env = env / m
        return self._env

    # --- géométrie
    def _main_rect(self):
        bot = self.height() - (self.LANE + 10 if self.result_lane else 0)
        return QRectF(0, 0, self.width(), bot)

    def _flipped(self):
        return self.target["flip"] < 0

    def _x(self, f):
        f = (f - self.v0) / max(1e-6, self.v1 - self.v0)
        if self._flipped():
            f = 1.0 - f
        return self.PAD + f * (self.width() - 2 * self.PAD)

    def _f(self, x):
        f = min(1.0, max(0.0, (x - self.PAD) / max(1, self.width() - 2 * self.PAD)))
        if self._flipped():
            f = 1.0 - f
        return self.v0 + f * (self.v1 - self.v0)

    # --- zoom : molette pour zoomer là où est la souris, Maj+molette pour se déplacer, double-clic pour revenir
    @property
    def zoom(self):
        return 1.0 / max(1e-6, self.v1 - self.v0)

    def set_view(self, v0, v1):
        span = min(1.0, max(v1 - v0, min(1.0, 0.04 / max(self.dur, 0.04))))
        v0 = min(max(0.0, v0), 1.0 - span)
        self.v0, self.v1 = v0, v0 + span
        self.update()

    def wheelEvent(self, e):
        if self.live is not None or self.dur <= 0:
            return super().wheelEvent(e)
        dy = e.angleDelta().y() or e.angleDelta().x()
        span = self.v1 - self.v0
        if e.modifiers() & Qt.ShiftModifier or (e.angleDelta().x() and not e.angleDelta().y()):
            self.set_view(self.v0 - dy / 1200 * span, self.v1 - dy / 1200 * span)
        else:
            c = self._f(e.position().x())
            ns = span * (0.8 if dy > 0 else 1.25)
            k = (c - self.v0) / span if span else 0.5
            self.set_view(c - k * ns, c - k * ns + ns)
        e.accept()

    def mouseDoubleClickEvent(self, e):
        self.set_view(0.0, 1.0)

    # --- souris
    def mousePressEvent(self, e):
        if not self.editable or self.live is not None:
            return
        if e.position().y() > self._main_rect().bottom():
            return
        x = e.position().x()
        da, db = abs(x - self._x(self.a)), abs(x - self._x(self.b))
        self._drag = "a" if da <= db else "b"
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag:
            f = self._f(e.position().x())
            gap = 0.05 / max(self.dur, 0.05)
            if self._drag == "a":
                self.a = min(f, self.b - gap)
            else:
                self.b = max(f, self.a + gap)
            self.update()
            self.changed.emit()

    def mouseReleaseEvent(self, e):
        self._drag = None

    # --- dessin
    def _gain_at(self, t):
        """Gain du fondu (0..1) au temps t (secondes, dans l'original).
        Comme dans le moteur, les fondus s'appliquent au résultat : après la vitesse et l'inversion."""
        a, b = self.a * self.dur, self.b * self.dur
        if t < a or t > b:
            return 1.0
        sp = max(0.25, self.shown["speed"])
        u = ((b - t) if self._flipped() else (t - a)) / sp      # temps dans le résultat
        out = (b - a) / sp
        g = 1.0
        fi, fo = self.shown["fi"], self.shown["fo"]
        if fi > 0.01:
            g = min(g, u / fi)
        if fo > 0.01:
            g = min(g, (out - u) / fo)
        return max(0.0, min(1.0, g))

    def _pulse(self, x, head):
        if head is None:
            return 1.0
        d = abs(x - head)
        if d > 40:
            return 1.0
        import math as _m
        return 1.0 + 0.35 * (1 - d / 40) * (0.6 + 0.4 * abs(_m.sin(time.monotonic() * 14 + x * 0.3)))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        mr = self._main_rect()
        r = mr.adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor("#23262e"), 1)); p.setBrush(QColor("#111318"))
        p.drawRoundedRect(r, 10, 10)
        W = self.width() - 2 * self.PAD
        if W < 20:
            return
        top, bot = 14.0, mr.bottom() - self.RULER - 6
        mid = (top + bot) / 2
        hmax = (bot - top) / 2
        step = 3
        n = max(1, int(W // step))
        acc, off = QColor(ACCENT), QColor("#3a3e48")
        if self.live is not None:
            self._paint_live(p, top, bot, mid, hmax, step, n)
            return
        flip = self.shown["flip"]
        cx = self.width() / 2

        def fx(x):              # inversion animée : les barres se croisent au centre
            return cx + (x - cx) * flip
        p.save(); p.setClipRect(QRectF(self.PAD - 8, 0, W + 16, mr.bottom()))
        xa, xb = self._x(self.a), self._x(self.b)
        lo, hi = min(xa, xb), max(xa, xb)
        sel = QColor(ACCENT); sel.setAlpha(18)
        p.setPen(Qt.NoPen); p.setBrush(sel)
        p.drawRect(QRectF(lo, top - 6, hi - lo, bot - top + 12))
        vw = (self.v0, self.v1)
        env = self._envelope(n, vw)
        head = self._x(self.play_pos) if self.play_pos is not None else None
        for i, v in enumerate(env):
            x0 = self.PAD + i * step + 1
            t = (self.v0 + (i + 0.5) / n * (self.v1 - self.v0)) * self.dur
            inside = self.a * self.dur <= t <= self.b * self.dur
            x = fx(x0)
            g = self._gain_at(t) if inside else 1.0
            h = max(1.5, float(v) * hmax * g * self._pulse(x, head))
            h = min(h, hmax + 4)
            p.setBrush(acc if inside else off)
            p.drawRoundedRect(QRectF(x - 1, mid - h, 2, 2 * h), 1, 1)
        # courbes des fondus
        fi, fo = self.shown["fi"], self.shown["fo"]
        if self.dur > 0 and (fi > 0.01 or fo > 0.01):
            pen = QPen(QColor(255, 255, 255, 120), 1.2); pen.setStyle(Qt.DashLine)
            p.setPen(pen); p.setBrush(Qt.NoBrush)
            a, b = self.a * self.dur, self.b * self.dur
            sp = max(0.25, self.shown["speed"])
            start, end = (b, a) if self._flipped() else (a, b)      # début / fin du résultat
            d = -1 if self._flipped() else 1
            if fi > 0.01:
                t1 = start + d * min(b - a, fi * sp)
                p.drawLine(QPointF(self._x(start / self.dur), bot), QPointF(self._x(t1 / self.dur), top))
            if fo > 0.01:
                t0 = end - d * min(b - a, fo * sp)
                p.drawLine(QPointF(self._x(t0 / self.dur), top), QPointF(self._x(end / self.dur), bot))
        # règle de temps (temps de l'original)
        p.setPen(QPen(QColor("#1d2027"), 1))
        ry = mr.bottom() - self.RULER
        p.drawLine(QPointF(self.PAD, ry), QPointF(self.width() - self.PAD, ry))
        if self.dur > 0:
            ticks = 6
            p.setFont(font(8)); p.setPen(QColor(DIM))
            for k in range(ticks + 1):
                f = k / ticks
                x = self.PAD + f * W
                t = (self.v0 + (1 - f if self._flipped() else f) * (self.v1 - self.v0)) * self.dur
                vis = (self.v1 - self.v0) * self.dur
                txt = (f"{t:.2f}s" if vis < 2 else f"{t:.1f}s") if self.dur < 10 or vis < 10 else f"{int(t // 60)}:{int(t % 60):02d}"
                al = Qt.AlignLeft if k == 0 else (Qt.AlignRight if k == ticks else Qt.AlignHCenter)
                rx = x if k == 0 else (x - 60 if k == ticks else x - 30)
                p.drawText(QRectF(rx, ry + 2, 60, self.RULER - 4), al | Qt.AlignVCenter, txt)
        if self.editable and abs(flip) > 0.98:
            for x in (xa, xb):
                p.setPen(QPen(QColor(TEXT), 1.5))
                p.drawLine(QPointF(x, top - 4), QPointF(x, bot + 4))
                p.setPen(QPen(QColor("#111318"), 2)); p.setBrush(QColor(TEXT))
                p.drawEllipse(QPointF(x, top - 4), 6, 6)
                p.drawEllipse(QPointF(x, bot + 4), 6, 6)
        if head is not None:
            p.setPen(QPen(QColor(OK), 2)); p.drawLine(QPointF(head, top - 6), QPointF(head, bot + 6))
        p.restore()
        if self.zoom > 1.01:
            p.setFont(font(8.5, QFont.DemiBold)); p.setPen(QColor(MUTED))
            p.drawText(QRectF(self.width() - 330, 4, 316, 18), Qt.AlignRight | Qt.AlignVCenter,
                       _("Zoom ×{z} • double-clic pour tout voir", z=f"{self.zoom:.1f}".rstrip("0").rstrip(".")))
        if self.result_lane:
            self._paint_lane(p, mr.bottom() + 10)

    def _paint_lane(self, p, y0):
        """Piste « Résultat » : le son tel qu'il sortira (découpé, fondus, vitesse, sens)."""
        r = QRectF(0.5, y0 + 0.5, self.width() - 1, self.LANE - 1)
        p.setPen(QPen(QColor("#23262e"), 1)); p.setBrush(QColor("#111318"))
        p.drawRoundedRect(r, 10, 10)
        if self.dur <= 0:
            return
        sp = max(0.25, self.shown["speed"])
        rep = max(1.0, self.shown["rep"])
        sel = (self.b - self.a) * self.dur
        out = sel / sp * rep
        ref = max(self.dur / 0.5, out) if self.dur else 1.0          # vitesse min x0.5 : place pour tout
        W = self.width() - 2 * self.PAD - 120
        x0 = self.PAD + 110
        p.setFont(font(8.5, QFont.DemiBold)); p.setPen(QColor(MUTED))
        p.drawText(QRectF(self.PAD, y0, 100, self.LANE / 2), Qt.AlignLeft | Qt.AlignBottom, _("Résultat"))
        p.setFont(font(8.5)); p.setPen(QColor(DIM))
        p.drawText(QRectF(self.PAD, y0 + self.LANE / 2, 100, self.LANE / 2), Qt.AlignLeft | Qt.AlignTop,
                   fmt_t(self.target["speed"] and sel / self.target["speed"] * self.target["rep"]))
        mid = y0 + self.LANE / 2
        hmax = self.LANE / 2 - 9
        # longueur d'origine en pointillés, pour comparer
        orig_w = W * sel / ref
        pen = QPen(QColor(255, 255, 255, 50), 1); pen.setStyle(Qt.DashLine)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(x0, mid - hmax - 3, orig_w, 2 * hmax + 6), 4, 4)
        out_w = max(4.0, W * out / ref)
        step = 3
        n = max(1, int(out_w // step))
        env = self._envelope(max(64, int(W)))
        L = len(env)
        ia, ib = int(self.a * L), max(int(self.a * L) + 1, int(self.b * L))
        seg = env[ia:ib]
        flip = self.shown["flip"]
        head = None
        if self.out_pos is not None:
            head = x0 + out_w * self.out_pos
        p.setPen(Qt.NoPen)
        gain = self.shown["gain"]
        for i in range(n):
            f = ((i + 0.5) / n * rep) % 1.0          # répétition : la sélection revient plusieurs fois
            # inversion : on lit la sélection à l'envers (animée par flip)
            fr = f if flip >= 0 else 1 - f
            v = float(seg[min(len(seg) - 1, int(fr * len(seg)))]) if len(seg) else 0.0
            t = self.a * self.dur + fr * sel
            g = self._gain_at(t)
            x = x0 + i * step + 1
            clip = v * gain > 1.02
            h = max(1.2, v * hmax * g * gain * abs(flip) * self._pulse(x, head))
            h = min(h, hmax + 3)
            done = head is not None and x <= head
            p.setBrush(QColor(OK) if done else QColor(WARN if clip else ACCENT))
            p.drawRoundedRect(QRectF(x - 1, mid - h, 2, 2 * h), 1, 1)
        if head is not None:
            p.setPen(QPen(QColor(OK), 2)); p.drawLine(QPointF(head, mid - hmax - 4), QPointF(head, mid + hmax + 4))

    def _paint_live(self, p, top, bot, mid, hmax, step, n):
        lv = self.live[-n:]
        acc = QColor(ACCENT)
        p.setPen(Qt.NoPen)
        for i, v in enumerate(lv):
            x = self.PAD + i * step + 1
            h = max(1.5, min(1.0, float(v)) * hmax)
            c = QColor(acc)
            if i >= len(lv) - 3:
                c = QColor(OK)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x - 1, mid - h, 2, 2 * h), 1, 1)
        x = self.PAD + len(lv) * step + 2
        p.setPen(QPen(QColor(DANGER), 2)); p.drawLine(QPointF(x, top - 4), QPointF(x, bot + 4))


def fmt_t(s):
    return f"{int(s // 60)}:{s % 60:05.2f}"


# ---------------------------------------------------------------------------- découpe
class TrimDialog(BaseDialog):
    def __init__(self, win, fav):
        super().__init__(win, _("Éditer le son"), 900, 720, header=False)
        self.win, self.fav = win, fav
        arr = win.engine.load(fav["file"])
        self.full = arr
        mono = arr.mean(axis=1)
        self.wave = Waveform(mono, result_lane=True)
        self.wave.setMinimumHeight(140 + Waveform.LANE + 10)     # tient dans un écran de 768 px de haut
        tr = fav.get("trim")
        if tr:
            self.wave.a = min(1.0, max(0.0, tr[0] / self.wave.dur))
            self.wave.b = min(1.0, max(self.wave.a, (tr[1] or self.wave.dur) / self.wave.dur))
        body = QVBoxLayout(); body.setContentsMargins(28, 22, 28, 18); body.setSpacing(12)
        # en-tête : titre + nom du son, fermer
        top = QHBoxLayout()
        tv = QVBoxLayout(); tv.setSpacing(2)
        tv.addWidget(lbl(_("Éditer le son"), 14, QFont.Bold))
        tv.addWidget(lbl(fav["name"], 9.5, color=MUTED))
        top.addLayout(tv); top.addStretch(1)
        dl = Button(_("Télécharger en MP3"), "download", "ghost"); dl.clicked.connect(self.download)
        dl.setToolTip(_("Enregistre le son retouché sur ton ordinateur"))
        top.addWidget(dl, 0, Qt.AlignTop); top.addSpacing(6)
        x = Button("", "close", "ghost"); x.setFixedSize(32, 32); x.clicked.connect(self.reject)
        top.addWidget(x, 0, Qt.AlignTop)
        body.addLayout(top)
        body.addWidget(lbl(_("Glisse les poignées pour choisir le début et la fin du son."), 9, color=DIM))
        body.addWidget(self.wave, 1)
        # début / fin / durée
        stats = QHBoxLayout(); stats.setSpacing(8)
        self.st_a, self.st_b, self.st_d = (self._stat(stats, t) for t in (_("Début"), _("Fin"), _("Durée")))
        stats.addStretch(1)
        self.st_o = lbl("", 9, color=DIM); stats.addWidget(self.st_o)
        body.addLayout(stats)
        # retouches
        from dsp import PRESETS
        from engine import EDIT_SPEEDS
        ed = dict(fav.get("edits") or {})
        card = QFrame(); card.setObjectName("card")
        g = QGridLayout(card); g.setContentsMargins(18, 12, 18, 12); g.setHorizontalSpacing(28); g.setVerticalSpacing(8)
        g.addWidget(lbl(_("Retouches"), 10.5, QFont.DemiBold), 0, 0, 1, 2)

        def row(text, w, r, c, stretch=False):
            h = QHBoxLayout(); h.setSpacing(10)
            l_ = lbl(text, 9.5, color=MUTED); l_.setFixedWidth(92); h.addWidget(l_)
            h.addWidget(w, 1 if stretch else 0)
            if not stretch:
                h.addStretch(1)
            g.addLayout(h, r, c)
        self.fade_in = ParamSlider(_("Fondu début"), 0, 3, ed.get("fade_in", 0), lambda v: f"{v:.1f} s", default=0, step=0.1)
        self.fade_out = ParamSlider(_("Fondu fin"), 0, 5, ed.get("fade_out", 0), lambda v: f"{v:.1f} s", default=0, step=0.1)
        self.pitch = ParamSlider(_("Hauteur"), -12, 12, ed.get("pitch", 0),
                                 lambda v: (f"{v:+.0f} " + _("demi-tons")) if round(v) else _("normale"), default=0, step=1)
        self.pitch.setToolTip(_("Plus grave ou plus aigu, sans changer la vitesse"))
        self.gain_db = ParamSlider(_("Volume"), -24, 12, ed.get("gain_db", 0), lambda v: f"{v:+.1f} dB" if abs(v) >= 0.05 else "0 dB",
                                   default=0, step=0.5)
        for sl in (self.fade_in, self.fade_out, self.pitch, self.gain_db):
            sl.valueChanged.connect(lambda _v: self._changed())
        g.addWidget(self.fade_in, 1, 0); g.addWidget(self.fade_out, 1, 1)
        g.addWidget(self.pitch, 2, 1); g.addWidget(self.gain_db, 3, 0)
        self._speeds = list(EDIT_SPEEDS)
        sp = ed.get("speed", 1.0)
        self.speed = Segmented([f"x{v:g}" for v in self._speeds], self._speeds.index(sp) if sp in self._speeds else 2)
        self.speed.changed.connect(lambda _i: self._changed())
        install_reset(self.speed, self._speeds.index(1.0), lambda i: self.speed.setIndex(i, emit=True), "x1")
        row(_("Vitesse"), self.speed, 2, 0)
        self.normalize = Toggle(bool(ed.get("normalize")))
        self.normalize.setToolTip(_("Met le son au bon niveau d'un clic (ni trop fort, ni trop faible)"))
        self.normalize.toggled.connect(lambda _on: self._changed())
        row(_("Normaliser"), self.normalize, 3, 1)
        self.voice_fx = QComboBox(); self.voice_fx.addItem(_("Aucun effet"), None)
        for n in PRESETS:
            if n != "Naturelle":
                self.voice_fx.addItem(_(n), n)
        i = self.voice_fx.findData(ed.get("voice"))
        self.voice_fx.setCurrentIndex(max(0, i)); self.voice_fx.setMinimumHeight(34)
        self.voice_fx.currentIndexChanged.connect(lambda _i: self._changed())
        row(_("Effet voix"), self.voice_fx, 4, 0, stretch=True)
        self.sound_fx = QComboBox(); self.sound_fx.setMinimumHeight(34)
        for key, text in ((None, _("Aucun")), ("echo", _("Écho")), ("reverb", _("Réverbération")), ("hall", _("Cathédrale")),
                          ("phone", _("Téléphone")), ("radio", _("Vieille radio")), ("bass", _("Bass boost")),
                          ("earrape", _("Earrape (saturé)"))):
            self.sound_fx.addItem(text, key)
        self.sound_fx.setCurrentIndex(max(0, self.sound_fx.findData(ed.get("fx"))))
        self.sound_fx.currentIndexChanged.connect(lambda _i: self._changed())
        row(_("Effet de son"), self.sound_fx, 4, 1, stretch=True)
        self._repeats = [1, "stutter", 2, 3, 4]
        rp = ed.get("repeat", 1)
        self.repeat = Segmented(["x1", _("Stutter"), "x2", "x3", "x4"], self._repeats.index(rp) if rp in self._repeats else 0)
        self.repeat.changed.connect(lambda _i: self._changed())
        install_reset(self.repeat, 0, lambda i: self.repeat.setIndex(i, emit=True), "x1")
        row(_("Répéter"), self.repeat, 5, 0)
        self.reverse = Toggle(bool(ed.get("reverse")))
        self.reverse.toggled.connect(lambda _on: self._changed())
        row(_("À l'envers"), self.reverse, 5, 1)
        g.setColumnStretch(0, 1); g.setColumnStretch(1, 1)
        body.addWidget(card)
        self.lay.addLayout(body, 1)
        # pied : annuler / rétablir et actions à gauche, valider à droite
        self.b_undo = Button("", "undo", "ghost"); self.b_undo.setFixedSize(36, 36); self.b_undo.clicked.connect(self.undo)
        self.b_undo.setToolTip(_("Annuler (Ctrl+Z)"))
        self.b_redo = Button("", "redo", "ghost"); self.b_redo.setFixedSize(36, 36); self.b_redo.clicked.connect(self.redo)
        self.b_redo.setToolTip(_("Rétablir (Ctrl+Y)"))
        b1 = Button(_("Écouter"), "play", "ghost"); b1.clicked.connect(self.preview)
        b2 = Button(_("Couper les blancs"), "sparkles", "ghost"); b2.clicked.connect(self.auto)
        b2.setToolTip(_("Retire le silence au début et à la fin"))
        b3 = Button("", "refresh", "ghost"); b3.setFixedSize(36, 36); b3.clicked.connect(self.reset)
        b3.setToolTip(_("Réinitialiser"))
        cancel = Button(_("Annuler"), None, "ghost"); cancel.clicked.connect(self.reject)
        dup = Button(_("Nouveau son"), "plus", "ghost"); dup.clicked.connect(self.save_as_new)
        dup.setToolTip(_("Ajoute cette version comme un nouveau son, et garde l'original tel quel"))
        ok = Button(_("Appliquer"), "check", "primary"); ok.clicked.connect(self.save)
        foot = QFrame(); foot.setObjectName("dlgfoot")
        fh = QHBoxLayout(foot); fh.setContentsMargins(24, 14, 24, 14); fh.setSpacing(10)
        fh.addWidget(self.b_undo); fh.addWidget(self.b_redo); fh.addSpacing(4)
        for b_ in (b3, b1, b2):
            fh.addWidget(b_)
        fh.addStretch(1); fh.addWidget(cancel); fh.addWidget(dup); fh.addWidget(ok)
        self.lay.addWidget(foot)
        from PySide6.QtGui import QShortcut, QKeySequence
        QShortcut(QKeySequence.Undo, self, activated=self.undo)
        QShortcut(QKeySequence.Redo, self, activated=self.redo)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, activated=self.redo)
        self._hist, self._hpos, self._restoring = [], -1, False
        self._hist_timer = QTimer(self, singleShot=True, interval=350, timeout=self._push_state)
        self.wave.changed.connect(self._changed)
        self._t0 = None
        self.timer = QTimer(self, interval=30, timeout=self._tick)
        self._live_timer = QTimer(self, singleShot=True, interval=140, timeout=self._live_update)
        self._upd(animate=False)
        self._push_state()

    def _stat(self, row, title):
        f = QFrame(); f.setObjectName("card")
        h = QHBoxLayout(f); h.setContentsMargins(12, 6, 12, 6); h.setSpacing(8)
        h.addWidget(lbl(title, 9, color=MUTED))
        v = QLabel(); v.setFont(font(10, QFont.DemiBold)); v.setStyleSheet(f"color:{TEXT};")
        h.addWidget(v)
        row.addWidget(f)
        return v

    def _sel(self):
        d = self.wave.dur
        return self.wave.a * d, self.wave.b * d

    def edits(self):
        from boomsyfile import clean_edits
        return clean_edits({"fade_in": round(self.fade_in.value(), 1), "fade_out": round(self.fade_out.value(), 1),
                            "speed": self._speeds[self.speed.index], "reverse": self.reverse.isChecked(),
                            "voice": self.voice_fx.currentData(), "pitch": round(self.pitch.value()),
                            "gain_db": round(self.gain_db.value(), 1), "normalize": self.normalize.isChecked(),
                            "fx": self.sound_fx.currentData(), "repeat": self._repeats[self.repeat.index]})

    def _lane_gain(self):
        """Hauteur des barres de la piste « Résultat » : volume et normalisation."""
        g = 10 ** (self.gain_db.value() / 20)
        if self.normalize.isChecked():
            env = self.wave._envelope(512)
            seg = env[int(self.wave.a * 512):max(int(self.wave.a * 512) + 1, int(self.wave.b * 512))]
            g *= 1.0 / max(0.05, float(seg.max()) if len(seg) else 1.0)
        return g

    def _lane_repeat(self):
        rp = self._repeats[self.repeat.index]
        if rp == "stutter":
            sel = max(1e-3, (self.wave.b - self.wave.a) * self.wave.dur)
            return 1.0 + 3 * max(0.06, min(0.22, sel / 6)) / sel
        return float(rp)

    def _changed(self):
        self._upd()
        if not self._restoring:
            self._hist_timer.start()
        if self.timer.isActive() and self._t0:
            self._live_timer.start()          # un son joue : on l'entend changer tout de suite

    def _live_update(self):
        """Pendant l'écoute : recalcule le son avec les nouveaux réglages et reprend au même endroit."""
        if not (self.timer.isActive() and self._t0):
            return
        t0, a0, b0, sp0, rev0 = self._t0
        frac = min(0.999, (time.perf_counter() - t0) / max(1e-3, (b0 - a0) / sp0))
        a, b = self._sel()
        ed = self.edits()
        gain = self.fav.get("gain", 1.0)
        self._live_gen = getattr(self, "_live_gen", 0) + 1
        gen = self._live_gen

        def job():
            from engine import render_sound
            try:
                x = render_sound(self.full, (a, b), ed, gain)
            except Exception:
                logging.getLogger("boomsy").warning("Aperçu en direct impossible", exc_info=True)
                return

            def play():
                if gen != self._live_gen or not self.isVisible() or not len(x):
                    return
                start = int(frac * len(x))
                self.win.engine.stop_key("__trim", fade=False)
                self.win.engine.play_array(np.ascontiguousarray(x[start:]), 1.0, "__trim", monitor_only=True)
                out = len(x) / SR
                self._t0 = (time.perf_counter() - frac * out, a, b, max(1e-3, (b - a) / out),
                            bool((ed or {}).get("reverse")))
                if not self.timer.isActive():
                    self.timer.start()
            self.win.ui(play)
        self.win.bg(job)

    def _upd(self, animate=True):
        if hasattr(self, "repeat"):
            self.wave.set_edits(self.fade_in.value(), self.fade_out.value(), self._speeds[self.speed.index],
                                self.reverse.isChecked(), animate=animate, gain=self._lane_gain(), repeat=self._lane_repeat())
        a, b = self._sel()
        self.st_a.setText(fmt_t(a)); self.st_b.setText(fmt_t(b)); self.st_d.setText(fmt_t(b - a))
        self.st_o.setText(_("Original : {o}", o=fmt_t(self.wave.dur)))

    # --- annuler / rétablir
    def _state(self):
        return (round(self.wave.a, 5), round(self.wave.b, 5), round(self.fade_in.value(), 2), round(self.fade_out.value(), 2),
                self.speed.index, self.reverse.isChecked(), self.voice_fx.currentIndex(), round(self.pitch.value()),
                round(self.gain_db.value(), 1), self.normalize.isChecked(), self.sound_fx.currentIndex(), self.repeat.index)

    def _push_state(self):
        st = self._state()
        if self._hist and self._hist[self._hpos] == st:
            return
        del self._hist[self._hpos + 1:]
        self._hist.append(st)
        self._hpos = len(self._hist) - 1
        self._upd_undo()

    def _upd_undo(self):
        self.b_undo.setEnabled(self._hpos > 0)
        self.b_redo.setEnabled(self._hpos < len(self._hist) - 1)

    def _apply_state(self, st):
        self._restoring = True
        try:
            (self.wave.a, self.wave.b, fi, fo, spi, rev, vi, pt, gd, nm, fxi, rpi) = st
            self.fade_in.setValue(fi, emit=False); self.fade_out.setValue(fo, emit=False)
            self.pitch.setValue(pt, emit=False); self.gain_db.setValue(gd, emit=False)
            self.speed.setIndex(spi); self.repeat.setIndex(rpi)
            self.reverse.setCheckedSilent(rev); self.normalize.setCheckedSilent(nm)
            for cb, i in ((self.voice_fx, vi), (self.sound_fx, fxi)):
                cb.blockSignals(True); cb.setCurrentIndex(i); cb.blockSignals(False)
            self.wave.update(); self._upd()
        finally:
            self._restoring = False
        self._upd_undo()

    def undo(self):
        self._hist_timer.stop()
        self._push_state()                 # un réglage en cours compte comme une étape
        if self._hpos > 0:
            self._hpos -= 1
            self._apply_state(self._hist[self._hpos])

    def redo(self):
        if self._hpos < len(self._hist) - 1:
            self._hpos += 1
            self._apply_state(self._hist[self._hpos])

    def preview(self):
        a, b = self._sel()
        self.win.engine.stop_key("__trim")
        ed = self.edits()
        self.win.bg(lambda: self.win.engine.play(self.fav["file"], self.fav.get("gain", 1.0), "__trim", (a, b),
                                                  monitor_only=True, edits=ed))
        sp = ((ed or {}).get("speed", 1.0) or 1.0) / self._lane_repeat()
        self._t0 = (time.perf_counter(), a, b, sp, bool((ed or {}).get("reverse")))
        self.timer.start()

    def _tick(self):
        if not self._t0:
            return
        t0, a, b, sp, rev = self._t0
        out = (b - a) / sp
        frac = (time.perf_counter() - t0) / max(out, 1e-3)
        if frac >= 1.0:
            self.wave.play_pos = self.wave.out_pos = None
            self.timer.stop()
        else:
            rf = (frac * self._lane_repeat()) % 1.0          # position dans la sélection (elle se répète)
            src = b - rf * (b - a) if rev else a + rf * (b - a)
            self.wave.play_pos = src / self.wave.dur
            self.wave.out_pos = frac
        self.wave.update()

    def auto(self):
        mono = np.abs(self.wave.data)
        thr = max(mono.max() * 0.02, 1e-4)
        idx = np.flatnonzero(mono > thr)
        if idx.size:
            pad = int(0.02 * SR)
            self.wave.a = max(0, idx[0] - pad) / len(mono)
            self.wave.b = min(len(mono), idx[-1] + pad) / len(mono)
            self.wave.update(); self._changed()

    def download(self):
        """Télécharge le son tel qu'il est réglé dans l'éditeur (découpe + retouches) en .mp3."""
        from PySide6.QtWidgets import QFileDialog
        from PySide6.QtCore import QStandardPaths
        from engine import export_mp3
        base = "".join(c for c in (self.fav.get("name") or "son") if c not in '\\/:*?"<>|').strip() or "son"
        folder = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or os.path.expanduser("~")
        path, _f = QFileDialog.getSaveFileName(self, _("Télécharger en MP3"), os.path.join(folder, base + ".mp3"),
                                               _("Son MP3 (*.mp3)"))
        if not path:
            return
        if not path.lower().endswith(".mp3"):
            path += ".mp3"
        a, b = self._sel()
        try:
            export_mp3(path, self.full, (a, b), self.edits(), self.fav.get("gain", 1.0))
        except Exception as ex:
            logging.getLogger("boomsy").warning("Export MP3 impossible : %s", ex)
            self.win.toast(_("Impossible d'enregistrer le MP3 : {e}", e=ex), True)
            return
        self.win.toast(_("Son enregistré : {n}", n=os.path.basename(path)))

    def reset(self):
        self._apply_state((0.0, 1.0, 0.0, 0.0, self._speeds.index(1.0), False, 0, 0, 0.0, False, 0, 0))
        self.wave.set_view(0.0, 1.0)
        self._push_state()

    def save_as_new(self):
        """Ajoute la version retouchée comme un nouveau son (même fichier, autres réglages) ; l'original ne change pas."""
        import copy
        a, b = self._sel()
        new = copy.deepcopy(self.fav)
        new["id"] = uuid.uuid4().hex[:10]
        for k in ("hotkey", "pad_bind", "pinned", "plays", "last_played"):
            new.pop(k, None)
        new["name"] = _("{n} (variante)", n=self.fav.get("name") or _("Son"))
        if a < 0.005 and b > self.wave.dur - 0.005:
            new.pop("trim", None)
        else:
            new["trim"] = [round(a, 3), round(b, 3)]
        ed = self.edits()
        if ed:
            new["edits"] = ed
        else:
            new.pop("edits", None)
        favs = self.win.cfg["favorites"]
        i = next((k for k, f in enumerate(favs) if f is self.fav), len(favs) - 1)
        favs.insert(i + 1, new)
        self.win.save_later(); self.win.refresh_board()
        self.win.toast(_("« {n} » ajouté au board", n=new["name"]))
        self.win.engine.stop_key("__trim")
        super().reject()          # l'original reste tel quel

    def save(self):
        a, b = self._sel()
        if a < 0.005 and b > self.wave.dur - 0.005:
            self.fav.pop("trim", None)
        else:
            self.fav["trim"] = [round(a, 3), round(b, 3)]
        ed = self.edits()
        if ed:
            self.fav["edits"] = ed
        else:
            self.fav.pop("edits", None)
        self.win.engine.stop_key("__trim")
        self.accept()

    def reject(self):
        self.win.engine.stop_key("__trim")
        super().reject()


# ---------------------------------------------------------------------------- enregistreur
def folder_combo(combo, win, current=None):
    """Liste des dossiers du board, avec « + Nouveau dossier… » à la fin (crée le dossier sans quitter la fenêtre)."""
    def fill(sel):
        combo.blockSignals(True)
        combo.clear()
        for n in win.folder_names():
            combo.addItem(n, n)
        combo.addItem(icon("plus", MUTED, 14), _("Nouveau dossier…"), "__new")
        i = combo.findData(sel)
        combo.setCurrentIndex(i if i >= 0 else 0)
        combo.blockSignals(False)
        combo._last = combo.currentData()

    def picked(i):
        if combo.itemData(i) != "__new":
            combo._last = combo.itemData(i)
            return
        name = win.new_folder(switch=False, parent=combo.window())
        fill(name or combo._last)
    fill(current)
    combo.activated.connect(picked)
    return combo


class RecordDialog(BaseDialog):
    MAX = 60
    MAX_PC = 120

    def __init__(self, win, source=0):
        super().__init__(win, _("Enregistrer un son"), 680, 540)
        self.win = win
        self.audio = None
        self.cap = None                      # capture du son du PC en cours
        self.src = Segmented([_("Mon micro"), _("Son du PC")], 0)
        self.src.changed.connect(self._set_source)
        srow = QHBoxLayout(); srow.addWidget(self.src); srow.addStretch(1)
        self.lay.addLayout(srow)
        self.intro = lbl("", 9.5, color=MUTED, wrap=True)
        self.lay.addWidget(self.intro)
        top = QHBoxLayout(); top.setSpacing(14)
        self.rec_btn = Button(_("Enregistrer"), "mic", "danger"); self.rec_btn.setMinimumHeight(48); self.rec_btn.setMinimumWidth(190)
        self.rec_btn.clicked.connect(self.toggle)
        top.addWidget(self.rec_btn)
        self.timer_lbl = lbl("0:00.00", 18, QFont.Black)
        top.addWidget(self.timer_lbl)
        top.addStretch(1)
        tv = QVBoxLayout(); tv.setSpacing(2)
        row_ = QHBoxLayout()
        self.fx_lbl = lbl(_("Avec mes effets voix"), 9.5, QFont.DemiBold); row_.addWidget(self.fx_lbl)
        self.fx_t = Toggle(True); row_.addWidget(self.fx_t); tv.addLayout(row_)
        self.meter = Meter(); self.meter.setFixedWidth(200); tv.addWidget(self.meter)
        top.addLayout(tv)
        self.lay.addLayout(top)
        self.wave = Waveform(); self.wave.editable = False
        self.wave.set_live([])
        self.lay.addWidget(self.wave, 1)
        f = QHBoxLayout(); f.setSpacing(8)
        self.name = QLineEdit(); self.name.setPlaceholderText(_("Nom du son"))
        f.addWidget(self.name, 1)
        self.folder = QComboBox(); self.folder.setMinimumWidth(180)
        folder_combo(self.folder, win, win.current_folder_for_new())
        f.addWidget(self.folder)
        self.lay.addLayout(f)
        row = QHBoxLayout()
        self.b_play = Button(_("Écouter"), "play", "ghost"); self.b_play.clicked.connect(self.preview); self.b_play.setEnabled(False)
        row.addWidget(self.b_play); row.addStretch(1)
        self.b_add = Button(_("Ajouter au board"), "plus", "primary"); self.b_add.clicked.connect(self.add); self.b_add.setEnabled(False)
        row.addWidget(self.b_add)
        self.lay.addLayout(row)
        self.t0 = None
        self.timer = QTimer(self, interval=40, timeout=self._tick)
        self._set_source(source)
        self.src.setIndex(source)

    @property
    def pc(self):
        return self.src.index == 1

    @property
    def recording(self):
        return self.t0 is not None

    def _set_source(self, i):
        if self.recording:
            self._stop()
        pc = i == 1
        self.intro.setText(_("Capture ce que tu entends sur ton PC : une vidéo YouTube, un jeu, un pote en vocal… et garde-le comme un son.")
                           if pc else _("Enregistre une phrase, un cri, une imitation… et ajoute-la à ton board comme n'importe quel son."))
        self.fx_lbl.setVisible(not pc); self.fx_t.setVisible(not pc)
        self.rec_btn.setIcon(icon("monitor" if pc else "mic", "#ffffff", 18))
        self.timer_lbl.setFont(font(18, QFont.Black)); self.timer_lbl.setStyleSheet(f"color:{TEXT};")
        self.timer_lbl.setText("0:00.00")
        ok = True
        if pc:
            from pccapture import available
            if not available():
                ok, msg = False, _("Capture du son du PC indisponible sur cet ordinateur")
        elif self.win.engine.mic_stream is None:
            ok, msg = False, _("Choisis ton micro dans Réglages")
        self.rec_btn.setEnabled(ok)
        if not ok:
            self.timer_lbl.setFont(font(10, QFont.DemiBold))
            self.timer_lbl.setStyleSheet(f"color:{WARN};")
            self.timer_lbl.setText(msg)

    def toggle(self):
        if not self.recording:
            self._levels, self._ci, self._acc = [], 0, []
            if self.pc:
                from pccapture import PcCapture
                self.cap = PcCapture(self.MAX_PC)
                if not self.cap.start():
                    self.win.toast(_("Capture du son du PC impossible : {e}", e=self.cap.error or "?"), True)
                    self.cap = None
                    return
                uisounds.pause(True)        # sinon la capture enregistrerait les sons de l'interface
            else:
                uisounds.play("enreg-debut")
                self.win.engine.start_recording(self.fx_t.isChecked())
            self.wave.set_live([])
            # pendant une nouvelle prise, on ne peut ni écouter ni ajouter l'ancienne
            self.b_play.setEnabled(False); self.b_add.setEnabled(False)
            self.t0 = time.perf_counter()
            self.rec_btn.setText(_("Arrêter"))
            self.rec_btn.setIcon(icon("stop", "#ffffff", 18))
            self.timer.start()
        else:
            self._stop()

    def _stop(self):
        self.timer.stop()
        self.t0 = None
        if self.cap is not None:
            y = self.cap.stop()             # stéréo, blancs déjà retirés
            self.cap = None
            uisounds.pause(False)
        else:
            y = self.win.engine.stop_recording()
            # coupe les blancs au début et à la fin
            a = np.abs(y)
            idx = np.flatnonzero(a > max(a.max() * 0.03, 1e-4)) if len(a) else np.array([])
            if idx.size:
                y = y[max(0, idx[0] - 2400):min(len(y), idx[-1] + 4800)]
        uisounds.play("enreg-fin")
        self.rec_btn.setText(_("Recommencer"))
        self.rec_btn.setIcon(icon("monitor" if self.pc else "mic", "#ffffff", 18))
        self.audio = y
        self.wave.set_data(y.mean(axis=1) if y.ndim == 2 else y)
        ok = len(y) > SR * 0.1
        self.b_play.setEnabled(ok); self.b_add.setEnabled(ok)
        if self.pc and len(y) and not ok:
            self.win.toast(_("Aucun son capté : lance une vidéo ou un jeu pendant l'enregistrement"), True)
        if not self.name.text():
            self.name.setText((_("Son du PC {n}") if self.pc else _("Ma voix {n}")).format(n=time.strftime("%H%M%S")))

    LIVE_BLOCK = SR // 25        # une barre toutes les 40 ms de voix

    def _tick(self):
        el = time.perf_counter() - self.t0
        self.timer_lbl.setText(fmt_t(el))
        if self.cap is not None:
            self.meter.setLevel(self.cap.peak)
            chunks = self.cap.chunks
        else:
            self.meter.setLevel(self.win.engine.mic_out_peak)
            chunks = self.win.engine.rec_chunks
        # forme d'onde qui se dessine pendant qu'on parle
        new = chunks[self._ci:]
        self._ci += len(new)
        for c in new:
            self._acc.append(c)
            if sum(len(x) for x in self._acc) >= self.LIVE_BLOCK:
                blk = np.concatenate(self._acc); self._acc = []
                for i in range(0, len(blk) - self.LIVE_BLOCK + 1, self.LIVE_BLOCK):
                    pk = float(np.abs(blk[i:i + self.LIVE_BLOCK]).max())
                    self._levels.append(min(1.0, pk * 1.4))
        self.wave.set_live(self._levels)
        if self.cap is not None and not self.cap.running:
            if self.cap.error:
                self.win.toast(_("Capture du son du PC impossible : {e}", e=self.cap.error), True)
            self._stop()
        elif el >= (self.MAX_PC if self.cap is not None else self.MAX):
            self._stop()

    def _stereo(self):
        y = self.audio
        return (y if y.ndim == 2 else np.repeat(y[:, None], 2, axis=1)).astype(np.float32)

    def preview(self):
        if self.audio is not None:
            self.win.engine.stop_key("__rec")
            self.win.engine.play_array(self._stereo(), 1.0, "__rec", monitor_only=True)

    def add(self):
        from paths import SOUNDS_DIR
        pre = "pc" if self.audio.ndim == 2 else "voix"
        path = os.path.join(SOUNDS_DIR, f"{pre}_{uuid.uuid4().hex[:8]}.wav")
        os.makedirs(SOUNDS_DIR, exist_ok=True)
        sf.write(path, self.audio, SR, subtype="PCM_16")
        default = _("Son du PC") if pre == "pc" else _("Ma voix")
        self.win.add_local_sound(path, self.name.text().strip() or default, self.folder.currentText())
        self.accept()

    def _cleanup(self):
        self.timer.stop()
        if self.cap is not None:
            self.cap.stop(); self.cap = None
            uisounds.pause(False)
        if self.win.engine.rec_on:
            self.win.engine.stop_recording()
        self.win.engine.stop_key("__rec")

    def accept(self):
        self._cleanup()
        super().accept()

    def reject(self):
        self._cleanup()
        super().reject()


# ---------------------------------------------------------------------------- texte -> voix
class TTSDialog(BaseDialog):
    def __init__(self, win):
        super().__init__(win, _("Texte → voix"), 680, 520)
        self.win = win
        self.sig = Sig()
        self.sig.done.connect(self._ready)
        self.sig.fail.connect(self._failed)
        self.cache_key, self.audio = None, None
        self.pending = None
        self.lay.addWidget(lbl(_("Tape une phrase : Boomsy la prononce directement dans le vocal, avec l'effet de ton choix."), 9.5, color=MUTED, wrap=True))
        self.text = QTextEdit(); self.text.setPlaceholderText(_("Salut les gars, c'est le démon de la partie…"))
        self.text.setStyleSheet(f"QTextEdit{{background:{SURFACE2}; border:1px solid {BORDER}; border-radius:12px; padding:10px; color:{TEXT};}}")
        self.text.setFont(font(11))
        self.lay.addWidget(self.text, 1)
        g = QHBoxLayout(); g.setSpacing(10)
        v1 = QVBoxLayout(); v1.addWidget(lbl(_("VOIX"), 8, QFont.Bold, DIM))
        self.voice = QComboBox(); self.voice.addItem(_("Chargement des voix…")); self.voice.setMinimumWidth(230)
        v1.addWidget(self.voice); g.addLayout(v1)
        v2 = QVBoxLayout(); v2.addWidget(lbl(_("EFFET"), 8, QFont.Bold, DIM))
        self.effect = QComboBox()
        from dsp import PRESETS
        self.effect.addItem(_("Aucun effet"), None)
        self.effect.addItem(_("Mon effet voix actuel"), "__current")
        for n in PRESETS:
            if n != "Naturelle":
                self.effect.addItem(_(n), n)
        v2.addWidget(self.effect); g.addLayout(v2)
        v3 = QVBoxLayout(); v3.addWidget(lbl(_("VITESSE"), 8, QFont.Bold, DIM))
        self.rate = QSlider(Qt.Horizontal); self.rate.setRange(-6, 6); self.rate.setValue(0); self.rate.setFixedWidth(130)
        install_reset(self.rate, 0, text="0")
        v3.addWidget(self.rate); g.addLayout(v3)
        self.lay.addLayout(g)
        self.status = lbl("", 9, color=MUTED, wrap=True)
        self.lay.addWidget(self.status)
        row = QHBoxLayout(); row.setSpacing(8)
        b1 = Button(_("Écouter"), "headphones", "ghost"); b1.clicked.connect(lambda: self.go("preview"))
        b2 = Button(_("Ajouter au board"), "plus", "ghost"); b2.clicked.connect(lambda: self.go("add"))
        b3 = Button(_("Dire dans le vocal"), "play", "primary"); b3.clicked.connect(lambda: self.go("say"))
        row.addWidget(b1); row.addWidget(b2); row.addStretch(1); row.addWidget(b3)
        self.lay.addLayout(row)
        self.btns = (b1, b2, b3)
        threading.Thread(target=self._load_voices, daemon=True).start()

    def _load_voices(self):
        try:
            import tts
            vs = tts.list_all_voices()
            self.sig.done.emit(("voices", vs))
        except Exception as ex:
            logging.getLogger("boomsy").warning("Voix SAPI indisponibles", exc_info=True)
            self.sig.fail.emit(_("Synthèse vocale Windows indisponible : {e}", e=ex))

    def _key(self):
        return (self.text.toPlainText().strip(), self.voice.currentData(), self.rate.value(), self.effect.currentData())

    def go(self, action):
        k = self._key()
        if not k[0]:
            self.status.setText(_("Écris d'abord une phrase."))
            return
        if k == self.cache_key and self.audio is not None:
            self._act(action)
            return
        self.pending = action
        for b in self.btns:
            b.setEnabled(False)
        self.status.setText(_("Génération de la voix…"))
        eff = k[3]
        params = None
        if eff == "__current":
            params = self.win.cfg["fx"] if self.win.engine.fx.enabled else None
        elif eff:
            from dsp import merged_preset
            params = merged_preset(eff)

        def job():
            try:
                import tts
                from engine import decode_file
                from dsp import render
                path = tts.synthesize(k[0], k[1], k[2])
                st = decode_file(path, True)
                mono = st.mean(axis=1)
                if params:
                    mono = render(mono, params)
                    pk = float(np.abs(mono).max()) or 1.0
                    mono = mono * min(1.0, 0.9 / pk)
                self.sig.done.emit(("audio", (k, mono.astype(np.float32))))
            except Exception as ex:
                logging.getLogger("boomsy").error("Texte → voix en erreur", exc_info=True)
                self.sig.fail.emit(_("Impossible de générer la voix : {e}", e=ex))
        threading.Thread(target=job, daemon=True).start()

    def _ready(self, payload):
        kind, data = payload
        if kind == "voices":
            self.voice.clear()
            if not data:
                self.voice.addItem(_("Voix par défaut de Windows"), None)
            for vid, n, c in data:
                self.voice.addItem(f"{n}  ({c})", vid)
            if any(v[0].startswith("winrt:") for v in data):
                self.voice.setToolTip(_("★ : voix modernes de Windows 10/11, plus naturelles"))
            return
        k, mono = data
        self.cache_key, self.audio = k, mono
        for b in self.btns:
            b.setEnabled(True)
        self.status.setText(_("Prêt — {d} s", d=f"{len(mono) / SR:.1f}"))
        if self.pending:
            self._act(self.pending)
            self.pending = None

    def _failed(self, msg):
        for b in self.btns:
            b.setEnabled(True)
        self.status.setText(f"<span style='color:{DANGER}'>{msg}</span>")

    def _act(self, action):
        st = np.repeat(self.audio[:, None], 2, axis=1).astype(np.float32)
        e = self.win.engine
        if action == "preview":
            e.stop_key("__tts"); e.play_array(st, 1.0, "__tts", monitor_only=True)
        elif action == "say":
            e.stop_key("__tts"); e.play_array(st, 1.0, "__tts")
            self.status.setText(_("Envoyé dans le vocal ✓"))
        elif action == "add":
            from paths import SOUNDS_DIR
            path = os.path.join(SOUNDS_DIR, f"tts_{uuid.uuid4().hex[:8]}.wav")
            sf.write(path, self.audio, SR, subtype="PCM_16")
            name = self.cache_key[0][:40]
            self.win.add_local_sound(path, name, self.win.current_folder_for_new())
            self.status.setText(_("Ajouté au board ✓"))


# ---------------------------------------------------------------------------- VB-Cable
class VBCableDialog(BaseDialog):
    def __init__(self, win):
        super().__init__(win, _("Installer VB-Cable"), 620, 430)
        self.win = win
        self.sig = Sig()
        self.sig.prog.connect(self._prog)
        self.sig.done.connect(self._done)
        self.sig.fail.connect(self._fail)
        self.lay.addWidget(lbl(_("VB-Cable est un câble audio virtuel gratuit : c'est grâce à lui que tes amis entendent tes sons et ta voix modifiée dans le chat vocal."), 10.5, wrap=True))
        self.lay.addWidget(lbl(_("Boomsy peut le télécharger depuis le site officiel de VB-Audio et lancer son installation pour toi :"), 9.5, color=MUTED, wrap=True))
        steps = lbl(_("1. Clique sur « Installer automatiquement » et accepte la demande de Windows<br>"
                      "2. Dans la fenêtre VB-Cable, clique sur <b>Install Driver</b><br>"
                      "3. <b>Redémarre ton PC</b> : Boomsy détectera le câble tout seul"), 10, wrap=True)
        steps.setTextFormat(Qt.RichText)
        self.lay.addWidget(steps)
        self.bar = QProgressBar(); self.bar.setRange(0, 1000); self.bar.setTextVisible(False); self.bar.hide()
        self.lay.addWidget(self.bar)
        self.status = lbl(_("VB-Cable est un logiciel de VB-Audio Software (<a href='https://www.vb-cable.com'>www.vb-cable.com</a>). « VB-CABLE is a donationware, all participations are welcome » : il est gratuit, et les dons à VB-Audio sont les bienvenus."), 8.5, color=DIM, wrap=True)
        self.status.setTextFormat(Qt.RichText)
        self.status.setOpenExternalLinks(True)
        self.lay.addWidget(self.status)
        self.lay.addStretch(1)
        row = QHBoxLayout()
        b1 = Button(_("Site de VB-Audio"), "link", "ghost"); b1.clicked.connect(lambda: webbrowser.open("https://vb-audio.com/Cable/"))
        row.addWidget(b1); row.addStretch(1)
        self.go = Button(_("Installer automatiquement"), "power", "primary"); self.go.clicked.connect(self.start)
        row.addWidget(self.go)
        self.lay.addLayout(row)

    def start(self):
        if os.name != "nt":
            self._fail(_("Disponible uniquement sous Windows."))
            return
        self.go.setEnabled(False)
        self.bar.show()
        self.status.setText(_("Téléchargement depuis vb-audio.com…"))

        def job():
            try:
                import vbcable
                p = vbcable.download(lambda a, b: self.sig.prog.emit(a, b))
                self.sig.prog.emit(-1, 0)
                vbcable.verify(p)
                vbcable.launch(p)
                self.sig.done.emit(p)
            except Exception as ex:
                logging.getLogger("boomsy").error("Installation de VB-Cable en erreur", exc_info=True)
                self.sig.fail.emit(str(ex))
        threading.Thread(target=job, daemon=True).start()

    def _prog(self, a, b):
        if a < 0:
            self.bar.setValue(1000)
            self.status.setText(_("Vérification de la signature…"))
        elif b:
            self.bar.setValue(int(1000 * a / b))

    def _done(self, p):
        self.status.setText(f"<span style='color:{OK}'>" + _("Installation lancée : clique sur « Install Driver », puis redémarre ton PC.") + "</span>")
        self.go.setText(_("Terminé"))
        self.go.setEnabled(True)
        self.go.clicked.disconnect()
        self.go.clicked.connect(self.accept)

    def _fail(self, msg):
        self.go.setEnabled(True)
        self.bar.hide()
        self.status.setText(f"<span style='color:{DANGER}'>{msg}</span>")


# ---------------------------------------------------------------------------- apparence d'un son
EMOJIS = ["😂", "🤣", "😱", "😡", "😭", "💀", "🔥", "💯", "👏", "🎉", "🥁", "🎺",
          "🎵", "🎸", "📯", "🚨", "💥", "⚡", "👻", "🤖", "👽", "🐐", "🐸", "🦆",
          "🍆", "🤡", "🗿", "🫡", "👀", "❤️", "✅", "❌", "⏰", "🏆", "🎮", "🔫"]


class _Swatch(QAbstractButton):
    def __init__(self, colors, parent=None):
        super().__init__(parent)
        self.colors = colors
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(34, 34)

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        if self.colors is None:
            p.setPen(QPen(QColor(MUTED), 1.5)); p.setBrush(QColor(SURFACE2))
            p.drawEllipse(r)
            p.drawLine(QPointF(r.left() + 6, r.bottom() - 6), QPointF(r.right() - 6, r.top() + 6))
        else:
            p.setPen(Qt.NoPen); p.setBrush(QColor(self.colors[1])); p.drawEllipse(r)
        if self.isChecked():
            p.setPen(QPen(QColor("#ffffff"), 2)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(QRectF(self.rect()).adjusted(1, 1, -1, -1))


class LookDialog(BaseDialog):
    """Couleur d'un son, avec aperçu du pad."""

    def __init__(self, win, fav, auto_color):
        super().__init__(win, _("Apparence du son"), 560, 340)
        self.fav = fav
        self.auto_color = auto_color
        self.emoji = fav.get("emoji")
        self.color = fav.get("color")
        self.preview = Pad(fav.get("name", ""), self._colors(), fav.get("hotkey"), "board")
        self.preview.setFixedSize(220, 110)
        self.preview.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.lay.addWidget(self.preview, 0, Qt.AlignHCenter)

        self._emoji_btns = []
        self.custom = QLineEdit()      # l'emoji n'est plus réglable ici (style sobre) : on garde celui du son
        self.lay.addWidget(lbl(sentence(_("COULEUR")), 9, QFont.DemiBold, MUTED))
        crow = QHBoxLayout(); crow.setSpacing(4)
        self._swatches = []
        auto = _Swatch(None); auto.setToolTip(_("Automatique"))
        auto.clicked.connect(lambda: self._set_color(None)); crow.addWidget(auto)
        self._swatches.append((None, auto))
        for i, c in enumerate(PAD_GRADIENTS):
            sw = _Swatch(c); sw.clicked.connect(lambda _c=False, k=i: self._set_color(k)); crow.addWidget(sw)
            self._swatches.append((i, sw))
        crow.addStretch(1)
        self.lay.addLayout(crow)
        self.lay.addStretch(1)
        btns = QHBoxLayout(); btns.addStretch(1)
        c = Button(_("Annuler"), None, "ghost"); c.clicked.connect(self.reject)
        ok = Button(_("Appliquer"), None, "primary"); ok.clicked.connect(self.accept)
        btns.addWidget(c); btns.addWidget(ok)
        self.lay.addLayout(btns)
        self._sync()

    def _colors(self):
        return PAD_GRADIENTS[self.color] if self.color is not None else self.auto_color

    def _set_emoji(self, e, from_field=False):
        self.emoji = e
        if not from_field:
            self.custom.setText(e if e and e not in EMOJIS else "")
        self._sync()

    def _set_color(self, k):
        self.color = k
        self._sync()

    def _sync(self):
        for em, b in self._emoji_btns:
            b.setChecked(em == self.emoji)
        for k, sw in self._swatches:
            sw.setChecked(k == self.color)
        self.preview.colors = self._colors()
        self.preview.update()

    def accept(self):
        self.fav["emoji"] = self.emoji
        self.fav["color"] = self.color
        super().accept()
