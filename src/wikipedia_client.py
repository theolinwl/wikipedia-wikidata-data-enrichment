import wikipediaapi
from datetime import datetime, timezone
import time
import pandas as pd
from pathlib import Path
import requests
import json


RAW_DIR = Path(__file__).resolve().parents[1] / 'data/raw/'
RESULTS_DIR = Path(__file__).resolve().parents[1] / 'results'


class WikipediaClient:
    def __init__(self, user_agent, language='ru', cache_ttl=24):
        self.wiki = wikipediaapi.Wikipedia(
            user_agent=user_agent,
            language=language
        )

        self.api_errors = []
        self.cache_ttl = cache_ttl
        self.cache_path = RAW_DIR / 'wikipedia_pages.json'

        if self.cache_path.exists():
            with open(self.cache_path, 'r', encoding='utf-8') as file:
                cached_pages = json.load(file)

                self.cache = {
                    page['wiki_title']: page 
                    for page in cached_pages
                }
        else:
            self.cache = {}

    def get_page(self, wiki_title, force_request=False):
        if not force_request:
            cached_page = self.get_cached_page(wiki_title)

            if cached_page is not None:
                print(f'Страница {wiki_title} получена из кеша.')
                return cached_page
        
        retrieved_at = datetime.now(timezone.utc).isoformat()
        print(f'Страница {wiki_title} выполняется запрос к API')
        try:
            page = self.wiki.page(wiki_title)

            if not page.exists():
                result = {
                    'wiki_title': wiki_title,
                    'exists': False,
                    'title': None,
                    'url': None,
                    'summary': None,
                    'retrieved_at': retrieved_at,
                    'error': 'Page not found',
                    'error_type': 'page_not_found',
                    'status_code': None
                }

            result = {
                'wiki_title': wiki_title,
                'exists': True,
                'title': page.title,
                'url': page.fullurl,
                'summary': page.summary[:200],
                'retrieved_at': retrieved_at,
                'error': None,
                'error_type': None,
                'status_code': None
            }

        except ValueError as e:
            error_type = 'invalid_response'
            error_message = str(e)
            status_code = None

        except requests.exceptions.HTTPError as e:
            status_code = (
                e.response.status_code
                if e.response is not None else None
            )
            error_type = (
                'rate_limit' if status_code == 429 else 'http_error'
            )
            error_message = str(e)

        except requests.exceptions.RequestException as e:
            error_type = 'network_error'
            error_message = str(e)
            status_code = None

        except Exception as e:
            error_type = 'unexpected_error'
            error_message = str(e)
            status_code = None

        if 'result' not in locals():
            result = {
                'wiki_title': wiki_title,
                'exists': None,
                'title': None,
                'url': None,
                'summary': None,
                'retrieved_at': retrieved_at,
                'error': error_message,
                'error_type': error_type,
                'status_code': status_code
            }

        if result['error_type'] in [None, 'page_not_found']:
            self.cache[wiki_title] = result
            self.save_cache()

        return result

    def log_error(self, result):
        if result['error'] is not None:
            self.api_errors.append({
                'wiki_title': result['wiki_title'],
                'error_type': result['error_type'],
                'error_message': result['error'],
                'status_code': result['status_code'],
                'timestamp': result['retrieved_at']
            })


    def get_pages(self, df, force_request=False):
        results = []

        for _, row in df.iterrows():
            res = self.get_page(row['wiki_title'], force_request=force_request)

            self.log_error(res)
            results.append(res)

            if res['error_type'] is None:
                time.sleep(1)

        return pd.DataFrame(results)

    def save_pages(self, pages, output_path=RAW_DIR / 'wikipedia_pages.json'):
        pages.to_json(
            output_path,
            orient='records',
            force_ascii=False,
            indent=4
        )

    def save_errors(self, output_path=RESULTS_DIR / 'api_errors.csv'):
        columns = [
            'wiki_title',
            'error_type',
            'error_message',
            'status_code',
            'timestamp'
        ]

        pd.DataFrame(
            self.api_errors,
            columns=columns
        ).to_csv(
            output_path,
            index=False,
            encoding='utf-8-sig'
        )

    def get_cached_page(self, wiki_title):
        if wiki_title not in self.cache:
            return None

        cached_page = self.cache[wiki_title]
        retrieved_at = datetime.fromisoformat(
            cached_page['retrieved_at']
        )

        page_age = datetime.now(timezone.utc) - retrieved_at
        if page_age.total_seconds() < self.cache_ttl * 3600:
            return cached_page

        return None

    def save_cache(self):
        with open(self.cache_path, 'w', encoding='utf-8') as f:
            json.dump(
                list(self.cache.values()),
                f,
                ensure_ascii=False,
                indent=4
            )