import pandas as pd
from src.config import PROCESSED_DIR, RESULTS_DIR, ROOT


LICENSE_NOTE = (
    'Wikipedia: CC BY-SA 4.0; Wikidata: CC0. '
    'Источник: ru.wikipedia.org, wikidata.org'
)


def build_cities_enriched(cities_mapping, wikipedia_df, wikidata_df):
    wiki = wikipedia_df[[
        'wiki_title', 'url', 'summary', 'retrieved_at', 'error', 'error_type'
    ]].rename(columns={
        'url': 'wikipedia_url', 'summary': 'wikipedia_summary',
        'retrieved_at': 'wikipedia_retrieved_at',
        'error': 'wikipedia_error', 'error_type': 'wikipedia_error_type'
    })

    wd = wikidata_df.rename(columns={
        'qid': 'wikidata_qid',
        'labels': 'wikidata_label_ru',
        'description': 'wikidata_description_ru',
        'status': 'wikidata_status',
        'error_reason': 'wikidata_error_reason'
    })

    df = (
        cities_mapping[['city_id', 'city_name', 'region_name', 'wiki_title']]
        .merge(wiki, on='wiki_title', how='left', validate='one_to_one')
        .merge(wd, on='wiki_title', how='left', validate='one_to_one')
    )

    df['wikidata_url'] = df['wikidata_qid'].map(
        lambda q: f'https://www.wikidata.org/wiki/{q}'
        if isinstance(q, str)
        else None
    )
    df['source_license_note'] = LICENSE_NOTE

    wiki_ok = df['wikipedia_error'].isna()
    wd_ok = df['wikidata_status'].eq('ok')
    df['status'] = (wiki_ok & wd_ok).map({True: 'ok', False: 'error'})
    df['error_reason'] = (
        df['wikipedia_error'].fillna(df['wikidata_error_reason'])
    )

    columns = [
        'city_id', 'city_name', 'region_name', 'wiki_title', 'wikipedia_url',
        'wikipedia_summary', 'wikidata_qid', 'wikidata_url',
        'wikidata_label_ru', 'wikidata_description_ru', 'country_qid',
        'country_name', 'latitude', 'longitude', 'population',
        'population_date', 'retrieved_at', 'wikipedia_retrieved_at',
        'source_license_note', 'status', 'error_reason'
    ]
    return df[columns]


def load_files():
    datamart = pd.read_csv(PROCESSED_DIR / 'data_mart_web.csv')
    cities = pd.read_csv(PROCESSED_DIR / 'cities_enriched.csv')

    return datamart, cities


def build_city_mapping(cities, datamart):
    # соответствие городов и qid
    assert cities['city_id'].is_unique, (
        'В таблице городов есть повторяющиеся city_id'
    )
    mapping = (
        datamart[['city_name', 'region_name']].drop_duplicates()
        .merge(
            cities[['city_name', 'region_name', 'city_id', 'wikidata_qid']],
            on=['city_name', 'region_name'],
            how='left',
            validate='many_to_one'
        )
    )

    duplicated = cities[
        cities.duplicated(['city_name', 'region_name'], keep=False)
    ]
    unmatched = mapping[mapping['city_id'].isna()]
    problems = pd.concat([duplicated, unmatched], ignore_index=True)
    return mapping, problems


def enrich_data_mart(datamart, cities):
    keys = cities[['city_id', 'city_name', 'region_name']]

    mart = datamart.merge(
        keys,
        on=['city_name', 'region_name'],
        how='left',
        validate='many_to_one'
    )

    assert mart['city_id'].notna().all(), 'Есть организации без city_id'

    geo = cities[[
        'city_id', 'wikidata_qid', 'wikipedia_url',
        'latitude', 'longitude', 'population', 'population_date'
    ]]

    data_mart_final = mart.merge(
        geo,
        on='city_id',
        how='left',
        validate='many_to_one',
        indicator=True
    )
    assert len(data_mart_final) == len(datamart)
    assert data_mart_final['org_id'].is_unique
    assert set(data_mart_final['org_id']) == set(datamart['org_id'])
    assert (data_mart_final['_merge'] == 'both').all(), (
        'Есть несопоставленные организации'
    )

    return data_mart_final


def save_data_mart(datamart, path=PROCESSED_DIR / 'data_mart_final.csv'):
    data_mart_final = datamart.drop(columns=['_merge'])

    data_mart_final.to_csv(
        path,
        index=False,
        encoding='utf-8-sig'
    )

    print(f'Результат сохранен в {path.relative_to(ROOT)}')
    return data_mart_final


def build_quality_report(cities, data_mart_final, ambiguous):
    enriched = (data_mart_final['wikidata_qid'].notna()
                & data_mart_final['latitude'].notna()
                & data_mart_final['longitude'].notna())

    total = len(data_mart_final)

    geo_cols = [
        'wikidata_qid',
        'wikipedia_url',
        'latitude',
        'longitude',
        'population',
        'population_date'
    ]

    rows = [
        ('Всего городов в справочнике', cities['city_id'].nunique()),
        ('Городов с организациями в витрине', data_mart_final['city_id'].nunique()),
        ('Городов с подтверждённым QID (status = ok)', int(cities['status'].eq('ok').sum())),
        ('Всего организаций', total),
        ('Успешно обогащённых организаций', int(enriched.sum())),
        ('Доля успешно обогащённых организаций, %', round(enriched.sum() / total * 100, 2) if total else 0),
        ('Неоднозначных или несопоставленных городов', len(ambiguous)),
        ('Отсутствующих значений (города, поля Wikidata/Wikipedia)', int(cities[geo_cols].isna().sum().sum())),
        ('Дата извлечения Wikipedia (мин)', cities['wikipedia_retrieved_at'].min()),
        ('Дата извлечения Wikipedia (макс)', cities['wikipedia_retrieved_at'].max()),
        ('Дата извлечения Wikidata (мин)', cities['retrieved_at'].min()),
        ('Дата извлечения Wikidata (макс)', cities['retrieved_at'].max()),
    ]

    return pd.DataFrame(
        rows,
        columns=['Метрика', 'Значение']
    ).astype({'Значение': str})


def save_quality_report(quality_report):
    quality_report.to_csv(
        RESULTS_DIR / 'quality_report.csv',
        index=False,
        encoding='utf-8-sig'
    )
