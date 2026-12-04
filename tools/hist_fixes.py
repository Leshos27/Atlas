#!/usr/bin/env python3
"""Исправления исторических карт поверх набора historical-basemaps.

Запуск из корня репозитория после tools/prep.py:  python3 tools/hist_fixes.py
Скрипт можно запускать повторно: уже внесённые правки он пропускает.

1. FORCE_STATE — государства, которые в исходном наборе записаны как «народы и культуры»
   (не закрашивались и не попадали в список государств: Киевская Русь в 900 и 1000 годах и др.).
2. RENAME — подписи, ошибочные только в отдельных срезах.
3. CARVE — государства, которых нет в срезе: их территория вырезается из соседнего полигона
   по приблизительному контуру (точность — как у исходных карт, BORDERPRECISION 1).
4. PATCHES (tools/hist_patches/*.json) — контуры, обведённые по картам атласов: вырезаются из всех
   полигонов среза и добавляются отдельным государством. Нужны numpy и opencv-python.
"""
import glob, hashlib, json, math, os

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

def _r(n, en=None, s=None):
    d = {'n': n}
    if en: d['en'] = en
    if s is not None: d['s'] = s
    return d


CULT, STATE = 0, 1
# объекты, которые не государства и не народы (озёра, мусор): убираются из среза
DROP = {(-100, 'Hövsgöl Nuur'), (700, 'Lake Vygozero'), (700, 'Lake Segozerskoye'), (-200, '?'), (1500, 'Denmark-Norway')}
RENAME = {
    (1000, 'Mali'): _r('Мандинго (ранний Мали)', 'Early Mali'),
    (1100, 'Mali'): _r('Мандинго (ранний Мали)', 'Early Mali'),
    (1200, 'Mali'): _r('Мандинго (ранний Мали)', 'Early Mali'),
    (1945, 'Mali'): _r('Французский Судан (Франция)', 'French Sudan'),
    (1960, 'Mali'): _r('Мали', 'Republic of Mali'),
    (1994, 'Mali'): _r('Мали', 'Republic of Mali'),
    (2000, 'Mali'): _r('Мали', 'Republic of Mali'),
    (2010, 'Mali'): _r('Мали', 'Republic of Mali'),
    (1715, 'Egypt'): _r('Египет (в составе Османской империи)', 'Egypt (modern)'),
    (1815, 'Egypt'): _r('Египет', 'Egypt (modern)'),
    (1880, 'Egypt'): _r('Египет (хедиват)', 'Egypt (modern)'),
    (1900, 'Egypt'): _r('Египет (хедиват)', 'Egypt (modern)'),
    (1914, 'Egypt'): _r('Египет (протекторат Великобритании)', 'Egypt (modern)'),
    (1920, 'Egypt'): _r('Египет (протекторат Великобритании)', 'Egypt (modern)'),
    (1930, 'Egypt'): _r('Египет', 'Egypt (modern)'),
    (1938, 'Egypt'): _r('Египет', 'Egypt (modern)'),
    (1945, 'Egypt'): _r('Египет', 'Egypt (modern)'),
    (1960, 'Egypt'): _r('Египет (ОАР)', 'Egypt (modern)'),
    (1994, 'Egypt'): _r('Египет', 'Egypt (modern)'),
    (2000, 'Egypt'): _r('Египет', 'Egypt (modern)'),
    (2010, 'Egypt'): _r('Египет', 'Egypt (modern)'),
    (1783, 'Persia'): _r('Персия (Зенды)', 'Qajar Iran'),
    (1800, 'Persia'): _r('Персия', 'Qajar Iran'),
    (1815, 'Persia'): _r('Персия', 'Qajar Iran'),
    (1880, 'Persia'): _r('Персия', 'Qajar Iran'),
    (1900, 'Persia'): _r('Персия', 'Qajar Iran'),
    (1914, 'Persia'): _r('Персия', 'Qajar Iran'),
    # --- ревизия, декабрь 2026: анахронизмы в подписях ---
    (1994, 'Finland'): _r('Финляндия'),
    (1994, 'Lithuania'): _r('Литва'),
    (1994, 'Burma'): _r('Мьянма'),
    (2000, 'Finland'): _r('Финляндия'),
    (2000, 'Lithuania'): _r('Литва'),
    (2000, 'Burma'): _r('Мьянма'),
    (2010, 'Finland'): _r('Финляндия'),
    (2010, 'Lithuania'): _r('Литва'),
    (2010, 'Burma'): _r('Мьянма'),
    (2000, 'Zaire'): _r('ДР Конго'),
    (2010, 'Zaire'): _r('ДР Конго'),
    (1945, 'Zaire'): _r('Бельгийское Конго'),
    (1960, 'Zaire'): _r('Республика Конго (Леопольдвиль)'),
    (1945, 'Congo'): _r('Среднее Конго (Франция)'),
    (1960, 'Congo'): _r('Республика Конго (Браззавиль)'),
    (1960, 'Vietnam'): _r('Северный Вьетнам (ДРВ)'),
    (1945, 'Pakistan'): _r('Британская Индия', 'British Raj'),
    (1945, 'Bangladesh'): _r('Британская Индия', 'British Raj'),
    (1945, 'India'): _r('Британская Индия', 'British Raj'),
    (1945, 'United Arab Emirates'): _r('Договорный Оман (Великобритания)'),
    (1960, 'United Arab Emirates'): _r('Договорный Оман (Великобритания)'),
    (1945, 'Burkina Faso'): _r('Верхняя Вольта (Франция)'),
    (1960, 'Burkina Faso'): _r('Верхняя Вольта'),
    (1945, 'Sri Lanka'): _r('Цейлон (Великобритания)'),
    (1960, 'Sri Lanka'): _r('Цейлон'),
    (1960, 'Malaysia'): _r('Малайская Федерация'),
    (1945, 'Namibia'): _r('Юго-Западная Африка (ЮАС)'),
    (1960, 'Namibia'): _r('Юго-Западная Африка (ЮАС)'),
    (1945, 'Rhodesia'): _r('Южная Родезия (Великобритания)'),
    (1945, 'Nyasaland'): _r('Ньясаленд (Великобритания)'),
    (1920, 'Iran'): _r('Персия'),
    (1930, 'Iran'): _r('Персия'),
    (1715, 'Haiti'): _r('Сан-Доминго (Франция)'),
    (1900, 'Kingdom of Hawaii'): _r('Территория Гавайи (США)'),
    (1900, 'Kingdom of Brazil'): _r('Бразилия (Соединённые Штаты Бразилии)'),
    (1930, 'Chinese Warlords'): _r('Китайская Республика (Гоминьдан)'),
    (1938, 'Chinese warlords'): _r('Китайская Республика (Гоминьдан)'),
    (1783, 'Africa'): _r('Государства йоруба'),
    (1800, 'Africa'): _r('Государства йоруба'),
    (1815, ''): _r('Объединённое королевство Нидерландов', 'United Kingdom of the Netherlands'),
    (1000, 'Denmark-Norway'): _r('Норманны в Гренландии', 'Norse Greenland', 0),
    (-2000, 'Dakapeng culture'): _r('Культура Дапэнкэн'),
    (1815, 'Haiti'): _r('Гаити'),
    (1880, 'Haiti'): _r('Гаити'),
    (1900, 'Haiti'): _r('Гаити'),
    (1914, 'Haiti'): _r('Гаити'),
    (1920, 'Haiti'): _r('Гаити'),
    (1930, 'Haiti'): _r('Гаити'),
    (1938, 'Haiti'): _r('Гаити'),
    (1945, 'Haiti'): _r('Гаити'),
    (1960, 'Haiti'): _r('Гаити'),
    (1994, 'Haiti'): _r('Гаити'),
    (2000, 'Haiti'): _r('Гаити'),
    (2010, 'Haiti'): _r('Гаити'),
    (1920, 'Malaysia'): _r('Британская Малайя'),
    (1930, 'Malaysia'): _r('Британская Малайя'),
    (1938, 'Malaysia'): _r('Британская Малайя'),
    (1945, 'Malaysia'): _r('Британская Малайя'),
    (1920, 'Tanzania, United Republic of'): _r('Танганьика (мандат Великобритании)'),
    (1930, 'Tanzania, United Republic of'): _r('Танганьика (мандат Великобритании)'),
    (1938, 'Tanzania, United Republic of'): _r('Танганьика (мандат Великобритании)'),
    (1945, 'Tanzania, United Republic of'): _r('Танганьика (мандат Великобритании)'),
    (1960, 'Tanzania, United Republic of'): _r('Танганьика (Великобритания)'),
    (1920, 'Zambia'): _r('Северная Родезия' + (' (Великобритания)' if 1920 < 1960 else '')),
    (1930, 'Zambia'): _r('Северная Родезия' + (' (Великобритания)' if 1930 < 1960 else '')),
    (1960, 'Zambia'): _r('Северная Родезия' + (' (Великобритания)' if 1960 < 1960 else '')),
    (1920, 'Zimbabwe'): _r('Южная Родезия' + (' (Великобритания)' if 1920 < 1960 else '')),
    (1930, 'Zimbabwe'): _r('Южная Родезия' + (' (Великобритания)' if 1930 < 1960 else '')),
    (1960, 'Zimbabwe'): _r('Южная Родезия' + (' (Великобритания)' if 1960 < 1960 else '')),
    (1914, 'Malawi'): _r('Ньясаленд (Великобритания)'),
    (1920, 'Malawi'): _r('Ньясаленд (Великобритания)'),
    (1930, 'Malawi'): _r('Ньясаленд (Великобритания)'),
    (1938, 'Malawi'): _r('Ньясаленд (Великобритания)'),
    (1960, 'Malawi'): _r('Ньясаленд (Великобритания)'),
    (1914, 'Botswana'): _r('Бечуаналенд (Великобритания)'),
    (1920, 'Botswana'): _r('Бечуаналенд (Великобритания)'),
    (1930, 'Botswana'): _r('Бечуаналенд (Великобритания)'),
    (1938, 'Botswana'): _r('Бечуаналенд (Великобритания)'),
    (1945, 'Botswana'): _r('Бечуаналенд (Великобритания)'),
    (1960, 'Botswana'): _r('Бечуаналенд (Великобритания)'),
    (1530, 'Republic of the Seven Zenden'): _r('Республика Семи Зенденов (Вале)'),
    (1600, 'Republic of the Seven Zenden'): _r('Республика Семи Зенденов (Вале)'),
    (1650, 'Republic of the Seven Zenden'): _r('Республика Семи Зенденов (Вале)'),
    (1700, 'Republic of the Seven Zenden'): _r('Республика Семи Зенденов (Вале)'),
    (1715, 'Republic of the Seven Zenden'): _r('Республика Семи Зенденов (Вале)'),
    (1783, 'Republic of the Seven Zenden'): _r('Республика Семи Зенденов (Вале)'),
    (1650, 'Hong Kong'): _r('Империя Цин', 'Manchu Empire'),
    (1700, 'Hong Kong'): _r('Империя Цин', 'Manchu Empire'),
    (1715, 'Hong Kong'): _r('Империя Цин', 'Manchu Empire'),
    (1783, 'Hong Kong'): _r('Империя Цин', 'Qing Empire'),
    (1800, 'Hong Kong'): _r('Империя Цин', 'Qing Empire'),
    (1815, 'Hong Kong'): _r('Империя Цин', 'Manchu Empire'),
    # в исходных данных Великобритания ошибочно подписана «Южная Георгия и Южные Сандвичевы острова»
    (1715, 'United Kingdom'): _r('Великобритания'),
    (1783, 'United Kingdom'): _r('Великобритания'),
    (1800, 'United Kingdom'): _r('Великобритания'),
    (1938, 'United Kingdom'): _r('Великобритания'),
    (1945, 'United Kingdom'): _r('Великобритания'),
    (1960, 'United Kingdom'): _r('Великобритания'),
    (1994, 'United Kingdom'): _r('Великобритания'),
    (2000, 'United Kingdom'): _r('Великобритания'),
    (2010, 'United Kingdom'): _r('Великобритания'),
    (1815, 'United Kingdom'): _r('Британский Гондурас (Великобритания)', 'British Honduras'),
    # В 1279 и 1300 годах полигон «Ryazan» покрывает почти все русские земли от Смоленска до Нижнего Новгорода.
    (1279, 'Ryazan'): _r('Русские княжества (под властью Золотой Орды)'),
    (1300, 'Ryazan'): _r('Русские княжества (под властью Золотой Орды)'),
    # в 1650–1715 гг. Речь Посполитая, Швеция и Австрия были одного цвета
    (1650, 'Polish–Lithuanian Commonwealth'): {'n': 'Речь Посполитая', 'c': 2},
    (1700, 'Polish–Lithuanian Commonwealth'): {'n': 'Речь Посполитая', 'c': 2},
    (1715, 'Polish–Lithuanian Commonwealth'): {'n': 'Речь Посполитая', 'c': 2},
    # Большая Ногайская Орда распалась в 1630-х; заволжские степи заняли калмыки (Калмыцкое ханство, 1630–1771)
    (1650, 'Nogai Horde'): _r('Калмыцкое ханство', 'Kalmyk Khanate'),
    (1700, 'Nogai Horde'): _r('Калмыцкое ханство', 'Kalmyk Khanate'),
    (1715, 'Nogai Horde'): _r('Калмыцкое ханство', 'Kalmyk Khanate'),
    (1880, 'Bokhara Khanate'): _r('Туркмены (Ахал-Теке, Мерв)', 'Turkmen tribes', 0),  # в наборе так подписан Закаспий; Бухара — tools/hist_patches/1880-bukhara.json
    # XX век: имена
    (1920, 'USSR'): {'n': 'РСФСР и советские республики'},  # СССР образован в декабре 1922 г.
    (1930, 'White Russia'): _r('СССР', 'USSR'),
    (1930, 'Far Eastern SSR'): _r('СССР', 'USSR'),  # ДВР вошла в РСФСР в 1922 г.
    (1930, 'Armenia'): _r('СССР', 'USSR'), (1930, 'Georgia'): _r('СССР', 'USSR'), (1930, 'Azerbaijan'): _r('СССР', 'USSR'),
    (1938, 'Armenia'): _r('СССР', 'USSR'),
    (1920, 'Finland'): {'n': 'Финляндия'},
    (1930, 'Finland'): {'n': 'Финляндия'},
    (1938, 'Finland'): {'n': 'Финляндия'},
    (1945, 'Finland'): {'n': 'Финляндия'},
    (1960, 'Finland'): {'n': 'Финляндия'},
    (1920, 'Lithuania'): {'n': 'Литва'},
    (1930, 'Lithuania'): {'n': 'Литва'},
    (1938, 'Lithuania'): {'n': 'Литва'},
    # в наборе — пятно от Тянь-Шаня до Маньчжурии: это монгольские и ойратские ханства и Яркендское ханство, а не Средняя Азия
    (1600, 'central Asian khanates'): {'n': 'Ханства Центральной Азии (монголы, ойраты, Яркенд)'},
    (1650, 'central Asian khanates'): {'n': 'Ханства Центральной Азии (монголы, ойраты, Яркенд)'},
    (1700, 'central Asian khanates'): {'n': 'Ханства Центральной Азии (монголы, ойраты, Яркенд)'},
    # Средние века (Авдеев, 2018)
    (900, 'Avars'): _r('Венгры (обретение родины)', 'Magyar tribes'),  # авары разгромлены франками в 790-х; в 895 г. в Паннонию пришли венгры
    (1000, 'Bulgar Khanate'): {'n': 'Первое Болгарское царство'},
    (1100, 'Bulgar Khanate'): _r('Византийская империя', 'Byzantine Empire'),  # Болгария покорена Василием II в 1018 г.
    (1200, 'Bulgar Khanate'): _r('Второе Болгарское царство', 'Second Bulgarian Empire'),  # восстание Асеней 1185 г.
    (1100, 'Duchy of Benevento'): _r('Норманнские владения (Апулия и Сицилия)', 'Norman Italy'),
    (1200, 'Duchy of Benevento'): _r('Сицилийское королевство', 'Kingdom of Sicily'),  # с 1130 г.
    (1200, 'Fatimid Caliphate'): _r('Государство Айюбидов', 'Ayyubid Sultanate'),  # Фатимиды упразднены Салах ад-Дином в 1171 г.
    (1200, 'Buwayhid Emirates'): _r('Хорезмшахи и иранские атабеки', 'Khwarazmian Empire'),
    (900, 'Bulgar Khanate'): {'n': 'Первое Болгарское царство'},  # Буиды пали в 1055 г.
    (1000, 'Buwayhid Emirates'): {'n': 'Государство Буидов (Аббасидский халифат)'},
    (400, 'Persia'): {'n': 'Сасанидская империя'},
    (600, 'Ostrogoths'): _r('Аварский каганат', 'Avars'),  # остготы уничтожены Византией в 553 г.; в Паннонии — авары и славяне
    (1938, 'Israel'): _r('Подмандатная Палестина (Великобритания)', 'Mandatory Palestine (GB)'),  # Израиль — с 1948 г.
    (1945, 'Israel'): _r('Подмандатная Палестина (Великобритания)', 'Mandatory Palestine (GB)'),
    (1920, 'Mesopotamia (GB)'): {'n': 'Ирак и Трансиордания (мандаты Великобритании)'},
    (1930, 'Mesopotamia (GB)'): {'n': 'Ирак и Трансиордания (мандаты Великобритании)'},
    (1938, 'Mesopotamia (GB)'): {'n': 'Ирак и Трансиордания'},  # Ирак независим с 1932 г.
    (1930, 'Danzig'): {'n': 'Вольный город Данциг'},
    (1920, 'East Prussia'): {'n': 'Восточная Пруссия (Германия)'},
    (1930, 'East Prussia'): {'n': 'Восточная Пруссия (Германия)'},
    (1783, 'Poland'): {'n': 'Польша', 'c': 2},  # сливалась по цвету с Пруссией
    (1500, 'Poland-Lithuania'): {'n': 'Польша и Литва', 'c': 6},  # иначе сливается по цвету с Москвой
    (1400, 'Poland-Lithuania'): dict(_r('Польша', 'Poland'), c=6, x=19.6, y=51.4),  # Литва — отдельно, tools/hist_patches/1400-lithuania.json

    # −4000: в наборе стоят государства III тыс. до н. э. На их месте — культуры, которые были тогда.
    (-4000, 'Indus valley civilization'): _r('Ранние земледельцы долины Инда (Мехргарх)', 'Mehrgarh culture', CULT),
    (-4000, 'Ur'): _r('Урук и первые города Шумера', 'Uruk', STATE),
    (-4000, 'Minoan'): _r('Ранние земледельцы Крита', 'Early Crete', CULT),
    (-4000, 'city-states'): _r('Убайдская культура (ранние поселения Месопотамии)', 'Ubaid culture', CULT),
    (-4000, 'Egypt'): _r('Додинастический Египет (культура Нагада)', 'Naqada culture', CULT),
    (-4000, 'Norte Chico'): _r('Ранние поселения побережья Перу', 'Early Peruvian coast', CULT),
    (-4000, 'Elam'): _r('Ранние Сузы (доэламская культура)', 'Early Susa', CULT),
    (-4000, 'Kerma'): _r('Нубийская культура группы А', 'Nubian A-Group', CULT),
    (-4000, 'Hurrian Kingdoms'): _r('Ранние земледельцы Северной Месопотамии', 'Early Northern Mesopotamia', CULT),
    # −3000
    (-3000, 'Ur'): _r('Шумерские города-государства (Урук, Ур)', 'Sumerian city-states', STATE),
    (-3000, 'Indus valley civilization'): _r('Раннехараппская культура', 'Early Harappan culture', CULT),
    (-3000, 'Kerma'): _r('Нубийская культура группы А', 'Nubian A-Group', CULT),
    (-3000, 'Hurrian Kingdoms'): _r('Ранние земледельцы Северной Месопотамии', 'Early Northern Mesopotamia', CULT),
    # −2000: Хеттское царство возникло около 1650 г. до н. э.
    (-2000, 'Hittites'): _r('Города-государства Анатолии (Канеш, Хаттуса)', 'Anatolian city-states', STATE),
    # −1500, −1000, −700: в наборе у трёх срезов один и тот же набор государств
    (-1500, 'Zhoa'): _r('Шан (Инь)', 'Shang', STATE),
    (-1500, 'Kingdom of David and Solomon'): _r('Ханаанские города-государства', 'Canaanite city-states', STATE),
    (-1500, 'Urartu'): _r('Хурритские племена', 'Hurrians', CULT),
    (-1500, 'Phrygians'): _r('Арцава', 'Arzawa', STATE),
    (-1500, 'Saba'): _r('Племена Южной Аравии', 'South Arabian tribes', CULT),
    (-1500, 'Wu'): _r('Культуры долины Янцзы', 'Yangtze cultures', CULT),
    (-1500, 'state societies and Aramaean kingdoms'): _r('Митанни', 'Mitanni', STATE),
    (-1500, 'Greek city-states'): _r('Микенская Греция', 'Mycenaean Greece', STATE),
    (-1500, 'Thrace'): _r('Фракийские племена', 'Thracians', CULT),
    (-1000, 'Thrace'): _r('Фракийские племена', 'Thracians', CULT),
    (-700, 'Thrace'): _r('Фракийские племена', 'Thracians', CULT),
    (-1000, 'Hittites'): _r('Неохеттские царства', 'Neo-Hittite states', STATE),
    (-1000, 'Urartu'): _r('Племена Наири (предки урартов)', 'Nairi', CULT),
    (-700, 'Hittites'): _r('Неохеттские царства (под властью Ассирии)', 'Neo-Hittite states', STATE),
    # Полигон «царства Давида и Соломона» в −700 покрывает весь Левант: к 700 г. до н. э. это ассирийские провинции
    # и вассалы (Иудея, Финикия); сама Ассирия в наборе — только Северная Месопотамия.
    (-700, 'Kingdom of David and Solomon'): _r('Ассирия (провинции и вассалы: Иудея, Финикия)', 'Assyria', STATE),
    (-700, 'Egypt'): _r('Египет (Кушитская династия)'),
    (-700, 'Babylonia'): _r('Вавилония (под властью Ассирии)'),
    (-700, 'state societies and Aramaean kingdoms'): _r('Арабские и мидийские племена', 'Arab and Median tribes', CULT),
    # −400: держава хунну возникла около 209 г. до н. э.
    (-400, 'Xiongnu'): _r('Кочевые племена Монголии (предки хунну)', 'Proto-Xiongnu nomads', CULT),
    (-200, 'Scythians'): _r('Сарматы и саки (кочевые племена)', 'Sarmatians and Saka', CULT),
    (-100, 'Scythians'): _r('Сарматы и саки (кочевые племена)', 'Sarmatians and Saka', CULT),
    # −100: Кушанское царство — с I в. н. э.; империя Маурьев распалась в 185 г. до н. э.
    (-100, 'Kushan Empire'): _r('Юэчжи (Тохаристан)', 'Yuezhi', STATE),
    (-100, 'Mauryan Empire'): _r('Империя Шунга', 'Shunga Empire', STATE),
    # 300 и 400: Парфию в 224 г. сменили Сасаниды; Сатаваханы и Сурены к этому времени исчезли
    (300, 'Parthian Empire'): _r('Сасанидская империя', 'Sasanian Empire', STATE),
    (300, 'Satavahanihara'): _r('Вакатаки и другие царства Декана', 'Vakataka', STATE),
    (300, 'Suren Kingdom'): _r('Кушаншахи (вассалы Сасанидов)', 'Kushano-Sasanians', STATE),
    (400, 'Satavahanihara'): _r('Вакатаки', 'Vakataka', STATE),
    (400, 'Suren Kingdom'): _r('Кидариты', 'Kidarites', STATE),
    # 500: империя Цзинь пала в 420 г., Западная Римская — в 476 г. (полигон — в Британии)
    (500, 'Jin Empire'): _r('Южная Ци (Южные династии)', 'Southern Qi', STATE),
    (500, 'Western Roman Empire'): _r('Романо-британские королевства', 'Sub-Roman Britain', STATE),
    # 700: Суй сменила Тан (618), Сасанидов завоевали арабы (651), Когурё пало (668)
    (700, 'Sui Empire'): _r('Империя Тан', 'Tang Empire', STATE),
    (700, 'Sasanian Empire'): _r('Омейядский халифат', 'Umayyad Caliphate', STATE),
    (700, 'Hejaz'): _r('Омейядский халифат', 'Umayyad Caliphate', STATE),
    (700, 'Sasanian dependencies'): _r('Бывшие владения Сасанидов', 'Former Sasanian dependencies', CULT),
    (700, 'Western Gokturk Khaganate'): _r('Тюргешский каганат', 'Türgesh Khaganate', STATE),
    (700, 'Koguryo'): _r('Бохай', 'Balhae', STATE),
}

# Название объединённого государства, если его части назывались по-разному
RENAME_MAIN = {(-700, 'Assyria'): 'Ассирия', (700, 'Umayyad Caliphate'): 'Омейядский халифат'}

CARVE = [
    # Остальные русские земли, которые в наборе тоже отданы Синей Орде: Тверь, Рязань, Смоленск и др.
    {'key': 'rus-1400', 'year': 1400, 'from': 'Blue Horde', 'en': 'Other Rus Principalities', 'n': 'Тверское, Рязанское и другие русские княжества', 'label': (35.4, 57.1),
     'pts': [(30.0, 54.5), (36.0, 53.3), (42.0, 53.3), (44.5, 55.0), (47.0, 57.0), (47.0, 62.5), (30.0, 62.5)]},
    # −100: Селевкиды к этому времени потеряли всё к востоку от Евфрата — эти земли у Парфии.
    {'key': 'parthia-100', 'year': -100, 'from': 'Seleucid Kingdom', 'en': 'Parthia', 'n': 'Парфия', 'src_label': (37.3, 35.2),
     'pts': [(39.8, 25.0), (61.0, 25.0), (61.0, 40.0), (39.8, 40.0)]},
    # 1715: Ингрия, Эстляндия и Лифляндия заняты Россией в 1702–1710 гг. (Петербург основан в 1703 г.),
    # Выборг и Кексгольм — в 1710 г.; закреплены Ништадтским миром 1721 г. Финляндия (оккупация 1713–1721) остаётся у Швеции.
    # Граница — по карте «Российская империя при Петре I» (атлас «История России XVIII–XIX вв.», 1998, с. 2).
    # 1800: Западная Галиция (Люблин, Радом, Краков, Седльце) по третьему разделу 1795 г. отошла Австрии, а не Пруссии
    {'key': 'wgalicia-1800', 'year': 1800, 'from': 'Prussia', 'into': 'Austrian Empire',
     'pts': [(19.3, 50.2), (19.3, 50.8), (21.2, 51.85), (21.6, 52.3), (23.2, 52.35), (24.2, 51.6), (24.2, 50.2)]},
    # 1815: прикаспийские ханства (Бакинское, Кубинское, Дербентское, Талышское) за восточной рамкой карты Кавказа — у России по Гюлистанскому миру 1813 г.
    {'key': 'caspian-1815', 'year': 1815, 'from': 'Persia', 'into': 'Russian Empire',
     'pts': [(46.8, 44.0), (47.8, 44.0), (48.7, 42.4), (50.6, 40.5), (49.2, 38.35), (48.6, 38.35), (48.3, 39.6), (47.2, 41.9)]},
    # 1880: Закаспий (Ахал-Теке — 1881, Мерв — 1884) ещё не российский; в наборе эти туркменские земли подписаны «Bokhara Khanate»
    {'key': 'transcaspia-1880', 'year': 1880, 'from': 'Russian Empire', 'into': 'Bokhara Khanate',
     'pts': [(54.4, 37.3), (54.4, 41.3), (61.8, 41.3), (62.8, 38.6), (62.8, 35.2), (60.0, 35.5)]},
    # Армения в наборе на 1920–1938 гг. — в границах Севрского договора 1920 г. (с Эрзерумом, Ваном, Трапезундом), которые так и не вступили в силу.
    # 1920: у Армении остаются Карс и Ардаган (до осени 1920 г.); 1930, 1938: восточная Анатолия и Карс — у Турции (Карсский договор 1921 г.)
    {'key': 'sevres-1920', 'year': 1920, 'from': 'Armenia', 'into': 'Ottoman Sultanate',
     'pts': [(37.0, 36.0), (37.0, 41.3), (41.6, 41.5), (42.5, 40.9), (42.8, 40.2), (43.6, 39.8), (44.8, 39.4), (44.8, 36.0)]},
    {'key': 'kars-1930', 'year': 1930, 'from': 'Armenia', 'into': 'Republic of Turkey',
     'pts': [(37.0, 36.0), (37.0, 41.2), (42.7, 41.6), (43.45, 41.15), (43.75, 40.7), (44.8, 39.7), (44.8, 36.0)]},
    {'key': 'kars-1938', 'year': 1938, 'from': 'Armenia', 'into': 'Turkey',
     'pts': [(37.0, 36.0), (37.0, 41.2), (42.7, 41.6), (43.45, 41.15), (43.75, 40.7), (44.8, 39.7), (44.8, 36.0)]},
    # 1930: Карельский перешеек с Выборгом и Приладожье — у Финляндии до 1940 г.
    {'key': 'karelia-1930', 'year': 1930, 'from': 'White Russia', 'into': 'Finland',
     'pts': [(27.5, 60.0), (29.5, 60.04), (29.95, 60.12), (30.95, 60.45), (32.9, 61.2), (31.5, 63.0), (27.5, 63.0)]},
    # 1600: по Тявзинскому миру 1595 г. Ивангород, Ям, Копорье и Корела возвращены России (Колпаков, 2018, с. 12–13)
    {'key': 'tyavzino-1600', 'year': 1600, 'from': 'Sweden', 'into': 'Tsardom of Muscovy',
     'pts': [(27.85, 58.9), (27.85, 59.5), (29.0, 59.95), (29.6, 60.25), (29.8, 61.3), (31.0, 62.2), (33.0, 61.5), (33.0, 59.3), (30.0, 58.8)]},
    # 1650: Смоленская и Чернигово-Северская земли — у Речи Посполитой по Деулинскому перемирию 1618 г. (до 1654/1667 г.)
    {'key': 'deulino-1650', 'year': 1650, 'from': 'Tsardom of Muscovy', 'into': 'Polish–Lithuanian Commonwealth',
     'pts': [(30.8, 55.9), (32.3, 56.0), (33.6, 55.3), (34.0, 54.6), (34.0, 53.5), (33.7, 53.0), (33.8, 52.4), (33.4, 51.9), (32.5, 51.2), (31.0, 51.2)]},
    # В наборе «Среднеазиатские ханства» на 1600–1700 гг. — сплошное пятно до Тихого океана. Тайга и тундра Сибири государством не были:
    # там жили эвенки, якуты, буряты, ханты и другие народы, которых в XVII в. постепенно приводили под власть России.
    {'key': 'siberia-1600', 'year': 1600, 'from': 'central Asian khanates', 'n': 'Народы Сибири', 'en': 'Peoples of Siberia', 's': 0,
     'pts': [(60.0, 53.0), (180.0, 53.0), (180.0, 80.0), (60.0, 80.0)]},
    {'key': 'siberia-1650', 'year': 1650, 'from': 'central Asian khanates', 'n': 'Народы Сибири (буряты, эвенки)', 'en': 'Peoples of Siberia', 's': 0,
     'pts': [(85.0, 52.5), (100.0, 50.5), (140.0, 50.5), (140.0, 62.0), (85.0, 62.0)]},
    # 1700: Прибайкалье и Забайкалье (Иркутск — 1661, Нерчинск — 1654, Нерчинский договор 1689 г.) — у России
    {'key': 'baikal-1700', 'year': 1700, 'from': 'central Asian khanates', 'into': 'Tsardom of Muscovy',
     'pts': [(88.0, 53.0), (100.0, 51.3), (108.0, 50.2), (117.0, 49.6), (121.0, 52.5), (122.0, 61.0), (88.0, 61.0)]},
    # 1815: Приамурье и Приморье — у Цинской империи до Айгунского (1858) и Пекинского (1860) договоров;
    # граница по Нерчинскому договору 1689 г. — Аргунь, Горбица, Становой хребет (Колпаков, 2018, «Важнейшие русские экспедиции в XIX веке»)
    {'key': 'amur-1815', 'year': 1815, 'from': 'Russian Empire', 'into': 'Manchu Empire',
     'pts': [(119.8, 52.0), (121.2, 53.3), (124.0, 53.6), (127.5, 54.4), (131.0, 55.3), (135.0, 55.9), (137.5, 55.1), (139.5, 54.2), (141.6, 53.2),
             (141.6, 51.0), (139.0, 47.0), (135.0, 43.0), (131.0, 42.2), (127.0, 46.0), (121.0, 50.0)]},
# Средние века: сверка с атласом И. А. Авдеева «История средних веков V–XIII вв.» (2018)
    # 1100 — после Первого крестового похода (1096–1099); Толедо — Кастилии с 1085 г.
    {'key': 'jerusalem-1100', 'year': 1100, 'from': 'Fatimid Caliphate', 'n': 'Иерусалимское королевство', 'en': 'Kingdom of Jerusalem', 'pts': [(34.75, 31.75), (35.0, 31.35), (35.55, 31.3), (35.65, 32.6), (35.6, 33.1), (35.25, 33.1), (35.0, 32.3)]},
    {'key': 'damascus-1100', 'year': 1100, 'from': 'Fatimid Caliphate', 'into': 'Seljuk Empire', 'pts': [(35.7, 32.6), (37.5, 32.0), (38.8, 33.5), (38.0, 35.5), (36.4, 35.5), (36.2, 34.6), (35.9, 33.3)]},
    {'key': 'zirids-1100', 'year': 1100, 'from': 'Fatimid Caliphate', 'n': 'Зириды и Хаммадиды', 'en': 'Zirid dynasty', 'pts': [(0.0, 28.0), (19.0, 28.0), (19.0, 38.0), (0.0, 38.0)]},
    {'key': 'antioch-1100', 'year': 1100, 'from': 'Byzantine Empire', 'n': 'Антиохийское княжество', 'en': 'Principality of Antioch', 'pts': [(35.75, 35.55), (36.6, 35.6), (36.9, 36.4), (36.6, 36.9), (35.9, 36.7)]},
    {'key': 'edessa-1100', 'year': 1100, 'from': 'Seljuk Empire', 'n': 'Графство Эдесса', 'en': 'County of Edessa', 'pts': [(37.6, 36.6), (39.6, 36.6), (40.0, 37.6), (38.5, 38.0), (37.4, 37.3)]},
    {'key': 'rum-1100', 'year': 1100, 'from': 'Byzantine Empire', 'n': 'Румский (Конийский) султанат', 'en': 'Sultanate of Rum', 'label': (33.5, 38.8), 'src_label': (25.5, 41.3), 'pts': [(30.8, 37.3), (31.0, 38.8), (32.0, 39.6), (34.0, 40.5), (37.0, 40.6), (40.5, 40.6), (41.0, 39.5), (40.0, 38.3), (37.5, 37.6), (36.0, 37.0), (33.0, 36.6), (31.5, 36.8)]},
    {'key': 'toledo-1100', 'year': 1100, 'from': 'Almoravid dynasty', 'into': 'Castilla', 'pts': [(-5.8, 41.3), (-2.0, 41.3), (-1.8, 40.0), (-3.2, 39.3), (-5.8, 39.6)]},
    {'key': 'zaragoza-1100', 'year': 1100, 'from': 'Almoravid dynasty', 'n': 'Сарагосская тайфа', 'en': 'Taifa of Zaragoza', 'pts': [(-2.1, 40.8), (0.6, 40.8), (0.8, 42.0), (-1.8, 42.2)]},
    # 1200 — после III крестового похода; Сарагоса — Арагона с 1118 г., Толедо — Кастилии; Ифрикия — Альмохадов
    {'key': 'acre-1200', 'year': 1200, 'from': 'Fatimid Caliphate', 'n': 'Иерусалимское королевство (Акра)', 'en': 'Kingdom of Jerusalem', 'pts': [(34.7, 31.95), (35.0, 31.95), (35.35, 33.3), (35.15, 33.35)]},
    {'key': 'tripoli-1200', 'year': 1200, 'from': 'Fatimid Caliphate', 'n': 'Графство Триполи', 'en': 'County of Tripoli', 'pts': [(35.6, 34.2), (36.1, 34.2), (36.2, 34.75), (35.8, 34.8)]},
    {'key': 'ifriqiya-1200', 'year': 1200, 'from': 'Fatimid Caliphate', 'into': 'Almohad Caliphate', 'pts': [(0.0, 28.0), (19.0, 28.0), (19.0, 38.0), (0.0, 38.0)]},
    {'key': 'antioch-1200', 'year': 1200, 'from': 'Byzantine Empire', 'n': 'Антиохийское княжество', 'en': 'Principality of Antioch', 'pts': [(35.75, 35.55), (36.6, 35.6), (36.9, 36.4), (36.6, 36.9), (35.9, 36.7)]},
    {'key': 'rum-1200', 'year': 1200, 'from': 'Byzantine Empire', 'n': 'Румский (Конийский) султанат', 'en': 'Sultanate of Rum', 'label': (33.5, 38.8), 'src_label': (25.5, 41.3), 'pts': [(30.0, 36.6), (29.8, 38.6), (30.6, 39.9), (32.3, 40.7), (34.5, 41.4), (36.5, 41.0), (40.5, 40.6), (41.0, 39.5), (40.0, 38.0), (37.0, 37.3), (36.0, 36.75), (33.5, 36.2), (31.5, 36.6)]},
    {'key': 'epirus-1200', 'year': 1200, 'from': 'Bulgar Khanate', 'into': 'Byzantine Empire', 'pts': [(16.0, 39.5), (24.0, 39.5), (24.0, 41.3), (16.0, 41.3)]},
    {'key': 'abbasid-1200', 'year': 1200, 'from': 'Buwayhid Emirates', 'n': 'Аббасидский халифат', 'en': 'Abbasid Caliphate', 'pts': [(40.5, 29.0), (48.5, 29.0), (48.5, 30.5), (46.5, 33.5), (45.5, 35.5), (42.0, 35.7), (40.5, 34.3)]},
    {'key': 'jazira-1200', 'year': 1200, 'from': 'Buwayhid Emirates', 'into': 'Fatimid Caliphate', 'pts': [(37.0, 35.5), (42.0, 35.6), (43.5, 37.0), (42.5, 38.5), (38.0, 38.2), (37.0, 37.0)]},
    {'key': 'zaragoza-1200', 'year': 1200, 'from': 'Almohad Caliphate', 'into': 'Aragón', 'pts': [(-2.1, 40.3), (0.4, 40.3), (0.9, 41.3), (0.6, 42.5), (-1.9, 42.5)]},
    {'key': 'toledo-1200', 'year': 1200, 'from': 'Almohad Caliphate', 'into': 'Castilla', 'pts': [(-5.8, 41.3), (-2.1, 41.3), (-1.4, 39.7), (-2.8, 38.9), (-4.8, 39.1), (-5.8, 39.6)]},
    # Чехия (Богемия и Моравия) — в Священной Римской империи, а не в Польше
    {'key': 'bohemia-1100', 'year': 1100, 'from': 'Poland', 'into': 'Holy Roman Empire', 'pts': [(12.1, 50.3), (12.9, 50.9), (14.3, 51.05), (15.0, 51.0), (16.3, 50.6), (16.9, 50.4), (17.8, 50.1), (18.85, 49.5), (17.6, 48.8), (16.9, 48.6), (15.0, 48.6), (13.8, 48.6), (12.6, 49.3)]},
    {'key': 'bohemia-1200', 'year': 1200, 'from': 'Poland', 'into': 'Holy Roman Empire', 'pts': [(12.1, 50.3), (12.9, 50.9), (14.3, 51.05), (15.0, 51.0), (16.3, 50.6), (16.9, 50.4), (17.8, 50.1), (18.85, 49.5), (17.6, 48.8), (16.9, 48.6), (15.0, 48.6), (13.8, 48.6), (12.6, 49.3)]},
    # 700: арабское завоевание Испании началось лишь в 711 г. — Пиренеи ещё у вестготов
    {'key': 'iberia-700', 'year': 700, 'from': 'Umayyad Caliphate', 'into': 'Visigothic Kingdom', 'pts': [(-9.8, 36.0), (-5.6, 35.95), (-2.0, 36.6), (0.5, 38.5), (3.4, 41.8), (3.4, 43.6), (-1.8, 43.6), (-9.8, 43.9)]},
    # Эльзас-Лотарингия: германская в 1871–1918 гг., французская после Версальского мира
    {'key': 'alsace-1880', 'year': 1880, 'from': 'France', 'into': 'Germany', 'pts': [(5.9, 49.45), (6.4, 49.48), (6.75, 49.17), (7.35, 49.15), (8.2, 48.98), (7.8, 48.5), (7.55, 47.95), (7.55, 47.55), (7.1, 47.5), (6.85, 47.8), (7.05, 48.3), (7.1, 48.5), (6.8, 48.62), (6.4, 48.8), (6.05, 48.98), (5.95, 49.25)]},
    {'key': 'alsace-1900', 'year': 1900, 'from': 'France', 'into': 'Germany', 'pts': [(5.9, 49.45), (6.4, 49.48), (6.75, 49.17), (7.35, 49.15), (8.2, 48.98), (7.8, 48.5), (7.55, 47.95), (7.55, 47.55), (7.1, 47.5), (6.85, 47.8), (7.05, 48.3), (7.1, 48.5), (6.8, 48.62), (6.4, 48.8), (6.05, 48.98), (5.95, 49.25)]},
    {'key': 'alsace-1914', 'year': 1914, 'from': 'France', 'into': 'German Empire', 'pts': [(5.9, 49.45), (6.4, 49.48), (6.75, 49.17), (7.35, 49.15), (8.2, 48.98), (7.8, 48.5), (7.55, 47.95), (7.55, 47.55), (7.1, 47.5), (6.85, 47.8), (7.05, 48.3), (7.1, 48.5), (6.8, 48.62), (6.4, 48.8), (6.05, 48.98), (5.95, 49.25)]},
    {'key': 'alsace-1920', 'year': 1920, 'from': 'Germany', 'into': 'France', 'pts': [(5.9, 49.45), (6.4, 49.48), (6.75, 49.17), (7.35, 49.15), (8.2, 48.98), (7.8, 48.5), (7.55, 47.95), (7.55, 47.55), (7.1, 47.5), (6.85, 47.8), (7.05, 48.3), (7.1, 48.5), (6.8, 48.62), (6.4, 48.8), (6.05, 48.98), (5.95, 49.25)]},
    {'key': 'alsace-1930', 'year': 1930, 'from': 'Germany', 'into': 'France', 'pts': [(5.9, 49.45), (6.4, 49.48), (6.75, 49.17), (7.35, 49.15), (8.2, 48.98), (7.8, 48.5), (7.55, 47.95), (7.55, 47.55), (7.1, 47.5), (6.85, 47.8), (7.05, 48.3), (7.1, 48.5), (6.8, 48.62), (6.4, 48.8), (6.05, 48.98), (5.95, 49.25)]},
    {'key': 'alsace-1938', 'year': 1938, 'from': 'Germany', 'into': 'France', 'pts': [(5.9, 49.45), (6.4, 49.48), (6.75, 49.17), (7.35, 49.15), (8.2, 48.98), (7.8, 48.5), (7.55, 47.95), (7.55, 47.55), (7.1, 47.5), (6.85, 47.8), (7.05, 48.3), (7.1, 48.5), (6.8, 48.62), (6.4, 48.8), (6.05, 48.98), (5.95, 49.25)]},
    {'key': 'alsace-1945', 'year': 1945, 'from': 'Germany (France)', 'into': 'France', 'pts': [(5.9, 49.45), (6.4, 49.48), (6.75, 49.17), (7.35, 49.15), (8.2, 48.98), (7.8, 48.5), (7.55, 47.95), (7.55, 47.55), (7.1, 47.5), (6.85, 47.8), (7.05, 48.3), (7.1, 48.5), (6.8, 48.62), (6.4, 48.8), (6.05, 48.98), (5.95, 49.25)]},
    {'key': 'thrace-1880', 'year': 1880, 'from': 'Bulgaria', 'into': 'Ottoman Empire', 'pts': [(26.0, 40.0), (26.05, 40.75), (26.6, 41.35), (26.35, 41.75), (26.6, 41.95), (27.4, 42.05), (28.0, 41.65), (29.5, 41.3), (29.5, 40.0)]},
    # 1914: Восточная Фракия с Адрианополем — у Османской империи (Константинопольский мир 1913 г.)
    {'key': 'thrace-1914', 'year': 1914, 'from': 'Bulgaria', 'into': 'Ottoman Empire', 'pts': [(26.0, 40.0), (26.05, 40.75), (26.6, 41.35), (26.35, 41.75), (26.6, 41.95), (27.4, 42.05), (28.0, 41.65), (29.5, 41.3), (29.5, 40.0)]},
    {'key': 'baltic-1715', 'year': 1715, 'from': 'Sweden', 'into': 'Tsardom of Muscovy',
     'pts': [(20.5, 56.3), (33.0, 56.3), (33.0, 59.9), (29.3, 59.9), (20.5, 59.65)]},
    {'key': 'karelia-1715', 'year': 1715, 'from': 'Sweden', 'into': 'Tsardom of Muscovy',
     'pts': [(27.6, 60.45), (28.9, 61.4), (31.4, 62.6), (33.0, 62.6), (33.0, 59.9), (29.3, 59.9)]},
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


# ---------- заплатки по картам атласов (растровые операции, шаг 0,02°) ----------
PATCH_DIR = os.path.join(ROOT, 'tools', 'hist_patches')
CELL = 0.02


def _rings_of(g):
    return [pl for pl in polys(g)]


def _raster(parts, x0, y0, w, h):
    import cv2, numpy as np
    m = np.zeros((h, w), np.uint8)
    for pl in parts:
        outer = np.array([[(x - x0) / CELL, (y0 - y) / CELL] for x, y in pl[0]], np.int32)
        cv2.fillPoly(m, [outer], 1)
        for hole in pl[1:]:
            cv2.fillPoly(m, [np.array([[(x - x0) / CELL, (y0 - y) / CELL] for x, y in hole], np.int32)], 0)
    return m


def _vector(m, x0, y0):
    import cv2
    cs, hier = cv2.findContours(m.astype('uint8'), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    parts = []
    if hier is None: return parts
    to = lambda c: [[round(x0 + (p[0][0] + .5) * CELL, 3), round(y0 - (p[0][1] + .5) * CELL, 3)] for p in c]
    for i, c in enumerate(cs):
        if hier[0][i][3] != -1 or cv2.contourArea(c) < 3: continue
        c = cv2.approxPolyDP(c, 0.6, True)
        if len(c) < 3: continue
        ring = to(c); ring.append(ring[0]); part = [ring]
        j = hier[0][i][2]
        while j != -1:
            hc = cv2.approxPolyDP(cs[j], 0.6, True)
            if len(hc) >= 3 and cv2.contourArea(cs[j]) >= 3:
                hr = to(hc); hr.append(hr[0]); part.append(hr)
            j = hier[0][j][0]
        parts.append(part)
    return parts


_MODERN = None


def _modern_land(x0, y1, w, h):
    global _MODERN
    if _MODERN is None:
        _MODERN = [polys(f['geometry']) for f in json.load(open(os.path.join(ROOT, 'data', 'countries.json'), encoding='utf-8'))['features']]
    x1, y0 = x0 + w * CELL, y1 - h * CELL
    near = [p for p in _MODERN if (lambda b: b[0] < x1 and b[2] > x0 and b[1] < y1 and b[3] > y0)(_bbox(p))]
    return sum(_raster(p, x0, y1, w, h) for p in near) > 0 if near else False


def _bbox(parts):
    xs = [x for pl in parts for x, y in pl[0]]; ys = [y for pl in parts for x, y in pl[0]]
    return min(xs), min(ys), max(xs), max(ys)


def apply_patches(y, d):
    """→ True, если срез изменён."""
    import numpy as np
    changed = False
    for fn in sorted(glob.glob(os.path.join(PATCH_DIR, '*.json'))):
        P = json.load(open(fn, encoding='utf-8'))
        key = 'patch:' + os.path.basename(fn)[:-5]
        if P['year'] != y or any(f['properties'].get('fix') == key for f in d['features']): continue
        old = []
        if P.get('replace'):  # прежний полигон этого государства в срезе заменяется целиком (его земля остаётся сушей)
            old = [f for f in d['features'] if f['properties']['en'] == P['en']]
            d['features'] = [f for f in d['features'] if f['properties']['en'] != P['en']]
        if P.get('drop'):  # государства, которые этот контур поглощает целиком (их остаток убирается)
            old += [f for f in d['features'] if f['properties']['en'] in P['drop']]
            d['features'] = [f for f in d['features'] if f['properties']['en'] not in P['drop']]
        pp = polys(P['geometry']); px0, py0, px1, py1 = _bbox(pp)
        hit = [f for f in d['features'] if (lambda b: b[0] < px1 and b[2] > px0 and b[1] < py1 and b[3] > py0)(_bbox(polys(f['geometry'])))]
        allb = [_bbox(polys(f['geometry'])) for f in hit + old] + [(px0, py0, px1, py1)]
        x0 = min(b[0] for b in allb) - CELL * 2; y1 = max(b[3] for b in allb) + CELL * 2
        w = int((max(b[2] for b in allb) - x0) / CELL) + 3; h = int((y1 - min(b[1] for b in allb)) / CELL) + 3
        pm = _raster(pp, x0, y1, w, h)
        land = sum(_raster(polys(f['geometry']), x0, y1, w, h) for f in hit + old) > 0
        land |= _modern_land(x0, y1, w, h)  # и пустая в срезе суша — по современной карте стран (море не заливается)
        new = (pm > 0) & land  # заплатка — только по суше, уже занятой в срезе
        for f in hit:
            fm = _raster(polys(f['geometry']), x0, y1, w, h)
            if not (fm & new).any(): continue
            rest = fm & ~new
            parts = _vector(rest, x0, y1)
            if parts:
                f['geometry'] = geom(parts); f['properties']['a'] = round(sum(part_area(p) for p in parts))
            else:
                f['_drop'] = True
        d['features'] = [f for f in d['features'] if not f.pop('_drop', False)]
        if P.get('merge'):  # заплатка присоединяется к уже существующему государству с этим en
            dst = next((f for f in d['features'] if f['properties']['en'] == P['en']), None)
            if dst is not None:
                dp = polys(dst['geometry']); bx = _bbox(dp)
                X0 = min(x0, bx[0] - CELL * 2); Y1 = max(y1, bx[3] + CELL * 2)
                W = int((max(x0 + w * CELL, bx[2]) - X0) / CELL) + 5; Hh = int((Y1 - min(y1 - h * CELL, bx[1])) / CELL) + 5
                big = _raster(dp, X0, Y1, W, Hh) > 0
                # маска «new» (заплатка по суше) переносится в общую рамку
                nm = np.zeros((Hh, W), bool); ox = int(round((x0 - X0) / CELL)); oy = int(round((Y1 - y1) / CELL))
                nm[oy:oy + h, ox:ox + w] = new[:max(0, min(h, Hh - oy)), :max(0, min(w, W - ox))]
                import cv2
                u = (big | nm).astype(np.uint8)  # щели в пиксель-два между старым контуром и заплаткой — заделываем, но только у заплатки
                near = cv2.dilate(nm.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
                u = (u > 0) | ((cv2.morphologyEx(u, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0) & near)
                parts = _vector(u, X0, Y1)
                dst['geometry'] = geom(parts); dst['properties']['a'] = round(sum(part_area(o) for o in parts))
                changed = True
                continue
        parts = _vector(new, x0, y1)
        lx, ly = P.get('label') or centroid(max(parts, key=lambda p: area_km2(p[0]))[0])
        d['features'].append({'type': 'Feature', 'geometry': geom(parts), 'id': max(f['id'] for f in d['features']) + 1,
                              'properties': {'n': P['n'], 'en': P['en'], 'a': round(sum(part_area(p) for p in parts)), 's': 1,
                                             'x': lx, 'y': ly, 'fix': key,
                                             'c': P.get('c', int(hashlib.md5(P['en'].encode()).hexdigest(), 16) % 9)}})
        changed = True
    return changed


def main():
    changed = {}
    for fn in sorted(os.listdir(HIST)):
        y = int(fn[:-5]); path = os.path.join(HIST, fn)
        d = json.load(open(path, encoding='utf-8')); n0 = json.dumps(d)
        for ft in d['features']:
            p = ft['properties']
            if p['en'] in FORCE_STATE: p['s'] = 1
            if p['en'] in SAME_AS: p['en'] = SAME_AS[p['en']]
        d['features'] = [f for f in d['features'] if (y, f['properties']['en']) not in DROP]
        for c in CARVE:
            if c['year'] != y or any(f['properties'].get('fix') == c['key'] for f in d['features']): continue
            src = next(f for f in d['features'] if f['properties']['en'] == c['from'])
            region = hull(c['pts'])
            ins = carve(src, region)
            if not ins: continue
            src['properties']['a'] = max(0, src['properties']['a'] - round(sum(part_area(o) for o in ins)))
            if c.get('src_label'): src['properties']['x'], src['properties']['y'] = c['src_label']
            if c.get('into'):  # вырезанное отходит к уже существующему государству
                dst = next(f for f in d['features'] if f['properties']['en'] == c['into'])
                pp = polys(dst['geometry']) + ins  # сливаем растром, чтобы не было шва по старой границе
                x0, y0, x1, y1 = _bbox(pp); x0 -= CELL * 2; y1 += CELL * 2
                w = int((x1 - x0) / CELL) + 5; h = int((y1 - y0) / CELL) + 5
                parts = _vector(_raster(pp, x0, y1, w, h) > 0, x0, y1)
                dst['geometry'] = geom(parts); dst['properties']['a'] = round(sum(part_area(o) for o in parts))
                sp = polys(src['geometry']); x0, y0, x1, y1 = _bbox(sp); x0 -= CELL * 2; y1 += CELL * 2  # и исходное — без дырок-заглушек
                parts = _vector(_raster(sp, x0, y1, int((x1 - x0) / CELL) + 5, int((y1 - y0) / CELL) + 5) > 0, x0, y1)
                src['geometry'] = geom(parts); src['properties']['a'] = round(sum(part_area(o) for o in parts))
                continue
            a = round(sum(part_area(o) for o in ins)); x, yy = c.get('label') or centroid(max(ins, key=lambda o: area_km2(o[0]))[0])
            d['features'].append({'type': 'Feature', 'geometry': geom(ins), 'id': max(f['id'] for f in d['features']) + 1,
                                  'properties': {'n': c['n'], 'en': c['en'], 'a': a, 's': c.get('s', 1), 'x': x, 'y': yy, 'fix': c['key'],
                                                 'c': int(hashlib.md5(c['en'].encode()).hexdigest(), 16) % 9}})
        apply_patches(y, d)
        renamed = set()
        for ft in d['features']:
            p = ft['properties']
            r = RENAME.get((y, p['en']))
            if r and 'en' in r: renamed.add(r['en'])
            if r and not p.get('fix'):
                if r.get('en', p['en']) != p['en']: p.pop('pop', None)  # оценка населения относилась к прежнему государству
                p.update(r)
                p['c'] = r.get('c', int(hashlib.md5(p['en'].encode()).hexdigest(), 16) % 9)
        # после переименований одно государство может оказаться несколькими полигонами — сводим в один
        for en in renamed:
            same = [f for f in d['features'] if f['properties']['en'] == en and not f['properties'].get('fix')]
            if len(same) < 2: continue
            main_ = max(same, key=lambda f: f['properties']['a'])
            parts = [pl for f in same for pl in polys(f['geometry'])]
            main_['geometry'] = geom(parts)
            main_['properties']['a'] = sum(f['properties']['a'] for f in same)
            main_['properties']['n'] = RENAME_MAIN.get((y, en), main_['properties']['n'])
            d['features'] = [f for f in d['features'] if f is main_ or f not in same]
        if json.dumps(d) != n0:
            open(path, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
            changed[y] = True
    # соседи не должны быть одного или похожего цвета
    import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import hist_colors; hist_colors.recolor_all()
    # число государств в срезе для шкалы времени
    yp = os.path.join(ROOT, 'data', 'years.json'); years = json.load(open(yp, encoding='utf-8'))
    for row in years:
        fs = json.load(open(os.path.join(HIST, f"{row['y']}.json"), encoding='utf-8'))['features']
        row['states'] = sum(1 for f in fs if f['properties']['s']); row['all'] = len(fs)
    open(yp, 'w', encoding='utf-8').write(json.dumps(years, ensure_ascii=False, separators=(',', ':')))
    print('изменены срезы:', sorted(changed))
    import glob as _g
    have = {(int(os.path.basename(f)[:-5]), x['properties']['en']) for f in _g.glob(os.path.join(HIST, '*.json'))
            for x in json.load(open(f, encoding='utf-8'))['features']}
    new = {(y, r.get('en', e)) for (y, e), r in RENAME.items()}
    miss = [k for k in RENAME if k not in have and (k[0], RENAME[k].get('en', k[1])) not in have]
    if miss: print('ВНИМАНИЕ, правила без совпадений:', miss)


if __name__ == '__main__':
    main()
