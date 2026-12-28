"""The German ICON global model (DWD open data, icosahedral ~13 km) behind the same call as daily.gfs_fields
(Fahad, 19 Dec 2026: «غير الأنهار الجوية إلى الألماني، وغير درجات الحرارة السطحية برضو إلى الألماني، وغير أماكن تصادم
الرياح في الجزيرة العربية والبحر الأحمر إلى الألماني»; he and the doctor find ICON the best for atmospheric rivers, surface
temperature and where the surface winds collide over the terrain).

fields_like_gfs(base, allow) -> f(cycle, fh, res="0p25", fields=[(name, GFS regex)]) returning the same arrays as
gfs_fields (lat 90..-90, lon 0..359.75, 721 x 1440). Only the ICON parameters in `allow` are read from ICON; every other
field, any hour past the ICON run (00/12 UTC runs reach 180 h = 7.5 days: hourly to 78 h, 3-hourly after) and any
failure is answered by `base` (GFS or the ECMWF wrapper), so a map is never lost. LAST.icon tells the caller whether
ICON answered its last call (the map header then names ICON).

Data: https://opendata.dwd.de/weather/nwp/v1/m/icon/p/<VAR>[/lvt1/100/lv1/<Pa>]/r/<run ISO>/s/PT<HHH>H00M.grib2
(the layout since late 2026; DWD keeps about 24 h of runs). The icosahedral cells are put on the 0.25 deg grid by the
nearest cell (CLAT/CLON of the run; the 13 km cells are finer than the 28 km grid). Specific humidity on pressure
levels is not given: q from RELHUM and T (Bolton, over water), as icon_cmp.py.
The raw files are kept in /tmp/icon_cache for the run (the 3-hourly map workers are separate processes).
"""
import os
import http.client
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import numpy as np

BASE = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p"
CACHE = "/tmp/icon_cache"
NAME_AR = "الألماني"
DEADLINE = 180      # seconds for one whole file (normally 1-3 s)
SLICE = 12          # seconds for one connection: a slower one is dropped and the file goes on from where it stood
OPEN = (4, 4, 4, 6, 6, 12, 12, 12)   # seconds a new connection gets to answer, try after try (see _http)
# GFS pattern -> (ICON parameter, level from the pattern or "", scale, offset)
MAP = [(r":TMP:(\d+) mb:", "T", 1.0, 0.0), (r":RH:(\d+) mb:", "RELHUM", 1.0, 0.0),
       (r":UGRD:(\d+) mb:", "U", 1.0, 0.0), (r":VGRD:(\d+) mb:", "V", 1.0, 0.0),
       (r":HGT:(\d+) mb:", "FI", 1 / 9.80665, 0.0), (r":SPFH:(\d+) mb:", "QV", 1.0, 0.0),
       (r":UGRD:10 m above ground:", "U_10M", 1.0, 0.0), (r":VGRD:10 m above ground:", "V_10M", 1.0, 0.0),
       (r":TMP:2 m above ground:", "T_2M", 1.0, 0.0), (r":DPT:2 m above ground:", "TD_2M", 1.0, 0.0),
       (r":MSLET:mean sea level:", "PMSL", 1.0, 0.0), (r":PRMSL:mean sea level:", "PMSL", 1.0, 0.0),
       (r":PWAT:entire", "TQV", 1.0, 0.0), (r":PRES:surface:", "PS", 1.0, 0.0)]
# what each map takes from ICON (the rest stays on its old model: CAPE on GFS, its thresholds were fitted on GFS)
WINDS = {"U_10M", "V_10M", "U", "V"}
TEMP2M = {"T_2M"}

FALLBACK = {"n": 0}
LAST = threading.local()
_RUNS = {}          # cycle -> (icon run, hours from the run to the cycle) or None
_IDX = {}           # "idx" -> int32 index of the ICON cell for each 0.25 deg point (721 * 1440)
_MEM = {}           # (run, var, lev, step) -> 721 x 1440 float32
_LOCK = threading.Lock()
_LOCK_P = threading.Lock()


class OutOfRange(ValueError):
    pass


def last_icon():
    return bool(getattr(LAST, "icon", False))


def steps(run):
    end = 180 if run[8:10] in ("00", "12") else 120
    return list(range(0, 79)) + list(range(81, end + 1, 3))


def _url(var, run, step, lev=""):
    r = f"{run[:4]}-{run[4:6]}-{run[6:8]}T{run[8:10]}%3A00"
    mid = f"{var}/lvt1/100/lv1/{int(lev) * 100}" if lev else var
    return f"{BASE}/{mid}/r/{r}/s/PT{step:03d}H00M.grib2"


_POOL = {"pid": 0, "idle": []}     # open connections waiting for the next file (this process only)


def _connect(url, timeout):
    """an open connection to the host and whether it was used before: (connection, True/False)"""
    with _LOCK_P:
        if _POOL["pid"] != os.getpid():       # a forked worker never shares its parent's sockets
            _POOL.update(pid=os.getpid(), idle=[])
        if _POOL["idle"]:
            c = _POOL["idle"].pop()
            c.sock.settimeout(timeout)
            return c, True
    u = urllib.parse.urlsplit(url)
    kind = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    px = None if urllib.request.proxy_bypass(u.hostname) else urllib.request.getproxies().get(u.scheme)
    if px and u.scheme == "https":
        q = urllib.parse.urlsplit(px)
        c = kind(q.hostname, q.port, timeout=timeout)
        c.set_tunnel(u.hostname, u.port or 443)
    else:
        c = kind(u.hostname, u.port, timeout=timeout)
    return c, False


def _release(c, r):
    """keep the connection for the next file when the answer was read to its end, else close it"""
    if r is not None and r.isclosed() and not r.will_close and c.sock is not None:
        with _LOCK_P:
            if _POOL["pid"] == os.getpid() and len(_POOL["idle"]) < 8:
                _POOL["idle"].append(c)
                return
    c.close()


def _http(url, tries=len(OPEN), head=False):
    """the whole file. 25 Dec 2026: some DWD connections trickled (minutes for a 3 MB file while a new connection took
    2 s), twice holding the river maps back over an hour; so a connection gets SLICE seconds, then a new one asks for the
    rest (Range). Only connections that bring nothing count as failed tries.
    27 Dec 2026: about one new connection in six to DWD never opens, whatever the load, while the others answer in under
    a second; a silent connection is given up after OPEN seconds and the next one starts at once.
    28 Dec 2026: the river part asks for over a thousand files, each on a new connection, and ran out of its time again;
    now a connection that worked is kept for the next file (_POOL), so few new ones are opened at all"""
    u = urllib.parse.urlsplit(url)
    path = u.path + ("?" + u.query if u.query else "")
    raw, tag, want, err, bad, end = b"", None, None, None, 0, time.monotonic() + DEADLINE
    while bad < tries and time.monotonic() < end:
        had, c, r, used, slow = len(raw), None, None, False, False
        try:
            h = {"Range": f"bytes={had}-", "If-Range": tag} if had and tag else {}
            if not h:
                raw = b""
            c, used = _connect(url, OPEN[min(bad, len(OPEN) - 1)])
            c.request("HEAD" if head else "GET", path, headers=h)
            r = c.getresponse()
            if r.status not in (200, 206):
                r.read()
                raise urllib.error.HTTPError(url, r.status, r.reason, r.headers, None)
            if head:
                r.read()
                return b""
            if r.status != 206:      # the whole file from its start (first call, or it was written anew)
                raw, tag, n = b"", r.headers.get("ETag"), r.headers.get("Content-Length")
                want = int(n) if n else None
            stop = time.monotonic() + SLICE
            while True:
                b = r.read1(1 << 20)
                if not b:
                    break
                raw += b
                if time.monotonic() > stop and (want is None or len(raw) < want):
                    slow = True
                    break
            if not slow and raw and (want is None or len(raw) == want):
                return raw
            err = f"{len(raw)} of {want} bytes"
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            if e.code == 416:
                raw, tag = b"", None
            err, used = e, False
        except Exception as e:  # noqa: BLE001
            err = e
        finally:
            if c is not None:
                _release(c, r)
        if len(raw) <= had and not used:     # an old connection the server closed meanwhile is not a failed try
            bad += 1
            time.sleep(0.3 if bad < 4 else 2 * bad)
    raise RuntimeError(f"{url}: {err!r}")


def _file(var, run, step, lev=""):
    """the GRIB file on disk (downloaded once per run, shared by the worker processes)"""
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f"{var}_{lev or 's'}_{run}_{step:03d}.grib2")
    if not os.path.exists(p):
        raw = _http(_url(var, run, step, lev))
        tmp = f"{p}.{os.getpid()}.{threading.get_ident()}"
        open(tmp, "wb").write(raw)
        os.replace(tmp, p)
    return p


def _decode(path):
    import pygrib
    with pygrib.open(path) as g:
        return np.asarray(g[1].values, dtype=np.float32).ravel()


def index(run):
    """nearest ICON cell for each point of the 0.25 deg grid (lat 90..-90, lon 0..359.75)"""
    if "idx" in _IDX:
        return _IDX["idx"]
    p = os.path.join(CACHE, "idx_r3b7.npy")
    if os.path.exists(p):
        _IDX["idx"] = np.load(p)
        return _IDX["idx"]
    from scipy.spatial import cKDTree
    la = _decode(_file("CLAT", run, 0)).astype(np.float64)
    lo = _decode(_file("CLON", run, 0)).astype(np.float64)
    if np.abs(la).max() < 4:      # radians in some files
        la, lo = np.degrees(la), np.degrees(lo)

    def xyz(a, b):
        a, b = np.radians(a), np.radians(b)
        return np.c_[np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a)]
    tree = cKDTree(xyz(la, lo))
    gla, glo = np.meshgrid(np.linspace(90, -90, 721), np.arange(1440) * 0.25, indexing="ij")
    _, idx = tree.query(xyz(gla.ravel(), glo.ravel()), workers=-1)
    idx = idx.astype(np.int32)
    os.makedirs(CACHE, exist_ok=True)
    np.save(p + ".tmp.npy", idx)
    os.replace(p + ".tmp.npy", p)
    _IDX["idx"] = idx
    return idx


def run_for(cycle):
    """the newest complete ICON 00/12 UTC run at or before the cycle (within a day): (run, hours run -> cycle)"""
    if cycle in _RUNS:
        if _RUNS[cycle] is None:
            raise RuntimeError(f"no ICON run for {cycle}")
        return _RUNS[cycle]
    t = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    t = t.replace(hour=t.hour - t.hour % 12)
    for k in range(3):
        r = (t - timedelta(hours=12 * k)).strftime("%Y%m%d%H")
        try:
            _http(_url("T_2M", r, 180), tries=6, head=True)
            off = int((datetime.strptime(cycle, "%Y%m%d%H") - datetime.strptime(r, "%Y%m%d%H")).total_seconds() // 3600)
            _RUNS[cycle] = (r, off)
            return _RUNS[cycle]
        except Exception:  # noqa: BLE001
            continue
    _RUNS[cycle] = None
    raise RuntimeError(f"no ICON run for {cycle}")


def prepare(cycle, log=print):
    """pick the run and build the grid index before the map workers fork; False when ICON is not there"""
    try:
        r, off = run_for(cycle)
        index(r)
        log("ICON:", cycle, "reads run", r, f"(+{off} h)", flush=True)
        return True
    except Exception as e:  # noqa: BLE001
        log("ICON not available:", cycle, repr(e)[:160], flush=True)
        return False


def run_txt(cycle):
    """«ICON run 19 Dec 12 UTC» of the run behind the cycle"""
    try:
        r = run_for(cycle)[0]
    except Exception:  # noqa: BLE001
        r = cycle
    mon = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return f"ICON run {int(r[6:8])} {mon[int(r[4:6]) - 1]} {r[8:10]} UTC"


def _raw(run, var, lev, step):
    key = (run, var, lev, step)
    a = _MEM.get(key)
    if a is not None:
        return a
    p = _file(var, run, step, lev)
    with _LOCK:              # pygrib is not thread safe
        v = _decode(p)
    a = v[index(run)].reshape(721, 1440)
    if len(_MEM) > 120:      # ~500 MB at most
        _MEM.pop(next(iter(_MEM)))
    _MEM[key] = a
    return a


def _one(run, var, lev, step):
    if var == "QV" and lev:   # no specific humidity on the pressure levels: from RELHUM and T
        t = _raw(run, "T", lev, step).astype(np.float64)
        rh = _raw(run, "RELHUM", lev, step).astype(np.float64)
        e = np.clip(rh, 0, 100) / 100 * 611.2 * np.exp(17.67 * (t - 273.15) / (t - 29.65))
        return (0.622 * e / (float(lev) * 100.0 - 0.378 * e)).astype(np.float32)
    return _raw(run, var, lev, step)


def field(cycle, fh, var, lev=""):
    """one ICON field at the cycle's forecast hour fh (linear in time between the run's steps)"""
    run, off = run_for(cycle)
    s = fh + off
    st = steps(run)
    if s < 0 or s > st[-1]:
        raise OutOfRange(f"step {s} beyond the ICON run {run} ({st[-1]} h)")
    if s in st:
        return _one(run, var, lev, s)
    lo = max(x for x in st if x < s)
    hi = min(x for x in st if x > s)
    w = (s - lo) / (hi - lo)
    return (1 - w) * _one(run, var, lev, lo) + w * _one(run, var, lev, hi)


def lookup(pat):
    for rx, par, scale, add in MAP:
        m = re.search(rx, pat.replace("\\", ""))
        if m:
            return par, (m.group(1) if m.groups() else ""), scale, add
    return None


def covers(cycle, fh):
    try:
        run, off = run_for(cycle)
        return 0 <= fh + off <= steps(run)[-1]
    except Exception:  # noqa: BLE001
        return False


def prefetch(cycle, fhs, pars, threads=6):
    """download the files of several steps at once (bytes only; decoding stays on one thread)"""
    from concurrent.futures import ThreadPoolExecutor
    try:
        run, off = run_for(cycle)
    except Exception:  # noqa: BLE001
        return
    st = steps(run)
    jobs = set()
    for fh in fhs:
        s = fh + off
        if s < 0 or s > st[-1]:
            continue
        ss = [s] if s in st else [max(x for x in st if x < s), min(x for x in st if x > s)]
        for var, lev in pars:
            for x in ss:
                if var == "QV" and lev:
                    jobs.update({("T", lev, x), ("RELHUM", lev, x)})
                else:
                    jobs.add((var, lev, x))

    def get(j):
        try:
            _file(j[0], run, j[2], j[1])
        except Exception as e:  # noqa: BLE001
            print("ICON prefetch failed", j, repr(e)[:100], flush=True)
    with ThreadPoolExecutor(threads) as ex:
        list(ex.map(get, sorted(jobs)))


def fields_like_gfs(base, allow=None):
    allow = set(allow) if allow else None

    def f(cycle, fh, extra=(), res="0p25", fields=None):
        fl = list(fields or []) + list(extra)
        out, rest, mine = {}, [], []
        for name, pat in fl:
            m = lookup(pat)
            if res != "0p25" or m is None or (allow is not None and m[0] not in allow):
                rest.append((name, pat))
            else:
                mine.append((name, pat, m))
        if mine:
            try:
                prefetch(cycle, [fh], [(m[0], m[1]) for _, _, m in mine])
                for name, _pat, (par, lev, scale, add) in mine:
                    out[name] = field(cycle, fh, par, lev) * scale + add
                LAST.icon = True
            except Exception as e:  # noqa: BLE001
                if not isinstance(e, OutOfRange):
                    print("ICON missing, old model used:", cycle, fh, repr(e)[:120], flush=True)
                    FALLBACK["n"] += 1
                for name, pat, _m in mine:
                    out.pop(name, None)
                    rest.append((name, pat))
                LAST.icon = False
        if rest:
            out.update(base(cycle, fh, res=res, fields=rest))
        return out
    return f
