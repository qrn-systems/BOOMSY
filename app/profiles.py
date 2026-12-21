# -*- coding: utf-8 -*-
"""Profils par jeu (le board et la voix changent selon le jeu au premier plan) et statistiques de jeu."""
import logging
import ntpath
import os

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor, QFont, QLinearGradient, QPen
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QApplication

from i18n import _
from ui_tools import BaseDialog, lbl
from widgets import SURFACE2, BORDER, TEXT, MUTED, DIM, ACCENT, ACCENT2, font, emoji_font, Button, sentence

log = logging.getLogger("boomsy")

IGNORED_EXES = {"boomsy.exe", "explorer.exe", "python.exe", "pythonw.exe", "applicationframehost.exe",
                "searchhost.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe", "lockapp.exe"}


def foreground_exe():
    """Nom de l'exécutable de la fenêtre au premier plan (« valorant.exe »), en minuscules. None hors Windows."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)       # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(buf))
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return os.path.basename(buf.value).lower()
        finally:
            kernel32.CloseHandle(h)
    except Exception:
        log.debug("Fenêtre au premier plan illisible", exc_info=True)
    return None


def clean_profile(p):
    if not isinstance(p, dict) or not isinstance(p.get("exe"), str) or not p["exe"].strip():
        return None
    exe = ntpath.basename(p["exe"].strip().lower())[:80]     # chemins Windows, même ailleurs
    return {"exe": exe,
            "folder": p["folder"] if isinstance(p.get("folder"), str) else None,
            "preset": p["preset"][:40] if isinstance(p.get("preset"), str) else None}


def pick_profile(profiles, exe):
    if not exe or exe in IGNORED_EXES:
        return None
    return next((p for p in profiles if p["exe"] == exe), None)


# ------------------------------------------------------------------ statistiques
def top_sounds(favs, n=10):
    played = [f for f in favs if int(f.get("plays", 0)) > 0]
    return sorted(played, key=lambda f: (-int(f["plays"]), f["name"].lower()))[:n]


def share_text(favs, n=5):
    lines = [_("Mon top {n} sur Boomsy :", n=n)]
    for i, f in enumerate(top_sounds(favs, n), 1):
        lines.append(f"{i}. {(f.get('emoji') or '') + ' ' if f.get('emoji') else ''}{f['name']} ({_('{p} lectures', p=f['plays'])})")
    return "\n".join(lines)


class _Bars(QWidget):
    def __init__(self, items, colors):
        super().__init__()
        self.items, self.colors = items, colors
        self.setMinimumHeight(max(40, 34 * len(items)))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.items:
            return
        top = max(int(f["plays"]) for f in self.items)
        W = self.width()
        for i, f in enumerate(self.items):
            y = i * 34
            p.setPen(QColor(MUTED)); p.setFont(font(9, QFont.Bold))
            p.drawText(QRectF(0, y, 24, 28), Qt.AlignVCenter | Qt.AlignRight, str(i + 1))
            label = f["name"]
            from PySide6.QtGui import QFontMetrics
            tw = QFontMetrics(font(9.5, QFont.DemiBold)).horizontalAdvance(label) + 24
            bw = max(float(tw), (W - 150) * int(f["plays"]) / top)
            r = QRectF(34, y + 2, bw, 26)
            c1, c2 = self.colors(f)
            fill = QColor(c2); fill.setAlpha(46)
            p.setPen(QPen(QColor(c2).darker(160), 1)); p.setBrush(fill); p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
            p.setPen(Qt.NoPen); p.setBrush(QColor(c2)); p.drawRoundedRect(QRectF(r.left(), r.top(), 3, r.height()), 1.5, 1.5)
            p.setPen(QColor(TEXT)); p.setFont(font(9.5, QFont.DemiBold))
            p.drawText(r.adjusted(10, 0, -6, 0), Qt.AlignVCenter | Qt.AlignLeft, label)
            p.setPen(QColor(TEXT)); p.setFont(font(9.5, QFont.Bold))
            p.drawText(QRectF(r.right() + 10, y, 100, 28), Qt.AlignVCenter | Qt.AlignLeft, str(f["plays"]))


class StatsDialog(BaseDialog):
    def __init__(self, win):
        super().__init__(win, _("Mes statistiques"), 620, 560)
        favs = win.cfg["favorites"]
        total = sum(int(f.get("plays", 0)) for f in favs)
        never = sum(1 for f in favs if not int(f.get("plays", 0)))
        row = QHBoxLayout(); row.setSpacing(12)
        for value, title in ((total, _("sons joués")), (len(favs), _("sons dans ton board")), (never, _("jamais joués"))):
            box = QVBoxLayout(); box.setSpacing(0)
            v = lbl(str(value), 20, QFont.Bold); box.addWidget(v)
            box.addWidget(lbl(title, 9, color=MUTED))
            row.addLayout(box)
        row.addStretch(1)
        self.lay.addLayout(row)
        self.lay.addWidget(lbl(sentence(_("TON TOP 10")), 9, QFont.DemiBold, MUTED))
        items = top_sounds(favs)
        if items:
            self.lay.addWidget(_Bars(items, win.fav_colors))
        else:
            self.lay.addWidget(lbl(_("Joue quelques sons et reviens voir ton classement."), 10, color=MUTED))
        self.lay.addStretch(1)
        btns = QHBoxLayout(); btns.addStretch(1)
        cp = Button(_("Copier mon top 5"), "link", "ghost")
        cp.clicked.connect(lambda: (QApplication.clipboard().setText(share_text(favs)), win.toast(_("Copié : colle-le dans Fluxer !"))))
        cp.setEnabled(bool(items))
        ok = Button(_("Fermer"), None, "primary"); ok.clicked.connect(self.accept)
        btns.addWidget(cp); btns.addWidget(ok)
        self.lay.addLayout(btns)


# ---------------------------------------------------------------------------- bilan partageable
def recap_stats(favs):
    """Chiffres du bilan : total, taille du board, top 3, dossier préféré, sons créés soi-même."""
    total = sum(int(f.get("plays", 0)) for f in favs)
    folders = {}
    for f in favs:
        if int(f.get("plays", 0)) and f.get("folder"):
            folders[f["folder"]] = folders.get(f["folder"], 0) + int(f["plays"])
    made = sum(1 for f in favs if os.path.basename(f.get("file") or "").startswith(("voix_", "pc_", "tts_", "replay_")))
    return {
        "total": total,
        "board": len(favs),
        "top": top_sounds(favs, 3),
        "folder": max(folders, key=folders.get) if folders else None,
        "made": made,
    }


def render_recap(favs, colors, w=1200, h=675):
    """Image du bilan (format paysage, s'affiche en grand dans Fluxer)."""
    from PySide6.QtGui import QImage, QPixmap
    from widgets import PAD_GRADIENTS, SURFACE
    from splash import asset
    st = recap_stats(favs)
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(SURFACE))
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    # halo de couleur du son signature
    c1, c2 = (colors(st["top"][0]) if st["top"] else PAD_GRADIENTS[0])[:2]
    from PySide6.QtGui import QRadialGradient
    g = QRadialGradient(w * 0.85, h * 0.1, w * 0.7)
    a = QColor(c1); a.setAlpha(90); g.setColorAt(0, a)
    b = QColor(c2); b.setAlpha(0); g.setColorAt(1, b)
    p.fillRect(img.rect(), g)
    m = 64
    # en-tête : logo S + Boomsy
    logo = QPixmap(asset("logo_S.png"))
    if not logo.isNull():
        p.drawPixmap(QRectF(m, m - 8, 56, 56), logo, QRectF(logo.rect()))
    p.setPen(QColor(TEXT)); p.setFont(font(26, QFont.Black))
    p.drawText(QRectF(m + 72, m - 8, 400, 56), Qt.AlignVCenter | Qt.AlignLeft, "Boomsy")
    p.setPen(QColor(MUTED)); p.setFont(font(15, QFont.DemiBold))
    p.drawText(QRectF(w - m - 500, m - 8, 500, 56), Qt.AlignVCenter | Qt.AlignRight, _("Mon bilan Boomsy"))
    # grand chiffre
    p.setPen(QColor(TEXT)); p.setFont(font(84, QFont.Black))
    p.drawText(QRectF(m, 150, 560, 130), Qt.AlignLeft | Qt.AlignVCenter, f"{st['total']:,}".replace(",", " "))
    p.setPen(QColor(MUTED)); p.setFont(font(18, QFont.DemiBold))
    p.drawText(QRectF(m, 282, 560, 36), Qt.AlignLeft | Qt.AlignVCenter, _("sons joués"))
    # petites cases
    boxes = [(str(st["board"]), _("sons dans mon board"))]
    if st["folder"]:
        boxes.append((st["folder"], _("dossier préféré")))
    if st["made"]:
        boxes.append((str(st["made"]), _("sons créés par moi")))
    bx = m
    for val, title in boxes[:3]:
        r = QRectF(bx, 360, 170, 104)
        p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(QColor(SURFACE2)); p.drawRoundedRect(r, 14, 14)
        p.setPen(QColor(TEXT)); p.setFont(font(22 if len(val) < 9 else 15, QFont.Bold))
        p.drawText(r.adjusted(16, 12, -12, -44), Qt.AlignLeft | Qt.AlignVCenter, val)
        p.setPen(QColor(MUTED)); p.setFont(font(11))
        p.drawText(r.adjusted(16, 58, -12, -10), Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap, title)
        bx += 186
    # top 3 à droite
    x0, y0 = 660, 150
    p.setPen(QColor(MUTED)); p.setFont(font(14, QFont.DemiBold))
    p.drawText(QRectF(x0, y0, 480, 30), Qt.AlignLeft | Qt.AlignVCenter, _("Mon top 3"))
    if not st["top"]:
        p.setPen(QColor(MUTED)); p.setFont(font(14))
        p.drawText(QRectF(x0, y0 + 50, 480, 60), Qt.AlignLeft | Qt.TextWordWrap, _("Joue quelques sons et reviens voir ton classement."))
    for i, f in enumerate(st["top"]):
        r = QRectF(x0, y0 + 46 + i * 98, 476, 84)
        cc1, cc2 = colors(f)[:2]
        gr = QLinearGradient(r.topLeft(), r.bottomRight()); gr.setColorAt(0, QColor(cc1)); gr.setColorAt(1, QColor(cc2))
        p.setPen(Qt.NoPen); p.setBrush(gr); p.drawRoundedRect(r, 16, 16)
        p.setPen(QColor(255, 255, 255, 220)); p.setFont(font(26, QFont.Black))
        p.drawText(r.adjusted(22, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, str(i + 1))
        name = ((f.get("emoji") + " ") if f.get("emoji") else "") + f["name"]
        p.setPen(QColor("#ffffff")); p.setFont(font(17, QFont.Bold))
        fm_name = p.fontMetrics().elidedText(name, Qt.ElideRight, int(r.width() - 190))
        p.drawText(r.adjusted(66, 0, -120, 0), Qt.AlignLeft | Qt.AlignVCenter, fm_name)
        p.setFont(font(13, QFont.DemiBold)); p.setPen(QColor(255, 255, 255, 210))
        p.drawText(r.adjusted(0, 0, -22, 0), Qt.AlignRight | Qt.AlignVCenter, _("{p} lectures", p=f["plays"]))
    # pied
    p.setPen(QColor(MUTED)); p.setFont(font(12))
    p.drawText(QRectF(m, h - m - 20, w - 2 * m, 30), Qt.AlignLeft | Qt.AlignVCenter,
               _("Soundboard & studio voix pour le chat vocal") + "  •  github.com/qrn-systems/Boomsy")
    p.end()
    return img


class RecapDialog(BaseDialog):
    def __init__(self, win):
        super().__init__(win, _("Mon bilan Boomsy"), 760, 560)
        self.win = win
        self.img = render_recap(win.cfg["favorites"], win.fav_colors)
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QLabel
        self.lay.addWidget(lbl(_("Tes sons préférés, prêts à partager en vocal."), 9.5, color=MUTED))
        view = QLabel()
        pm = QPixmap.fromImage(self.img).scaledToWidth(696, Qt.SmoothTransformation)
        view.setPixmap(pm); view.setFixedSize(pm.size())
        self.lay.addWidget(view, 0, Qt.AlignHCenter)
        self.lay.addStretch(1)
        btns = QHBoxLayout(); btns.addStretch(1)
        sv = Button(_("Enregistrer l'image"), "save", "ghost"); sv.clicked.connect(self.save_png)
        cp = Button(_("Copier l'image"), "copy", "primary"); cp.clicked.connect(self.copy)
        btns.addWidget(sv); btns.addWidget(cp)
        self.lay.addLayout(btns)

    def copy(self):
        QApplication.clipboard().setImage(self.img)
        self.win.toast(_("Image copiée : colle-la dans Fluxer avec Ctrl+V"))

    def save_png(self):
        from PySide6.QtWidgets import QFileDialog
        from PySide6.QtCore import QStandardPaths
        folder = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation) or os.path.expanduser("~")
        path, _f = QFileDialog.getSaveFileName(self, _("Enregistrer l'image"), os.path.join(folder, "bilan-boomsy.png"),
                                               _("Image PNG (*.png)"))
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        if self.img.save(path, "PNG"):
            self.win.toast(_("Image enregistrée : {n}", n=os.path.basename(path)))
        else:
            self.win.toast(_("Impossible d'enregistrer l'image"), True)
