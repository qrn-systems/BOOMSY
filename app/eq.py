"""Égaliseur du micro : courbe interactive, analyseur en direct, bandes réglables et presets."""
import copy
import math

import numpy as np
from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QPainterPath, QLinearGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QLabel

from i18n import _
from dsp import MIC_EQ_BANDS, MIC_EQ_PRESETS, DEFAULT_MIC_EQ, mic_eq_curve, mic_eq_preset, clean_mic_eq, SR
from widgets import (TEXT, MUTED, DIM, ACCENT, OK, font, Button, Toggle, ParamSlider, Chip, reset_menu)
from ui_tools import BaseDialog, lbl

FMIN, FMAX = 20.0, 20000.0
DB = 15.0
BAND_NAMES = ["Sub", "Basses", "Bas-médium", "Médium", "Présence", "Clarté", "Air"]


def fmt_hz(f):
    return f"{f / 1000:.1f} kHz".replace(".0 kHz", " kHz") if f >= 1000 else f"{f:.0f} Hz"


class EqCurve(QWidget):
    """Courbe de l'égaliseur : glisse un point (haut/bas = gain, gauche/droite = fréquence),
    molette = largeur (Q), double-clic ou clic droit = remettre à zéro."""
    changed = Signal()

    def __init__(self, eq, engine=None, parent=None):
        super().__init__(parent)
        self.eq = eq
        self.engine = engine
        self.setMinimumHeight(260)
        self.setMouseTracking(True)
        self._drag = None
        self._hover = None
        self._spec = None
        self.freqs = np.geomspace(FMIN, FMAX, 300)
        self.timer = QTimer(self, interval=50, timeout=self._spectrum)
        if engine is not None:
            self.timer.start()

    # --- repères
    def _plot(self):
        return QRectF(44, 14, self.width() - 58, self.height() - 40)

    def fx(self, f):
        r = self._plot()
        return r.left() + r.width() * math.log(f / FMIN) / math.log(FMAX / FMIN)

    def xf(self, x):
        r = self._plot()
        t = min(1.0, max(0.0, (x - r.left()) / r.width()))
        return FMIN * (FMAX / FMIN) ** t

    def fy(self, db):
        r = self._plot()
        return r.center().y() - (db / DB) * r.height() / 2

    def yd(self, y):
        r = self._plot()
        return max(-DB, min(DB, (r.center().y() - y) / (r.height() / 2) * DB))

    def _node(self, i):
        b = self.eq["bands"][i]
        return QPointF(self.fx(b["f"]), self.fy(b["g"]))

    def _hit(self, pos):
        best, bd = None, 14.0
        for i in range(len(MIC_EQ_BANDS)):
            d = (self._node(i) - pos).manhattanLength()
            if d < bd:
                best, bd = i, d
        return best

    # --- analyseur
    def _spectrum(self):
        if not self.isVisible() or self.engine is None:
            return
        x = getattr(self.engine, "mic_hist", None)
        if x is None or not len(x) or float(np.abs(x).max()) < 1e-5:
            self._spec = None if self._spec is None else self._spec * 0.8
            self.update()
            return
        w = np.hanning(len(x))
        sp = np.abs(np.fft.rfft(x * w)) / (len(x) / 4)
        fr = np.fft.rfftfreq(len(x), 1 / SR)
        db = 20 * np.log10(np.maximum(sp, 1e-7))
        v = np.interp(np.log(self.freqs), np.log(np.maximum(fr[1:], 1)), db[1:])
        self._spec = v if self._spec is None else np.maximum(v, self._spec * 1.0 - 1.5)
        self.update()

    # --- souris
    def mousePressEvent(self, e):
        i = self._hit(e.position())
        if e.button() == Qt.LeftButton and i is not None:
            self._drag = i
        elif e.button() == Qt.RightButton and i is not None:
            reset_menu(self, e.globalPosition().toPoint(), "0 dB", lambda: self.reset_band(i))

    def mouseDoubleClickEvent(self, e):
        i = self._hit(e.position())
        if i is not None:
            self.reset_band(i)

    def reset_band(self, i):
        spec = MIC_EQ_BANDS[i]
        self.eq["bands"][i] = {"f": spec[1], "g": 0.0, "q": spec[2]}
        self.update(); self.changed.emit()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            i = self._drag
            spec = MIC_EQ_BANDS[i]
            b = self.eq["bands"][i]
            b["f"] = round(min(spec[4], max(spec[3], self.xf(e.position().x()))), 0)
            b["g"] = round(self.yd(e.position().y()) * 2) / 2
            self.update(); self.changed.emit()
        else:
            h = self._hit(e.position())
            if h != self._hover:
                self._hover = h
                self.setCursor(Qt.SizeAllCursor if h is not None else Qt.ArrowCursor)
                self.update()

    def mouseReleaseEvent(self, e):
        self._drag = None

    def wheelEvent(self, e):
        i = self._hit(e.position())
        if i is None:
            e.ignore()
            return
        b = self.eq["bands"][i]
        # molette vers le haut : la courbe s'élargit (Q plus petit) ; vers le bas : elle se resserre
        b["q"] = round(min(4.0, max(0.3, b["q"] * (1 / 1.12 if e.angleDelta().y() > 0 else 1.12))), 2)
        self.update(); self.changed.emit()

    # --- dessin
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        R = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor("#23262e"), 1)); p.setBrush(QColor("#111318"))
        p.drawRoundedRect(R, 10, 10)
        r = self._plot()
        on = self.eq.get("on")
        # grille
        p.setFont(font(8))
        for f in (50, 100, 200, 500, 1000, 2000, 5000, 10000):
            x = self.fx(f)
            p.setPen(QPen(QColor("#1b1e25"), 1)); p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(QColor(DIM))
            p.drawText(QRectF(x - 30, r.bottom() + 4, 60, 16), Qt.AlignCenter, fmt_hz(f).replace(" ", ""))
        for db in (-12, -6, 0, 6, 12):
            y = self.fy(db)
            p.setPen(QPen(QColor("#262a33" if db == 0 else "#1b1e25"), 1))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(QColor(DIM))
            p.drawText(QRectF(4, y - 8, 36, 16), Qt.AlignRight | Qt.AlignVCenter, f"{db:+d}" if db else "0")
        # analyseur (ta voix en direct)
        if self._spec is not None:
            path = QPainterPath()
            path.moveTo(self.fx(self.freqs[0]), r.bottom())
            for f, v in zip(self.freqs, self._spec):
                y = r.bottom() - max(0.0, min(1.0, (v + 90) / 80)) * r.height()
                path.lineTo(self.fx(f), y)
            path.lineTo(self.fx(self.freqs[-1]), r.bottom()); path.closeSubpath()
            p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 16)); p.drawPath(path)
        # courbe
        resp = mic_eq_curve(self.eq, self.freqs)
        path = QPainterPath()
        for k, (f, v) in enumerate(zip(self.freqs, resp)):
            pt = QPointF(self.fx(f), self.fy(max(-DB, min(DB, float(v)))))
            if k == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
        col = QColor(ACCENT) if on else QColor(MUTED)
        fill = QPainterPath(path)
        fill.lineTo(self.fx(self.freqs[-1]), self.fy(0)); fill.lineTo(self.fx(self.freqs[0]), self.fy(0)); fill.closeSubpath()
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        c1 = QColor(col); c1.setAlpha(55); c2 = QColor(col); c2.setAlpha(8)
        g.setColorAt(0, c1); g.setColorAt(0.5, c2); g.setColorAt(1, c1)
        p.setPen(Qt.NoPen); p.setBrush(g); p.drawPath(fill)
        p.setPen(QPen(col, 2)); p.setBrush(Qt.NoBrush); p.drawPath(path)
        # coupe-bas
        if self.eq.get("hp", 0) >= 20:
            x = self.fx(self.eq["hp"])
            pen = QPen(QColor(255, 255, 255, 70), 1); pen.setStyle(Qt.DashLine)
            p.setPen(pen); p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        # points
        for i in range(len(MIC_EQ_BANDS)):
            pt = self._node(i)
            act = i in (self._hover, self._drag)
            p.setPen(QPen(QColor("#111318"), 2))
            p.setBrush(QColor(TEXT) if act else col)
            rad = 7 if act else 5.5
            p.drawEllipse(pt, rad, rad)
            p.setFont(font(7.5, QFont.Bold)); p.setPen(QColor("#111318") if act else QColor(TEXT))
            if act:
                b = self.eq["bands"][i]
                p.setFont(font(8.5, QFont.DemiBold)); p.setPen(QColor(TEXT))
                txt = f"{_(BAND_NAMES[i])}  {fmt_hz(b['f'])}  {b['g']:+.1f} dB  Q {b['q']:.2f}"
                tr = QRectF(pt.x() - 110, pt.y() - 30, 220, 18)
                tr.moveLeft(max(r.left(), min(r.right() - 220, tr.left())))
                p.drawText(tr, Qt.AlignCenter, txt)


class EqualizerDialog(BaseDialog):
    """Fenêtre « Égaliseur du micro »."""

    def __init__(self, win):
        super().__init__(win, _("Égaliseur du micro"), 920, 720, header=False)
        self.win = win
        self.eq = clean_mic_eq(win.cfg.get("mic_eq"))
        self._saved = copy.deepcopy(self.eq)
        body = QVBoxLayout(); body.setContentsMargins(28, 22, 28, 16); body.setSpacing(12)
        top = QHBoxLayout()
        tv = QVBoxLayout(); tv.setSpacing(2)
        tv.addWidget(lbl(_("Égaliseur du micro"), 14, QFont.Bold))
        tv.addWidget(lbl(_("Ajuste les basses, les médiums et les aigus de ta voix, avant les effets."), 9.5, color=MUTED))
        top.addLayout(tv); top.addStretch(1)
        top.addWidget(lbl(_("Activé"), 9.5, QFont.DemiBold, MUTED))
        self.on = Toggle(self.eq["on"]); self.on.toggled.connect(self._set_on)
        top.addWidget(self.on); top.addSpacing(10)
        x = Button("", "close", "ghost"); x.setFixedSize(32, 32); x.clicked.connect(self.reject)
        top.addWidget(x, 0, Qt.AlignTop)
        body.addLayout(top)
        # presets
        pr = QHBoxLayout(); pr.setSpacing(8)
        self.chips = {}
        for name in MIC_EQ_PRESETS:
            c = Chip(_(name)); c.clicked.connect(lambda _c=False, n=name: self.apply_preset(n))
            pr.addWidget(c); self.chips[name] = c
        pr.addStretch(1)
        body.addLayout(pr)
        self.curve = EqCurve(self.eq, win.engine)
        self.curve.changed.connect(self._curve_changed)
        body.addWidget(self.curve, 1)
        body.addWidget(lbl(_("Glisse les points • molette sur un point : plus large ou plus étroit • clic droit : remettre à zéro"),
                           8.5, color=DIM))
        # bandes
        card = QFrame(); card.setObjectName("card")
        g = QGridLayout(card); g.setContentsMargins(18, 12, 18, 12); g.setHorizontalSpacing(28); g.setVerticalSpacing(4)
        self.sliders = []
        for i, spec in enumerate(MIC_EQ_BANDS):
            name = f"{_(BAND_NAMES[i])} · {fmt_hz(spec[1])}"
            sl = ParamSlider(name, -DB, DB, self.eq["bands"][i]["g"], "{:+.1f} dB", default=0.0, step=0.5)
            sl.label_w = 150
            sl.valueChanged.connect(lambda v, k=i: self._band(k, v))
            self.sliders.append(sl)
            g.addWidget(sl, i // 2, i % 2)
        self.hp = ParamSlider(_("Coupe-bas"), 0, 300, self.eq["hp"],
                              lambda v: _("désactivé") if v < 20 else f"{v:.0f} Hz", default=0.0, step=5)
        self.hp.label_w = 150
        self.hp.setToolTip(_("Retire les grondements (souffle, bureau, clavier) sous cette fréquence"))
        self.hp.valueChanged.connect(self._hp)
        g.addWidget(self.hp, 3, 1)
        self.gain = ParamSlider(_("Volume"), -12, 12, self.eq["gain"], "{:+.1f} dB", default=0.0, step=0.5)
        self.gain.label_w = 150
        self.gain.valueChanged.connect(self._gain)
        g.addWidget(self.gain, 4, 0)
        body.addWidget(card)
        self.lay.addLayout(body, 1)
        foot = QFrame(); foot.setObjectName("dlgfoot")
        fh = QHBoxLayout(foot); fh.setContentsMargins(24, 14, 24, 14); fh.setSpacing(10)
        hear = Button(_("M'écouter"), "headphones", "ghost"); hear.setCheckable(True)
        hear.setChecked(bool(win.cfg.get("hear_self")))
        hear.setToolTip(_("Entends ta voix dans ton casque pour régler l'égaliseur"))
        hear.toggled.connect(lambda on: win.hear_toggle.setChecked(on) if hasattr(win, "hear_toggle") else None)
        rs = Button(_("Tout remettre à plat"), "refresh", "ghost"); rs.clicked.connect(lambda: self.apply_preset("Plat"))
        fh.addWidget(hear); fh.addWidget(rs); fh.addStretch(1)
        cancel = Button(_("Annuler"), None, "ghost"); cancel.clicked.connect(self.reject)
        ok = Button(_("Appliquer"), "check", "primary"); ok.clicked.connect(self.accept)
        fh.addWidget(cancel); fh.addWidget(ok)
        self.lay.addWidget(foot)
        self._sync_chips()

    # --- changements (en direct : on entend tout de suite)
    def _push(self, preset=False):
        if not preset:
            self.eq["preset"] = None
        self.win.engine.mic_eq.set_params(self.eq)
        self.curve.update()
        self._sync_chips()

    def _sync_chips(self):
        for n, c in self.chips.items():
            c.setChecked(self.eq.get("preset") == n)

    def _set_on(self, on):
        self.eq["on"] = bool(on)
        self._push(preset=True)

    def _band(self, i, v):
        self.eq["bands"][i]["g"] = float(v)
        if not self.eq["on"]:
            self.on.setCheckedSilent(True); self.eq["on"] = True
        self._push()

    def _hp(self, v):
        self.eq["hp"] = 0.0 if v < 20 else float(v)
        if not self.eq["on"] and v >= 20:
            self.on.setCheckedSilent(True); self.eq["on"] = True
        self._push()

    def _gain(self, v):
        self.eq["gain"] = float(v)
        self._push()

    def _curve_changed(self):
        for sl, b in zip(self.sliders, self.eq["bands"]):
            sl.setValue(b["g"], emit=False)
        if not self.eq["on"]:
            self.on.setCheckedSilent(True); self.eq["on"] = True
        self._push()

    def apply_preset(self, name):
        new = mic_eq_preset(name)
        self.eq.clear(); self.eq.update(new)
        for sl, b in zip(self.sliders, self.eq["bands"]):
            sl.setValue(b["g"], emit=False)
        self.hp.setValue(self.eq["hp"], emit=False)
        self.gain.setValue(self.eq["gain"], emit=False)
        self.on.setCheckedSilent(self.eq["on"])
        self._push(preset=True)

    # --- fermer
    def accept(self):
        self.win.cfg["mic_eq"] = copy.deepcopy(self.eq)
        self.win.save_later()
        if hasattr(self.win, "update_eq_button"):
            self.win.update_eq_button()
        self.curve.timer.stop()
        super().accept()

    def reject(self):
        self.win.engine.mic_eq.set_params(self._saved)      # annule les essais
        self.curve.timer.stop()
        super().reject()
