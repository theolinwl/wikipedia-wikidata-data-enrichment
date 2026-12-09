# Лабораторная работа 4. Wikipedia, Wikidata и устойчивый сбор данных

Приложение обогащает аналитическую витрину организаций (лабораторная III) сведениями о городах из Wikipedia и Wikidata, аккуратно обрабатывает ограничения доступа (задержки, повторные попытки, 403/404/429/503, timeout) и показывает работу локального учебного proxy.

Итог работы: `data/processed/cities_enriched.csv`, `data/processed/data_mart_final.csv`, API-клиенты, журнал сетевых запросов, отчёт качества данных и схема происхождения данных.

## Быстрый старт

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Для этапов D и E нужен локальный стенд. Его запускают **в двух отдельных терминалах из корня проекта** и держат запущенным, пока выполняется ноутбук:

```bash
# терминал 1: учебный HTTP-сервер, http://127.0.0.1:8766
python src/network_lab.py

# терминал 2: учебный proxy, http://127.0.0.1:8877
python src/proxy_server.py
```

Затем открыть `lab_4.ipynb` и выполнить **Run All** из корня проекта (пути в ноутбуке относительные, ядро должно стартовать в корне).

Перед повторным запуском ноутбука с нуля перезапустите сервер из терминала 1: счётчики `/limited`, `/unavailable` и `/error_recovery` хранятся в памяти сервера, и без перезапуска эксперименты с повторными попытками не воспроизведутся (сервер сразу вернёт 200).

## Структура проекта

```
.
├── README.md
├── requirements.txt
├── user-config.py              # настройки pywikibot (только чтение)
├── lab_4.ipynb                 # основной ноутбук, этапы A–F
├── src/
│   ├── config.py               # конфигурация - пути, user_agent, группа и количество попыток
│   ├── http_client.py          # HTTPClient: requests.Session, задержки, retry, лог
│   ├── wikipedia_client.py     # WikipediaClient: wikipediaapi + кэш по wiki_title
│   ├── wikidata_client.py      # WikidataClient: pywikibot, QID и свойства P17/P625/P1082
│   ├── enrich_mart.py          # соответствие городов, LEFT JOIN, отчёт качества
│   ├── network_lab.py          # локальный тестовый сервер (порт 8766)
│   └── proxy_server.py         # локальный учебный proxy (порт 8877)
├── data/
│   ├── raw/
│   │   ├── regions.db              # SQLite из лабораторной II
│   │   ├── cities_source.csv       # города из regions.db (SELECT)
│   │   ├── wikipedia_pages.json    # ответы Wikipedia (он же кэш)
│   │   └── wikidata_entities.json  # свойства Wikidata
│   └── processed/
│       ├── data_mart_web.csv       # витрина лабораторной III (вход)
│       ├── cities_enriched.csv     # города + Wikipedia/Wikidata
│       └── data_mart_final.csv     # итоговая витрина
└── results/
    ├── report.md                   # отчёт
    ├── data_lineage.md             # происхождение данных
    ├── network_log.csv             # журнал requests-клиента
    ├── api_errors.csv              # ошибки Wikipedia API
    ├── quality_report.csv          # отчёт качества данных
    ├── organizations_by_city.png
    └── organizations_by_geo_metadata.png
```

## Порядок работы ноутбука

| Этап | Что делает | Результат |
| --- | --- | --- |
| A | `SELECT` из `regions.db`, список городов, `wiki_title` | `data/raw/cities_source.csv` |
| B | `WikipediaClient`: `exists()`, заголовок, URL, аннотация, кэш | `data/raw/wikipedia_pages.json`, `results/api_errors.csv` |
| C | `WikidataClient`: `ItemPage.fromPage`, QID, label/description, P17, P625, P1082 | `data/raw/wikidata_entities.json`, `data/processed/cities_enriched.csv` |
| D | `HTTPClient`: контрольный запрос `wbgetentities` (Q649), `/ok`, `/headers`, журнал | `results/network_log.csv` |
| E | Лимит частоты, 429 + Retry-After, 503/500 + backoff, 403/404, timeout, proxy | `results/network_log.csv` |
| F | `LEFT JOIN` с `validate='many_to_one'`, отчёт качества, графики | `data/processed/data_mart_final.csv`, `results/quality_report.csv`, PNG |

## Библиотеки

Версии зафиксированы в `requirements.txt`:

| Пакет | Версия | Назначение |
| --- | --- | --- |
| Wikipedia-API (`import wikipediaapi`) | 0.17.0 | страницы Wikipedia |
| pywikibot | 11.10.0 | элементы и свойства Wikidata |
| requests | 2.34.2 | HTTP-клиент, диагностика, proxy |
| pandas | 3.1.2 | таблицы, JOIN, CSV |
| matplotlib | 3.11.2 | графики |
| ipykernel | 7.4.0 | ядро для ноутбука |

Стандартная библиотека: `sqlite3`, `json`, `time`, `datetime`, `email.utils`, `http.server`, `urllib.parse`, `pathlib`.

## Настройка User-Agent

Wikimedia требует идентифицирующий User-Agent с контактом ответственного за приложение. Используется одна и та же строка во всех местах:

```
WikiLab4/1.0 (https://github.com/theolinwl/wikipedia-wikidata-data-enrichment)
```

Где она задаётся:

- `src/config.py`, константа `USER_AGENT` (requests-клиент);

Правила: контакт настоящий (страница проекта), под браузер клиент не маскируется, User-Agent не меняется в ответ на 403.

`user-config.py` лежит в корне проекта, поэтому ядро ноутбука и pywikibot нужно запускать из корня. Настроено только чтение (`family = 'wikipedia'`, `mylang = 'ru'`), редактирование Wikidata не выполняется.

## Повторные попытки и задержки (`src/http_client.py`)

- Не более **3 попыток** на запрос.
- К Wikimedia: последовательные запросы, интервал между запросами не меньше **1 секунды**; фактические интервалы пишутся в `HTTPClient.request_intervals`.
- **429**: ожидание по `Retry-After` (секунды или HTTP-дата), затем повтор; если корректного заголовка нет, клиент прекращает попытки.
- **500 / 503**: ожидание по `Retry-After`, а без него exponential backoff 1 с, 2 с.
- **400 / 403 / 404**: без повторов, клиент выбрасывает `HTTPError`. На 403 ничего не обходится: ни браузерный User-Agent, ни смена IP.
- **Timeout**: фиксируется в журнале и прерывается без повтора.
- Каждая попытка пишется в `results/network_log.csv`: `timestamp, url, status_code, attempt, elapsed_ms, wait_seconds, via_proxy, result`.

Решения по кодам сведены в таблицу в `lab_4.ipynb` и в `results/report.md`.

## Кэширование

- **Wikipedia:** `WikipediaClient` хранит ответы по `wiki_title` в `data/raw/wikipedia_pages.json`. Если запись моложе 24 часов (`cache_ttl=24`), повторный запрос к API не выполняется; `force_request=True` принудительно обновляет данные. В кэш попадают только успешные ответы и «страница не найдена».
- **requests-клиент:** одинаковые запросы к Wikimedia в рамках одного экземпляра `HTTPClient` берутся из памяти.
- **Wikidata (pywikibot)** своего кэша в проекте не имеет.

## Локальный proxy

`src/proxy_server.py` принимает GET от клиента, пересылает его на учебный сервер `http://127.0.0.1:8766` и добавляет в ответ заголовок `X-Lab-Proxy: passed`. Подключение в клиенте:

```python
http_client.get(
    'http://127.0.0.1:8766/ok',
    via_proxy=True,
    proxies={'http': 'http://127.0.0.1:8877'}
)
```

Proxy служит только для демонстрации маршрутизации. Он не отменяет ограничений сервера и не используется для обхода блокировок или лимитов.


## Лицензии и источники

- Текст Wikipedia: CC BY-SA 4.0. В витрину попадают только URL статьи и короткая аннотация (до 300 символов в `cities_enriched.csv`), полные тексты не копируются.
- Структурированные данные Wikidata: CC0.
- Финансовые данные и организации в витрине лабораторных II–III учебные.

Подробнее: [`results/report.md`](results/report.md), [`results/data_lineage.md`](results/data_lineage.md).