# -*- coding: utf-8 -*-
"""Texte -> voix avec les voix installées dans Windows : voix classiques (System.Speech / SAPI 5)
et voix modernes de Windows 10/11 (Windows.Media.SpeechSynthesis, souvent plus naturelles).

Le texte est transmis par variable d'environnement (aucune injection possible dans la commande).
"""
from i18n import _
import os
import subprocess
import tempfile
import uuid

import winpaths

_FLAGS = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW


def _ps(script, env_extra=None, timeout=60):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    full = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Add-Type -AssemblyName System.Speech; " + script
    r = subprocess.run([winpaths.powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", full],
                       capture_output=True, timeout=timeout, env=env, creationflags=_FLAGS)
    out = r.stdout.decode("utf-8", "replace")
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode != 0:
        raise RuntimeError(err.strip().splitlines()[-1] if err.strip() else _('code {a0}', a0=(r.returncode)))
    return out


WINRT = "winrt:"      # préfixe des voix modernes dans les identifiants de voix

_WINRT_PRELUDE = (
    "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
    "$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]; "
    "$null = [Windows.Storage.Streams.DataReader,Windows.Storage.Streams,ContentType=WindowsRuntime]; "
    "$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and "
    "$_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
    "function Await($op, [Type]$t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); "
    "$null = $task.Wait(-1); $task.Result }; ")


def list_winrt_voices():
    """[(nom, langue)] des voix modernes de Windows 10/11 ([] si indisponibles)."""
    if os.name != "nt":
        return []
    try:
        out = _ps(_WINRT_PRELUDE + "foreach ($v in [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices) { "
                  "Write-Output ($v.DisplayName + '|' + $v.Language) }", timeout=30)
    except Exception:
        return []
    res = []
    for line in out.splitlines():
        if "|" in line:
            n, c = line.strip().split("|", 1)
            res.append((n, c))
    return res


def list_all_voices():
    """[(identifiant, libellé, langue)] : voix modernes d'abord (plus naturelles), puis classiques ;
    françaises en premier dans chaque groupe."""
    modern = [(WINRT + n, f"{n} ★", c) for n, c in list_winrt_voices()]
    classic = [(n, n, c) for n, c in list_voices()]
    key = lambda v: (not v[2].lower().startswith("fr"), v[1])
    return sorted(modern, key=key) + sorted(classic, key=key)


def list_voices():
    """[(nom, langue)] des voix disponibles, françaises en premier."""
    out = _ps("$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "foreach ($v in $s.GetInstalledVoices()) { if ($v.Enabled) { "
              "Write-Output ($v.VoiceInfo.Name + '|' + $v.VoiceInfo.Culture.Name) } }", timeout=30)
    voices = []
    for line in out.splitlines():
        if "|" in line:
            n, c = line.strip().split("|", 1)
            voices.append((n, c))
    voices.sort(key=lambda v: (not v[1].lower().startswith("fr"), v[0]))
    return voices


def synthesize(text, voice=None, rate=0):
    """Crée un fichier WAV et renvoie son chemin. rate : -10 (lent) à 10 (rapide)."""
    folder = os.path.join(tempfile.gettempdir(), "Boomsy-tts")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"tts_{uuid.uuid4().hex[:8]}.wav")
    if voice and voice.startswith(WINRT):
        return _synthesize_winrt(text, voice[len(WINRT):], rate, path)
    script = ("$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "if ($env:BOOMSY_TTS_VOICE) { $s.SelectVoice($env:BOOMSY_TTS_VOICE) }; "
              "$s.Rate = [int]$env:BOOMSY_TTS_RATE; $s.Volume = 100; "
              "$s.SetOutputToWaveFile($env:BOOMSY_TTS_OUT); $s.Speak($env:BOOMSY_TTS_TEXT); $s.Dispose(); Write-Output 'ok'")
    _ps(script, {"BOOMSY_TTS_TEXT": text, "BOOMSY_TTS_VOICE": voice or "", "BOOMSY_TTS_RATE": str(int(rate)),
                 "BOOMSY_TTS_OUT": path})
    if not os.path.exists(path) or os.path.getsize(path) < 100:
        raise RuntimeError(_("Aucun son généré"))
    return path


def winrt_speaking_rate(rate):
    """-10..10 (comme SAPI) -> 0,5..3 (SpeakingRate de Windows.Media, 1 = normal)."""
    return max(0.5, min(3.0, 1.1 ** int(rate)))


def _synthesize_winrt(text, name, rate, path):
    script = (_WINRT_PRELUDE +
              "$s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer; "
              "$v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -eq $env:BOOMSY_TTS_VOICE } | Select-Object -First 1; "
              "if ($v) { $s.Voice = $v }; "
              "try { $s.Options.SpeakingRate = [double]$env:BOOMSY_TTS_RATE } catch { }; "
              "$st = Await ($s.SynthesizeTextToStreamAsync($env:BOOMSY_TTS_TEXT)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]); "
              "$r = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0)); "
              "$n = [uint32]$st.Size; $null = Await ($r.LoadAsync($n)) ([uint32]); "
              "$b = New-Object byte[] $n; $r.ReadBytes($b); [IO.File]::WriteAllBytes($env:BOOMSY_TTS_OUT, $b); Write-Output 'ok'")
    _ps(script, {"BOOMSY_TTS_TEXT": text, "BOOMSY_TTS_VOICE": name, "BOOMSY_TTS_RATE": f"{winrt_speaking_rate(rate):.3f}",
                 "BOOMSY_TTS_OUT": path})
    if not os.path.exists(path) or os.path.getsize(path) < 100:
        raise RuntimeError(_("Aucun son généré"))
    return path
