"""Who may put which maps on the page, and how the publishers never wait for each other (Fahad, 22 Dec 2026: «الخرائط
اللي في صفحة التذبذب ... مرتبطة بتحديثات الأمريكي أو الألماني أو الأوروبي أولا بأول»).

The page data (climate-data: mjo.json + pictures) has three groups of maps, each stamped with the runs behind it:
  main   every GFS / ECMWF map and table (daily.MAP_KEYS)     (maps_cycle or cycle, ec_cycle)
  river  German ICON alone: river, storms on it, 2 m temperature, river timetable        icon_cycle
  winds  ICON winds with GFS CAPE: wind collision   (icon_w_cycle, icon_w_gfs)
  ecriv  the river and the storms on it from ECMWF alone, to compare with the German ones      ecriv_cycle
  env    the environment map (envmap.py): column water vapour and 500 hPa heights from ECMWF    env_cycle
A publisher clones the LATEST page data and lays its groups on it, each only when it is newer than the published one:
  python3 pubmaps.py lay SRC DST [START]   SRC: a run's out folder with maps.json (maps.yml), icon.json (icon-maps.yml)
                                           or ecriver.json / env.json (maps.yml, jobs ecriver and envmap);
                                           only pictures newer than the file START are taken for the main group
  python3 pubmaps.py keep PUB LATEST       the night run (climate.yml) before it replaces the branch by its own folder
                                           PUB: a group the page already has from newer runs is carried over
The 2 m temperature lives inside ksa (hrs[k][].t.kt2, pictures kt2_KK / kt2h_KK_HH, KK = index in ksa.days): it is
moved by date, never by index.
"""
import copy
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone

RIVER_F = re.compile(r"^(riv|rsa|rst)_\d\d\.png$|^rsth_\d\d_\d\d\.webp$")
KT2_F = re.compile(r"^kt2_\d\d\.png$|^kt2h_\d\d_\d\d\.webp$")
WINDS_F = re.compile(r"^(tconv|tcape)_\d\d_\d\d\.png$|^tconv_line\.png$|^tconvh_\d\d_\d\d\.webp$")
ECRIV_F = re.compile(r"^ec(riv|rsa|rst)_\d\d\.png$|^ecrsth_\d\d_\d\d\.webp$")
ENV_F = re.compile(r"^env_\d\d_\d\d\.webp$")
TT_F = "rivtt.png"
# the night report's own pictures: never part of a maps group
REPORT_F = re.compile(r"^(coldmap|convclock|fertility|humcol|obsrain|refwave|yesterday|rivtt)\.png$|^(thmap|wmap)_\d+\.png$")
MAIN_ROOT = ("ksa_wind.bin", "ksa_vals.bin", "svr.json", "svr_ec.json")
WINDS_K = ("taifc",)      # the Red Sea flow and inland energy (rsflow) are GFS alone, main group (22 Dec 2026)
NOT_MAIN = ("river", "river_ec") + WINDS_K


def own_group(f):
    """a picture of another group than main"""
    return any(x.match(f) for x in (RIVER_F, WINDS_F, KT2_F, ECRIV_F, ENV_F, REPORT_F))


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def load(d, name="mjo.json"):
    with open(os.path.join(d, name)) as f:
        return json.load(f)


def save(b, d):
    p = os.path.join(d, "mjo.json")
    with open(p + ".tmp", "w") as f:
        json.dump(b, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(p + ".tmp", p)



def stamp(b, group):
    """what the group on a page (or in a run's result) was drawn from; larger = newer. Page data written before
    22 Dec 2026 has no ICON stamps: nothing is known, so any stamped group replaces it"""
    if group == "main":
        # ec_cycle "" = drawn without a complete ECMWF run (the early pass); absent = the old night run (its own cycle)
        c = b.get("maps_cycle") or b.get("cycle") or ""
        return (c, b["ec_cycle"] if "ec_cycle" in b else c)
    if group == "river":
        return (b.get("icon_cycle") or "",)
    if group == "ecriv":
        return (b.get("ecriv_cycle") or "",)
    if group == "env":
        return (b.get("env_cycle") or "",)
    return (b.get("icon_w_cycle") or "", b.get("icon_w_gfs") or "")


def _fig(d):
    p = os.path.join(d, "fig")
    os.makedirs(p, exist_ok=True)
    return p


def _swap(src, dst, rx):
    """the group's pictures of dst replaced by those of src; none in src: dst keeps its own"""
    s, d = _fig(src), _fig(dst)
    new = [f for f in os.listdir(s) if rx.match(f)]
    if not new:
        return 0
    for f in os.listdir(d):
        if rx.match(f):
            os.remove(os.path.join(d, f))
    for f in new:
        shutil.copy2(os.path.join(s, f), os.path.join(d, f))
    return len(new)


# ------------------------------------------------------------------ the 2 m temperature inside ksa, by date
def kt2_read(b, d):
    """{"hrs": {date: {hour: text}}, "pics": {(date, hour or None): bytes}}"""
    K = b.get("ksa") or {}
    days = K.get("days") or []
    hrs, pics = {}, {}
    for k, hs in enumerate(K.get("hrs") or []):
        if k < len(days):
            for o in hs or []:
                if "kt2" in (o.get("t") or {}):
                    hrs.setdefault(days[k], {})[o["h"]] = o["t"]["kt2"]
    for f in os.listdir(_fig(d)):
        if KT2_F.match(f):
            n = [int(x) for x in re.findall(r"_(\d\d)", f)]
            if n[0] < len(days):
                with open(os.path.join(d, "fig", f), "rb") as fh:
                    pics[(days[n[0]], n[1] if len(n) > 1 else None)] = fh.read()
    return {"hrs": hrs, "pics": pics, "model": K.get("t2_model")}


def kt2_write(b, d, T):
    """T (kt2_read) becomes the 2 m temperature of page b in folder d, on b's own days"""
    K = b.get("ksa") or {}
    days = K.get("days") or []
    fig = _fig(d)
    for f in os.listdir(fig):
        if KT2_F.match(f):
            os.remove(os.path.join(fig, f))
    old = K.get("hrs") or []
    out = []
    for k, day in enumerate(days):
        fr = {}
        for o in (old[k] if k < len(old) else None) or []:
            t = {a: v for a, v in (o.get("t") or {}).items() if a != "kt2"}
            if t:
                fr[o["h"]] = {**o, "t": t}
        for h, txt in T["hrs"].get(day, {}).items():
            if (day, h) not in T["pics"]:
                continue
            fr.setdefault(h, {"h": h, "t": {}})["t"]["kt2"] = txt
            with open(os.path.join(fig, f"kt2h_{k:02d}_{h:02d}.webp"), "wb") as fh:
                fh.write(T["pics"][(day, h)])
        if (day, None) in T["pics"]:
            with open(os.path.join(fig, f"kt2_{k:02d}.png"), "wb") as fh:
                fh.write(T["pics"][(day, None)])
        out.append([fr[h] for h in sorted(fr)])
    K["hrs"] = out
    if T.get("model"):
        K["t2_model"] = T["model"]
    b["ksa"] = K


def case(b, *others):
    """«تتبع الحالة»: the runs behind the river maps kept with the page (nextcase.py); never stops a publisher"""
    try:
        import nextcase
        nextcase.update(b, *others)
        return True
    except Exception as e:  # noqa: BLE001
        print("case track failed:", repr(e)[:200], flush=True)
        return False


# ------------------------------------------------------------------ one group from (a, src) onto (b, dst)
def take_river(a, src, b, dst):
    n = 0
    if a.get("river"):
        n = _swap(src, dst, RIVER_F)
        b["river"] = a["river"]
    T = kt2_read(a, src)
    if T["hrs"]:
        kt2_write(b, dst, T)
    t = a.get("tabx") or {}
    if t.get("rivtt") and os.path.exists(os.path.join(src, "fig", TT_F)):
        shutil.copy2(os.path.join(src, "fig", TT_F), os.path.join(_fig(dst), TT_F))
        b.setdefault("tabx", {})
        b["tabx"] = {**(b["tabx"] or {}), "rivtt": t["rivtt"], "rivtt_info": t.get("rivtt_info")}
    b["icon_cycle"] = a["icon_cycle"]
    b["icon_updated"] = a.get("icon_updated") or now()
    return n + len(T["pics"])


def take_winds(a, src, b, dst):
    n = _swap(src, dst, WINDS_F)
    for k in WINDS_K:
        if a.get(k):
            b[k] = a[k]
    b["icon_w_cycle"], b["icon_w_gfs"] = a["icon_w_cycle"], a.get("icon_w_gfs") or ""
    b["icon_updated"] = a.get("icon_updated") or now()
    return n


def take_main(a, src, b, dst, newer_than=None):
    """every main map key and picture of a; b's 2 m temperature stays (moved onto a's days)"""
    import daily
    T = kt2_read(b, dst)
    for k in daily.MAP_KEYS:
        if k in a and k not in NOT_MAIN:
            b[k] = copy.deepcopy(a[k])     # ksa is edited below: never the source's own
    b["maps_cycle"], b["ec_cycle"] = stamp(a, "main")
    n = 0
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        top = rel.split(os.sep)[0]
        if top not in (".", "fig", "pw"):
            continue
        for f in files:
            if rel == "." and f not in MAIN_ROOT:
                continue
            if top == "fig" and own_group(f):
                continue
            p = os.path.join(root, f)
            if newer_than is not None and os.path.getmtime(p) <= newer_than:
                continue
            q = os.path.join(dst, rel, f)
            os.makedirs(os.path.dirname(q), exist_ok=True)
            shutil.copy2(p, q)
            n += 1
    if T["hrs"]:
        kt2_write(b, dst, T)
    elif kt2_read(a, src)["hrs"]:
        kt2_write(b, dst, kt2_read(a, src))
    return n


def take_ecriv(a, src, b, dst):
    n = _swap(src, dst, ECRIV_F)
    b["river_ec"], b["ecriv_cycle"] = a["river_ec"], a["ecriv_cycle"]
    return n


def take_env(a, src, b, dst):
    n = _swap(src, dst, ENV_F)
    b["env"], b["env_cycle"] = a["env"], a["env_cycle"]
    return n


GROUPS = ("river", "winds", "ecriv", "env")
TAKE = {"river": take_river, "winds": take_winds, "ecriv": take_ecriv, "env": take_env}


def has(a, group):
    if group == "main":
        return bool(a.get("maps_cycle"))
    if group == "ecriv":
        return bool(a.get("ecriv_cycle") and a.get("river_ec"))
    if group == "env":
        return bool(a.get("env_cycle") and a.get("env"))
    return bool(a.get("icon_cycle") and a.get("river")) if group == "river" else bool(a.get("icon_w_cycle") and a.get("taifc"))


def lay(src, dst, start=None):
    """the groups of a maps run or of an ICON run onto the latest page data; the names of those laid"""
    name = next(n for n in ("maps.json", "icon.json", "ecriver.json", "env.json") if os.path.exists(os.path.join(src, n)))
    a, b = load(src, name), load(dst)
    done = []
    if has(a, "main"):
        if stamp(a, "main") >= stamp(b, "main"):
            n = take_main(a, src, b, dst, os.path.getmtime(start) if start else None)
            done.append(f"main {stamp(a, 'main')} {n} files")
        else:
            print("main: the page has newer", stamp(b, "main"), "than", stamp(a, "main"), flush=True)
    for g in GROUPS:
        if not has(a, g):
            continue
        if stamp(a, g) > stamp(b, g):
            done.append(f"{g} {stamp(a, g)} {TAKE[g](a, src, b, dst)} files")
        else:
            print(g + ": the page already has", stamp(b, g), "this run", stamp(a, g), flush=True)
    if done:
        case(b)
        b["updated"] = now()         # the page fetches the new pictures (URLs carry ?v=updated)
        save(b, dst)
    print("laid:", done or "nothing newer than the page", flush=True)
    return done


def keep(pub, latest):
    """the night run: groups the page already has from newer runs are carried over into pub before it is published"""
    a, b = load(latest), load(pub)
    done = []
    if stamp(a, "main") > stamp(b, "main"):
        fig = _fig(pub)       # its own older main pictures leave first, so no stale frame stays
        for f in os.listdir(fig):
            if not own_group(f):
                os.remove(os.path.join(fig, f))
        done.append(f"main {stamp(a, 'main')} {take_main(a, latest, b, pub)} files")
    for g in GROUPS:
        if has(a, g) and stamp(a, g) > stamp(b, g):
            done.append(f"{g} {stamp(a, g)} {TAKE[g](a, latest, b, pub)} files")
    if done:
        b["updated"] = now()
    if case(b, a) or done:
        save(b, pub)
    print("kept from the page:", done or "nothing (the night run is the newest)", flush=True)
    return done


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    if sys.argv[1] == "lay":
        lay(*sys.argv[2:5])
    else:
        keep(*sys.argv[2:4])
