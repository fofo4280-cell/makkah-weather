#!/usr/bin/env python3
"""The atmospheric river and the thunderstorms on it from ECMWF alone, next to the German ones (Fahad, 22 Dec 2026: «هل
تستطيع إضافة الأوروبي بجانبها للمقارنة بينهما», «حتى النهر أضف الأوروبي فيه أيضا»). The same maps (river.py,
riverstorm.py), the page switches between the two models.

ecriver.py <out>    draws the newest complete IFS 00/12 UTC run. <out> holds the published page data (mjo.json is read for
                    the days of the German maps and the river's support strip). Writes <out>/fig/ecriv_KK.png, ecrsa_KK.png,
                    ecrst_KK.png, ecrsth_KK_HH.webp and <out>/ecriver.json for pubmaps.py lay. EC_CYCLE=YYYYMMDDHH: a
                    given run.

The two models are never joined: these are ECMWF from the first day to the last, and they stop on the last day of the
German maps so the same days are compared.
"""
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def days_like_icon(out, run):
    """how many days from the run's first one to the last day of the published German river (8 when unknown)"""
    t0 = datetime.strptime(run, "%Y%m%d%H")
    d0 = (t0 + timedelta(days=1)).date() if t0.hour >= 12 else t0.date()
    try:
        R = json.load(open(os.path.join(out, "mjo.json")))["river"]
        if R.get("model") == "icon":
            return min(9, max(7, (date.fromisoformat(R["days"][-1]) - d0).days + 1))
    except Exception as e:  # noqa: BLE001
        print("ECMWF river: German days unknown", repr(e)[:100], flush=True)
    return 8


def _page(out):
    try:
        with open(os.path.join(out, "mjo.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def main():
    import daily
    import ecmwf
    import iconmaps
    import pubmaps
    import river
    out = sys.argv[1]
    run = os.environ.get("EC_CYCLE") or ecmwf.latest_full(datetime.now(timezone.utc))
    if not run:
        sys.exit("no complete ECMWF run")
    fig = os.path.join(out, "fig")
    os.makedirs(fig, exist_ok=True)
    for f in os.listdir(fig):
        if pubmaps.ECRIV_F.match(f):
            os.remove(os.path.join(fig, f))
    river.DAYS = days_like_icon(out, run)
    print("ECMWF river", run, river.DAYS, "days", flush=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        r = river.run(run, tmp, gfs_fields=iconmaps.gfs_static, defer=True, use_icon=False)
        good = sum(1 for x in (r or {}).get("rows", []) if x.get("g"))
        frames = sum(map(len, (r or {}).get("storm_hrs") or []))
        if not r or good < river.DAYS - 1 or frames < 35:
            sys.exit(f"ECMWF river: {good} days, {frames} storm frames: not published")
        river.draw_rivers(daily.river_fert_prev(out))
        for f in os.listdir(tmp):
            if re.match(r"^((riv|rsa|rst|rsth)_|(rvg|rstm)\.)", f):
                os.replace(os.path.join(tmp, f), os.path.join(fig, "ec" + f))
    if r.get("globe"):
        r["globe"]["f"] = "ec" + r["globe"]["f"]
    if r.get("move"):
        r["move"]["f"] = "ec" + r["move"]["f"]
    r["ver"] = "e" + run
    done = {"river_ec": r, "ecriv_cycle": run}
    try:                       # the rising and sinking air of the same run (Fahad, 1 Jan 2027); the river never waits on its failure
        import airmove
        air = {}
        done["air_ec"] = airmove.run(run, fig, air)
        import rainmix          # which ingredients of rain meet over each region (Fahad, 1 Jan 2027)
        done["mix_ec"] = rainmix.run(run, air)
        try:                   # the verdict board (Fahad, 2 Jan 2027); the two maps above never wait on its failure
            import verdict
            done["vd_ec"] = verdict.run(run, air, _page(out).get("vd_ec"))
        except Exception as e:  # noqa: BLE001
            print("verdict board: not made", repr(e)[:200], flush=True)
    except Exception as e:  # noqa: BLE001
        print("air or rain ingredients: not drawn", repr(e)[:200], flush=True)
    try:                       # the trough meeting the moisture, to the end of the run (Fahad, 2 Jan 2027)
        import meetmap
        done["meet_ec"] = meetmap.run(run, fig)
    except Exception as e:  # noqa: BLE001
        print("trough and moisture: not drawn", repr(e)[:200], flush=True)
    with open(os.path.join(out, "ecriver.json"), "w") as f:
        json.dump(done, f, ensure_ascii=False, separators=(",", ":"))
    print("ECMWF river", run, "done:", good, "days,", frames, "storm frames", flush=True)


if __name__ == "__main__":
    main()
