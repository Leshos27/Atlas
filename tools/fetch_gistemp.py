#!/usr/bin/env python3
"""Аномалии температуры по широтным поясам (NASA GISS, GISTEMP v4) для режима «Климат → Потепление».
Отклонение среднегодовой температуры от нормы 1951–1980 гг., °C. Пишет data/gistemp.json.
Запуск из корня: python3 tools/fetch_gistemp.py (раз в месяц — .github/workflows/climate.yml)"""
import csv, io, json, os, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
URL = 'https://data.giss.nasa.gov/gistemp/tabledata_v4/ZonAnn.Ts+dSST.csv'
BANDS = ['64N-90N', '44N-64N', '24N-44N', 'EQU-24N', '24S-EQU', '44S-24S', '64S-44S', '90S-64S']


def main():
    rq = urllib.request.Request(URL, headers={'User-Agent': 'earthatlas.ru (+https://earthatlas.ru)'})
    txt = urllib.request.urlopen(rq, timeout=60).read().decode()
    rows = list(csv.DictReader(io.StringIO(txt)))
    years, glob, bands = [], [], {b: [] for b in BANDS}
    for r in rows:
        try: y = int(r['Year'])
        except ValueError: continue
        try: vals = [float(r[b]) for b in BANDS]; g = float(r['Glob'])
        except (ValueError, KeyError): continue
        years.append(y); glob.append(g)
        for b, v in zip(BANDS, vals): bands[b].append(v)
    out = {'src': 'NASA GISS Surface Temperature Analysis (GISTEMP v4)', 'base': '1951–1980',
           'bands': [[90, 64], [64, 44], [44, 24], [24, 0], [0, -24], [-24, -44], [-44, -64], [-64, -90]],
           'years': years, 'glob': glob, 'z': [bands[b] for b in BANDS]}
    json.dump(out, open(os.path.join(ROOT, 'data', 'gistemp.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('лет:', len(years), years[0], '…', years[-1], 'глобально', glob[-1])


if __name__ == '__main__':
    main()
