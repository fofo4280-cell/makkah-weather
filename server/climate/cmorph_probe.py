#!/usr/bin/env python3
"""list CPC CMORPH2 near-real-time folders (probe)"""
import re, sys, urllib.request
def ls(u):
    try:
        t = urllib.request.urlopen(u, timeout=60).read().decode(errors="ignore")
        return re.findall(r'href="([^"?/][^"]*)"', t)
    except Exception as e:
        return [repr(e)]
for u in ["https://ftp.cpc.ncep.noaa.gov/precip/CMORPH2/", "https://ftp.cpc.ncep.noaa.gov/precip/CMORPH_RT/"]:
    a = ls(u); print(u, a[:30])
    for sub in a[:6]:
        b = ls(u + sub); print("  ", sub, b[-8:])
        for s2 in b[-2:]:
            c = ls(u + sub + s2); print("     ", s2, c[-6:])
            for s3 in c[-1:]:
                print("        ", s3, ls(u + sub + s2 + s3)[-6:])
