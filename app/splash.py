# -*- coding: utf-8 -*-
"""Écran de chargement animé + éléments de marque QRN Systems."""
import math
import os
import sys
import time

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, QPropertyAnimation, QEasingCurve, Signal
from PySide6.QtGui import QPainter, QColor, QLinearGradient, QRadialGradient, QPen, QFont, QPainterPath, QFontMetrics, QImage, QPixmap
from PySide6.QtWidgets import QWidget, QApplication

from i18n import _
from widgets import font, ACCENT, ACCENT2, TEXT, MUTED, DIM

BRAND = "QRN Systems"
PRODUCT = "Boomsy"
YEAR = "2026"


def asset(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


_PIX = {}


def pix(name):
    if name not in _PIX:
        _PIX[name] = QPixmap(asset(name))
    return _PIX[name]


def scaled_pix(name, w, h, dpr=1.0):
    """Image réduite à la taille exacte en pixels de l'écran. Réduire un grand PNG au moment du dessin
    saute des pixels (contours crénelés) ; ici la réduction fait une vraie moyenne, une seule fois par taille."""
    size = (max(1, round(w * dpr)), max(1, round(h * dpr)))
    key = (name, *size, dpr)
    if key not in _PIX:
        pm = pix(name)
        if not pm.isNull():
            pm = QPixmap.fromImage(pm.toImage().convertToFormat(QImage.Format_ARGB32_Premultiplied)
                                   .scaled(*size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
            pm.setDevicePixelRatio(dpr)
        _PIX[key] = pm
    return _PIX[key]


def draw_pix(p, name, rect):
    dpr = p.device().devicePixelRatioF()
    pm = scaled_pix(name, rect.width(), rect.height(), dpr)
    if not pm.isNull():                                                # calée sur les pixels de l'écran : reste nette
        p.drawPixmap(QPointF(round(rect.x() * dpr) / dpr, round(rect.y() * dpr) / dpr), pm)


def wordmark_rect(x, y, h):
    pm = pix("wordmark.png")
    ratio = (pm.width() / pm.height()) if not pm.isNull() and pm.height() else 4.5
    return QRectF(x, y, h * ratio, h)


def paint_brand_text(p, x, y, size=8.5, color=MUTED):
    p.setPen(QColor(color))
    p.setFont(spaced("x", size, QFont.Bold, size * 0.4))
    p.drawText(QRectF(x, y, 400, size * 2.4), Qt.AlignLeft | Qt.AlignVCenter, "QRN SYSTEMS")


def spaced(text, size, weight=QFont.Bold, spacing=4.0):
    f = font(size, weight)
    f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    f.setCapitalization(QFont.AllUppercase)
    return f


def paint_qrn_mark(p, center, size, glow=0.0):
    """Monogramme QRN : losange à facettes + barre lumineuse."""
    cx, cy = center.x(), center.y()
    s = size / 2
    path = QPainterPath()
    path.moveTo(cx, cy - s)
    path.lineTo(cx + s, cy)
    path.lineTo(cx, cy + s)
    path.lineTo(cx - s, cy)
    path.closeSubpath()
    g = QLinearGradient(QPointF(cx - s, cy - s), QPointF(cx + s, cy + s))
    g.setColorAt(0, QColor(ACCENT2)); g.setColorAt(1, QColor(ACCENT))
    p.setPen(Qt.NoPen)
    if glow > 0:
        rg = QRadialGradient(center, size * 1.2)
        c = QColor(ACCENT); c.setAlpha(int(90 * glow))
        rg.setColorAt(0, c); rg.setColorAt(1, QColor(0, 0, 0, 0))
        p.setBrush(rg)
        p.drawEllipse(center, size * 1.2, size * 1.2)
    p.setBrush(g)
    p.drawPath(path)
    inner = QPainterPath()
    k = s * 0.46
    inner.moveTo(cx, cy - k); inner.lineTo(cx + k, cy); inner.lineTo(cx, cy + k); inner.lineTo(cx - k, cy); inner.closeSubpath()
    p.setBrush(QColor("#0c0d11"))
    p.drawPath(inner)
    p.setBrush(QColor(255, 255, 255, 230))
    p.drawRect(QRectF(cx + k * 0.15, cy + k * 0.15, s * 0.55, s * 0.14))


def paint_wordmark(p, x, y, height, color=TEXT, sub=MUTED):
    """Logo complet : monogramme + QRN + SYSTEMS. Retourne la largeur dessinée."""
    paint_qrn_mark(p, QPointF(x + height / 2, y + height / 2), height)
    p.setPen(QColor(color))
    f1 = spaced("QRN", height * 0.42, QFont.Black, height * 0.06)
    p.setFont(f1)
    fm = QFontMetrics(f1)
    tx = x + height + height * 0.35
    p.drawText(QRectF(tx, y - 2, 400, height * 0.62), Qt.AlignLeft | Qt.AlignVCenter, "QRN")
    p.setPen(QColor(sub))
    f2 = spaced("SYSTEMS", height * 0.2, QFont.DemiBold, height * 0.09)
    p.setFont(f2)
    p.drawText(QRectF(tx + 1, y + height * 0.55, 400, height * 0.4), Qt.AlignLeft | Qt.AlignVCenter, "SYSTEMS")
    return tx - x + max(fm.horizontalAdvance("QRN"), QFontMetrics(f2).horizontalAdvance("SYSTEMS"))


class Splash(QWidget):
    finished = Signal()
    W, H = 760, 440

    def __init__(self, version):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.SplashScreen)
        self.version = version
        self.setFixedSize(self.W, self.H)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.t0 = time.perf_counter()
        self.progress = 0.0
        self.target = 0.0
        self.status = "Initialisation…"
        self.static = False
        self._timer = QTimer(self, interval=16, timeout=self._step)
        self._timer.start()
        scr = QApplication.primaryScreen()
        if scr is not None:
            g = scr.availableGeometry()
            self.move(g.center().x() - self.W // 2, g.center().y() - self.H // 2)

    @staticmethod
    def _ease(k):
        return 1 - (1 - k) ** 3                                       # ease-out cubique

    def _progress_at(self, delay, dur):
        if self.static:
            return 1.0
        k = (time.perf_counter() - self.t0 - delay) / dur
        return max(0.0, min(1.0, k))

    def set_step(self, text, value):
        self.status = text
        self.target = max(self.target, value)

    def _step(self):
        self.progress += (self.target - self.progress) * 0.12
        self.update()

    def fade_out(self, then):
        self.anim = QPropertyAnimation(self, b"windowOpacity", self)
        self.anim.setDuration(320)
        self.anim.setStartValue(1.0); self.anim.setEndValue(0.0)
        self.anim.setEasingCurve(QEasingCurve.InCubic)
        self.anim.finished.connect(lambda: (self._timer.stop(), self.close(), then()))
        self.anim.start()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.W, self.H
        # fond uni (style sobre)
        p.fillRect(self.rect(), QColor("#0b0c10"))
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(0.5, 0.5, W - 1, H - 1))
        # crédit en haut à gauche, version en haut à droite
        paint_brand_text(p, 34, 28, 8.5, MUTED)
        p.setPen(QColor(DIM)); p.setFont(font(8))
        p.drawText(QRectF(34, 48, 300, 16), Qt.AlignLeft | Qt.AlignVCenter, _("présente"))
        p.setPen(QColor(MUTED))
        p.setFont(spaced("v", 8, QFont.DemiBold, 2))
        p.drawText(QRectF(W - 234, 28, 200, 20), Qt.AlignRight | Qt.AlignVCenter, _("VERSION {v}", v=self.version))
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        # une ligne s'étire depuis le centre, BOOMSY sort de la ligne vers le haut,
        # le slogan glisse de la ligne vers le bas, en fondu
        line_y = H * 0.56
        e = self._ease(self._progress_at(0.10, 0.55))
        if e > 0:
            half = (W * 0.30) * e
            g = QLinearGradient(QPointF(W / 2 - half, 0), QPointF(W / 2 + half, 0))
            c0 = QColor(ACCENT); c0.setAlpha(0)
            c1 = QColor(ACCENT); c1.setAlpha(230)
            g.setColorAt(0, c0); g.setColorAt(0.5, c1); g.setColorAt(1, c0)
            p.fillRect(QRectF(W / 2 - half, line_y - 1, half * 2, 2), g)
        wr = wordmark_rect(0, 0, 70)
        gap = 22
        k = self._ease(self._progress_at(0.50, 0.75))
        if k > 0:
            p.save()
            p.setClipRect(QRectF(0, 0, W, line_y - 1))                 # seulement au-dessus de la ligne
            wr.moveLeft(W / 2 - wr.width() / 2)
            wr.moveTop(line_y - gap - wr.height() + (1 - k) * (wr.height() + gap))
            p.setOpacity(k)
            draw_pix(p, "wordmark.png", wr)
            p.restore()
        k = self._ease(self._progress_at(0.70, 0.75))
        if k > 0:
            p.save()
            p.setClipRect(QRectF(0, line_y + 1, W, H))                 # seulement sous la ligne
            p.setOpacity(k)
            p.setPen(QColor(TEXT))
            p.setFont(spaced("x", 9, QFont.Bold, 4))
            p.drawText(QRectF(0, line_y + 18 - (1 - k) * 30, W, 22), Qt.AlignCenter,
                       _("SOUNDBOARD  •  STUDIO VOIX  •  CHAT VOCAL"))
            p.restore()
        # état du chargement
        p.setPen(QColor(MUTED))
        p.setFont(font(9))
        p.drawText(QRectF(0, H - 82, W, 20), Qt.AlignCenter, self.status)
        p.setPen(QColor(DIM))
        p.setFont(font(8))
        p.drawText(QRectF(0, H - 44, W, 16), Qt.AlignCenter, _("© {y} {b}. Logiciel libre (GPL v3).", y=YEAR, b=BRAND))
        # progression : une ligne fine tout en bas
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 14))
        p.drawRect(QRectF(1, H - 3, W - 2, 2))
        p.setBrush(QColor(ACCENT))
        p.drawRect(QRectF(1, H - 3, (W - 2) * self.progress, 2))
