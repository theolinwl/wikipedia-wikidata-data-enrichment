# Происхождение данных (data lineage)

## Схема

```mermaid
flowchart LR
    A[(regions.db<br/>таблица cities, лаб. II)] -->|SELECT| B[cities_source.csv]
    B -->|wiki_title = city_name| C[WikipediaClient<br/>wikipediaapi, кэш 24 ч]
    C --> D[wikipedia_pages.json]
    B --> E[WikidataClient<br/>pywikibot: ItemPage.fromPage]
    E --> F[wikidata_entities.json]
    D -->|url| G[cities_enriched.csv]
    F -->|QID, label, P17, P625, P1082| G
    H[data_mart_web.csv<br/>лаб. III] --> I{LEFT JOIN<br/>city_name + region_name<br/>many_to_one}
    G --> I
    I --> J[data_mart_final.csv]
    J --> K[quality_report.csv]
    J --> L[PNG-графики]
    M[HTTPClient<br/>requests] --> N[network_log.csv]
    C -.-> O[api_errors.csv]
```

## Таблица происхождения

| Артефакт | Источник | Как получен | Что сохраняется |
| --- | --- | --- | --- |
| `data/raw/cities_source.csv` | `data/raw/regions.db`, таблица `cities` | `SELECT city_id, city_name, region_name`, pandas | 20 городов |
| `data/raw/wikipedia_pages.json` | ru.wikipedia.org | `wikipediaapi.Wikipedia(language='ru').page()`, `src/wikipedia_client.py` | `wiki_title`, `exists`, `title`, `url`, `summary`, `retrieved_at`, поля ошибок |
| `data/raw/wikidata_entities.json` | wikidata.org | `pywikibot.ItemPage.fromPage`, `src/wikidata_client.py` | QID, label и description (ru), P17, P625, P1082 |
| `data/processed/cities_enriched.csv` | два файла выше + `cities_source.csv` | объединение по `wiki_title` (`validate='one_to_one'`) | сведения о городах |
| `data/processed/data_mart_final.csv` | `data_mart_web.csv` (лаб. III) + `cities_enriched.csv` | `LEFT JOIN`, `validate='many_to_one'`, `src/enrich_mart.py` | 50 организаций + QID, URL, координаты, население, дата |
| `results/quality_report.csv` | `data_mart_final.csv`, `cities_enriched.csv` | `build_quality_report` | метрики полноты |
| `results/network_log.csv` | запросы `HTTPClient` | `save_log()` | `timestamp, url, status_code, attempt, elapsed_ms, wait_seconds, via_proxy, result` |
| `results/api_errors.csv` | ошибки `WikipediaClient` | `save_errors()` | `wiki_title, error_type, error_message, status_code, timestamp` |

## Условия воспроизводимости

- Версии библиотек: `requirements.txt`; Python 3.10+.
- User-Agent: `WikiLab4/1.0 (https://github.com/theolinwl/wikipedia-wikidata-data-enrichment)`.
- Язык Wikipedia и Wikidata: `ru`; правило выбора населения: самое позднее датированное (P585) недепрекированное утверждение P1082.
- Даты извлечения: Wikipedia 8–9 декабря 2026 (`retrieved_at`); срок годности кэша Wikipedia 24 часа.
- Источники и лицензии: текст Wikipedia CC BY-SA 4.0, данные Wikidata CC0; финансовые данные витрины учебные.
- Запуск: см. `README.md`.