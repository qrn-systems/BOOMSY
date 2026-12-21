# -*- coding: utf-8 -*-
"""Journal d'erreurs : fichier créé dans le dossier de données, exceptions des fils notées,
messages répétés limités, plantage natif précédent recopié au lancement suivant."""
import os
import subprocess
import sys
import textwrap

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")


def _run(tmp_path, code):
    env = dict(os.environ, APPDATA=str(tmp_path), HOME=str(tmp_path), USERPROFILE=str(tmp_path))
    r = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], cwd=APP, env=env,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    data_dir = os.path.join(str(tmp_path), "Boomsy") if os.name == "nt" else os.path.join(str(tmp_path), ".boomsy")
    return os.path.join(data_dir, "logs")


def test_log_file_threads_and_repeats(tmp_path):
    logs = _run(tmp_path, """
        import threading
        import applog
        log = applog.setup("9.9.9")
        for i in range(50):
            log.warning("toujours pareil")
        def boom():
            raise RuntimeError("panne dans un fil")
        t = threading.Thread(target=boom, name="essai"); t.start(); t.join()
        log.info("fin")
    """)
    text = open(os.path.join(logs, "boomsy.log"), encoding="utf-8").read()
    assert "Boomsy 9.9.9" in text
    assert "panne dans un fil" in text and "essai" in text
    assert text.count("toujours pareil") == 20
    assert "fin" in text


def test_previous_native_crash_is_imported(tmp_path):
    logs = _run(tmp_path, "import applog; applog.setup('1')")
    with open(os.path.join(logs, "crash.log"), "w", encoding="utf-8") as f:
        f.write("Windows fatal exception: access violation\n")
    _run(tmp_path, "import applog; applog.setup('2')")
    text = open(os.path.join(logs, "boomsy.log"), encoding="utf-8").read()
    assert "access violation" in text
    assert os.path.getsize(os.path.join(logs, "crash.log")) == 0
