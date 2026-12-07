#!/usr/bin/env python3
"""Текущая температура для режима «Климат → Сейчас»: опрашивает MET Norway (api.met.no, данные CC BY 4.0)
по сетке 5° над сушей и по столицам и пишет data/weather.json. Запускается GitHub Actions раз в 3 часа
(.github/workflows/weather.yml): браузеры посетителей к API не обращаются, как и просит MET.
Запуск из корня: python3 tools/fetch_weather.py"""
import json, os, random, sys, time, urllib.request, gzip
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
UA = 'earthatlas.ru/1.0 (+https://earthatlas.ru; github.com/Leshos27/Atlas)'
URL = 'https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={:.4f}&lon={:.4f}'


def get(lat, lon):
    for attempt in range(3):
        try:
            rq = urllib.request.Request(URL.format(lat, lon), headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
            with urllib.request.urlopen(rq, timeout=30) as r:
                raw = r.read()
                if r.headers.get('Content-Encoding') == 'gzip': raw = gzip.decompress(raw)
            ts = json.loads(raw)['properties']['timeseries'][0]['data']
            t = ts['instant']['details']['air_temperature']
            sym = ((ts.get('next_1_hours') or ts.get('next_6_hours') or {}).get('summary') or {}).get('symbol_code', '')
            return round(t), sym
        except Exception as e:
            time.sleep(2 + attempt * 3 + random.random())
    return None


def main():
    P = json.load(open(os.path.join(ROOT, 'tools', 'weather_points.json'), encoding='utf-8'))
    jobs = [(c[3], c[2]) for c in P['cells']] + [(c[3], c[2]) for c in P['caps']]
    with ThreadPoolExecutor(8) as ex:  # ~8–10 запросов в секунду, лимит MET — 20
        res = list(ex.map(lambda a: get(*a), jobs))
    ok = sum(r is not None for r in res)
    print(f'получено {ok} из {len(jobs)}')
    if ok < len(jobs) * 0.7:
        print('слишком много ошибок, файл не обновляю'); return 1
    n = len(P['cells'])
    out = {'t': time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime()),
           'src': 'MET Norway (api.met.no), CC BY 4.0',
           'cells': [[c[0], c[1], r[0], r[1]] for c, r in zip(P['cells'], res[:n]) if r],
           'caps': [[c[0], c[1], c[2], c[3], r[0], r[1]] for c, r in zip(P['caps'], res[n:]) if r]}
    json.dump(out, open(os.path.join(ROOT, 'data', 'weather.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
