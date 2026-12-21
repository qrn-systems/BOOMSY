# -*- coding: utf-8 -*-
"""Chemins complets des outils de Windows lancés par Boomsy.

Appeler « powershell » ou « control.exe » par leur nom seul laisse Windows les chercher aussi dans le
dossier courant : un faux powershell.exe posé à côté d'un fichier ouvert dans Boomsy pourrait alors être
lancé. On passe donc toujours par le dossier System32 de Windows."""
import os


def system32(*parts):
    root = os.environ.get("SystemRoot") or os.environ.get("windir") or r"C:\Windows"
    return os.path.join(root, "System32", *parts)


def powershell():
    """Chemin complet de Windows PowerShell (ou « powershell » hors Windows, pour les tests)."""
    if os.name != "nt":
        return "powershell"
    return system32("WindowsPowerShell", "v1.0", "powershell.exe")


def control():
    return system32("control.exe") if os.name == "nt" else "control.exe"


def rundll32():
    return system32("rundll32.exe") if os.name == "nt" else "rundll32.exe"
