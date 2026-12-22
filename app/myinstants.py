# -*- coding: utf-8 -*-
import os, re, hashlib
import html as htmlmod
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
from urllib.parse import urljoin, quote_plus, urlparse, unquote

import requests

BASE = "https://www.myinstants.com"
# Classements mélangés dans Explorer
COUNTRIES = ("us", "fr", "es", "br", "de", "it", "gb", "mx", "ca", "pt", "nl", "pl", "tr", "ru", "ar", "in", "jp", "kr")
_http = requests.Session()
_http.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
})

_PLAY_RE = re.compile(r"""play\(\s*['"]([^'"]+\.(?:mp3|wav|ogg|m4a|flac))['"]""", re.I)
_LINK_RE = re.compile(r"""<a\b[^>]*instant-link[^>]*>(.*?)</a>""", re.I | re.S)
_TITLE_RE = re.compile(r"""title\s*=\s*["'](?:Jouer le son|Play|Reproducir)\s*(.*?)(?:\s+sound)?["']""", re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(s):
    return htmlmod.unescape(_TAG_RE.sub("", s)).strip()


def parse_instants(page):
    out, seen = [], set()
    matches = list(_PLAY_RE.finditer(page))
    for k, m in enumerate(matches):
        limit = matches[k + 1].start() if k + 1 < len(matches) else m.end() + 3000
        url = urljoin(BASE, m.group(1))
        if url in seen:
            continue
        seen.add(url)
        name = None
        lm = _LINK_RE.search(page, m.end(), limit)
        if lm:
            name = _clean(lm.group(1))
        if not name:
            tag_start = page.rfind("<", 0, m.start())
            tag_end = page.find(">", m.end())
            tm = _TITLE_RE.search(page, tag_start, tag_end + 1 if tag_end > 0 else m.end() + 500)
            if tm:
                name = _clean(tm.group(1))
        if not name:
            name = os.path.splitext(unquote(os.path.basename(urlparse(url).path)))[0].replace("_", " ")
        out.append((name, url))
    return out


def search(query, page=1):
    r = _http.get(f"{BASE}/fr/search/?name={quote_plus(query)}&page={page}", timeout=15)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return parse_instants(r.text)


def _country_index(country, page):
    """Une page du classement d'un pays ([] au-delà de la dernière page)."""
    r = _http.get(f"{BASE}/en/index/{country}/?page={page}", timeout=15)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return parse_instants(r.text)


def trending(page=1):
    """Tendances du monde entier : les classements de tous les pays de COUNTRIES, mélangés à tour de rôle
    et sans doublon. Un pays qui ne répond pas est ignoré ; l'erreur ne remonte que si aucun ne répond."""
    lists, error = [], None
    with ThreadPoolExecutor(max_workers=len(COUNTRIES)) as pool:
        for job in [pool.submit(_country_index, c, page) for c in COUNTRIES]:
            try:
                lists.append(job.result())
            except requests.RequestException as ex:
                error = ex
    if error and not lists:
        raise error
    out, seen = [], set()
    for row in zip_longest(*lists):
        for item in row:
            if item and item[1] not in seen:
                seen.add(item[1])
                out.append(item)
    return out


def local_path_for(url, folder):
    base = unquote(os.path.basename(urlparse(url).path)) or "son.mp3"
    base = re.sub(r'[^\w.\- ]', "_", base)
    h = hashlib.md5(url.encode()).hexdigest()[:6]
    return os.path.join(folder, f"{h}_{base}")


def download(url, folder):
    path = local_path_for(url, folder)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    r = _http.get(url, timeout=30)
    r.raise_for_status()
    with open(path + ".part", "wb") as f:
        f.write(r.content)
    os.replace(path + ".part", path)
    return path
