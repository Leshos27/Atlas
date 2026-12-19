"""Картинки-превью 1200×630 для страниц стран и государств (og/<страница>.jpg).

Снимает настоящую карту сайта: открывает её с нужной страной или государством (как кнопка «Показать на карте»),
скрывает панели и накладывает подпись с названием и главными фактами.
Список страниц берёт из tools/og_items.json, который пишет tools/pages.py.

Запуск: сайт должен быть доступен по адресу BASE (например, python3 -m http.server 8769 в копии сайта).
  python3 tools/og_images.py [--force] [--only strany-rossiya,...]
После картинок снова запустить tools/pages.py — он подставит их в og:image.
"""
import json, os, sys, html, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get('OG_BASE', 'http://localhost:8769/')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'og')
items = json.load(open(os.path.join(ROOT, 'tools', 'og_items.json'), encoding='utf-8'))
force = '--force' in sys.argv
only = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
os.makedirs(OUT, exist_ok=True)

CSS = """
#og-card{position:absolute;left:28px;bottom:28px;z-index:99;max-width:760px;padding:22px 28px 20px;border-radius:16px;
 background:rgba(255,255,255,.93);box-shadow:0 8px 30px rgba(0,0,0,.22);font-family:'Golos Text',system-ui,sans-serif;color:#14263a}
#og-card h1{margin:0 0 8px;font:700 50px/1.05 'Playfair Display',Georgia,serif;letter-spacing:-.5px}
#og-card p{margin:0;font:500 23px/1.35 'Golos Text',system-ui,sans-serif;color:#2b3f53}
#og-brand{position:absolute;right:24px;top:22px;z-index:99;padding:9px 16px;border-radius:12px;background:rgba(255,255,255,.93);
 box-shadow:0 4px 16px rgba(0,0,0,.18);font:600 20px/1 'Golos Text',system-ui,sans-serif;color:#14263a}
#og-brand b{font:700 22px/1 'Playfair Display',Georgia,serif;margin-right:8px}
"""

# выделить страну или государство и вписать его в свободную от подписи часть кадра
FOCUS = r'''(q) => {
  const A = window.__atlas, map = A.map, D = A.data(), p = new URLSearchParams(q);
  let f = null, src = null;
  if (p.get('country')) { f = D.countries.features.find((x) => x.properties.iso === p.get('country')); src = ['ctry', ['==', ['get', 'iso'], p.get('country')]]; }
  else { const h = D.hist[D.years[A.S.yi].y]; f = h && h.features && h.features.find((x) => x.properties.en === p.get('state')); src = ['hist', ['==', ['get', 'en'], p.get('state')]]; }
  ['og-fill', 'og-line', 'og-halo'].forEach((id) => { if (map.getLayer(id)) map.removeLayer(id); });
  if (!f) return;
  const lbl = map.getLayer('city') ? 'city' : undefined;
  map.addLayer({ id: 'og-fill', type: 'fill', source: src[0], filter: src[1], paint: { 'fill-color': '#c2500f', 'fill-opacity': p.get('country') ? 0.38 : 0.18 } }, lbl);
  map.addLayer({ id: 'og-halo', type: 'line', source: src[0], filter: src[1], paint: { 'line-color': '#ffffff', 'line-width': 6, 'line-opacity': 0.9 } }, lbl);
  map.addLayer({ id: 'og-line', type: 'line', source: src[0], filter: src[1], paint: { 'line-color': '#c2500f', 'line-width': 3 } }, lbl);
  const pts = []; const walk = (c) => { if (typeof c[0] === 'number') pts.push(c); else c.forEach(walk); }; walk(f.geometry.coordinates);
  let xs = pts.map((c) => c[0]); const ys = pts.map((c) => c[1]);
  if (Math.max(...xs) - Math.min(...xs) > 180) xs = xs.map((x) => (x < 0 ? x + 360 : x));
  const bb = [[Math.min(...xs), Math.max(Math.min(...ys), -75)], [Math.max(...xs), Math.min(Math.max(...ys), 78)]];
  map.fitBounds(bb, { padding: { top: 80, bottom: 200, left: 50, right: 50 }, maxZoom: 6.5, duration: 0 });
}'''

todo = [it for it in items if (only is None or it['name'] in only) and (force or not os.path.exists(os.path.join(OUT, it['name'] + '.jpg')))]
print('картинок к съёмке:', len(todo), flush=True)
with sync_playwright() as pw:
    br = pw.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--no-sandbox'])
    pg = br.new_page(viewport={'width': 1200, 'height': 630})
    pg.add_init_script("localStorage.setItem('atlas-cookie','no')")
    pg.goto(BASE); pg.wait_for_function('window.__atlas && window.__atlas.map && window.__atlas.map.loaded()', timeout=60000)
    pg.wait_for_timeout(1500)
    pg.add_style_tag(content=CSS)
    pg.evaluate("document.querySelector('#clean-on').click(); document.querySelector('#clean-bar').style.display='none'")
    t0 = time.time()
    for k, it in enumerate(todo):
        sub = ' · '.join(html.escape(s) for s in it['sub'])
        pg.evaluate("""([q, title, sub]) => {
            history.replaceState(null, '', '?' + q);
            document.querySelectorAll('#og-card,#og-brand').forEach((e) => e.remove());
            window.__atlas.openFromUrl();
            const c = document.createElement('div'); c.id = 'og-card'; c.innerHTML = '<h1></h1><p></p>';
            c.querySelector('h1').textContent = title; c.querySelector('p').innerHTML = sub;
            const b = document.createElement('div'); b.id = 'og-brand'; b.innerHTML = '<b>Атлас мира</b>earthatlas.ru';
            document.body.append(c, b);
        }""", [it['q'], it['title'], sub])
        if 'mode=history' in it['q']:
            pg.wait_for_function('(() => { const A = window.__atlas, D = A.data(); return A.S.mode === "history" && D.hist[D.years[A.S.yi].y]; })()', timeout=30000)
        pg.wait_for_timeout(1500)
        pg.evaluate(FOCUS, it['q'])
        pg.wait_for_timeout(300)
        try:
            pg.wait_for_function('!window.__atlas.map.isMoving() && window.__atlas.map.areTilesLoaded()', timeout=8000)
        except Exception:
            pass
        pg.wait_for_timeout(500)
        pg.screenshot(path=os.path.join(OUT, it['name'] + '.jpg'), type='jpeg', quality=80)
        if k % 20 == 0:
            print(k, it['name'], f'{time.time() - t0:.0f} с', flush=True)
    br.close()
print('готово', flush=True)
