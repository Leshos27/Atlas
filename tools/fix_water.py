#!/usr/bin/env python3
"""Исправления рек и озёр (data/water.json) по ревизии, декабрь 2026: русские названия вместо латиницы, дубли, устаревшие
и тавтологичные названия. Идемпотентный. Запуск из корня: python3 tools/fix_water.py"""
import json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
RU = {
    'Albany': 'Олбани', 'Ariège': 'Арьеж', 'Back': 'Бак', 'Bahr el  Zeraf': 'Бахр-эз-Зераф', 'Bamingui': 'Баминги', 'Barito': 'Барито',
    'Braco Menor': 'Бразу-Менор', 'Busira': 'Бусира', 'Chattahoochee': 'Чаттахучи', 'Chattooga': 'Чаттуга', 'Chixoy': 'Чишой',
    'Chulyshman': 'Чулышман', 'Coco': 'Коко', 'Copper': 'Коппер', 'Coppermine': 'Коппермайн', 'Culuene': 'Кулуэни', 'Dadu': 'Даду',
    'Daly': 'Дейли', 'Desaguadero': 'Десагуадеро', 'Digul': 'Дигул', 'Double Mountain Fork Brazos': 'Дабл-Маунтин-Форк (Бразос)',
    'Ferenc Csatorna': 'канал Ференца', 'Finlay': 'Финлей', 'Genala': 'Генале', 'Gharraf Canal': 'Гарраф', 'Great Pee Dee': 'Грейт-Пи-Ди',
    'Holston': 'Холстон', 'Indaiá': 'Индаия', 'Indragi': 'Индрагири', 'Ishikari': 'Исикари', 'Ismailiya Canal': 'Исмаилийский канал',
    'Jequitinhonha': 'Жекитиньонья', 'Kadéï': 'Кадеи', 'Katherine': 'Катерин', 'Kayan': 'Каян', 'Klamath': 'Кламат',
    'Kokemäenjoki': 'Кокемяэнйоки', 'Konqi': 'Кончедарья', 'Koukourou': 'Кукуру', 'Koyukuk': 'Коюкук', 'Lom': 'Лом',
    'Mananantanana': 'Манананантанана', 'Mangoky': 'Мангуки', 'Mendoza': 'Мендоса', 'Mitchell': 'Митчелл',
    'N. Fork Kuskokwim': 'Северный Кускоквим', 'Nakanbé': 'Наканбе (Белая Вольта)', 'Ord': 'Орд', 'Ouham': 'Уам', 'Paraiba': 'Параиба',
    'Pend Oreille': 'Пенд-Орей', 'Pit': 'Пит', 'Porcupine': 'Поркьюпайн', 'Purari': 'Пурари', 'Pánuco': 'Пануко', 'Quan': 'Цяньцзян',
    'R. des Outaouais': 'Оттава', 'Rainy': 'Рейни', 'Ruki': 'Руки', 'Rupert': 'Руперт', 'Río Grande de Santiago': 'Рио-Гранде-де-Сантьяго',
    'S. Branch Potomac': 'Южный Потомак', 'Saint John': 'Сент-Джон', 'San Joaquin': 'Сан-Хоакин', 'Sassandra': 'Сассандра',
    'Semliki': 'Семлики', 'Setit': 'Сетит (Текезе)', 'Skeena': 'Скина', 'Soroksari Duna': 'Сорокшарский Дунай', 'Sprague': 'Спрейг',
    'Susitna': 'Суситна', 'Taritatu': 'Таритату', 'Tikchik Lakes': 'озёра Тикчик', 'Tshuapa': 'Чуапа', 'Tugaloo': 'Тугалу', 'Verde': 'Верде',
    'Vorma': 'Ворма', 'Waikato': 'Уаикато', 'Waitaki': 'Уаитаки', 'Willamette': 'Уилламетт', 'Xar Moron': 'Шара-Мурэн', 'Xiliao': 'Силяохэ',
    'Yadkin': 'Ядкин',
    # озёра
    'Рудольф': 'Туркана', 'озеро Джорж': 'озеро Джордж', 'озеро Черное': 'озеро Чёрное', 'Псковско-Чудское озеро': 'Чудское озеро',
    'водохранилище Резервуар-Гуен': 'водохранилище Гуэн', 'водохранилище Резервуар-Пипмюакан': 'водохранилище Пипмуакан',
    'водохранилище Резервуар-ла-Гран-Ривьер 3': 'водохранилище Ла-Гранд-3', 'водохранилище Репреза-ди-Жупия': 'водохранилище Жупиа',
    'водохранилище Репреза-ди-Тукуруи': 'водохранилище Тукуруи', 'водохранилище Лагоа-ди-Итайпу': 'водохранилище Итайпу',
}


def main():
    p = os.path.join(ROOT, 'data', 'water.json')
    d = json.load(open(p, encoding='utf-8'))
    for f in d['features']:
        q = f['properties']
        if q['n'] in RU: q['n'] = RU[q['n']]
    # озёра: точные дубли убираем, части одного озера сводим в один объект
    out, lakes = [], {}
    for f in d['features']:
        q = f['properties']
        if q['k'] != 'l' or not q['n']:
            out.append(f); continue
        prev = lakes.get(q['n'])
        if prev is None:
            lakes[q['n']] = f; out.append(f); continue
        pq = prev['properties']
        if json.dumps(prev['geometry']) == json.dumps(f['geometry']):
            pq['r'] = min(pq['r'], q['r']); continue
        polys = lambda g: [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        big = pq if pq.get('a', 0) >= q.get('a', 0) else q
        prev['geometry'] = {'type': 'MultiPolygon', 'coordinates': polys(prev['geometry']) + polys(f['geometry'])}
        pq.update({'r': min(pq['r'], q['r']), 'a': pq.get('a', 0) + q.get('a', 0), 'x': big.get('x'), 'y': big.get('y')})
    d['features'] = out
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    import re
    left = sorted({f['properties']['n'] for f in out if f['properties']['n'] and re.search('[A-Za-z]', f['properties']['n'])})
    print('объектов:', len(out), 'латиницей осталось:', left)


if __name__ == '__main__':
    main()
