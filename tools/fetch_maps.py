#!/usr/bin/env python3
"""Скачивает карты исторических атласов из общественного достояния (Perry-Castañeda Library, Техасский университет)
для сверки границ: Shepherd 1923-26 и 1911, Cambridge Modern History Atlas 1912. Результат — папка maps/<атлас>/."""
import os, re, sys, time, urllib.request, urllib.parse
PAGES = {
    'shepherd1923': 'https://maps.lib.utexas.edu/maps/historical/history_shepherd_1923.html',
    'shepherd1911': 'https://maps.lib.utexas.edu/maps/historical/history_shepherd_1911.html',
}
try:  # адрес страницы Cambridge Modern History Atlas берём со страницы исторических карт мира
    w = urllib.request.urlopen(urllib.request.Request('https://maps.lib.utexas.edu/maps/historical/history_world.html', headers={'User-Agent': 'earthatlas.ru'}), timeout=60).read().decode('utf-8', 'replace')
    m = re.search(r'href="([^"]+)"[^>]*>\s*Cambridge Modern History Atlas', w)
    if m: PAGES['cambridge1912'] = urllib.parse.urljoin('https://maps.lib.utexas.edu/maps/historical/history_world.html', m.group(1))
    print('cambridge:', PAGES.get('cambridge1912'))
except Exception as e:
    print('нет страницы Cambridge', e)
UA = {'User-Agent': 'earthatlas.ru map research (+https://earthatlas.ru)'}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
for name, url in PAGES.items():
    try: html = get(url).decode('utf-8', 'replace')
    except Exception as e:
        print('нет страницы', url, e); continue
    links = sorted(set(urllib.parse.urljoin(url, h) for h in re.findall(r'href="([^"]+\.(?:jpg|jpeg|png|gif))"', html, re.I)))
    print(name, len(links), 'карт'); os.makedirs(f'maps/{name}', exist_ok=True)
    titles = dict((urllib.parse.urljoin(url, h), re.sub('<[^>]+>', '', t).strip()) for h, t in re.findall(r'href="([^"]+\.(?:jpg|jpeg|png|gif))"[^>]*>(.*?)</a>', html, re.I | re.S))
    with open(f'maps/{name}/index.txt', 'w') as idx:
        for u in links:
            fn = os.path.basename(urllib.parse.urlparse(u).path)
            try:
                open(f'maps/{name}/{fn}', 'wb').write(get(u)); idx.write(f'{fn}\t{titles.get(u, "")}\t{u}\n')
            except Exception as e:
                print('ошибка', u, e)
            time.sleep(0.3)
