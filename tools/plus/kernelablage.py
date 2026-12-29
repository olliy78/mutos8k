#!/usr/bin/env python3
"""Plan 72 H2: store of finished host-built kernels, addressed by the checksum of everything that determines them (the key is
made by hostbau.schluessel()).  Not committed: work/kernelablage (env MUTOS_KERNELABLAGE).  MUTOS_ABLAGE=0 switches it off,
MUTOS_ABLAGE_MB limits its size (default 200, the least recently used entries go first).

  holen(key)            -> {name: bytes} or None (a damaged entry is removed and counts as missing)
  ablegen(key, files)   atomic (rename of a finished folder); safe with concurrent users
  sperre(key)           context manager: one builder per key, the others wait and then get the entry
  eintraege(), leeren()
"""
import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import tempfile
import time

WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUMMEN = "summen.json"
GRENZE_MB = 200


def ordner():
    return os.path.abspath(os.environ.get("MUTOS_KERNELABLAGE") or os.path.join(WURZEL, "work", "kernelablage"))


def aktiv():
    return os.environ.get("MUTOS_ABLAGE", "1") != "0"


def _summe(inhalt):
    return hashlib.sha256(inhalt).hexdigest()


@contextlib.contextmanager
def _flock(name):
    os.makedirs(os.path.join(ordner(), "sperren"), exist_ok=True)
    with open(os.path.join(ordner(), "sperren", name), "w") as f:      # lock files are never removed
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def sperre(key):
    return _flock("bau-" + key[:2])


def _entfernen(pfad):
    """make the folder `pfad` disappear at once, then delete it"""
    try:
        weg = tempfile.mkdtemp(prefix=".weg-", dir=ordner())
        os.rename(pfad, os.path.join(weg, "e"))
    except OSError:
        return
    shutil.rmtree(weg, ignore_errors=True)


def holen(key):
    d = os.path.join(ordner(), key)
    if not os.path.isdir(d):
        return None
    try:
        with open(os.path.join(d, SUMMEN), "rb") as f:
            s = json.load(f)
        if s["schluessel"] != key or not s["dateien"]:
            raise ValueError("entry of another key")
        aus = {}
        for name, soll in s["dateien"].items():
            with open(os.path.join(d, name), "rb") as f:
                aus[name] = f.read()
            if _summe(aus[name]) != soll:
                raise ValueError(name)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print("kernel store: entry %s is damaged, removed" % key[:12])
        _entfernen(d)
        return None
    try:
        os.utime(d)
    except OSError:
        pass
    return aus


def ablegen(key, dateien):
    os.makedirs(ordner(), exist_ok=True)
    neu = tempfile.mkdtemp(prefix=".neu-", dir=ordner())
    for name, inhalt in dateien.items():
        with open(os.path.join(neu, name), "wb") as f:
            f.write(inhalt)
    with open(os.path.join(neu, SUMMEN), "w") as f:
        json.dump({"schluessel": key, "dateien": {n: _summe(i) for n, i in dateien.items()}}, f)
    try:
        os.rename(neu, os.path.join(ordner(), key))
    except OSError:              # somebody else stored the same key
        shutil.rmtree(neu, ignore_errors=True)
    aufraeumen(behalten=key)


def eintraege():
    """-> [(mtime, bytes, key)], oldest first"""
    aus = []
    try:
        namen = os.listdir(ordner())
    except OSError:
        return aus
    for n in namen:
        d = os.path.join(ordner(), n)
        if len(n) != 64 or not os.path.isdir(d):
            continue
        try:
            aus.append((os.path.getmtime(d), sum(os.path.getsize(os.path.join(d, x)) for x in os.listdir(d)), n))
        except OSError:
            pass
    return sorted(aus)


def aufraeumen(behalten=None):
    """remove the oldest entries above the size limit and leftovers of interrupted runs"""
    with _flock("aufraeumen"):
        for n in os.listdir(ordner()):
            d = os.path.join(ordner(), n)
            try:
                if n.startswith((".neu-", ".weg-")) and time.time() - os.path.getmtime(d) > 86400:
                    shutil.rmtree(d, ignore_errors=True)
            except OSError:
                pass
        alle = eintraege()
        rest = sum(g for _, g, _ in alle)
        grenze = float(os.environ.get("MUTOS_ABLAGE_MB") or GRENZE_MB) * 1000000
        for _, g, n in alle:
            if rest <= grenze:
                break
            if n != behalten:
                _entfernen(os.path.join(ordner(), n))
                rest -= g


def leeren():
    """remove every entry and every extracted guest root"""
    if not os.path.isdir(ordner()):
        return 0
    n = 0
    for _, _, k in eintraege():
        _entfernen(os.path.join(ordner(), k))
        n += 1
    for name in os.listdir(ordner()):
        d = os.path.join(ordner(), name)
        if name.startswith("wurzel-"):
            if os.path.isdir(d):
                _entfernen(d)
            else:
                os.unlink(d)
    return n
