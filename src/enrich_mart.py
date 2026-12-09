import pandas as pd
from pathlib import Path


PROCESSED_DIR = Path(__file__).resolve().parents[1] / 'data/processed'
RESULTS_DIR = Path(__file__).resolve().parents[1] / 'results'


def load_files():
    datamart = pd.read_csv(PROCESSED_DIR / 'data_mart_web.csv')
    cities = pd.read_csv(PROCESSED_DIR / 'cities_enriched.csv')

    return datamart, cities


def build_city_mapping(cities, datamart):
    # соответствие городов и qid
    mapping_join = pd.merge(
        datamart,
        cities,
        how='left',
        left_on='city_name',
        right_on='wiki_title'
    )[['city_name', 'city_id', 'region_name_y', 'wikidata_qid']].drop_duplicates().reset_index(drop=True)

    assert mapping_join['city_id'].is_unique, (
        'В таблице городов обнаружены повторяющиеся city_id'
    )

    ambiguous = mapping_join[
        mapping_join.duplicated(
            subset=['city_name', 'region_name_y'],
            keep=False
        )
    ].sort_values(['city_name', 'region_name_y'])

    return mapping_join, ambiguous


def enrich_data_mart(datamart, cities):
    data_mart_final = datamart.merge(
        cities,
        left_on=['city_name', 'region_name'],
        right_on=['wiki_title', 'region_name'],
        how='left',
        validate='many_to_one',
        indicator=True,
        suffixes=('', '_wikidata')
    )

    assert len(data_mart_final) == len(datamart)
    assert data_mart_final['org_id'].nunique() == datamart['org_id'].nunique()

    return data_mart_final


def save_data_mart(datamart, path=PROCESSED_DIR / 'data_mart_final.csv'):
    data_mart_final = datamart.drop(columns=[
        'wiki_title', 'labels', 'description_wikidata',
        'country_qid', 'country_name', 'city_id', '_merge'
    ])

    data_mart_final.to_csv(
        path,
        index=False,
        encoding='utf-8-sig'
    )

    print(f'Результат сохранен в {path}')
    return data_mart_final


def build_quality_report(cities, data_mart_final, ambiguous):
    total_cities = cities['city_id'].nunique()
    confirmed_qid = cities['wikidata_qid'].notna().sum()

    total_records = len(data_mart_final)

    enriched_mask = (
        data_mart_final['wikidata_qid'].notna()
        & data_mart_final['latitude'].notna()
        & data_mart_final['longitude'].notna()
    )

    enriched_count = enriched_mask.sum()

    metadata_columns = [
        'wikidata_qid',
        'wikipedia_url',
        'latitude',
        'longitude',
        'population',
        'population_date'
    ]

    missing_values = data_mart_final[metadata_columns].isna().sum().sum()

    quality_report = pd.DataFrame({
        'Метрика': [
            'Всего городов',
            'Городов с подтверждённым QID',
            'Всего организаций',
            'Успешно обогащенных организаций',
            'Доля успешно обогащённых организаций',
            'Количество неоднозначних сопоставлений',
            'Число отсутствующих значений'
        ],
        'Значение': [
            total_cities,
            confirmed_qid,
            total_records,
            enriched_count,
            round(enriched_count / total_records * 100, 2)
                if total_records else 0,
            len(ambiguous),
            missing_values
        ]
    })

    return quality_report


def save_quality_report(quality_report):
    quality_report.to_csv(
        RESULTS_DIR / 'quality_report.csv',
        index=False,
        encoding='utf-8-sig'
    )
