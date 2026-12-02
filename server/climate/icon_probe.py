#!/usr/bin/env python3
"""list a few DWD ICON open-data file names (probe for icon_cmp.py)"""
import re, sys, urllib.request
for v in sys.argv[2:]:
    u = f"https://opendata.dwd.de/weather/nwp/icon/grib/06/{v}/"
    try:
        t = urllib.request.urlopen(u, timeout=60).read().decode()
        names = re.findall(r'href="([^"]+)"', t)
        print(v, len(names), names[:3], [n for n in names if "_000_" in n or "_018_" in n][:6])
    except Exception as e:
        print(v, repr(e))
