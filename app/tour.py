"""Visite guidée du premier lancement : quelques bulles qui montrent les zones clés de Boomsy."""
from PySide6.QtCore import Qt, QRectF, QPointF, QRect, Signal
from PySide6.QtGui import QPainter, QColor, QPainterPath, QPen, QFont, QFontMetrics
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame

from i18n import _
from widgets import SURFACE2, BORDER, TEXT, MUTED, DIM, ACCENT, font, Button


class TourOverlay(QWidget):
    """Assombrit la fenêtre, découpe un trou autour de la zone montrée et affiche une bulle d'explication.

    steps : liste de (fonction qui renvoie le widget à montrer, titre, texte)."""
    finished = Signal()

    BUBBLE_W = 340

    def __init__(self, win, steps):
        super().__init__(win)
        self.win, self.steps, self.i = win, steps, 0
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setGeometry(win.rect())
        self.bubble = QFrame(self); self.bubble.setObjectName("tourbubble")
        self.bubble.setStyleSheet(f"QFrame#tourbubble{{background:{SURFACE2}; border:1px solid #3a3f4a; border-radius:12px;}}"
                                  "QLabel{background:transparent; border:none;}")
        self.bubble.setFixedWidth(self.BUBBLE_W)
        bl = QVBoxLayout(self.bubble); bl.setContentsMargins(18, 16, 18, 14); bl.setSpacing(6)
        self.step_lbl = QLabel(); self.step_lbl.setFont(font(8.5, QFont.DemiBold)); self.step_lbl.setStyleSheet(f"color:{ACCENT};")
        self.title = QLabel(); self.title.setFont(font(11.5, QFont.Bold)); self.title.setStyleSheet(f"color:{TEXT};")
        self.text = QLabel(); self.text.setFont(font(9.5)); self.text.setStyleSheet(f"color:{MUTED};")
        self.text.setWordWrap(True)
        bl.addWidget(self.step_lbl); bl.addWidget(self.title); bl.addWidget(self.text)
        row = QHBoxLayout(); row.setContentsMargins(0, 8, 0, 0); row.setSpacing(8)
        self.skip = Button(_("Passer"), None, "flat"); self.skip.clicked.connect(self.finish)
        self.prev = Button(_("Retour"), None, "ghost"); self.prev.clicked.connect(lambda: self.show_step(self.i - 1))
        self.next = Button(_("Suivant"), None, "primary"); self.next.clicked.connect(self._next)
        row.addWidget(self.skip); row.addStretch(1); row.addWidget(self.prev); row.addWidget(self.next)
        bl.addLayout(row)
        win.installEventFilter(self)
        self.show_step(0)

    # --- navigation
    def _next(self):
        if self.i >= len(self.steps) - 1:
            self.finish()
        else:
            self.show_step(self.i + 1)

    def show_step(self, i):
        self.i = max(0, min(len(self.steps) - 1, i))
        _getter, title, text = self.steps[self.i]
        self.step_lbl.setText(_("Étape {i} sur {n}", i=self.i + 1, n=len(self.steps)))
        self.title.setText(title)
        self.text.setText(text)
        self.prev.setVisible(self.i > 0)
        self.next.setText(_("Terminer") if self.i == len(self.steps) - 1 else _("Suivant"))
        self.bubble.adjustSize()
        self._place()
        self.show(); self.raise_()
        self.update()

    def finish(self):
        self.win.removeEventFilter(self)
        self.hide()
        self.finished.emit()
        self.deleteLater()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.finish()
        elif e.key() in (Qt.Key_Right, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self._next()
        elif e.key() == Qt.Key_Left:
            self.show_step(self.i - 1)

    def eventFilter(self, obj, ev):
        if obj is self.win and ev.type() == ev.Type.Resize:
            self.setGeometry(self.win.rect())
            self._place()
        return False

    # --- géométrie
    def _target(self):
        try:
            ws = self.steps[self.i][0]()
        except Exception:
            ws = None
        ws = [w for w in (ws if isinstance(ws, (list, tuple)) else [ws]) if w is not None and w.isVisible()]
        if not ws:
            return QRectF()
        r = QRectF()
        for w in ws:
            tl = w.mapTo(self.win, w.rect().topLeft())
            r = r.united(QRectF(tl.x(), tl.y(), w.width(), w.height())) if not r.isNull() else QRectF(tl.x(), tl.y(), w.width(), w.height())
        return r.adjusted(-6, -6, 6, 6)

    def _place(self):
        t = self._target()
        b = self.bubble
        b.adjustSize()
        bw, bh = b.width(), b.height()
        W, H = self.width(), self.height()
        if t.isNull():
            x, y = (W - bw) / 2, (H - bh) / 2
        elif t.bottom() + 14 + bh < H - 10:           # en dessous
            x, y = t.center().x() - bw / 2, t.bottom() + 14
        elif t.top() - 14 - bh > 10:                  # au-dessus
            x, y = t.center().x() - bw / 2, t.top() - 14 - bh
        else:                                         # à gauche
            x, y = t.left() - 14 - bw, t.center().y() - bh / 2
        x = max(12, min(W - bw - 12, x)); y = max(12, min(H - bh - 12, y))
        b.move(int(x), int(y))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath(); path.addRect(QRectF(self.rect()))
        t = self._target()
        if not t.isNull():
            hole = QPainterPath(); hole.addRoundedRect(t, 10, 10)
            path = path.subtracted(hole)
        p.fillPath(path, QColor(0, 0, 0, 165))
        if not t.isNull():
            p.setPen(QPen(QColor(ACCENT), 2)); p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(t, 10, 10)

    def mousePressEvent(self, e):
        e.accept()          # bloque les clics derrière la visite


def board_tour_steps(win):
    nav = win.nav
    return [
        (lambda: nav.button(0), _("Mon board"),
         _("Tes sons, prêts à partir dans le chat vocal. Clique sur un son pour le jouer, Maj+clic pour l'écouter seul. Les flèches du clavier et Entrée marchent aussi.")),
        (lambda: nav.button(1), _("Explorer"),
         _("Des milliers de sons. Laisse la souris sur un son pour l'écouter dans ton casque, "
           "puis clique sur « Ajouter au board ».")),
        (lambda: nav.button(2), _("Studio voix"),
         _("Change ta voix en direct pour tes amis : démon, robot, auto-tune, anti-bruit…")),
        (lambda: [win.dot_discord, win.dot_mic, win.dot_fx], _("État de Boomsy"),
         _("Ces pastilles montrent si le chat vocal, ton micro et les effets sont prêts. Clique dessus pour régler.")),
        (lambda: win.player_bar, _("Barre de lecture"),
         _("Règle le volume pour tes amis, pour toi et pour ta voix. Le bouton rond coupe tous les sons.")),
    ]
