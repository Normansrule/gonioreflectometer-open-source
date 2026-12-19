"""Computer vision on single photos: the object's outline, where a highlight sits, whether two scan photos match.

    opengonio vision info                                        which backend each function uses here
    opengonio vision outline photo.png --background empty.png --out mask.png
    opengonio vision highlight frame.png                         centre (sub-pixel), width, clipped part
    opengonio vision match img_0000.jpg img_0001.jpg             shared detail between two scan photos

Uses OpenCV [R49] where it is installed (`pip install "opengonio[hw]"`): Otsu's threshold [S21], morphology and
connected components for the outline, image moments for the highlight, ORB features [S22] with a RANSAC check for
the match. All three also run on plain numpy (outline and highlight slower on large photos and without morphology;
the match with Harris corners and brightness patches, which do not stand turned photos), so a laptop without OpenCV
can still process a run; where both exist the tests require them to agree. Every reader returns the
signal plane of imageio (grey, equal weight of R, G and B).
"""
from __future__ import annotations

import numpy as np

from . import imageio

CONTRAST = 8.0            # grey levels: an outline needs the object to differ from the backdrop by more than this
SPECK = 0.0005            # of the picture's area: smaller parts are specks (hot pixels, dust), never the object
KEEP = 0.10               # further parts are kept when at least this fraction of the largest part's area
RISE = 15.0               # grey levels above the picture's median before a bright spot counts as a highlight
CLIP = 250                # grey level from which a pixel counts as clipped
ENOUGH = 30               # matches that survive the geometry check, for photogrammetry to have a chance


def available() -> bool:
    try:
        import cv2  # noqa: F401
        return True
    except Exception:
        return False


def _backend(backend: str | None) -> str:
    if backend not in (None, "numpy", "opencv"):
        raise ValueError(f"backend {backend!r}: use numpy or opencv")
    if backend == "opencv" and not available():
        raise RuntimeError('OpenCV is not installed: pip install "opengonio[hw]"')
    return backend or ("opencv" if available() else "numpy")


def _grey(img) -> np.ndarray:
    return imageio.signal_plane(np.asarray(img)).astype(np.float32)


def _box(a: np.ndarray, k: int = 5) -> np.ndarray:
    """k x k mean (edges repeated): what the numpy backend uses in place of OpenCV's Gaussian blur."""
    pad = np.pad(a, k // 2, mode="edge")
    c = np.cumsum(np.cumsum(np.pad(pad, ((1, 0), (1, 0))), axis=0), axis=1)
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def otsu(values: np.ndarray) -> float:
    """Otsu's threshold on grey levels 0..255: the level that separates two groups with the least spread inside each."""
    hist = np.bincount(np.clip(values, 0, 255).astype(np.uint8).ravel(), minlength=256).astype(float)
    total, levels = hist.sum(), np.arange(256)
    w0 = np.cumsum(hist)
    m0 = np.cumsum(hist * levels)
    with np.errstate(divide="ignore", invalid="ignore"):
        between = (m0[-1] * w0 - m0 * total) ** 2 / (w0 * (total - w0))
    return float(np.nanargmax(np.where(np.isfinite(between), between, np.nan)))


def _parts(mask: np.ndarray, seed: tuple[int, int] | None = None) -> list[np.ndarray]:
    """Connected parts (4-neighbour) as index arrays, largest first; with `seed`, only the part that holds it."""
    seen, h, w, out = np.zeros(mask.shape, bool), mask.shape[0], mask.shape[1], []
    starts = [seed] if seed is not None else list(zip(*np.nonzero(mask)))
    for y0, x0 in starts:
        if seen[y0, x0] or not mask[y0, x0]:
            continue
        stack, part = [(y0, x0)], []
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            part.append((y, x))
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    stack.append((yy, xx))
        out.append(np.array(part))
    return sorted(out, key=len, reverse=True)


def silhouette(img, background=None, threshold: float | None = None, backend: str | None = None) -> tuple[np.ndarray, dict]:
    """(mask of the object, facts). The difference from the empty-backdrop photo (or, without one, from the picture's
    median) is smoothed, cut at `threshold` (Otsu's, when not given) and cleaned of specks: the largest part stays,
    and others of at least KEEP of its area."""
    backend = _backend(backend)
    g = _grey(img)
    diff = np.abs(g - (_grey(background) if background is not None else float(np.median(g))))
    info = {"backend": backend, "objects": 0, "area_percent": 0.0, "note": ""}
    if backend == "opencv":
        import cv2
        smooth = cv2.GaussianBlur(diff, (5, 5), 0)
        level = float(threshold) if threshold is not None else float(cv2.threshold(np.clip(smooth, 0, 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
    else:
        smooth = _box(diff)
        level = float(threshold) if threshold is not None else otsu(smooth)
    info["threshold"] = round(level, 1)
    if threshold is None and level < CONTRAST:
        info["note"] = f"no object: nothing differs from the backdrop by more than {CONTRAST:.0f} grey levels"
        return np.zeros(g.shape, bool), info
    raw = smooth > level
    if backend == "opencv":
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        clean = cv2.morphologyEx(cv2.morphologyEx(raw.astype(np.uint8), cv2.MORPH_OPEN, kernel), cv2.MORPH_CLOSE, kernel)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(clean, connectivity=4)
        areas = stats[1:, cv2.CC_STAT_AREA] if count > 1 else np.array([], int)
        keep = [i + 1 for i, a in enumerate(areas) if a >= max(KEEP * areas.max(), SPECK * g.size)] if len(areas) else []
        mask = np.isin(labels, keep)
    else:
        parts = _parts(raw)
        keep = [p for p in parts if len(p) >= max(KEEP * len(parts[0]), SPECK * g.size)] if parts else []
        mask = np.zeros(g.shape, bool)
        for p in keep:
            mask[p[:, 0], p[:, 1]] = True
    info["objects"], info["area_percent"] = len(keep), round(100.0 * float(mask.mean()), 2)
    if not keep:
        info["note"] = "no object: only specks differ from the backdrop"
    return mask, info


def highlight(img, backend: str | None = None) -> dict:
    """Where the brightest spot is: centre to a fraction of a pixel (weighted by brightness above the floor), its
    full width at half height (as the diameter of a circle of the same area), how far it is from the picture's
    centre and how much of it is clipped. A clipped highlight has lost its top: shorten the exposure."""
    backend = _backend(backend)
    g = _grey(img)
    h, w = g.shape
    if backend == "opencv":
        import cv2
        smooth = cv2.GaussianBlur(g, (3, 3), 0)
        _, peak, _, where = cv2.minMaxLoc(smooth)
        py, px = where[1], where[0]
    else:
        smooth = _box(g, 3)
        py, px = np.unravel_index(int(np.argmax(smooth)), smooth.shape)
        peak = float(smooth[py, px])
    floor = float(np.median(g))
    out = {"backend": backend, "found": False, "x": None, "y": None, "width_px": None, "offset_px": None, "peak": round(float(g.max()), 1),
           "floor": round(floor, 1), "clipped_percent": 0.0, "note": ""}
    if peak - floor < RISE:
        whole = 100.0 * float((g >= CLIP).mean())                  # an evenly lit picture can still be overexposed
        out["clipped_percent"] = round(whole, 1)
        out["note"] = f"no highlight: nothing rises {RISE:.0f} grey levels above the picture's median" + (
            f"; {whole:.0f} % of the picture is clipped" if whole > 0.5 else "")
        return out
    above = smooth >= floor + (peak - floor) / 2
    if backend == "opencv":
        _, labels = cv2.connectedComponents(above.astype(np.uint8), connectivity=4)
        region = labels == labels[py, px]
        m = cv2.moments(np.where(region, g - floor, 0).astype(np.float32))
        x, y = m["m10"] / m["m00"], m["m01"] / m["m00"]
    else:
        part = _parts(above, (int(py), int(px)))[0]
        region = np.zeros(g.shape, bool)
        region[part[:, 0], part[:, 1]] = True
        weight = np.where(region, g - floor, 0)
        yy, xx = np.mgrid[:h, :w]
        x, y = float((weight * xx).sum() / weight.sum()), float((weight * yy).sum() / weight.sum())
    area = int(region.sum())
    clipped = 100.0 * float((g[region] >= CLIP).mean())
    out.update(found=True, x=round(float(x), 2), y=round(float(y), 2), width_px=round(2.0 * float(np.sqrt(area / np.pi)), 2),
               offset_px=round(float(np.hypot(x - (w - 1) / 2, y - (h - 1) / 2)), 2), clipped_percent=round(clipped, 1))
    if clipped > 0.5:
        out["note"] = f"clipped: {clipped:.0f} % of the highlight is at the top of the scale; its centre still holds, its height does not"
    return out


MATCH_SIDE = 640      # px: the numpy matcher works on photos averaged down to this long side
MATCH_MOST = 600      # corners it keeps per photo (the strongest)
PATCH = 6             # a corner is described by the (2 * PATCH + 1) px square around it


def _corners(g: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Harris corners of a grey picture and a description of each: (xy, patches). A corner is where brightness
    changes in two directions at once; its patch is made zero mean and unit length, so a brighter or more contrasty
    second photo describes the same corner the same way. Patches are not turned: fine for neighbouring scan photos."""
    gs = _box(_box(g.astype(float), 3), 3)
    gy, gx = np.gradient(gs)
    xx, yy, xy = (_box(v, 7) for v in (gx * gx, gy * gy, gx * gy))
    score = xx * yy - xy * xy - 0.05 * (xx + yy) ** 2
    m = PATCH + 1
    score[:m], score[-m:], score[:, :m], score[:, -m:] = 0, 0, 0, 0
    if score.max() <= 1e-6:
        return np.zeros((0, 2)), np.zeros((0, (2 * PATCH + 1) ** 2))
    win = np.lib.stride_tricks.sliding_window_view
    peak = win(np.pad(score, ((0, 0), (3, 3))), 7, axis=1).max(axis=2)        # largest in a 7 x 7 square, one axis at a time
    peak = win(np.pad(peak, ((3, 3), (0, 0))), 7, axis=0).max(axis=2)
    ys, xs = np.nonzero((score == peak) & (score > 0.01 * score.max()))
    top = np.argsort(score[ys, xs])[::-1][:MATCH_MOST]
    ys, xs = ys[top], xs[top]
    k = np.arange(-PATCH, PATCH + 1)
    patch = gs[(ys[:, None, None] + k[None, :, None]), (xs[:, None, None] + k[None, None, :])].reshape(len(ys), -1)
    patch = patch - patch.mean(axis=1, keepdims=True)
    return np.stack([xs, ys], 1).astype(float), patch / np.maximum(np.linalg.norm(patch, axis=1, keepdims=True), 1e-9)


def _one_move(pa: np.ndarray, pb: np.ndarray, within: float = 2.0, tries: int = 400) -> np.ndarray:
    """Which point pairs does a single camera move explain? RANSAC on the fundamental matrix (eight pairs at a time,
    coordinates centred and scaled first), a pair kept when it lies within `within` px of where that move puts it
    (Sampson distance). The same seed every time: the same photos give the same answer."""
    n = len(pa)
    if n < 8:
        return np.zeros(n, bool)

    def unit(p):
        c = p.mean(axis=0)
        s = np.sqrt(2) / max(float(np.mean(np.linalg.norm(p - c, axis=1))), 1e-9)
        t = np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])
        return np.c_[p, np.ones(len(p))] @ t.T, t

    (ha, ta), (hb, tb) = unit(pa), unit(pb)
    rows = np.einsum("ni,nj->nij", hb, ha).reshape(n, 9)                       # one equation per pair: b' F a = 0

    def solve(idx):
        f = np.linalg.svd(rows[idx])[2][-1].reshape(3, 3)
        u, d, vt = np.linalg.svd(f)
        return tb.T @ (u @ np.diag([d[0], d[1], 0.0]) @ vt) @ ta               # rank 2, back in pixels

    a1, b1 = np.c_[pa, np.ones(n)], np.c_[pb, np.ones(n)]

    def close(f):
        fa, fb = a1 @ f.T, b1 @ f
        d2 = np.einsum("ni,ni->n", b1, fa) ** 2 / np.maximum(fa[:, 0] ** 2 + fa[:, 1] ** 2 + fb[:, 0] ** 2 + fb[:, 1] ** 2, 1e-12)
        return d2 < within ** 2

    rng, best = np.random.default_rng(0), np.zeros(n, bool)
    for _ in range(tries):
        keep = close(solve(rng.choice(n, 8, replace=False)))
        if keep.sum() > best.sum():
            best = keep
    if best.sum() >= 8:
        again = close(solve(np.nonzero(best)[0]))                              # once more from all that agreed
        if again.sum() >= best.sum():
            best = again
    return best


def match(a, b, backend: str | None = None) -> dict:
    """Detail two scan photos share: corners matched between them, kept when a single camera move explains them
    (RANSAC on the fundamental matrix). Under ENOUGH kept matches, photogrammetry has little to hold on to: the
    surface is too plain, too glossy or out of focus; silhouette carving does not need them.
    opencv: ORB corners, which stand the picture being turned. numpy: Harris corners with a brightness patch each,
    on the photo averaged down to MATCH_SIDE px; they do not stand a turn of more than a few degrees between photos."""
    backend = _backend(backend)
    out = {"backend": backend, "corners": [0, 0], "matches": 0, "inliers": 0, "shift_px": None, "enough": False, "note": ""}
    if backend == "opencv":
        import cv2
        ga, gb = (np.clip(_grey(x), 0, 255).astype(np.uint8) for x in (a, b))
        orb = cv2.ORB_create(nfeatures=1500)
        ka, da = orb.detectAndCompute(ga, None)
        kb, db = orb.detectAndCompute(gb, None)
        out["corners"] = [len(ka), len(kb)]
        if da is not None and db is not None and len(ka) >= 8 and len(kb) >= 8:
            pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2)
            good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
            out["matches"] = len(good)
            if len(good) >= 8:
                pa = np.float32([ka[m.queryIdx].pt for m in good])
                pb = np.float32([kb[m.trainIdx].pt for m in good])
                _, inl = cv2.findFundamentalMat(pa, pb, cv2.FM_RANSAC, 2.0, 0.99)
                keep = inl.ravel().astype(bool) if inl is not None else np.zeros(len(good), bool)
                out["inliers"] = int(keep.sum())
                if keep.any():
                    out["shift_px"] = round(float(np.median(np.linalg.norm(pb[keep] - pa[keep], axis=1))), 1)
    else:
        ga, gb = _grey(a), _grey(b)
        k = max(1, -(-max(ga.shape + gb.shape) // MATCH_SIDE))                 # both photos averaged down by the same whole factor
        small = lambda g: g[:g.shape[0] // k * k, :g.shape[1] // k * k].reshape(g.shape[0] // k, k, g.shape[1] // k, k).mean(axis=(1, 3))
        (pa, da), (pb, db) = _corners(small(ga)), _corners(small(gb))
        out["corners"] = [len(pa), len(pb)]
        if len(pa) >= 8 and len(pb) >= 8:
            far = np.sqrt(np.maximum(2 - 2 * da @ db.T, 0))                    # distance between unit patches
            first = far.argmin(axis=1)
            rows = np.arange(len(pa))
            nearest = far[rows, first]
            rest = far.copy(); rest[rows, first] = np.inf
            good = (nearest < 0.75 * rest.min(axis=1)) & (far.argmin(axis=0)[first] == rows)   # clearly the best, and both ways
            out["matches"] = int(good.sum())
            pa, pb = pa[good] * k, pb[first[good]] * k
            keep = _one_move(pa, pb, within=2.0 * k)
            out["inliers"] = int(keep.sum())
            if keep.any():
                out["shift_px"] = round(float(np.median(np.linalg.norm(pb[keep] - pa[keep], axis=1))), 1)
    out["enough"] = out["inliers"] >= ENOUGH
    if not out["enough"]:
        out["note"] = (f"too little detail in common ({out['inliers']} matches kept, {ENOUGH} wanted): photogrammetry will struggle here; "
                       "the silhouette hull does not need detail")
    return out


def info() -> dict:
    cv = available()
    version = __import__("cv2").__version__ if cv else None
    return {"opencv": version, "outline": "opencv" if cv else "numpy", "highlight": "opencv" if cv else "numpy",
            "match": "opencv" if cv else "numpy"}


def command(a) -> int:
    """`opengonio vision ...`: prints JSON; 2 when a file cannot be read or OpenCV is needed and missing."""
    import json
    import sys
    try:
        if a.action == "info":
            print(json.dumps(info(), indent=1))
            return 0
        need = 2 if a.action == "match" else 1
        if len(a.files) != need:
            raise ValueError(f"vision {a.action}: give {need} picture file{'s' if need > 1 else ''}")
        read = imageio.default_reader()
        def load(path):
            from pathlib import Path
            if not Path(path).is_file():
                raise ValueError(f"no such picture: {path}")
            img = read(path)
            if img is None or not imageio.decoded(img):
                raise ValueError(f"cannot read {path} as a picture")
            return img
        pictures = [load(f) for f in a.files]
        if a.action == "outline":
            mask, facts = silhouette(pictures[0], load(a.background) if a.background else None, a.threshold, a.backend)
            if a.out:
                imageio.write_png(a.out, mask.astype(np.uint8) * 255)
                facts["mask"] = str(a.out)
            print(json.dumps(facts, indent=1))
        elif a.action == "highlight":
            print(json.dumps(highlight(pictures[0], a.backend), indent=1))
        else:
            print(json.dumps(match(*pictures, backend=a.backend), indent=1))
        return 0
    except (ValueError, RuntimeError) as err:
        print(str(err), file=sys.stderr)
        return 2
