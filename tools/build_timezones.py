#!/usr/bin/env python3
"""Часовые пояса для режима «Часовые пояса»: границы IANA-зон из timezone-boundary-builder (ODbL, по данным OpenStreetMap),
вариант «now» — зоны, совпадающие по правилам сейчас, вместе с морскими поясами. Упрощение — mapshaper (общие границы
упрощаются одинаково, без щелей). Время и переход на летнее время считает браузер по tzid (Intl).
Пишет data/timezones.json и data/tz_caps.json (часовой пояс каждой столицы).
Нужны: node (npx mapshaper) и pip install timezonefinder. Запуск из корня: python3 tools/build_timezones.py"""
import io, json, os, subprocess, tempfile, urllib.request, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BASE = 'https://github.com/evansiroky/timezone-boundary-builder/releases/latest/download/'


def main():
    tmp = tempfile.mkdtemp()
    for name in ('timezones-with-oceans-now.geojson.zip', 'timezones-with-oceans.geojson.zip'):
        try:
            raw = urllib.request.urlopen(BASE + name, timeout=300).read(); break
        except Exception as e:
            print('нет', name, e)
    z = zipfile.ZipFile(io.BytesIO(raw)); src = os.path.join(tmp, 'tz.json')
    gj = [n for n in z.namelist() if n.endswith('json')][0]
    open(src, 'wb').write(z.read(gj))
    out = os.path.join(tmp, 'out.json')
    subprocess.run(['npx', '-y', 'mapshaper', src, '-simplify', '1.5%', 'keep-shapes', 'planar', '-filter-fields', 'tzid',
                    '-o', out, 'format=geojson', 'precision=0.01'], check=True)
    d = json.load(open(out, encoding='utf-8'))
    json.dump(d, open(os.path.join(ROOT, 'data', 'timezones.json'), 'w', encoding='utf-8'), separators=(',', ':'))
    print('зон:', len(d['features']), 'размер:', os.path.getsize(os.path.join(ROOT, 'data', 'timezones.json')) // 1024, 'КБ')
    from timezonefinder import TimezoneFinder
    tf = TimezoneFinder()
    P = json.load(open(os.path.join(ROOT, 'tools', 'weather_points.json'), encoding='utf-8'))
    caps = [[n, c, lon, lat, tf.timezone_at(lng=lon, lat=lat) or tf.closest_timezone_at(lng=lon, lat=lat) or 'Etc/UTC'] for n, c, lon, lat in P['caps']]
    json.dump(caps, open(os.path.join(ROOT, 'data', 'tz_caps.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('столиц:', len(caps))


if __name__ == '__main__':
    main()
