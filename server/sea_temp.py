"""Satellite sea temperature for the GFS-driven runs: replaces TSK (and SST) over water in the wrfinput files.

GFS starts with a Red Sea and Gulf 0.3-1 K colder than two satellite analyses (NOAA CRW CoralTemp 5 km and OISST,
checked 21 and 26 Dec 2026); ECMWF is within 0.3 K of them, so its runs are left alone. sst_update is off, so the
model keeps this temperature for the whole run.
The newest daily file up to four days before the cycle is used. On any problem (no download, unlikely values) the
files stay exactly as real.exe made them and the exit code is still 0: this step never stops a forecast.
usage: sea_temp.py <cycle YYYYMMDDHH> <wrfinput_d01> [...]
"""
import os
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta

import netCDF4
import numpy as np

URL = "https://www.star.nesdis.noaa.gov/pub/socd/mecb/crw/data/5km/v3.1_op/nc/v1.0/daily/sst/%Y/coraltemp_v3.1_%Y%m%d.nc"
MAX_CHANGE, MAX_MEAN = 8.0, 3.0   # K: beyond these the satellite file or the grid is not trusted


def download(cycle):
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    for back in range(1, 5):
        day = t0 - timedelta(days=back)
        for _ in range(2):
            try:
                raw = urllib.request.urlopen(day.strftime(URL), timeout=60).read()
                f = tempfile.NamedTemporaryFile(suffix=".nc", delete=False)
                f.write(raw); f.close()
                return f.name, day
            except Exception as e:
                print(f"sea temperature {day:%Y-%m-%d}: {e}")
    return None, None


def field(path, box):
    """(lat, lon, K) on ascending axes inside box, gaps near the coast filled from the nearest sea."""
    with netCDF4.Dataset(path) as d:
        la, lo = np.ma.filled(d["lat"][:]), np.ma.filled(d["lon"][:])
        j = np.flatnonzero((la > box[0]) & (la < box[1])); i = np.flatnonzero((lo > box[2]) & (lo < box[3]))
        s = np.ma.filled(d["analysed_sst"][0, j[0]:j[-1] + 1, i[0]:i[-1] + 1].astype(float), np.nan)
    la, lo = la[j], lo[i]
    if la[0] > la[-1]:
        la, s = la[::-1], s[::-1]
    for _ in range(5):   # about 25 km inland, so small lakes farther away keep their own value
        p = np.pad(s, 1, constant_values=np.nan)
        near = np.stack([p[1 + a:p.shape[0] - 1 + a, 1 + b:p.shape[1] - 1 + b] for a in (-1, 0, 1) for b in (-1, 0, 1)])
        n = np.isfinite(near).sum(0)
        mean = np.nansum(near, 0) / np.maximum(n, 1)
        s = np.where(np.isfinite(s), s, np.where(n > 0, mean, np.nan))
    return la, lo, s + 273.15


def at(la, lo, s, y, x):
    """bilinear; nan where any corner is missing"""
    fy = (y - la[0]) / (la[1] - la[0]); fx = (x - lo[0]) / (lo[1] - lo[0])
    j, i = np.floor(fy).astype(int), np.floor(fx).astype(int)
    ok = (j >= 0) & (i >= 0) & (j < la.size - 1) & (i < lo.size - 1)
    j, i = np.where(ok, j, 0), np.where(ok, i, 0)
    a, b = fy - j, fx - i
    v = (1 - a) * ((1 - b) * s[j, i] + b * s[j, i + 1]) + a * ((1 - b) * s[j + 1, i] + b * s[j + 1, i + 1])
    return np.where(ok, v, np.nan)


def main(cycle, files):
    path, day = download(cycle)
    if not path:
        print("sea temperature: no satellite file, the GFS one is kept")
        return
    try:
        new = {}
        for f in files:   # every grid is checked before any is changed, so parent and nest never disagree
            with netCDF4.Dataset(f) as d:
                y, x = np.ma.filled(d["XLAT"][0]).astype(float), np.ma.filled(d["XLONG"][0]).astype(float)
                water = np.ma.filled(d["XLAND"][0]) > 1.5
                tsk = np.ma.filled(d["TSK"][0]).astype(float)
            la, lo, s = field(path, (y.min() - 1, y.max() + 1, x.min() - 1, x.max() + 1))
            v = at(la, lo, s, y, x)
            sea = water & np.isfinite(v)
            use = sea & (np.abs(v - tsk) <= MAX_CHANGE)   # a stray cell keeps its own value
            if not sea.any():
                print(f"{os.path.basename(f)}: no sea in this grid")
                continue
            ch = (v - tsk)[use]
            if use.sum() < 0.99 * sea.sum() or abs(ch.mean()) > MAX_MEAN:
                print(f"{os.path.basename(f)}: unlikely change (mean {(v - tsk)[sea].mean():+.2f} K), the GFS sea is kept")
                return
            new[f] = (np.where(use, v, tsk), use)
            print(f"{os.path.basename(f)}: sea temperature of {day:%Y-%m-%d} at {use.sum()} points, "
                  f"mean {ch.mean():+.2f} K, range {ch.min():+.2f} to {ch.max():+.2f}")
        for f, (v, use) in new.items():
            with netCDF4.Dataset(f, "r+") as d:
                d["TSK"][0] = v
                if "SST" in d.variables:
                    d["SST"][0] = np.where(use, v, np.ma.filled(d["SST"][0]))
    finally:
        os.unlink(path)


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2:])
    except Exception as e:
        print(f"sea temperature: {type(e).__name__}: {e}; the GFS one is kept")
