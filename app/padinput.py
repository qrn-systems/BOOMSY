# -*- coding: utf-8 -*-
"""Manettes (Xbox, PlayStation via Steam/DS4Windows…) et contrôleurs MIDI : déclencher les sons du board.

- manette : XInput (xinput1_4.dll), lu 100 fois par seconde dans un fil à part ;
- MIDI : winmm (midiIn*), tous les appareils branchés, rebranchement détecté toutes les 3 s.
Chaque appui produit un identifiant court (« pad:A », « midi:note:36 », « midi:cc:20 ») envoyé à `on_event`
depuis un fil de fond : c'est à l'appelant de revenir sur le fil de l'interface."""
import atexit
import collections
import logging
import sys
import threading
import time

log = logging.getLogger("boomsy")

# bits de XINPUT_GAMEPAD.wButtons
XINPUT_BUTTONS = [
    (0x1000, "A"), (0x2000, "B"), (0x4000, "X"), (0x8000, "Y"),
    (0x0100, "LB"), (0x0200, "RB"), (0x0001, "UP"), (0x0002, "DOWN"), (0x0004, "LEFT"), (0x0008, "RIGHT"),
    (0x0010, "START"), (0x0020, "BACK"), (0x0040, "LS"), (0x0080, "RS"),
]
TRIGGER_ON = 128            # gâchettes LT / RT : appui au-delà de la moitié

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def pressed_buttons(prev, cur, prev_lt=0, cur_lt=0, prev_rt=0, cur_rt=0):
    """Boutons qui viennent d'être enfoncés (fronts montants)."""
    out = [name for bit, name in XINPUT_BUTTONS if cur & bit and not prev & bit]
    if cur_lt >= TRIGGER_ON > prev_lt:
        out.append("LT")
    if cur_rt >= TRIGGER_ON > prev_rt:
        out.append("RT")
    return out


def midi_event(msg, cc_state=None):
    """Message court winmm (DWORD) -> identifiant d'appui, ou None (relâchement, horloge…)."""
    status, d1, d2 = msg & 0xFF, (msg >> 8) & 0x7F, (msg >> 16) & 0x7F
    kind = status & 0xF0
    if kind == 0x90 and d2 > 0:
        return f"midi:note:{d1}"
    if kind == 0xB0:
        # boutons en mode CC : 127 à l'appui, 0 au relâchement -> on ne garde que le front montant
        st = cc_state if cc_state is not None else {}
        was = st.get(d1, 0)
        st[d1] = d2
        if d2 >= 64 > was:
            return f"midi:cc:{d1}"
    return None


def describe(ev):
    """Texte lisible pour un identifiant (« Manette : A », « MIDI : note 36 (C2) »)."""
    from i18n import _
    if not ev:
        return ""
    parts = ev.split(":")
    if parts[0] == "pad" and len(parts) == 2:
        return _("Manette : {b}", b=parts[1])
    if parts[0] == "midi" and len(parts) == 3:
        n = int(parts[2]) if parts[2].isdigit() else 0
        if parts[1] == "note":
            return _("MIDI : note {n} ({name})", n=n, name=f"{NOTE_NAMES[n % 12]}{n // 12 - 1}")
        return _("MIDI : bouton CC {n}", n=n)
    return ev


_ACTIVE = None


@atexit.register
def _shutdown():
    if _ACTIVE is not None:
        _ACTIVE.close()


class PadInput:
    def __init__(self, on_event):
        self.on_event = on_event
        self.gamepad = False
        self.midi = False
        self._learn = None
        self._stop = threading.Event()
        self._q = collections.deque()
        self._wake = threading.Event()
        self._threads = []
        self._midi_handles = {}
        self._midi_cb = None
        self._cc = {}
        self.midi_names = []
        self.pads_connected = 0

    @property
    def supported(self):
        return sys.platform == "win32"

    def configure(self, cfg, start=False):
        """Applique les réglages. Les fils ne démarrent que si un son est associé (start=True)
        ou pendant une association (learn) : rien ne tourne pour qui n'utilise pas de manette."""
        self.gamepad = bool(cfg.get("gamepad", True))
        self.midi = bool(cfg.get("midi", True))
        if start:
            self.ensure_running()

    def ensure_running(self):
        global _ACTIVE
        if self.supported and not self._threads and (self.gamepad or self.midi):
            if _ACTIVE is not None and _ACTIVE is not self:
                _ACTIVE.close()            # une seule instance lit les manettes à la fois
            _ACTIVE = self
            for target, name in ((self._xinput_loop, "boomsy-gamepad"), (self._midi_loop, "boomsy-midi"),
                                 (self._dispatch_loop, "boomsy-padinput")):
                t = threading.Thread(target=target, name=name, daemon=True)
                t.start()
                self._threads.append(t)

    def close(self):
        """Arrête les fils et ferme les appareils MIDI (avant la fin du programme : le rappel winmm
        ne doit plus pouvoir être appelé une fois Python arrêté)."""
        self._stop.set()
        self._wake.set()
        for t in self._threads:
            if t is not threading.current_thread():
                t.join(4.0)
        self._threads = []

    def learn(self, cb):
        """Le prochain appui (manette ou MIDI) est envoyé à cb au lieu de déclencher un son."""
        self._learn = cb
        self.ensure_running()

    def cancel_learn(self):
        self._learn = None

    def emit(self, ev):
        self._q.append(ev)
        self._wake.set()

    def _dispatch_loop(self):
        while not self._stop.is_set():
            self._wake.wait(1.0)
            self._wake.clear()
            while self._q:
                ev = self._q.popleft()
                cb, self._learn = self._learn, None
                try:
                    (cb or self.on_event)(ev)
                except Exception:
                    log.warning("Entrée manette/MIDI : erreur dans le traitement de %s", ev, exc_info=True)

    # --- manette
    def _xinput_loop(self):
        import ctypes
        from ctypes import wintypes

        class GAMEPAD(ctypes.Structure):
            _fields_ = [("wButtons", wintypes.WORD), ("bLeftTrigger", ctypes.c_ubyte), ("bRightTrigger", ctypes.c_ubyte),
                        ("sThumbLX", ctypes.c_short), ("sThumbLY", ctypes.c_short),
                        ("sThumbRX", ctypes.c_short), ("sThumbRY", ctypes.c_short)]

        class STATE(ctypes.Structure):
            _fields_ = [("dwPacketNumber", wintypes.DWORD), ("Gamepad", GAMEPAD)]

        dll = None
        for name in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
            try:
                dll = ctypes.WinDLL(name)
                break
            except OSError:
                continue
        if dll is None:
            log.info("XInput introuvable : manettes désactivées")
            return
        get = dll.XInputGetState
        get.argtypes = [wintypes.DWORD, ctypes.POINTER(STATE)]
        get.restype = wintypes.DWORD
        st = STATE()
        prev = [None] * 4
        next_scan = [0.0] * 4
        while not self._stop.is_set():
            now = time.monotonic()
            n = 0
            for i in range(4):
                if prev[i] is None and now < next_scan[i]:
                    continue                    # manette absente : on ne revérifie que toutes les 2 s
                if get(i, ctypes.byref(st)) != 0:
                    prev[i] = None
                    next_scan[i] = now + 2.0
                    continue
                n += 1
                g = st.Gamepad
                cur = (g.wButtons, g.bLeftTrigger, g.bRightTrigger)
                if prev[i] is not None and self.gamepad:
                    p = prev[i]
                    for b in pressed_buttons(p[0], cur[0], p[1], cur[1], p[2], cur[2]):
                        self.emit(f"pad:{b}")
                prev[i] = cur
            self.pads_connected = n
            time.sleep(0.01 if n else 0.25)

    # --- MIDI
    def _midi_loop(self):
        import ctypes
        from ctypes import wintypes
        try:
            winmm = ctypes.WinDLL("winmm")
        except OSError:
            return
        CB = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.UINT, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t)
        MIM_DATA = 0x3C3

        def cb(h, msg, inst, p1, p2):
            # fil système de winmm : on se contente de mettre l'appui en file
            if msg == MIM_DATA and self.midi:
                ev = midi_event(int(p1) & 0xFFFFFFFF, self._cc)
                if ev:
                    self.emit(ev)
        self._midi_cb = CB(cb)

        class CAPS(ctypes.Structure):
            _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("vDriverVersion", wintypes.UINT),
                        ("szPname", wintypes.WCHAR * 32), ("dwSupport", wintypes.DWORD)]

        winmm.midiInOpen.argtypes = [ctypes.POINTER(wintypes.HANDLE), wintypes.UINT, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
        winmm.midiInStart.argtypes = [wintypes.HANDLE]
        winmm.midiInStop.argtypes = [wintypes.HANDLE]
        winmm.midiInClose.argtypes = [wintypes.HANDLE]
        winmm.midiInReset.argtypes = [wintypes.HANDLE]
        winmm.midiInGetDevCapsW.argtypes = [ctypes.c_size_t, ctypes.POINTER(CAPS), wintypes.UINT]
        CALLBACK_FUNCTION = 0x30000
        cb_ptr = ctypes.cast(self._midi_cb, ctypes.c_void_p)
        while not self._stop.is_set():
            try:
                names = []
                for i in range(winmm.midiInGetNumDevs()):
                    caps = CAPS()
                    if winmm.midiInGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                        names.append(caps.szPname)
                if names != self.midi_names:
                    # appareils branchés / débranchés : on rouvre tout (les numéros changent)
                    for h in self._midi_handles.values():
                        winmm.midiInStop(h); winmm.midiInClose(h)
                    self._midi_handles = {}
                    for i, nm in enumerate(names):
                        h = wintypes.HANDLE()
                        if winmm.midiInOpen(ctypes.byref(h), i, cb_ptr, 0, CALLBACK_FUNCTION) == 0:
                            winmm.midiInStart(h)
                            self._midi_handles[i] = h
                        else:
                            log.info("MIDI : impossible d'ouvrir %s (déjà utilisé par un autre logiciel ?)", nm)
                    self.midi_names = names
                    if names:
                        log.info("MIDI : %s", ", ".join(names))
            except Exception:
                log.warning("MIDI : erreur pendant la détection", exc_info=True)
            self._stop.wait(3.0)
        for h in self._midi_handles.values():
            try:
                winmm.midiInStop(h); winmm.midiInReset(h); winmm.midiInClose(h)
            except Exception:
                pass
        self._midi_handles = {}
