# -*- coding: utf-8 -*-
"""Explorer : les tendances mélangent les classements de tous les pays."""
import pytest
import requests

import myinstants as mi


class _Rep:
    def __init__(self, names, status=200):
        self.status_code = status
        self.text = "".join(f"<button onclick=\"play('/media/sounds/{n}.mp3')\"></button>"
                            f'<a class="instant-link">{n}</a>' for n in names)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def _site(monkeypatch, pages):
    """pages : {pays: _Rep ou exception}"""
    def get(url, timeout=None):
        rep = pages[url.split("/index/")[1].split("/")[0]]
        if isinstance(rep, Exception):
            raise rep
        return rep
    monkeypatch.setattr(mi, "COUNTRIES", tuple(pages))
    monkeypatch.setattr(mi._http, "get", get)


def test_tendances_melangees_sans_doublon(monkeypatch):
    _site(monkeypatch, {"us": _Rep(["a", "commun", "b"]), "fr": _Rep(["commun", "c"])})
    assert [n for n, _u in mi.trending()] == ["a", "commun", "c", "b"]


def test_un_pays_en_panne_ou_termine_est_ignore(monkeypatch):
    _site(monkeypatch, {"us": requests.ConnectionError("x"), "fr": _Rep([], 404), "es": _Rep(["d"])})
    assert [n for n, _u in mi.trending(3)] == ["d"]


def test_erreur_si_aucun_pays_ne_repond(monkeypatch):
    _site(monkeypatch, {"us": requests.ConnectionError("x"), "fr": _Rep([], 500)})
    with pytest.raises(requests.RequestException):
        mi.trending()
