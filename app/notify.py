# -*- coding: utf-8 -*-
"""Notifications de Boomsy : une petite carte en bas à droite de l'écran, aux couleurs de l'app.

Remplace les bulles de Windows (QSystemTrayIcon.showMessage), qui ne peuvent pas être stylées.
La carte ne prend pas le focus : elle ne dérange pas un jeu en cours."""
from PySide6.QtCore import Qt, QTimer, QRectF, QElapsedTimer
from PySide6.QtGui import QPainter, QColor, QPen, QFont
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QApplication

from i18n import _
from splash import draw_pix
from widgets import SURFACE2, BORDER, TEXT, MUTED, DIM, ACCENT, OK, WARN, DANGER, font, icon_pixmap, Button

KINDS = {"info": ("info", ACCENT), "update": ("download", ACCENT), "ok": ("check", OK),
         "warn": ("alert", WARN), "error": ("alert", DANGER)}


class Notification(QWidget):
    W = 380

    def __init__(self, title, body="", kind="info", actions=(), timeout=8000, on_click=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setFixedWidth(self.W)
        self.kind = kind if kind in KINDS else "info"
        self.timeout = max(0, int(timeout))
        self.on_click = on_click
        self._clock = QElapsedTimer()
        v = QVBoxLayout(self); v.setContentsMargins(16, 12, 12, 16); v.setSpacing(8)
        hd = QHBoxLayout(); hd.setSpacing(8)
        logo = QWidget(); logo.setFixedSize(16, 16)
        logo.paintEvent = lambda e, w=logo: self._paint_logo(w)
        hd.addWidget(logo)
        app = QLabel("Boomsy"); app.setFont(font(8.5, QFont.DemiBold)); app.setStyleSheet(f"color:{MUTED};")
        hd.addWidget(app)
        when = QLabel("•  " + _("maintenant")); when.setFont(font(8.5)); when.setStyleSheet(f"color:{DIM};")
        hd.addWidget(when); hd.addStretch(1)
        x = QLabel(); x.setPixmap(icon_pixmap("close", MUTED, 14)); x.setCursor(Qt.PointingHandCursor)
        x.mousePressEvent = lambda e: self.close()
        hd.addWidget(x)
        v.addLayout(hd)
        row = QHBoxLayout(); row.setSpacing(12)
        ic = QWidget(); ic.setFixedSize(32, 32)
        ic.paintEvent = lambda e, w=ic: self._paint_icon(w)
        row.addWidget(ic, 0, Qt.AlignTop)
        col = QVBoxLayout(); col.setSpacing(3)
        t = QLabel(title); t.setFont(font(10.5, QFont.Bold)); t.setWordWrap(True); t.setStyleSheet(f"color:{TEXT};")
        col.addWidget(t)
        if body:
            b = QLabel(body); b.setFont(font(9)); b.setWordWrap(True); b.setStyleSheet(f"color:{MUTED};")
            col.addWidget(b)
        if actions:
            ar = QHBoxLayout(); ar.setSpacing(8); ar.setContentsMargins(0, 6, 0, 0)
            for i, (txt, fn) in enumerate(actions):
                bt = Button(txt, None, "primary" if i == 0 else "ghost", size=9)
                bt.setMinimumHeight(32)
                bt.clicked.connect(lambda _c=False, f=fn: (self.close(), f() if f else None))
                ar.addWidget(bt)
            ar.addStretch(1)
            col.addLayout(ar)
        row.addLayout(col, 1)
        v.addLayout(row)
        self.adjustSize()
        self._timer = QTimer(self, interval=40, timeout=self._tick)

    def _paint_logo(self, w):
        p = QPainter(w)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_pix(p, "logo_S.png", QRectF(-1, -1, 18, 18))

    def _paint_icon(self, w):
        name, col = KINDS[self.kind]
        p = QPainter(w)
        p.setRenderHint(QPainter.Antialiasing)
        c = QColor(col); c.setAlpha(36)
        p.setPen(Qt.NoPen); p.setBrush(c)
        p.drawEllipse(QRectF(0, 0, 32, 32))
        p.drawPixmap(8, 8, icon_pixmap(name, QColor(col).name(), 16))

    def popup(self):
        scr = QApplication.primaryScreen()
        if scr is not None:
            g = scr.availableGeometry()
            self.move(g.right() - self.width() - 16, g.bottom() - self.height() - 16)
        self.show()
        self.raise_()
        if self.timeout:
            self._clock.start()
            self._timer.start()
        return self

    def _tick(self):
        if self.underMouse():
            self._clock.restart()       # pas de fermeture pendant que la souris est dessus
        if self._clock.elapsed() >= self.timeout:
            self._timer.stop()
            self.close()
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.on_click:
            fn = self.on_click
            self.close()
            fn()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.fillRect(self.rect(), QColor("#111318"))
        p.setPen(QPen(QColor("#2a2e37"), 1)); p.setBrush(Qt.NoBrush)
        p.drawRect(r)
        if self.timeout and self._clock.isValid():
            left = max(0.0, 1.0 - self._clock.elapsed() / self.timeout)
            p.setPen(Qt.NoPen); p.setBrush(QColor(ACCENT))
            p.drawRect(QRectF(1, self.height() - 3, (self.width() - 2) * left, 2))


def notify(title, body="", kind="info", actions=(), timeout=8000, on_click=None):
    return Notification(title, body, kind, actions, timeout, on_click).popup()
