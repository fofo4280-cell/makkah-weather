"""The numbers behind the turning globes of the oscillation page (Fahad, 30 Dec 2026: «الأنهار الجوية اجعلها على صورة
كرة أرضية مثل ما نسوي حنا في مقطع الفيديو … وحط مكانه حركة قلب الحدث الدافئ على هيئة الكرة الأرضية»). The page draws the
globe itself (model/globe.js), so it needs the field, not a picture: every moment is one 8-bit grey latitude-longitude
panel (90 N .. 90 S, 0 .. 360 E), all of them in one WebP, panels left to right then down.

    fig/wcg.webp     the warm/cold event index, one panel a day (st.lowwarm.pool.globe)
    fig/rvg.webp     the river's water-vapour transport every 6 hours, ICON (st.river.globe); ecrvg.webp from ECMWF

The block that goes into mjo.json: {"f": file, "w", "h": one panel, "cols", "lo", "hi": the values of grey 0 and 255,
"t": ["YYYY-MM-DDTHH" UTC of each panel]}.
"""
import numpy as np

SIDE = 16000          # WebP allows 16383 pixels a side


def save(path, fields, times, lo, hi, sigma=0.0, quality=None):
    """fields: equal arrays (lat 90..-90, lon 0..360). quality None = lossless. Returns the mjo.json block"""
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    h, w = fields[0].shape
    cols = -(-len(fields) * h // SIDE)
    rows = -(-len(fields) // cols)
    out = np.zeros((rows * h, cols * w), np.uint8)
    for n, f in enumerate(fields):
        f = np.nan_to_num(np.asarray(f, np.float32))
        if sigma:
            f = gaussian_filter(f, sigma, mode=("nearest", "wrap"))
        r, c = divmod(n, cols)
        out[r * h:(r + 1) * h, c * w:(c + 1) * w] = np.clip(np.rint((f - lo) / (hi - lo) * 255), 0, 255)
    kw = {"lossless": True} if quality is None else {"quality": quality}
    Image.fromarray(out).convert("RGB").save(path, "WEBP", method=4, **kw)
    return {"f": path.replace("\\", "/").rsplit("/", 1)[-1], "w": w, "h": h, "cols": cols, "lo": lo, "hi": hi,
            "t": [t.strftime("%Y-%m-%dT%H") for t in times]}
