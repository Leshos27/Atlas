#!/usr/bin/env python3
"""Минимальная геометрия для генератора страниц без shapely (numpy + matplotlib + scipy).

Что умеет — ровно то, что нужно tools/pages.py:
  Countries(features)          — контуры стран;
    .country_of(lon, lat, off)  — страна, содержащая точку, иначе ближайшая в пределах off градусов;
    .river_lengths(coords)      — {индекс страны: длина участка реки внутри страны, в градусах};
    .neighbours(tol, min_pts)   — соседи по суше: участок границы, где контуры ближе tol, длиной не меньше
                                  min_pts шагов уплотнения (одна общая точка — например, сближение
                                  Намибии и Зимбабве у Казунгулы — соседства не даёт).
"""
import numpy as np
from matplotlib.path import Path
from scipy.spatial import cKDTree

STEP = 0.01


def _polys(g):
    t, c = g['type'], g['coordinates']
    if t == 'Polygon': return [c]
    if t == 'MultiPolygon': return c
    return []


def _lines(g):
    t, c = g['type'], g['coordinates']
    if t == 'LineString': return [c]
    if t == 'MultiLineString': return c
    return []


def _densify(ring, step=STEP):
    a = np.asarray(ring, float)
    if len(a) < 2: return a
    out = []
    for p, q in zip(a[:-1], a[1:]):
        n = max(1, int(np.ceil(np.abs(q - p).max() / step)))
        t = np.arange(n)[:, None] / n
        out.append(p + (q - p) * t)
    out.append(a[-1:])
    return np.vstack(out)


class Countries:
    def __init__(self, features):
        self.n = len(features)
        self.parts = []  # (индекс, Path внешнего контура, [Path дыр], bbox)
        pts, own = [], []
        for i, f in enumerate(features):
            for poly in _polys(f['geometry']):
                ext = np.asarray(poly[0], float)
                holes = [Path(np.asarray(h, float)) for h in poly[1:]]
                self.parts.append((i, Path(ext), holes, (*ext.min(0), *ext.max(0))))
                for ring in poly:
                    d = _densify(ring)
                    pts.append(d); own.append(np.full(len(d), i))
        self.pts = np.vstack(pts); self.own = np.concatenate(own)
        self.tree = cKDTree(self.pts)

    def _inside(self, xy):
        """Для массива точек — индекс страны (или -1)."""
        xy = np.atleast_2d(xy); res = np.full(len(xy), -1)
        for i, path, holes, (x0, y0, x1, y1) in self.parts:
            m = (res < 0) & (xy[:, 0] >= x0) & (xy[:, 0] <= x1) & (xy[:, 1] >= y0) & (xy[:, 1] <= y1)
            if not m.any(): continue
            idx = np.where(m)[0]
            ins = path.contains_points(xy[idx])
            for h in holes:
                ins &= ~h.contains_points(xy[idx])
            res[idx[ins]] = i
        return res

    def country_of(self, lon, lat, offshore=1.5):
        i = int(self._inside([[lon, lat]])[0])
        if i >= 0: return i
        d, k = self.tree.query([lon, lat])
        return int(self.own[k]) if d <= offshore else None

    def river_lengths(self, geom, near=0.05):
        """Длина реки по странам; участок вдоль границы (ближе near градусов) засчитывается обеим странам."""
        out = {}
        for line in _lines(geom):
            d = _densify(line, 0.02)
            if len(d) < 2: continue
            mid = (d[:-1] + d[1:]) / 2
            seg = np.hypot(*(d[1:] - d[:-1]).T)
            who = self._inside(mid)
            for k, (pts, w) in enumerate(zip(self.tree.query_ball_point(mid, near), who)):
                s = {int(self.own[x]) for x in pts}
                if w >= 0: s.add(int(w))
                for i in s:
                    out[i] = out.get(i, 0) + float(seg[k])
        return out

    def neighbours(self, tol=0.03, min_pts=4):
        cnt = {}
        for a, b in self.tree.query_pairs(tol, output_type='ndarray'):
            i, j = self.own[a], self.own[b]
            if i == j: continue
            # считаем точки каждой страны, у которых есть близкая точка соседа
            cnt.setdefault((i, j), set()).add(a); cnt.setdefault((j, i), set()).add(b)
        nb = {i: set() for i in range(self.n)}
        for (i, j), s in cnt.items():
            if len(s) >= min_pts and len(cnt.get((j, i), ())) >= min_pts:
                nb[int(i)].add(int(j))
        return nb
