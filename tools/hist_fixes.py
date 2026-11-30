#!/usr/bin/env python3
"""Исправления исторических карт поверх набора historical-basemaps.

Запуск из корня репозитория после tools/prep.py:  python3 tools/hist_fixes.py
Скрипт можно запускать повторно: уже внесённые правки он пропускает.

1. FORCE_STATE — государства, которые в исходном наборе записаны как «народы и культуры»
   (не закрашивались и не попадали в список государств: Киевская Русь в 900 и 1000 годах и др.).
2. RENAME — подписи, ошибочные только в отдельных срезах.
3. CARVE — государства, которых нет в срезе: их территория вырезается из соседнего полигона
   по приблизительному контуру (точность — как у исходных карт, BORDERPRECISION 1).
"""
import hashlib, json, math, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
HIST = os.path.join(ROOT, 'data', 'hist')

FORCE_STATE = {
    # Русь и Восточная Европа
    "Rus' Khaganate", 'Kyivan Rus', 'Great Moravia', 'East Francia', 'West Francia', 'Danube Bulgars',
    # Древность
    'Xia', 'Gojoseon', 'Parthia', 'Bactria', 'Atropatene', 'Cappadocia', 'Numidia', 'Mauretania',
    'Nan-Yue', 'Min-Yue', 'Maan',
    # Азия, I тыс. н. э. и Средние века
    'Chola', 'Han Zhao', 'Northern Liang', 'Vakataka', 'Funan', 'Lavo', 'Kanauj', 'Kamarupa', 'Shaskanka',
    'Chalukyas', 'Western Gokturk Khaganate', 'Nan-Zhao', 'Parhae', 'Balhae', 'Gurjara Pratihara',
    'Hindu Shahis', 'Rashtrakuta', 'Saffarids', 'Banas', 'Senas', 'Haripunjaya', 'Harapunchai',
    'Karkhanids', 'Western Chalukyas', 'Paramas', 'Pratiharas', 'Chandellas', 'Solankis', 'Goryeo',
    'Bagan', 'Ifat',
}

# Одно государство под двумя написаниями в разных срезах → одно имя (для страниц и подсказок)
SAME_AS = {'Kyivan Rus': 'Kievan Rus'}

RENAME = {
    # В 1279 и 1300 годах полигон «Ryazan» покрывает почти все русские земли от Смоленска до Нижнего Новгорода.
    (1279, 'Ryazan'): 'Русские княжества (под властью Золотой Орды)',
    (1300, 'Ryazan'): 'Русские княжества (под властью Золотой Орды)',
}

CARVE = [
    # В 1400 году Великого княжества Московского в наборе нет: его земли отданы Синей Орде.
    # Контур — Москва, Коломна, Владимир, Кострома, Галич, Белоозеро, Нижний Новгород и Муром (присоединены в 1392 г.).
    {'year': 1400, 'from': 'Blue Horde', 'en': 'Grand Duchy of Moscow', 'n': 'Великое княжество Московское',
     'pts': [(35.2, 55.3), (37.4, 54.75), (39.2, 54.95), (42.0, 55.2), (45.8, 55.6), (46.3, 57.2),
             (43.5, 59.3), (40.5, 60.3), (37.3, 60.4), (36.0, 57.3)]},
    # Остальные русские земли, которые в наборе тоже отданы Синей Орде: Тверь, Рязань, Смоленск и др.
    {'year': 1400, 'from': 'Blue Horde', 'en': 'Other Rus Principalities', 'n': 'Тверское, Рязанское и другие русские княжества', 'label': (34.6, 56.4),
     'pts': [(30.0, 54.5), (36.0, 53.3), (42.0, 53.3), (44.5, 55.0), (47.0, 57.0), (47.0, 62.5), (30.0, 62.5)]},
]


def hull(pts):
    pts = sorted(set(pts))
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0: hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]  # против часовой стрелки


def clip(ring, a, b, keep_left=True):
    """Отсечение кольца полуплоскостью слева (или справа) от направленной прямой a→b (Сазерленд — Ходжман)."""
    def side(p): return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    def inside(p): return side(p) >= 0 if keep_left else side(p) < 0
    def cut(p, q):
        sp, sq = side(p), side(q); t = sp / (sp - sq)
        return [round(p[0] + (q[0] - p[0]) * t, 2), round(p[1] + (q[1] - p[1]) * t, 2)]
    out = []
    pts = ring[:-1] if ring and ring[0] == ring[-1] else ring
    for i, cur in enumerate(pts):
        prev = pts[i - 1]
        if inside(cur):
            if not inside(prev): out.append(cut(prev, cur))
            out.append(list(cur))
        elif inside(prev):
            out.append(cut(prev, cur))
    if len(out) < 3: return None
    return out + [out[0]]


def area_km2(ring):
    # синусоидальная (равновеликая) проекция, затем формула площади многоугольника
    pts = [(x * math.cos(math.radians(y)) * 111.32, y * 111.32) for x, y in ring]
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:]))) / 2


def centroid(ring):
    best = (0, 0, 0)
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        c = x1 * y2 - x2 * y1; a += c; cx += (x1 + x2) * c; cy += (y1 + y2) * c
    if abs(a) < 1e-9: return ring[0]
    return round(cx / (3 * a), 2), round(cy / (3 * a), 2)


def in_convex(p, region):
    return all((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0
               for a, b in zip(region, region[1:] + region[:1]))


def part_area(part):
    return area_km2(part[0]) - sum(area_km2(h) for h in part[1:])


def polys(g):
    return g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]


def carve(feat, region):
    """Вырезает из полигона область: → части внутри неё. Сами части становятся дырками в исходном полигоне,
    так что он остаётся цельным, без лишних швов."""
    edges = list(zip(region, region[1:] + region[:1]))
    inside = []
    parts = polys(feat['geometry'])
    for pl in parts:
        r = pl[0]
        for a, b in edges:
            r = clip(r, a, b) if r else None
        if r and area_km2(r) > 500:
            # дырки, уже вырезанные раньше внутри этой области, остаются дырками и в новой части
            old = [h for h in pl[1:] if in_convex(centroid(h), region)]
            inside.append([r] + old)
            pl.append(r[::-1])  # дырка — обратный обход
    feat['geometry'] = geom(parts)
    return inside


def geom(parts):
    return {'type': 'Polygon', 'coordinates': parts[0]} if len(parts) == 1 else {'type': 'MultiPolygon', 'coordinates': parts}


def main():
    changed = {}
    for fn in sorted(os.listdir(HIST)):
        y = int(fn[:-5]); path = os.path.join(HIST, fn)
        d = json.load(open(path, encoding='utf-8')); n0 = json.dumps(d)
        for ft in d['features']:
            p = ft['properties']
            if p['en'] in FORCE_STATE: p['s'] = 1
            if p['en'] in SAME_AS: p['en'] = SAME_AS[p['en']]
            if (y, p['en']) in RENAME: p['n'] = RENAME[(y, p['en'])]
        for c in CARVE:
            if c['year'] != y or any(f['properties']['en'] == c['en'] for f in d['features']): continue
            src = next(f for f in d['features'] if f['properties']['en'] == c['from'])
            region = hull(c['pts'])
            ins = carve(src, region)
            if not ins: continue
            src['properties']['a'] = max(0, src['properties']['a'] - round(sum(part_area(o) for o in ins)))
            a = round(sum(part_area(o) for o in ins)); x, yy = c.get('label') or centroid(max(ins, key=lambda o: area_km2(o[0]))[0])
            d['features'].append({'type': 'Feature', 'geometry': geom(ins), 'id': max(f['id'] for f in d['features']) + 1,
                                  'properties': {'n': c['n'], 'en': c['en'], 'a': a, 's': 1, 'x': x, 'y': yy,
                                                 'c': int(hashlib.md5(c['en'].encode()).hexdigest(), 16) % 9}})
        if json.dumps(d) != n0:
            open(path, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
            changed[y] = True
    # число государств в срезе для шкалы времени
    yp = os.path.join(ROOT, 'data', 'years.json'); years = json.load(open(yp, encoding='utf-8'))
    for row in years:
        fs = json.load(open(os.path.join(HIST, f"{row['y']}.json"), encoding='utf-8'))['features']
        row['states'] = sum(1 for f in fs if f['properties']['s']); row['all'] = len(fs)
    open(yp, 'w', encoding='utf-8').write(json.dumps(years, ensure_ascii=False, separators=(',', ':')))
    print('изменены срезы:', sorted(changed))


if __name__ == '__main__':
    main()
