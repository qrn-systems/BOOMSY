# -*- coding: utf-8 -*-
"""Accès rapide : palette de commandes (Ctrl+K), mini-lecteur flottant au-dessus du jeu
et roue de sons (maintenir un raccourci, viser, relâcher)."""
import math
import unicodedata

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, Signal
from PySide6.QtGui import (QPainter, QColor, QFont, QPen, QCursor, QPainterPath, QLinearGradient, QKeySequence, QShortcut,
                           QFontMetrics)
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QLabel,
                               QApplication, QFrame)

from i18n import _
from widgets import (SURFACE, SURFACE2, SURFACE3, BORDER, TEXT, MUTED, DIM, ACCENT, ACCENT2, PAD_GRADIENTS,
                     font, emoji_font, icon, Pad, FlowGrid, fade_window_in, ANIM_FAST)


def _norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def match_score(query, text):
    """Score de correspondance (plus petit = meilleur), None si `text` ne correspond pas.
    Tous les mots de la recherche doivent apparaître ; un début de mot compte plus qu'un milieu."""
    q = _norm(query).split()
    if not q:
        return 0
    t = _norm(text)
    words = t.split()
    score = 0
    for w in q:
        pos = t.find(w)
        if pos < 0:
            return None
        score += 0 if any(x.startswith(w) for x in words) else 2
        score += pos / 100.0
    return score


class Command:
    __slots__ = ("kind", "title", "run", "hint", "emoji")

    def __init__(self, kind, title, run, hint="", emoji=None):
        self.kind, self.title, self.run, self.hint, self.emoji = kind, title, run, hint, emoji


def build_commands(win):
    """Tout ce qu'on peut lancer depuis la palette : sons, voix, pages, actions."""
    from dsp import PRESETS
    cmds = []
    for fav in win.cfg["favorites"]:
        cmds.append(Command(_("Son"), fav["name"], lambda f=fav: win.play_fav(f),
                            (fav.get("hotkey") or "").upper(), fav.get("emoji")))
    names = [n for n in PRESETS] + [n for n in win.cfg.get("user_presets", {}) if n not in PRESETS]
    for n in names:
        cmds.append(Command(_("Voix"), _(n) if n in PRESETS else n, lambda nm=n: win._hotkey_preset(nm),
                            (win.cfg.get("preset_hotkeys", {}).get(n) or "").upper()))
    for c in win.cfg.get("combos", []):
        cmds.append(Command(_("Combo"), c["name"], lambda cc=c: win.combo_runner.run(cc), (c.get("hotkey") or "").upper()))
    for i, t in enumerate((_("Mon board"), _("Explorer"), _("Studio voix"), _("Réglages"), _("Convertir"))):
        cmds.append(Command(_("Aller à"), t, lambda k=i: (win.show_from_tray(), win.go(k))))
    hk = win.cfg["hotkeys"]
    for title, fn, key in ((_("Couper tous les sons"), win.stop_all, "stop"),
                           (_("Couper / réactiver mon micro"), win.toggle_mic, "mute"),
                           (_("Activer / désactiver les effets voix"), lambda: win.set_fx_enabled(not win.engine.fx.enabled), "fx"),
                           (_("Jouer un son au hasard"), win.play_random, "random"),
                           (_("Mini-lecteur"), win.toggle_mini, "mini"),
                           (_("Garder les 30 dernières secondes (replay)"), win.save_replay, "replay"),
                           (_("Mes statistiques"), lambda: __import__("profiles").StatsDialog(win).exec(), None),
                           (_("Configurer Boomsy pour ton chat vocal"), lambda: win.open_setup(0), None),
                           (_("Tester : mes amis m'entendent ?"), lambda: win.open_setup(3), None)):
        cmds.append(Command(_("Action"), title, fn, (hk.get(key) or "").upper() if key else ""))
    return cmds


def filter_commands(cmds, query, limit=60):
    if not query.strip():
        return cmds[:limit]
    scored = []
    for i, c in enumerate(cmds):
        s = match_score(query, c.title)
        if s is not None:
            scored.append((s, i, c))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [c for _s, _i, c in scored[:limit]]


class _Popup(QFrame):
    """Fenêtre flottante sans bordure, aux couleurs de Boomsy."""

    def __init__(self, parent=None, flags=Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint):
        super().__init__(parent, flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.body = QFrame(self)
        self.body.setObjectName("quickbody")
        self.body.setStyleSheet(f"QFrame#quickbody{{background:{SURFACE}; border:1px solid #2a2e37; border-radius:12px;}}")
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0); outer.addWidget(self.body)
        self.lay = QVBoxLayout(self.body); self.lay.setContentsMargins(14, 14, 14, 14); self.lay.setSpacing(10)

    def showEvent(self, e):
        super().showEvent(e)
        fade_window_in(self, ANIM_FAST)

    def _search_box(self, placeholder):
        q = QLineEdit(); q.setPlaceholderText(placeholder); q.setFixedHeight(44); q.setFont(font(11))
        q.setStyleSheet("QLineEdit{min-height:42px;}")
        q.addAction(icon("search", MUTED, 18), QLineEdit.LeadingPosition)
        return q


# ------------------------------------------------------------------ palette de commandes
class CommandPalette(_Popup):
    def __init__(self, win):
        super().__init__(win, Qt.Popup | Qt.FramelessWindowHint)
        self.win = win
        self.setFixedSize(620, 440)
        self.q = self._search_box(_("Jouer un son, changer de voix, aller dans une page…"))
        self.q.textChanged.connect(self._fill)
        self.q.installEventFilter(self)
        self.lay.addWidget(self.q)
        self.list = QListWidget()
        self.list.setStyleSheet(
            f"QListWidget{{background:transparent; border:none; outline:none;}}"
            f"QListWidget::item{{padding:9px 10px; border-radius:6px; color:{TEXT};}}"
            f"QListWidget::item:selected{{background:{SURFACE3};}}")
        self.list.setFont(font(10.5))
        self.list.itemActivated.connect(self._run_item)
        self.list.itemClicked.connect(self._run_item)
        self.lay.addWidget(self.list, 1)
        hint = QLabel(_("↑↓ pour choisir • Entrée pour lancer • Échap pour fermer"))
        hint.setFont(font(8.5)); hint.setStyleSheet(f"color:{DIM};")
        self.lay.addWidget(hint)
        self.cmds = []

    def open(self):
        self.cmds = build_commands(self.win)
        self.q.clear()
        self._fill("")
        g = self.win.geometry()
        self.move(g.center().x() - self.width() // 2, g.top() + 110)
        self.show(); self.raise_(); self.activateWindow()
        self.q.setFocus()

    def _fill(self, text=None):
        self.list.clear()
        for c in filter_commands(self.cmds, self.q.text()):
            label = f"{c.emoji}  {c.title}" if c.emoji else c.title
            it = QListWidgetItem(f"{c.kind}  ·  {label}" + (f"      {c.hint}" if c.hint else ""))
            it.setData(Qt.UserRole, c)
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def eventFilter(self, obj, ev):
        if obj is self.q and ev.type() == ev.Type.KeyPress:
            k = ev.key()
            if k in (Qt.Key_Down, Qt.Key_Up):
                r = self.list.currentRow() + (1 if k == Qt.Key_Down else -1)
                if self.list.count():
                    self.list.setCurrentRow(max(0, min(self.list.count() - 1, r)))
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                it = self.list.currentItem()
                if it:
                    self._run_item(it)
                return True
            if k == Qt.Key_Escape:
                self.hide()
                return True
        return super().eventFilter(obj, ev)

    def _run_item(self, it):
        c = it.data(Qt.UserRole)
        self.hide()
        if c:
            c.run()


# ------------------------------------------------------------------ mini-lecteur
class MiniPlayer(_Popup):
    """Petite fenêtre toujours au premier plan : recherche + sons épinglés / récents.
    Pratique avec un jeu en « plein écran fenêtré » ou sur un deuxième écran."""

    def __init__(self, win):
        super().__init__(None)
        self.win = win
        self.setWindowTitle("Boomsy mini")
        self.resize(340, 540)
        self.lay.setContentsMargins(0, 0, 0, 0); self.lay.setSpacing(0)
        head = QFrame(); head.setStyleSheet(f"QFrame{{border:none; border-bottom:1px solid {BORDER};}}")
        top = QHBoxLayout(head); top.setContentsMargins(14, 10, 10, 10); top.setSpacing(8)
        logo = QWidget(); logo.setFixedSize(96, 24)
        logo.paintEvent = lambda e, w_=logo: self._paint_logo(w_)
        top.addWidget(logo); top.addStretch(1)
        self.voice = QLabel(""); self.voice.setFont(font(8.5, QFont.DemiBold))
        self.voice.setStyleSheet(f"color:{TEXT}; background:{SURFACE2}; border:1px solid {BORDER}; border-radius:6px; padding:3px 8px;")
        top.addWidget(self.voice)
        self.voice.hide()
        from widgets import Button, Segmented
        close = Button("", "close", "ghost"); close.setFixedSize(30, 30); close.clicked.connect(self.hide)
        top.addWidget(close)
        self.lay.addWidget(head)
        mid = QVBoxLayout(); mid.setContentsMargins(12, 12, 12, 8); mid.setSpacing(10)
        self.q = self._search_box(_("Chercher dans mon board…"))
        self.q.setMinimumHeight(38)
        self.q.textChanged.connect(lambda _t: self.refresh())
        self.q.returnPressed.connect(self._play_first)
        mid.addWidget(self.q)
        self.filter = Segmented([_("Tous"), _("Épinglés"), _("Récents")], 0)
        self.filter.changed.connect(lambda _i: self.refresh())
        mid.addWidget(self.filter)
        self.grid = FlowGrid(min_w=2000, row_h=40, gap=4)
        mid.addWidget(self.grid)
        mid.addStretch(1)
        self.lay.addLayout(mid, 1)
        foot = QFrame(); foot.setStyleSheet(f"QFrame{{background:#0a0b0e; border:none; border-top:1px solid {BORDER};"
                                            "border-bottom-left-radius:12px; border-bottom-right-radius:12px;}")
        fl = QHBoxLayout(foot); fl.setContentsMargins(12, 10, 12, 10)
        hk = (win.cfg.get("hotkeys", {}).get("mini") or "")
        self.hint = QLabel(_("{k} pour cacher", k=hk.title()) if hk else _("Échap pour cacher"))
        self.hint.setFont(font(8.5)); self.hint.setStyleSheet(f"color:{MUTED}; border:none; background:transparent;")
        fl.addWidget(self.hint); fl.addStretch(1)
        stop = Button(_("Tout couper"), "stop", "danger", size=9); stop.setMinimumHeight(32)
        stop.setToolTip(_("Couper tous les sons"))
        stop.clicked.connect(win.stop_all)
        fl.addWidget(stop)
        self.lay.addWidget(foot)
        self.pads = {}
        self._drag = None
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.hide)

    def _paint_logo(self, w):
        from splash import draw_pix, wordmark_rect
        p = QPainter(w)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_pix(p, "logo_S.png", QRectF(0, 0, 24, 24))
        draw_pix(p, "wordmark.png", wordmark_rect(28, 6, 12))

    def favs(self):
        q = self.q.text().strip()
        favs = self.win.cfg["favorites"]
        if q:
            scored = [(match_score(q, f["name"]), i, f) for i, f in enumerate(favs)]
            return [f for s, i, f in sorted(x for x in scored if x[0] is not None)][:12]
        pinned = [f for f in favs if f.get("pinned")]
        recent = sorted((f for f in favs if f.get("last_played") and not f.get("pinned")), key=lambda f: -f["last_played"])
        rest = [f for f in favs if f not in pinned and f not in recent]
        mode = getattr(self, "filter", None).index if getattr(self, "filter", None) else 0
        if mode == 1:
            return pinned[:12]
        if mode == 2:
            return sorted((f for f in favs if f.get("last_played")), key=lambda f: -f["last_played"])[:12]
        return (pinned + recent + rest)[:12]

    def refresh(self):
        self.grid.clear()
        self.pads = {}
        for f in self.favs():
            pad = Pad(f["name"], self.win.fav_colors(f), f.get("hotkey"), "row")
            pad.compact = True
            pad.setMinimumHeight(36)
            pad.clicked.connect(lambda ff=f: self.win.click_fav(ff))
            self.grid.add(pad)
            self.pads[f["id"]] = pad
        p = self.win.cfg.get("fx_preset")
        self.voice.setText(_("Voix : {p}", p=_(p)) if p and p != "Naturelle" and self.win.engine.fx.enabled else "")
        self.voice.setVisible(bool(self.voice.text()))

    def _play_first(self):
        favs = self.favs()
        if favs:
            self.win.play_fav(favs[0])

    def toggle(self):
        if self.isVisible():
            self.hide()
            return
        self.refresh()
        if not getattr(self, "_placed", False):
            scr = QApplication.primaryScreen().availableGeometry()
            self.move(scr.right() - self.width() - 24, scr.top() + 80)
            self._placed = True
        self.show(); self.raise_(); self.activateWindow()
        self.q.setFocus()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None


# ------------------------------------------------------------------ roue de sons
WHEEL_SLOTS = 8


def wheel_slot(dx, dy, n=WHEEL_SLOTS, dead=40):
    """Case visée depuis le centre (0 = en haut, puis sens horaire), None dans la zone morte."""
    if math.hypot(dx, dy) < dead:
        return None
    ang = (math.degrees(math.atan2(dx, -dy)) + 360 + 180 / n) % 360
    return int(ang // (360 / n))


class SoundWheel(QWidget):
    """Roue de 8 sons autour de la souris : on maintient le raccourci, on vise, on relâche."""
    R = 190

    def __init__(self, win):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.win = win
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(2 * self.R + 40, 2 * self.R + 40)
        self.favs = []
        self.sel = None
        self.is_held = None             # fonction : le raccourci est-il encore enfoncé ?
        self.timer = QTimer(self, interval=25, timeout=self._poll)

    def wheel_favs(self):
        favs = self.win.cfg["favorites"]
        pinned = [f for f in favs if f.get("pinned")]
        rest = sorted((f for f in favs if not f.get("pinned")), key=lambda f: (-int(f.get("plays", 0)), favs.index(f)))
        return (pinned + rest)[:WHEEL_SLOTS]

    def open(self, is_held):
        self.favs = self.wheel_favs()
        if not self.favs:
            self.win.toast(_("Ton board est vide"), True)
            return
        self.is_held = is_held
        self.sel = None
        c = QCursor.pos()
        self.move(c.x() - self.width() // 2, c.y() - self.height() // 2)
        self.show(); self.raise_()
        self.timer.start()

    def _center(self):
        return self.mapToGlobal(self.rect().center())

    def _poll(self):
        c, m = self._center(), QCursor.pos()
        s = wheel_slot(m.x() - c.x(), m.y() - c.y())
        if s is not None and s >= len(self.favs):
            s = None
        if s != self.sel:
            self.sel = s
            self.update()
        if self.is_held is not None and not self.is_held():
            self.release()

    def release(self):
        self.timer.stop()
        self.hide()
        if self.sel is not None and self.sel < len(self.favs):
            self.win.play_fav(self.favs[self.sel])

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        R, r0 = self.R, 52
        p.setPen(QPen(QColor("#2a2e37"), 1)); p.setBrush(QColor(13, 14, 18, 240))
        p.drawEllipse(c, R, R)
        n = WHEEL_SLOTS
        step = 360 / n
        outer = QRectF(c.x() - R + 8, c.y() - R + 8, 2 * R - 16, 2 * R - 16)
        for i in range(n):
            start = 90 - i * step + step / 2          # Qt : degrés dans le sens trigo, 0 = à droite
            path = QPainterPath()
            path.arcMoveTo(outer, start)
            path.arcTo(outer, start, -step + 1.5)
            path.arcTo(QRectF(c.x() - r0, c.y() - r0, 2 * r0, 2 * r0), start - step + 1.5, step - 1.5)
            path.closeSubpath()
            on = i == self.sel
            col = QColor(self.win.fav_colors(self.favs[i])[1]) if i < len(self.favs) else None
            p.setBrush(QColor("#1c1f26" if on else "#14161b"))
            p.setPen(QPen(QColor(ACCENT) if on else QColor(255, 255, 255, 18), 1.4 if on else 1))
            p.drawPath(path)
            if col is not None:
                # liseré de couleur du son, sur le bord extérieur
                arc = outer.adjusted(4, 4, -4, -4)
                pc = QColor(ACCENT) if on else QColor(col)
                if not on:
                    pc.setAlpha(150)
                p.setPen(QPen(pc, 3.5 if on else 2, Qt.SolidLine, Qt.FlatCap)); p.setBrush(Qt.NoBrush)
                p.drawArc(arc, int((start - 3) * 16), int((-step + 7.5) * 16))
            if i < len(self.favs):
                f = self.favs[i]
                mid = math.radians(i * step)
                rr = (R + r0) / 2
                tc = QPointF(c.x() + math.sin(mid) * rr, c.y() - math.cos(mid) * rr)
                box = QRectF(tc.x() - 62, tc.y() - 12, 124, 24)
                p.setPen(QColor("#ffffff" if on else "#c9ced8"))
                p.setFont(font(9, QFont.Bold if on else QFont.DemiBold))
                fm = QFontMetrics(p.font())
                p.drawText(box, Qt.AlignCenter, fm.elidedText(f["name"], Qt.ElideRight, int(box.width())))
        p.setPen(QPen(QColor("#2a2e37"), 1)); p.setBrush(QColor("#0b0c10"))
        p.drawEllipse(c, r0 - 6, r0 - 6)
        if self.sel is not None and self.sel < len(self.favs):
            p.setPen(QColor(TEXT)); p.setFont(font(9, QFont.Bold))
            fm = QFontMetrics(p.font())
            p.drawText(QRectF(c.x() - 44, c.y() - 18, 88, 18), Qt.AlignCenter,
                       fm.elidedText(self.favs[self.sel]["name"], Qt.ElideRight, 86))
            p.setPen(QColor(MUTED)); p.setFont(font(7.5))
            p.drawText(QRectF(c.x() - 46, c.y() + 1, 92, 16), Qt.AlignCenter, _("Relâche pour jouer"))
        else:
            p.setPen(QColor(MUTED)); p.setFont(font(8, QFont.DemiBold))
            p.drawText(QRectF(c.x() - 44, c.y() - 20, 88, 40), Qt.AlignCenter | Qt.TextWordWrap, _("Vise un son"))
