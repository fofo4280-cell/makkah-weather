"""Cold (and, May-September, heat) waves over the Kingdom in the next 16 days: ECMWF (IFS 0.25) daily minimum
(maximum) temperature at two or three towns per region (Open-Meteo, corrected to each town's height) against the ERA5
normals of those towns (2001-2020, kept per calendar month). Fahad 16 Dec 2026: «في الموجات الباردة خذها من الأوروبي لا
الأمريكي مع درجات الحرارة السطحية». GFS answers only a town-day ECMWF leaves empty (its 16th day, or a failed call);
LAST_SRC counts both so the report says when GFS filled in.

A cold day for a region: the mean minimum of its towns 3 degrees or more below normal (5 or more: a strong one).
A cold wave: two or more such days in a row. A heat day: the mean maximum 3 degrees or more above normal.
Returns [{"regions", "a", "b", "days", "anom", "tmin" | "tmax", "town", "strong", "peak", "reach", "frost",
"near"}]: peak = the day of the wave's largest regional anomaly; reach = {region: its first day} (the order the wave
crosses the Kingdom); frost = towns at or under 0 C (cold) / towns at or over 46 C (heat); near = towns at or under
3 C (cold) / 43-46 C (heat). Used by report7's early-warning section (thermalwave.py, Fahad 3 Dec 2026).
"""
from datetime import date, timedelta

import numpy as np

import sa_geo as G
import today as T


LAST_DAILY = {}     # kind -> {region: [[date, mean of its towns, anomaly, coldest (hottest) town, its value]]}
LAST_SRC = {}       # kind -> {"ec": town-days from ECMWF, "gfs": town-days GFS filled, "last_ec": last ECMWF day}
EC, GFS = "ecmwf_ifs025", "gfs_seamless"


def cold_waves(om, state_dir, day0, days=16, log=print):
    return waves(om, state_dir, day0, "cold", days, log)


def heat_waves(om, state_dir, day0, days=16, log=print):
    return waves(om, state_dir, day0, "heat", days, log)


def waves(om, state_dir, day0, kind="cold", days=16, log=print):
    cold = kind == "cold"
    var = "temperature_2m_min" if cold else "temperature_2m_max"
    regs = G.regions()
    towns = sorted({t for ts in G.NORMAL_TOWNS.values() for t in ts})
    try:
        js = om.get(G.FORECAST, {"daily": var, "models": f"{EC},{GFS}", "timezone": "Asia/Riyadh",
                                 "forecast_days": days}, [G.PLACE[t][0] for t in towns], [G.PLACE[t][1] for t in towns],
                    weight=2 * days / 14)
    except Exception as e:  # noqa: BLE001
        log(f"{kind} waves: ECMWF and GFS call failed, GFS alone: {e!r}")
        js = om.get(G.FORECAST, {"daily": var, "models": GFS, "timezone": "Asia/Riyadh",
                                 "forecast_days": days}, [G.PLACE[t][0] for t in towns], [G.PLACE[t][1] for t in towns],
                    weight=days / 14)
    tv = {}
    dates = None
    src = {"ec": 0, "gfs": 0, "last_ec": None}
    for t, j in zip(towns, js):
        d = j.get("daily") or {}
        dates = [date.fromisoformat(x) for x in d.get("time", [])]
        e = d.get(f"{var}_{EC}") or []
        g = d.get(f"{var}_{GFS}") or d.get(var) or []
        row = []
        for k in range(len(dates)):
            x = e[k] if k < len(e) else None
            if x is not None:
                src["ec"] += 1
                src["last_ec"] = max(src["last_ec"] or dates[k].isoformat(), dates[k].isoformat())
            else:
                x = g[k] if k < len(g) else None
                if x is not None:
                    src["gfs"] += 1
            row.append(np.nan if x is None else x)
        tv[t] = row
    LAST_SRC[kind] = src
    log(f"{kind} waves: town-days ECMWF {src['ec']}, GFS {src['gfs']} (ECMWF to {src['last_ec']})")
    if not dates:
        return []
    norm = {}
    for dd in dates:
        try:
            norm[dd] = T.normals(om, state_dir, dd)
        except Exception as e:
            log(f"{kind} waves: normals for {dd} unavailable: {e!r}")
            norm[dd] = {}
    ni = 1 if cold else 0                      # normals: (tmax, tmin)
    sign = -1 if cold else 1
    by_region = {}
    for r in regs:
        ts = [t for t in G.NORMAL_TOWNS[r["id"]] if t in tv]
        rows = []
        for k, dd in enumerate(dates):
            an = [tv[t][k] - norm[dd][t][ni] for t in ts if t in norm[dd] and k < len(tv[t]) and np.isfinite(tv[t][k])]
            vals = [(tv[t][k], t) for t in ts if k < len(tv[t]) and np.isfinite(tv[t][k])]
            ext = (min(vals) if cold else max(vals)) if vals else (np.nan, "")
            rows.append((dd, float(np.mean(an)) if an else np.nan, ext, vals))
        by_region[r["name"]] = rows
    # the surface reading day by day for every region (Fahad 9 Dec 2026: «الموجات الباردة تهمني الدرجات على السطح
    # لا ٨٥٠ والمسبب لها»), kept for report8 whether or not a wave is found
    LAST_DAILY[kind] = {name: [[dd.isoformat(), round(float(np.mean([v for v, _t in vals])), 1) if vals else None,
                                round(an, 1) if np.isfinite(an) else None, ext[1], round(float(ext[0]), 1) if vals else None]
                               for dd, an, ext, vals in rows] for name, rows in by_region.items()}
    eps = []
    for name, rows in by_region.items():
        run = []
        for dd, an, ext, vals in rows + [(None, np.nan, (np.nan, ""), [])]:
            if dd is not None and np.isfinite(an) and sign * an >= 3:
                run.append((dd, an, ext, vals))
            else:
                if len(run) >= 2:
                    pk = max(run, key=lambda x: sign * x[1])
                    eps.append({"region": name, "a": run[0][0], "b": run[-1][0], "anom": pk[1], "peak": pk[0],
                                "ext": (min if cold else max)((x[2] for x in run), key=lambda e: e[0]),
                                "vals": [v for x in run for v in x[3]]})
                run = []
    eps.sort(key=lambda e: e["a"])
    waves_ = []
    for e in eps:
        for w in waves_:
            if e["a"] <= w["b"] + timedelta(days=1) and e["b"] >= w["a"] - timedelta(days=1):
                w["regions"].append(e["region"]); w["a"] = min(w["a"], e["a"]); w["b"] = max(w["b"], e["b"])
                w["reach"][e["region"]] = e["a"]
                if sign * e["anom"] > sign * w["anom"]:
                    w["anom"], w["peak"] = e["anom"], e["peak"]
                if (e["ext"][0] < w["ext"][0]) if cold else (e["ext"][0] > w["ext"][0]):
                    w["ext"] = e["ext"]
                w["vals"] += e["vals"]
                break
        else:
            waves_.append({"regions": [e["region"]], "a": e["a"], "b": e["b"], "anom": e["anom"], "peak": e["peak"],
                           "ext": e["ext"], "reach": {e["region"]: e["a"]}, "vals": list(e["vals"])})
    out = []
    for w in waves_:
        low = {}
        for v, t in w["vals"]:
            low[t] = min(low.get(t, v), v) if cold else max(low.get(t, v), v)
        frost = sorted(t for t, v in low.items() if (v <= 0 if cold else v >= 46))
        near = sorted(t for t, v in low.items() if t not in frost and (v <= 3 if cold else v >= 43))
        out.append({"regions": w["regions"], "a": w["a"].isoformat(), "b": w["b"].isoformat(),
                    "days": (w["b"] - w["a"]).days + 1, "anom": round(w["anom"], 1),
                    ("tmin" if cold else "tmax"): round(float(w["ext"][0]), 1), "town": w["ext"][1],
                    "strong": sign * w["anom"] >= 5, "peak": w["peak"].isoformat(),
                    "reach": {k: v.isoformat() for k, v in sorted(w["reach"].items(), key=lambda kv: kv[1])},
                    "frost": frost, "near": near, "kind": kind})
    return out
