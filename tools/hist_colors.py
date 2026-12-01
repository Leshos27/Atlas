#!/usr/bin/env python3
"""Перекраска исторических срезов: соседние государства не получают одинаковых или похожих цветов.

Цвет — индекс c в палитре HIST (index.html). Соседство считается по близости границ (контуры
уплотняются до шага ~0,2° и раскладываются по сетке 0,3°; общие или смежные ячейки = соседи,
поэтому учитываются и соседи через узкий пролив). Цвета стараются сохранять от среза к срезу:
сначала пробуется цвет того же государства на предыдущем срезе, потом исходный.
Запуск из корня: python3 tools/hist_colors.py (вызывается и в конце tools/hist_fixes.py).
"""
import glob, itertools, json, math, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
HIST = os.path.join(ROOT, 'data', 'hist')
PAL = ['#d1495b', '#edae49', '#00798c', '#6a994e', '#8367c7', '#e07a5f', '#3d5a80', '#bc6c25', '#2a9d8f']
CELL, STEP, MIN_DE = 0.3, 0.2, 30


def _lab(h):
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = f(r), f(g), f(b)
    X = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047; Y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    Z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    t = lambda v: v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116
    return 116 * t(Y) - 16, 500 * (t(X) - t(Y)), 200 * (t(Y) - t(Z))


LAB = [_lab(h) for h in PAL]
DE = [[math.dist(a, b) for b in LAB] for a in LAB]
CLASH = [[DE[i][j] < MIN_DE for j in range(len(PAL))] for i in range(len(PAL))]


def _rings(g):
    if g['type'] == 'Polygon': return g['coordinates']
    if g['type'] == 'MultiPolygon': return [r for p in g['coordinates'] for r in p]
    return []


def _cells(g):
    out = set()
    for ring in _rings(g):
        for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
            n = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) / STEP))
            for k in range(n + 1):
                x = x0 + (x1 - x0) * k / n; y = y0 + (y1 - y0) * k / n
                out.add((math.floor(x / CELL), math.floor(y / CELL)))
    return out


def neighbours(feats):
    own = {}
    for i, f in enumerate(feats):
        for cx, cy in _cells(f['geometry']):
            own.setdefault((cx, cy), set()).add(i)
    nb = {i: set() for i in range(len(feats))}
    for (cx, cy), s in own.items():
        near = set(s)
        for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
            near |= own.get((cx + dx, cy + dy), set())
        for i in s:
            nb[i] |= near - {i}
        for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
            for j in own.get((cx + dx, cy + dy), ()):
                nb[j] |= s - {j}
    return nb


def recolor_all():
    years = sorted(int(os.path.basename(p)[:-5]) for p in glob.glob(os.path.join(HIST, '*.json')))
    prev, total = {}, 0
    for y in years:
        path = os.path.join(HIST, f'{y}.json')
        d = json.load(open(path, encoding='utf-8'))
        fs = d['features']
        idx = [i for i, f in enumerate(fs) if f['properties'].get('s')]
        nb = neighbours([fs[i] for i in idx])
        col, cur = {}, {}
        order = sorted(range(len(idx)), key=lambda k: -fs[idx[k]]['properties'].get('a', 0))
        for k in order:
            p = fs[idx[k]]['properties']
            used = [col[j] for j in nb[k] if j in col]
            cands = []
            for c in (prev.get(p['en']), p.get('c')):
                if c is not None and c not in cands: cands.append(c)
            cands += [c for c in range(len(PAL)) if c not in cands]
            ok = [c for c in cands if not any(CLASH[c][u] for u in used)]
            if ok: c = ok[0]
            else: c = max(cands, key=lambda c: min([DE[c][u] for u in used] or [99]))
            col[k] = c
            if p.get('c') != c: total += 1
            p['c'] = c; cur[p['en']] = c
        for _ in range(3):  # добор: конфликтующим пробуем любой цвет, свободный от всех соседей
            for k in order:
                used = [col[j] for j in nb[k]]
                if not any(CLASH[col[k]][u] for u in used): continue
                ok = [c for c in range(len(PAL)) if not any(CLASH[c][u] for u in used)]
                if ok:
                    p = fs[idx[k]]['properties']; col[k] = p['c'] = cur[p['en']] = ok[0]
        prev = cur
        open(path, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
    print('перекрашено государств (по срезам):', total)


def check():
    bad = 0
    for p in sorted(glob.glob(os.path.join(HIST, '*.json'))):
        fs = [f for f in json.load(open(p, encoding='utf-8'))['features'] if f['properties'].get('s')]
        nb = neighbours(fs)
        for i, s in nb.items():
            for j in s:
                if i < j and CLASH[fs[i]['properties']['c']][fs[j]['properties']['c']]:
                    bad += 1
    return bad


if __name__ == '__main__':
    print('конфликтов до:', check())
    recolor_all()
    print('конфликтов после:', check())
