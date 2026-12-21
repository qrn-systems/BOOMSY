# -*- coding: utf-8 -*-
"""Assistant de configuration : câble virtuel, réglages Boomsy, réglages du chat vocal et test
« mes amis m'entendent ? » en quatre étapes."""
import logging
import os
import subprocess
import threading
import webbrowser

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QLinearGradient, QPainterPath
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget, QLabel, QCheckBox, QFrame

import engine as eng
import vbcable
import winpaths
from i18n import _
from ui_tools import BaseDialog, Sig, lbl, VBCableDialog
from widgets import SURFACE2, SURFACE3, BORDER, TEXT, MUTED, DIM, ACCENT, ACCENT2, OK, DANGER, WARN, font, Button

log = logging.getLogger("boomsy")

FLUXER_APP = "https://fluxer.com/app"

# Seuils du test : le carillon arrive au câble à ~0,35 x volume des sons, puis décroît.
TEST_MIN_LEVEL = 0.01
TEST_SNR = 4.0


def judge_test(level, noise, sound_vol):
    """Verdict du test du câble : (réussi, message)."""
    if level >= TEST_MIN_LEVEL and level >= TEST_SNR * noise:
        return True, _("Le son arrive bien dans le câble : tes amis l'entendent si ton chat vocal écoute « CABLE Output ».")
    if sound_vol < 0.05:
        return False, _("Le volume « Sons chez mes amis » est presque à zéro : monte-le, puis relance le test.")
    return False, _("Aucun son n'arrive à l'autre bout du câble. Vérifie que « Sortie vers le chat vocal » est bien CABLE Input, puis clique sur « Revérifier » à l'étape 1. Si ça ne marche toujours pas, redémarre ton PC.")


def open_windows_sound_settings():
    """Panneau son classique de Windows (onglet Lecture), là où se règle le format 48000 Hz."""
    if os.name != "nt":
        return False
    try:
        subprocess.Popen([winpaths.rundll32(), "shell32.dll,Control_RunDLL", "mmsys.cpl,,0"], creationflags=0x08000000)
        return True
    except Exception:
        log.warning("Panneau son de Windows impossible à ouvrir", exc_info=True)
        return False


class StepBar(QWidget):
    """Les étapes de l'assistant, en colonne : numéro, titre et détail ; celle en cours est surlignée."""

    def __init__(self, titles, subs=None):
        super().__init__()
        self.titles = titles
        self.subs = subs or [""] * len(titles)
        self.index = 0
        self.done = set()
        self.on_click = None
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(len(titles) * 66)

    def set_index(self, i):
        self.index = i
        self.update()

    def mousePressEvent(self, e):
        i = int(e.position().y() // 66)
        if self.on_click and 0 <= i < len(self.titles):
            self.on_click(i)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i, t in enumerate(self.titles):
            box = QRectF(0.5, i * 66 + 0.5, self.width() - 1, 60)
            done, cur = i in self.done, i == self.index
            if cur:
                p.setPen(QPen(QColor("#2a2e37"), 1)); p.setBrush(QColor(SURFACE2))
                p.drawRoundedRect(box, 8, 8)
            r = QRectF(box.left() + 10, box.top() + 10, 22, 22)
            # Rempli + ✓ : étape validée. Contour coloré : étape en cours, pas encore validée.
            if done:
                p.setPen(Qt.NoPen); p.setBrush(QColor(ACCENT))
            elif cur:
                p.setPen(QPen(QColor(ACCENT), 1.6)); p.setBrush(Qt.NoBrush)
            else:
                p.setPen(QPen(QColor("#30343e"), 1)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(r)
            p.setPen(QColor("#ffffff" if done or cur else MUTED))
            p.setFont(font(8.5, QFont.Bold))
            p.drawText(r, Qt.AlignCenter, "✓" if done else str(i + 1))
            p.setPen(QColor(TEXT if cur else MUTED))
            p.setFont(font(10, QFont.DemiBold))
            p.drawText(QRectF(box.left() + 44, box.top() + 9, box.width() - 52, 22), Qt.AlignLeft | Qt.AlignVCenter, t)
            p.setPen(QColor(DIM if not cur else MUTED))
            p.setFont(font(8.5))
            p.drawText(QRectF(box.left() + 44, box.top() + 30, box.width() - 52, 18), Qt.AlignLeft | Qt.AlignVCenter,
                       self.subs[i])


class CheckBox(QCheckBox):
    """Case à cocher dessinée à la main : le style de Qt ne montrait que le fond, sans coche."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(22, 22)
        self.setCursor(Qt.PointingHandCursor)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(1, 1, 20, 20)
        if self.isChecked():
            p.setPen(Qt.NoPen); p.setBrush(QColor(ACCENT))
        else:
            p.setPen(QPen(QColor(BORDER), 1)); p.setBrush(QColor(SURFACE2))
        p.drawRoundedRect(r, 6, 6)
        if self.isChecked():
            pen = QPen(QColor("#ffffff"), 2.4); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen); p.setBrush(Qt.NoBrush)
            path = QPainterPath(); path.moveTo(6, 11.5); path.lineTo(9.5, 15); path.lineTo(16, 7.5)
            p.drawPath(path)


def status_html(ok, text):
    col = {True: OK, False: DANGER, None: WARN}[ok]
    mark = {True: "✓", False: "✕", None: "!"}[ok]
    return f"<span style='color:{col}; font-weight:700'>{mark}</span>&nbsp; {text}"


class SetupWizard(BaseDialog):
    def __init__(self, win, start=0):
        super().__init__(win, _("Configurer Boomsy pour ton chat vocal"), 880, 600, header=False)
        self.win = win
        self.sig = Sig()
        self.sig.done.connect(self._test_done)
        self.sig.fail.connect(self._test_failed)
        body = QHBoxLayout(); body.setContentsMargins(0, 0, 0, 0); body.setSpacing(0)
        # colonne des étapes
        rail = QFrame(); rail.setObjectName("rail"); rail.setFixedWidth(250)
        rail.setStyleSheet(f"QFrame#rail{{background:#0a0b0e; border-right:1px solid {BORDER};}}")
        rv = QVBoxLayout(rail); rv.setContentsMargins(18, 22, 18, 20); rv.setSpacing(14)
        hr = QHBoxLayout(); hr.setSpacing(10)
        logo = QWidget(); logo.setFixedSize(28, 28)
        logo.paintEvent = lambda e, w_=logo: self._paint_logo(w_)
        hr.addWidget(logo)
        hr.addWidget(lbl(_("Configuration"), 11.5, QFont.Bold)); hr.addStretch(1)
        rv.addLayout(hr)
        self.steps = StepBar([_("Le câble virtuel"), _("Les réglages de Boomsy"), _("Les réglages du chat vocal"),
                              _("Mes amis m'entendent ?")],
                             [_("Installer VB-Cable"), _("Vérifier tes périphériques"), _("4 réglages à cocher"),
                              _("Test du son en direct")])
        self.steps.on_click = self.show_step
        rv.addWidget(self.steps)
        rv.addStretch(1)
        rv.addWidget(lbl(_("Une seule fois. Tu peux relancer l'assistant depuis Réglages → Chat vocal."), 8.5, color=DIM, wrap=True))
        body.addWidget(rail)
        # contenu
        right = QVBoxLayout(); right.setContentsMargins(0, 0, 0, 0); right.setSpacing(0)
        top = QHBoxLayout(); top.setContentsMargins(32, 16, 16, 0); top.addStretch(1)
        x = Button("", "close", "ghost"); x.setFixedSize(32, 32); x.clicked.connect(self.reject)
        top.addWidget(x)
        right.addLayout(top)
        self.stack = QStackedWidget()
        sw = QWidget(); sl = QVBoxLayout(sw); sl.setContentsMargins(32, 0, 32, 20); sl.addWidget(self.stack)
        right.addWidget(sw, 1)
        for build in (self._page_cable, self._page_boomsy, self._page_discord, self._page_test):
            self.stack.addWidget(build())
        foot = QFrame(); foot.setObjectName("dlgfoot")
        nav = QHBoxLayout(foot); nav.setContentsMargins(24, 14, 24, 14); nav.setSpacing(10)
        self.step_lbl = lbl("", 9, color=MUTED)
        self.back = Button(_("Retour"), None, "ghost"); self.back.clicked.connect(lambda: self.show_step(self.stack.currentIndex() - 1))
        self.next = Button(_("Suivant"), None, "primary"); self.next.setMinimumWidth(110); self.next.clicked.connect(self._next)
        nav.addWidget(self.step_lbl); nav.addStretch(1); nav.addWidget(self.back); nav.addWidget(self.next)
        right.addWidget(foot)
        body.addLayout(right, 1)
        self.lay.addLayout(body)
        self.show_step(start)

    def _paint_logo(self, w):
        from splash import draw_pix
        p = QPainter(w)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_pix(p, "logo_S.png", QRectF(-2, -2, 32, 32))

    # ------------------------------------------------------------------ pages
    def _page(self, title, intro):
        w = QWidget()
        v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(12)
        v.addWidget(lbl(title, 15, QFont.Bold))
        it = lbl(intro, 10, color=MUTED, wrap=True); it.setTextFormat(Qt.RichText)
        v.addWidget(it)
        return w, v

    def _status(self):
        s = QLabel(); s.setWordWrap(True); s.setTextFormat(Qt.RichText); s.setFont(font(10.5))
        s.setStyleSheet(f"background:{SURFACE2}; border:1px solid {BORDER}; border-radius:8px; padding:12px 14px; color:{TEXT};")
        return s

    def _page_cable(self):
        w, v = self._page(_("1. Le câble virtuel"),
                          _("VB-Cable (gratuit) relie Boomsy au chat vocal : Boomsy joue dans « CABLE Input », et Fluxer, TeamSpeak ou ton jeu écoutent « CABLE Output »."))
        self.cable_status = self._status()
        v.addWidget(self.cable_status)
        row = QHBoxLayout()
        self.b_install = Button(_("Installer VB-Cable"), "power", "primary"); self.b_install.clicked.connect(self._install)
        b = Button(_("Revérifier"), "refresh", "ghost"); b.clicked.connect(self._recheck)
        row.addWidget(self.b_install); row.addWidget(b); row.addStretch(1)
        v.addLayout(row)
        v.addStretch(1)
        return w

    def _page_boomsy(self):
        w, v = self._page(_("2. Les réglages de Boomsy"),
                          _("Boomsy a choisi tes périphériques. Tu peux les changer plus tard dans Réglages → Périphériques audio."))
        self.dev_status = self._status()
        v.addWidget(self.dev_status)
        self.sr_status = self._status()
        v.addWidget(self.sr_status)
        row = QHBoxLayout()
        self.b_winsound = Button(_("Ouvrir les réglages son de Windows"), "settings", "ghost")
        self.b_winsound.clicked.connect(self._open_win_sound)
        b = Button(_("Revérifier"), "refresh", "ghost"); b.clicked.connect(self._recheck)
        row.addWidget(self.b_winsound); row.addWidget(b); row.addStretch(1)
        v.addLayout(row)
        v.addStretch(1)
        return w

    def _page_discord(self):
        w, v = self._page(_("3. Les réglages du chat vocal"),
                          _("Dans les réglages voix de ton chat vocal (sur Fluxer : réglages Voix et vidéo). Coche chaque réglage une fois fait."))
        self.discord_checks = []
        items = [
            _("Périphérique d'entrée : <b>CABLE Output (VB-Audio Virtual Cable)</b>"),
            _("Suppression du bruit : <b>Aucune</b> (sur Fluxer : Voice processing → Custom), sinon il prend tes sons pour du bruit"),
            _("<b>Annulation de l'écho</b> et <b>Contrôle automatique du gain</b> : désactivés"),
            _("Sensibilité d'entrée : réglage automatique désactivé, curseur assez bas (ou push-to-talk)"),
        ]
        for t in items:
            cb = CheckBox()
            lab = QLabel(t); lab.setTextFormat(Qt.RichText); lab.setWordWrap(True); lab.setFont(font(10.5))
            lab.mousePressEvent = lambda e, c=cb: c.toggle()
            row = QHBoxLayout(); row.setSpacing(10)
            row.addWidget(cb, 0, Qt.AlignTop); row.addWidget(lab, 1)
            v.addLayout(row)
            self.discord_checks.append(cb)
        b = Button(_("Ouvrir Fluxer"), "link", "ghost")
        b.clicked.connect(lambda: webbrowser.open(FLUXER_APP))
        v.addWidget(b, 0, Qt.AlignLeft)
        tip = lbl(_("Astuce : si ton serveur le permet, monte le débit binaire du salon vocal."), 9, color=DIM, wrap=True)
        v.addWidget(tip)
        v.addStretch(1)
        return w

    def _page_test(self):
        w, v = self._page(_("4. Mes amis m'entendent ?"),
                          _("Boomsy joue un petit carillon dans le câble et vérifie qu'il arrive à l'autre bout, là où ton chat vocal écoute. Tes amis peuvent l'entendre s'ils sont en vocal avec toi."))
        self.b_test = Button(_("Lancer le test"), "play", "primary"); self.b_test.setMinimumHeight(48)
        self.b_test.clicked.connect(self.run_test)
        v.addWidget(self.b_test, 0, Qt.AlignLeft)
        self.test_status = self._status(); self.test_status.hide()
        v.addWidget(self.test_status)
        v.addStretch(1)
        nxt = lbl(_("Ensuite : ajoute des sons depuis « Explorer » et essaie une voix dans le « Studio voix »."), 9.5, color=MUTED, wrap=True)
        v.addWidget(nxt)
        return w

    # ------------------------------------------------------------------ navigation
    def show_step(self, i):
        i = max(0, min(self.stack.count() - 1, i))
        self.stack.setCurrentIndex(i)
        self.steps.set_index(i)
        self.step_lbl.setText(_("Étape {i} sur {n}", i=i + 1, n=self.stack.count()))
        self.back.setVisible(i > 0)
        self.next.setText(_("Terminer") if i == self.stack.count() - 1 else _("Suivant"))
        self._refresh()

    def _next(self):
        i = self.stack.currentIndex()
        self.steps.done.add(i)
        if i == self.stack.count() - 1:
            self.win.cfg["onboarded"] = True
            self.win.save_later()
            self.accept()
        else:
            self.show_step(i + 1)

    # ------------------------------------------------------------------ état
    def cable_state(self):
        outs = getattr(self.win, "_dev_lists", {}).get("cable", [])
        return vbcable.is_installed(outs)

    def _refresh(self):
        has = self.cable_state()
        self.b_install.setVisible(not has)
        self.cable_status.setText(status_html(True, _("VB-Cable est installé.")) if has else
                                  status_html(False, _("VB-Cable n'est pas installé. Installe-le, puis redémarre ton PC.")))
        e = self.win.engine
        name, sr = e.cable_info()
        mic = e.open_devices().get("mic")
        lines = [status_html(bool(name), _("Sortie vers le chat vocal : <b>{n}</b>", n=name) if name else _("Aucune sortie vers le chat vocal"))]
        lines.append(status_html(bool(mic), _("Ton micro : <b>{n}</b>", n=mic) if mic else _("Aucun micro choisi")))
        self.dev_status.setText("<br>".join(lines))
        if not name:
            self.sr_status.setText(status_html(None, _("Format du câble : inconnu tant qu'il n'est pas branché.")))
            self.b_winsound.setVisible(False)
        elif sr and sr != eng.SR:
            self.sr_status.setText(status_html(None, _(
                "Le câble est réglé à <b>{sr} Hz</b>. Pour la meilleure qualité, mets <b>CABLE Input</b> (onglet Lecture) "
                "et <b>CABLE Output</b> (onglet Enregistrement) en <b>48000 Hz</b> : clic droit → Propriétés → Avancé.", sr=sr)))
            self.b_winsound.setVisible(os.name == "nt")
        else:
            self.sr_status.setText(status_html(True, _("Le câble est réglé à 48000 Hz.")))
            self.b_winsound.setVisible(False)

    def _install(self):
        d = VBCableDialog(self.win)
        d.exec()
        self._refresh()

    def _recheck(self):
        self.win.reconnect_audio(manual=True)
        self._refresh()

    def _open_win_sound(self):
        if not open_windows_sound_settings():
            self.win.toast(_("Disponible uniquement sous Windows."), True)

    # ------------------------------------------------------------------ test
    def run_test(self):
        e = self.win.engine
        rec = eng.cable_record_name(e.cable_info()[0], getattr(self.win, "_dev_lists", {}).get("mic", []))
        self.test_status.show()
        if not e.cable_active():
            self.test_status.setText(status_html(False, _("Aucune sortie vers le chat vocal : reviens à l'étape 1.")))
            return
        if rec is None:
            self.test_status.setText(status_html(None, _(
                "Ce câble n'est pas VB-Cable : Boomsy ne peut pas écouter l'autre bout. Joue un son et demande à un ami.")))
            return
        self.b_test.setEnabled(False)
        self.test_status.setText(_("Test en cours…"))

        def job():
            try:
                self.sig.done.emit(e.cable_loopback_test(rec))
            except Exception as ex:
                log.warning("Test du câble impossible", exc_info=True)
                self.sig.fail.emit(str(ex))
        threading.Thread(target=job, daemon=True).start()

    def _test_done(self, res):
        level, noise = res
        ok, msg = judge_test(level, noise, self.win.engine.sound_vol)
        log.info("Test du câble : niveau %.4f, bruit %.4f -> %s", level, noise, "ok" if ok else "échec")
        self.b_test.setEnabled(True)
        self.b_test.setText(_("Relancer le test"))
        self.test_status.setText(status_html(ok, msg))
        if ok:
            self.steps.done.add(3)
            self.steps.update()

    def _test_failed(self, msg):
        self.b_test.setEnabled(True)
        self.test_status.setText(status_html(False, _("Test impossible : {e}", e=msg)))
