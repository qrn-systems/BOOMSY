# -*- coding: utf-8 -*-
"""Packs de sons communautaires : des listes de sons prêtes à installer d'un clic.

Un pack ne contient pas de fichiers audio : chaque son est décrit par une recherche MyInstants
(le premier résultat est téléchargé). La liste à jour est lue dans le dépôt GitHub de Boomsy
(packs/index.json) ; sans Internet ou si elle est illisible, Boomsy utilise la liste intégrée.
"""
import json

from PySide6.QtCore import Qt, Signal, QObject
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget, QScrollArea, QFrame, QLabel

from i18n import _, LANG
from ui_tools import BaseDialog, lbl
from widgets import SURFACE2, BORDER, TEXT, MUTED, Button, icon_pixmap

INDEX_URL = "https://raw.githubusercontent.com/qrn-systems/Boomsy/main/packs/index.json"
MAX_PACKS = 50
MAX_SOUNDS = 40

# Liste intégrée (même format que packs/index.json). Les textes passent par _() pour l'anglais.
BUNDLED = [
    {"id": "reactions", "name": "Réactions cultes",
     "desc": "Les classiques pour réagir à tout en vocal.",
     "sounds": [{"name": "Vine boom", "query": "vine boom"}, {"name": "Bruh", "query": "bruh"},
                {"name": "Sad violin", "query": "sad violin"}, {"name": "Airhorn", "query": "mlg airhorn"},
                {"name": "Windows XP error", "query": "windows xp error"},
                {"name": "Emotional damage", "query": "emotional damage"},
                {"name": "Oh no no no", "query": "oh no no no"}, {"name": "Wow", "query": "anime wow"}]},
    {"id": "gaming", "name": "Gaming",
     "desc": "Pour tes parties entre potes : kills, défaites et moments épiques.",
     "sounds": [{"name": "Headshot", "query": "headshot"}, {"name": "Among Us", "query": "among us"},
                {"name": "Oof", "query": "minecraft oof"}, {"name": "Coin", "query": "mario coin"},
                {"name": "Wasted", "query": "gta wasted"}, {"name": "Mission failed", "query": "mission failed"},
                {"name": "Alert", "query": "metal gear alert"}, {"name": "Victory", "query": "victory"}]},
    {"id": "fr", "name": "Mèmes français",
     "desc": "Les répliques que tout le monde reconnaît sur les serveurs FR.",
     "sounds": [{"name": "Ah tu sais", "query": "ah tu sais"}, {"name": "C'est pas faux", "query": "c'est pas faux"},
                {"name": "Issou", "query": "issou"}, {"name": "Ouais c'est Greg", "query": "ouais c'est greg"},
                {"name": "Nous sommes en guerre", "query": "nous sommes en guerre"},
                {"name": "Et bah non", "query": "et bah non"}]},
    {"id": "ambiance", "name": "Ambiance",
     "desc": "Suspense, applaudissements et silences gênants.",
     "sounds": [{"name": "Roulement de tambour", "query": "drum roll"}, {"name": "Suspense", "query": "dun dun dun"},
                {"name": "Applaudissements", "query": "applause"}, {"name": "Criquets", "query": "crickets"},
                {"name": "Ba dum tss", "query": "rimshot"}, {"name": "Illuminati", "query": "illuminati"}]},
]


def _text(d, key):
    """Texte d'un pack dans la langue de l'interface ("name_en" / "desc_en" facultatifs)."""
    if LANG == "en" and isinstance(d.get(key + "_en"), str) and d[key + "_en"].strip():
        return d[key + "_en"].strip()
    return d.get(key, "")


def clean_pack(p):
    """Pack lu dans un index : None s'il est inutilisable."""
    if not isinstance(p, dict) or not isinstance(p.get("id"), str) or not isinstance(p.get("name"), str):
        return None
    sounds = []
    for s in p.get("sounds", []) if isinstance(p.get("sounds"), list) else []:
        if isinstance(s, dict) and isinstance(s.get("query"), str) and s["query"].strip():
            q = s["query"].strip()[:80]
            n = s.get("name") if isinstance(s.get("name"), str) and s["name"].strip() else q
            sounds.append({"name": n.strip()[:60], "query": q})
        if len(sounds) >= MAX_SOUNDS:
            break
    if not sounds:
        return None
    out = {"id": p["id"][:40], "name": p["name"].strip()[:40], "sounds": sounds,
           "desc": p["desc"].strip()[:200] if isinstance(p.get("desc"), str) else ""}
    for k in ("name_en", "desc_en"):
        if isinstance(p.get(k), str):
            out[k] = p[k].strip()[:200]
    return out


def parse_index(text):
    """Contenu de packs/index.json -> [pack]. Lève ValueError s'il n'y a aucun pack valable."""
    data = json.loads(text)
    raw = data.get("packs") if isinstance(data, dict) else None
    packs, seen = [], set()
    for p in raw if isinstance(raw, list) else []:
        c = clean_pack(p)
        if c and c["id"] not in seen:
            seen.add(c["id"])
            packs.append(c)
        if len(packs) >= MAX_PACKS:
            break
    if not packs:
        raise ValueError("index vide")
    return packs


def bundled():
    return [dict(clean_pack(p), name=_(p["name"]), desc=_(p["desc"])) for p in BUNDLED]


def fetch_index(get=None):
    """Packs du dépôt GitHub, ou la liste intégrée si le réseau ou le fichier pose problème.
    Renvoie (packs, en_ligne)."""
    try:
        if get is None:
            import requests
            get = lambda u: requests.get(u, timeout=8)
        r = get(INDEX_URL)
        r.raise_for_status()
        return parse_index(r.text), True
    except Exception:
        return bundled(), False


def install(pack, search, download, known_urls=(), progress=None):
    """Cherche et télécharge chaque son du pack. search(query) -> [(nom, url)],
    download(url) -> chemin. Renvoie (ajoutés [(nom, url, chemin)], ratés [nom])."""
    added, failed, known = [], [], set(known_urls)
    for i, s in enumerate(pack["sounds"]):
        if progress:
            progress(i, len(pack["sounds"]), s["name"])
        try:
            res = search(s["query"])
            if not res:
                failed.append(s["name"])
                continue
            url = res[0][1]
            if url in known:
                continue                # déjà dans le board : rien à faire
            path = download(url)
            known.add(url)
            added.append((s["name"], url, path))
        except Exception:
            failed.append(s["name"])
    return added, failed


# ----------------------------------------------------------------------------- fenêtre
class _Sig(QObject):
    loaded = Signal(object)


class PackRow(QFrame):
    """Une ligne de pack : nom, nombre de sons, bouton « Installer » puis progression / « Installé »."""

    def __init__(self, win, pack, detailed=False):
        super().__init__()
        self.win, self.pack = win, pack
        self.setObjectName("packrow")
        self.setStyleSheet(f"QFrame#packrow{{background:transparent; border:none; border-top:1px solid {BORDER};}}")
        h = QHBoxLayout(self); h.setContentsMargins(0, 12, 0, 12); h.setSpacing(12)
        col = QVBoxLayout(); col.setSpacing(2)
        name = _text(pack, "name")
        col.addWidget(lbl(name, 10.5 if detailed else 10, QFont.Bold))
        d = _text(pack, "desc")
        if detailed and d:
            col.addWidget(lbl(d, 9, color=MUTED, wrap=True))
        sub = _("{n} sons", n=len(pack["sounds"]))
        if detailed:
            sub += " • " + ", ".join(x["name"] for x in pack["sounds"][:4]) + ("…" if len(pack["sounds"]) > 4 else "")
        col.addWidget(lbl(sub, 8.5, color=MUTED, wrap=detailed))
        h.addLayout(col, 1)
        self.state = lbl("", 9.5, QFont.DemiBold, MUTED)
        self.state.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.button = Button(_("Installer"), None, "ghost", size=9.5)
        self.button.setMinimumHeight(32)
        self.button.clicked.connect(self._install)
        h.addWidget(self.button, 0, Qt.AlignVCenter); h.addWidget(self.state, 0, Qt.AlignVCenter)
        if name in set(win.cfg.get("folders", [])):
            self._mark_installed()
        else:
            self.state.hide()

    def _mark_installed(self):
        self.button.hide()
        self.state.setText("✓  " + _("Installé"))
        self.state.show()

    def _install(self):
        # Pendant le téléchargement : un texte (un bouton désactivé serait grisé).
        self.button.hide()
        self.state.setText(_("Installation…"))
        self.state.show()

        def progress(i, n, _name):
            self.win.ui(lambda: self.state.setText(f"{i + 1} / {n}"))

        def done(added, failed):
            if added or not failed:
                self._mark_installed()
            else:                       # rien n'a pu être téléchargé : on peut réessayer
                self.state.hide()
                self.button.show()
        self.win.install_pack(self.pack, progress, done)


class PacksPanel(QFrame):
    """Colonne « Packs » de l'onglet Explorer."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("card")
        self.setFixedWidth(300)
        v = QVBoxLayout(self); v.setContentsMargins(16, 10, 16, 8); v.setSpacing(8)
        # en-tête cliquable : le panneau se déroule vers le bas, et reste replié sinon
        self.head = QWidget(); self.head.setCursor(Qt.PointingHandCursor); self.head.setFixedHeight(34)
        top = QHBoxLayout(self.head); top.setContentsMargins(0, 0, 0, 0); top.setSpacing(8)
        ic = QLabel(); ic.setPixmap(icon_pixmap("layers", MUTED, 16)); top.addWidget(ic)
        top.addWidget(lbl(_("Packs"), 11.5, QFont.Bold)); top.addStretch(1)
        self.chev = QLabel(); top.addWidget(self.chev)
        self.head.setToolTip(_("Afficher ou masquer les packs"))
        self.head.mousePressEvent = lambda _e: self.set_open(not self.body.isVisible())
        v.addWidget(self.head)
        self.body = QWidget(); bv = QVBoxLayout(self.body); bv.setContentsMargins(0, 0, 0, 0); bv.setSpacing(8)
        bv.addWidget(lbl(_("Des sélections prêtes à l'emploi, chacune dans son propre dossier."), 9, color=MUTED, wrap=True))
        self.rows = QVBoxLayout(); self.rows.setSpacing(0)
        bv.addLayout(self.rows)
        more = Button(_("Tout voir"), None, "ghost", size=9); more.setMinimumHeight(30)
        more.clicked.connect(win.open_packs)
        bv.addWidget(more)
        v.addWidget(self.body)
        self.set_open(bool(win.cfg.get("packs_open", False)), save=False)
        self.sig = _Sig(); self.sig.loaded.connect(self.show_packs)
        self._loaded = False

    def set_open(self, on, save=True):
        self.body.setVisible(on)
        self.chev.setPixmap(icon_pixmap("chevup" if on else "chevdown", MUTED, 16))
        if save:
            self.win.cfg["packs_open"] = bool(on)
            self.win.save_later()

    def load(self):
        if not self._loaded:
            self._loaded = True
            self.show_packs((bundled(), False))
            self.win.bg(lambda: self.sig.loaded.emit(fetch_index()))

    def show_packs(self, payload):
        packs, _online = payload
        while self.rows.count():
            it = self.rows.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for p in packs[:6]:
            self.rows.addWidget(PackRow(self.win, p))


class PacksDialog(BaseDialog):
    """Liste des packs avec un bouton « Installer » ; l'installation est confiée à la fenêtre principale."""

    def __init__(self, win):
        super().__init__(win, _("Packs de sons"), 640, 600)
        self.win = win
        self.lay.addWidget(lbl(_("Des sélections de sons prêtes à l'emploi. Chaque pack s'installe dans son propre dossier."),
                               9.5, color=MUTED, wrap=True))
        self.info = lbl(_("Chargement des packs…"), 9, color=MUTED)
        self.lay.addWidget(self.info)
        self.list_w = QWidget(); self.rows = QVBoxLayout(self.list_w)
        self.rows.setContentsMargins(0, 0, 6, 0); self.rows.setSpacing(0)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame)
        sc.setStyleSheet("QScrollArea{background:transparent;} QScrollArea > QWidget > QWidget{background:transparent;}")
        sc.setWidget(self.list_w)
        self.lay.addWidget(sc, 1)
        self.sig = _Sig(); self.sig.loaded.connect(self.show_packs)
        self.buttons = {}
        win.bg(lambda: self.sig.loaded.emit(fetch_index()))

    def show_packs(self, payload):
        packs, online = payload
        self.info.setText("" if online else _("Hors ligne : liste intégrée à Boomsy"))
        for p in packs:
            self.rows.addWidget(PackRow(self.win, p, detailed=True))
        self.rows.addStretch(1)
