# -*- coding: utf-8 -*-
"""Convertisseur : un fichier audio ou vidéo → MP3, WAV, OGG, FLAC ou M4A.

La lecture passe par FFmpeg (bibliothèque PyAV), donc aussi les vidéos : seule la piste son est gardée. Le fichier
est converti morceau par morceau, sans être chargé en entier en mémoire. Tout se fait sur le PC, rien n'est envoyé."""
import os
import re
import tempfile
from pathlib import Path

import numpy as np

FORMATS = ("mp3", "wav", "ogg", "flac", "m4a")
LOSSY = ("mp3", "ogg", "m4a")                     # formats où la qualité se règle
QUALITIES = (128, 192, 320)                       # kbit/s
DEFAULT_QUALITY = 192
AUDIO_EXT = (".mp3", ".wav", ".ogg", ".oga", ".opus", ".flac", ".m4a", ".aac", ".wma", ".aif", ".aiff", ".amr", ".ac3")
VIDEO_EXT = (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".flv", ".mpg", ".mpeg", ".ts", ".3gp")
INPUT_EXT = AUDIO_EXT + VIDEO_EXT
MIME = {"mp3": "audio/mpeg", "wav": "audio/wav", "ogg": "audio/ogg", "flac": "audio/flac", "m4a": "audio/mp4"}

_VORBIS_LEVEL = {128: 0.6, 192: 0.4, 320: 0.1}    # libsndfile : 0 = meilleure qualité, 1 = plus petit fichier
_TAGS = ("title", "artist", "album", "date", "genre", "track", "comment")


class NoAudio(Exception):
    """Le fichier ne contient aucune piste son."""


class Cancelled(Exception):
    """Conversion arrêtée par l'utilisateur."""


def _open(src):
    import av
    if isinstance(src, (str, os.PathLike)):
        src = Path(src)               # une chaîne brute serait lue comme une adresse ou un motif (« %d »)
    # fichiers du PC seulement : une liste de lecture déguisée ne peut pas faire ouvrir une adresse web
    c = av.open(src, options={"protocol_whitelist": "file"})
    if not c.streams.audio:
        c.close()
        raise NoAudio()
    return c


def _duration(container, stream):
    if stream.duration and stream.time_base:
        return float(stream.duration * stream.time_base)
    return (container.duration or 0) / 1e6


def probe(src):
    """{seconds, codec, rate, channels} ; seconds vaut 0 si la durée est inconnue."""
    with _open(src) as c:
        s = c.streams.audio[0]
        return {"seconds": _duration(c, s), "codec": s.codec_context.name, "rate": s.codec_context.sample_rate,
                "channels": s.codec_context.channels}


def _rate(fmt, rate):
    """Fréquence de sortie : celle du fichier, ou la plus proche que le format accepte."""
    if fmt in ("wav", "flac") or rate in (32000, 44100, 48000):
        return rate
    return 44100 if rate % 11025 == 0 else 48000


def _frames(container, stream):
    """Morceaux décodés. Un passage abîmé est sauté au lieu d'arrêter toute la conversion."""
    import av
    for packet in container.demux(stream):
        try:
            frames = packet.decode()
        except av.InvalidDataError:
            continue
        yield from frames


def unique_path(folder, name, ext):
    """Chemin libre dans `folder` : « nom.mp3 », puis « nom (2).mp3 »… On n'écrase jamais un fichier."""
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:120] or "son"
    path, n = os.path.join(folder, f"{base}.{ext}"), 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{base} ({n}).{ext}")
        n += 1
    return path


def convert(src, dst, fmt, quality=DEFAULT_QUALITY, progress=None, cancelled=None, title=None):
    """Convertit `src` (chemin ou fichier ouvert) vers `dst`. Renvoie la durée en secondes.

    progress(0..1) est appelé pendant le travail ; cancelled() -> True l'arrête (exception Cancelled).
    `dst` n'apparaît qu'une fois complet : une conversion ratée ou annulée ne laisse rien."""
    if fmt not in FORMATS:
        raise ValueError(f"format inconnu : {fmt}")
    quality = quality if quality in QUALITIES else DEFAULT_QUALITY
    with _open(src) as inp:
        s = inp.streams.audio[0]
        ctx = s.codec_context
        total = _duration(inp, s)
        rate, channels = _rate(fmt, ctx.sample_rate), 1 if ctx.channels == 1 else 2
        deep = ctx.format is not None and ctx.format.name.startswith("s32")     # source en 24 ou 32 bits
        tags = {k.lower(): v for k, v in {**inp.metadata, **s.metadata}.items() if k.lower() in _TAGS}
        if title:
            tags["title"] = title
        fd, tmp = tempfile.mkstemp(prefix=".boomsy-", suffix=".part", dir=os.path.dirname(os.path.abspath(dst)))
        os.close(fd)
        try:
            make = _VorbisOut if fmt == "ogg" else _FFmpegOut
            out = make(tmp, fmt, rate, channels, quality, deep, tags)
            done = 0.0
            try:
                for frame in _frames(inp, s):
                    if cancelled and cancelled():
                        raise Cancelled()
                    out.write(frame)
                    done += frame.samples / frame.sample_rate
                    if progress and total:
                        progress(min(1.0, done / total))
            finally:
                out.close(ok=done > 0)
            if not done:
                raise NoAudio()
            os.replace(tmp, dst)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
    return done


class _FFmpegOut:
    """MP3 (LAME), M4A (AAC), WAV et FLAC."""

    def __init__(self, path, fmt, rate, channels, quality, deep, tags):
        import av
        codec = {"mp3": "libmp3lame", "m4a": "aac", "flac": "flac", "wav": "pcm_s24le" if deep else "pcm_s16le"}[fmt]
        self.c = av.open(Path(path), "w", format={"m4a": "ipod"}.get(fmt, fmt))
        self.c.metadata.update(tags)
        self.s = self.c.add_stream(codec, rate=rate)
        self.s.codec_context.layout = "mono" if channels == 1 else "stereo"
        if fmt in LOSSY:
            self.s.codec_context.bit_rate = quality * 1000
        elif fmt == "flac":
            self.s.codec_context.format = "s32" if deep else "s16"

    def write(self, frame):
        frame.pts = None              # à la suite : les horodatages d'une vidéo n'ajoutent ni trou ni décalage
        self.c.mux(self.s.encode(frame))

    def close(self, ok):
        try:
            if ok:
                self.c.mux(self.s.encode(None))
        finally:
            self.c.close()


class _VorbisOut:
    """OGG Vorbis, par libsndfile : l'encodeur Vorbis fourni avec PyAV est expérimental."""

    def __init__(self, path, fmt, rate, channels, quality, deep, tags):
        import av
        import soundfile as sf
        self.r = av.AudioResampler(format="flt", layout="mono" if channels == 1 else "stereo", rate=rate)
        self.ch = channels
        self.f = sf.SoundFile(path, "w", rate, channels, format="OGG", subtype="VORBIS",
                              compression_level=_VORBIS_LEVEL[quality])
        for k in ("title", "artist", "album", "date", "genre", "comment"):
            if tags.get(k):
                setattr(self.f, k, tags[k])

    def _put(self, frames):
        for f in frames:
            self.f.write(np.ascontiguousarray(f.to_ndarray().reshape(-1, self.ch)))

    def write(self, frame):
        frame.pts = None
        self._put(self.r.resample(frame))

    def close(self, ok):
        try:
            if ok:
                self._put(self.r.resample(None))
        finally:
            self.f.close()


def decode(path):
    """Tout le son d'un fichier que libsndfile ne lit pas (M4A…) : tableau (trames × canaux) float32 et fréquence."""
    import av
    with _open(path) as c:
        s = c.streams.audio[0]
        rate, ch = s.codec_context.sample_rate, 1 if s.codec_context.channels == 1 else 2
        r = av.AudioResampler(format="flt", layout="mono" if ch == 1 else "stereo", rate=rate)
        parts = []
        for frame in _frames(c, s):
            frame.pts = None
            parts += [f.to_ndarray().reshape(-1, ch) for f in r.resample(frame)]
        parts += [f.to_ndarray().reshape(-1, ch) for f in r.resample(None)]
    if not parts:
        raise NoAudio()
    return np.concatenate(parts).astype(np.float32, copy=False), rate
