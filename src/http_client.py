import requests
from pathlib import Path
import time
from datetime import datetime, timezone
import pandas as pd
from urllib.parse import urlparse
from email.utils import parsedate_to_datetime


USER_AGENT = 'WikiLab4/1.0 (https://github.com/theolinwl/wikipedia-wikidata-data-enrichment)'
RESULTS_DIR = Path(__file__).resolve().parents[1] / 'results'


class HTTPClient:
    def __init__(self):
        self.session = requests.Session()

        self.session.headers.update({
            'User-Agent': USER_AGENT,
            'Accept': 'application/json',
            'X-Student-Group': 'ID23-3 Data Engineering'
        })

        self.network_log = []

        self.last_wikimedia_request = None
        self.request_cache = {}
        self.request_intervals = []

    def get(self, url, params=None, timeout=10, via_proxy=False, proxies=None):
        is_wikimedia = self.is_wikimedia_request(url)
        cache_key = (url, tuple(sorted((params or {}).items())))
        if is_wikimedia and cache_key in self.request_cache:
            return self.request_cache[cache_key]

        attempt = 0
        wait_seconds = 0

        while attempt < 3:
            if is_wikimedia:
                self.wait_interval()

            attempt += 1
            start_time = time.time()
            response = None

            try:
                response = self.session.get(
                    url=url,
                    params=params,
                    timeout=timeout,
                    proxies=proxies
                )

                elapsed_ms = round((time.time() - start_time) * 1000, 2)

                result = 'success' if response.ok else 'http_error'

                self.log_request(
                    response.url,
                    response.status_code,
                    elapsed_ms,
                    result,
                    via_proxy,
                    attempt,
                    wait_seconds
                )

                if response.status_code == 429:
                    if attempt == 3:
                        response.raise_for_status()
                    delay = self.get_retry_delay(response)

                    if delay is None:
                        raise requests.exceptions.HTTPError('429 without valid Retry-After')

                    time.sleep(delay)
                    wait_seconds = delay
                    continue

                if response.status_code in (500, 503):
                    if attempt == 3:
                        response.raise_for_status()

                    delay = self.get_retry_delay(response)
                    if delay is None:
                        delay = 2 ** (attempt - 1)

                    time.sleep(delay)
                    wait_seconds = delay
                    continue

                response.raise_for_status()
                if is_wikimedia:
                    self.request_cache[cache_key] = response
                return response
    
            except requests.exceptions.RequestException as e:
                if response is None:
                    elapsed_ms = round((time.time() - start_time) * 1000, 2)

                    self.log_request(
                        url,
                        None,
                        elapsed_ms,
                        type(e).__name__,
                        via_proxy,
                        attempt,
                        wait_seconds
                    )

                raise

    def log_request(self, url, status_code, elapsed_ms, result, via_proxy, attempt=1, wait_seconds=2):
        self.network_log.append({
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'url': url,
            'status_code': status_code,
            'attempt': attempt,
            'elapsed_ms': elapsed_ms,
            'wait_seconds': wait_seconds,
            'via_proxy': via_proxy,
            'result': result
        })

    def save_log(self):
        logs = pd.DataFrame(self.network_log)

        log_path = RESULTS_DIR / 'network_log.csv'
        logs.to_csv(
            log_path,
            mode='a',
            header=not log_path.exists(),
            index=False,
            encoding='utf-8-sig'
        )

        self.network_log.clear()

    def is_wikimedia_request(self, url):
        host = urlparse(url).hostname or ''

        return (
            host == 'wikipedia.org'
            or host.endswith('.wikipedia.org')
            or host == 'wikidata.org'
            or host.endswith('.wikidata.org')
        )

    def wait_interval(self):
        now = time.monotonic()

        if self.last_wikimedia_request is not None:
            elapsed = now - self.last_wikimedia_request

            if elapsed < 1:
                time.sleep(1 - elapsed)
                now = time.monotonic()

            interval = now - self.last_wikimedia_request
            self.request_intervals.append(interval)

        self.last_wikimedia_request = now

    def get_retry_delay(self, response):
        retry_after = response.headers.get('Retry-After')
        if retry_after is None:
            return None

        try:
            return max(0, float(retry_after))
        except ValueError:
            try:
                retry_date = parsedate_to_datetime(retry_after)
                now = datetime.now(timezone.utc)
                return max(0, (retry_date - now).total_seconds())
            except (ValueError, TypeError):
                return None
