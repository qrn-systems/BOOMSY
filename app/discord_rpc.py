# -*- coding: utf-8 -*-
"""Discord Rich Presence : « Joue à Boomsy » sur le profil Discord, avec un bouton de téléchargement.

Parle directement au client Discord par son tube local (\\\\.\\pipe\\discord-ipc-N), sans librairie.
Rien ne part sur Internet : c'est Discord, s'il est ouvert, qui affiche l'activité.
Tout tourne dans un fil à part : si Discord est fermé, on réessaie tranquillement plus tard."""
import json
import logging
import os
import struct
import sys
import threading
import time
import uuid

log = logging.getLogger("boomsy")

# Identifiant public de l'application Discord (Discord Developer Portal → Applications → Application ID).
# Le nom affiché (« Joue à … ») et l'image sont ceux réglés dans ce portail : renommer l'application en
# « Boomsy » et y remplacer l'image du logo. Ce n'est pas un secret. BOOMSY_DISCORD_APP_ID="" la désactive (tests).
CLIENT_ID = os.environ.get("BOOMSY_DISCORD_APP_ID", "1582022639512457339")
DOWNLOAD_URL = "https://github.com/qrn-systems/Boomsy/releases/latest"
LARGE_IMAGE = "boomsy"        # nom de l'image envoyée dans Rich Presence → Art Assets

OP_HANDSHAKE, OP_FRAME, OP_CLOSE = 0, 1, 2
MIN_INTERVAL = 15.0          # Discord limite à 5 mises à jour / 20 s


def pack(op, payload):
    data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return struct.pack("<II", op, len(data)) + data


def unpack(raw):
    op, n = struct.unpack("<II", raw[:8])
    return op, json.loads(raw[8:8 + n].decode("utf-8") or "null")


def build_activity(details, state, start, button_label, large_text="Boomsy"):
    act = {
        "details": details[:128],
        "timestamps": {"start": int(start)},
        "assets": {"large_image": LARGE_IMAGE, "large_text": large_text[:128]},
        "buttons": [{"label": button_label[:32], "url": DOWNLOAD_URL}],
        "instance": False,
    }
    if state:
        act["state"] = state[:128]
    return act


class Presence:
    def __init__(self, client_id=CLIENT_ID):
        self.client_id = client_id
        self.enabled = False
        self.start = time.time()
        self._want = None            # activité voulue (dict) ou None pour l'effacer
        self._sent = object()
        self._last = 0.0
        self._pipe = None
        self._wake = threading.Event()
        self._thread = None

    @property
    def supported(self):
        return bool(self.client_id) and sys.platform == "win32"

    def set_enabled(self, on):
        self.enabled = bool(on) and self.supported
        if self.enabled and (self._thread is None or not self._thread.is_alive()):
            self._thread = threading.Thread(target=self._loop, name="boomsy-discord", daemon=True)
            self._thread.start()
        self._wake.set()

    def update(self, details, state, button_label):
        self._want = build_activity(details, state, self.start, button_label)
        self._wake.set()

    # --- fil de fond
    def _connect(self):
        for i in range(10):
            try:
                f = open(r"\\.\pipe\discord-ipc-%d" % i, "r+b", buffering=0)
            except OSError:
                continue
            try:
                f.write(pack(OP_HANDSHAKE, {"v": 1, "client_id": self.client_id}))
                op, msg = self._read(f)
                if op == OP_FRAME and (msg or {}).get("evt") == "READY":
                    return f
                log.info("Discord RPC : réponse inattendue %s", msg)
            except Exception:
                log.debug("Discord RPC : tube %d inutilisable", i, exc_info=True)
            try:
                f.close()
            except Exception:
                pass
        return None

    @staticmethod
    def _read(f):
        head = f.read(8)
        if len(head) < 8:
            raise OSError("tube fermé")
        n = struct.unpack("<II", head)[1]
        body = b""
        while len(body) < n:
            chunk = f.read(n - len(body))
            if not chunk:
                raise OSError("tube fermé")
            body += chunk
        return unpack(head + body)

    def _send(self, activity):
        payload = {"cmd": "SET_ACTIVITY", "args": {"pid": os.getpid()}, "nonce": str(uuid.uuid4())}
        if activity is not None:
            payload["args"]["activity"] = activity
        self._pipe.write(pack(OP_FRAME, payload))
        self._read(self._pipe)

    def _close(self):
        if self._pipe is not None:
            try:
                self._pipe.close()
            except Exception:
                pass
        self._pipe = None
        self._sent = object()

    def _loop(self):
        while True:
            self._wake.wait(30)
            self._wake.clear()
            want = self._want if self.enabled else None
            if not self.enabled and self._pipe is None:
                continue
            wait = MIN_INTERVAL - (time.time() - self._last)
            if wait > 0 and self._pipe is not None:
                time.sleep(wait)
                want = self._want if self.enabled else None
            try:
                if self._pipe is None:
                    if not self.enabled:
                        continue
                    self._pipe = self._connect()
                    if self._pipe is None:
                        continue          # Discord fermé : on réessaie au prochain réveil (30 s max)
                if want != self._sent:
                    self._send(want)
                    self._sent = want
                    self._last = time.time()
                if not self.enabled:
                    self._close()
            except Exception:
                log.debug("Discord RPC : connexion perdue", exc_info=True)
                self._close()
