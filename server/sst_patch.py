"""TEST ONLY (Jeddah case of 27 Dec 2026): put a satellite sea temperature into wrfinput files after real.exe.

Changes water points only (XLAND = 2): TSK and SST. sst_update is off, so WRF keeps them for the whole run.
Coast cells the satellite grid does not cover take its nearest sea value; water farther than 25 km from any
satellite value (small inland lakes) is left alone.
usage: sst_patch.py <npz with lat, lon, sst in deg C> <wrfinput_d01> [...]
"""
import sys
import netCDF4
import numpy as np

z = np.load(sys.argv[1])
LON, LAT = np.meshgrid(z["lon"], z["lat"])
ok = np.isfinite(z["sst"])
X, Y, S = LON[ok], LAT[ok], z["sst"][ok].astype(float) + 273.15
for f in sys.argv[2:]:
    with netCDF4.Dataset(f, "r+") as d:
        lat, lon = d["XLAT"][0].filled(), d["XLONG"][0].filled()
        tsk = np.ma.filled(d["TSK"][0]).astype(float)
        new = tsk.copy()
        n = 0
        for j, i in np.argwhere(d["XLAND"][0] > 1.5):
            c = np.cos(np.radians(lat[j, i]))
            near = np.flatnonzero((np.abs(Y - lat[j, i]) < 0.23) & (np.abs(X - lon[j, i]) < 0.25))
            if not near.size:
                continue
            r2 = ((X[near] - lon[j, i]) * c) ** 2 + (Y[near] - lat[j, i]) ** 2
            k = np.argsort(r2)[:4]
            w = 1 / (r2[k] + 1e-6)
            new[j, i] = (w * S[near][k]).sum() / w.sum()
            n += 1
        ch = (new - tsk)[new != tsk]
        assert n > 1000 and np.abs(ch).max() < 8, (f, n, np.abs(ch).max())
        d["TSK"][0] = new
        if "SST" in d.variables:
            sst = np.ma.filled(d["SST"][0]).astype(float)
            d["SST"][0] = np.where(new != tsk, new, sst)
        print(f"{f}: sea temperature changed at {n} points, mean {ch.mean():+.2f} K, range {ch.min():+.2f} to {ch.max():+.2f}")
