# -*- coding: utf-8 -*-
"""Reconnexion audio automatique : micro, casque et VB-Cable branchés / débranchés pendant que Boomsy tourne.
Le scénario tourne dans un processus séparé (faux PortAudio, dossier de données temporaire)."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def test_hotplug_scenario(tmp_path):
    env = dict(os.environ, APPDATA=str(tmp_path), HOME=str(tmp_path), USERPROFILE=str(tmp_path),
               QT_QPA_PLATFORM="offscreen")
    r = subprocess.run([sys.executable, os.path.join(HERE, "reconnect_scenario.py")], env=env,
                       capture_output=True, text=True, timeout=120)
    print(r.stdout)
    assert r.returncode == 0 and "SCENARIO OK" in r.stdout, r.stdout + r.stderr
