import requests
from pathlib import Path
import time
from datetime import datetime, timezone
import pandas as pd


USER_AGENT = 'WikiLab4/1.0 (https://github.com/theolinwl/wiki_lab4)'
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

    def get(self, url, params=None, timeout=10, via_proxy=False):
        start_time = time.time()
        
        try:
            response = self.session.get(
                url=url,
                params=params,
                timeout=timeout
            )

            elapsed_ms = round((time.time() - start_time) * 1000, 2)

            result = 'success' if response.ok else 'http_error'

            self.log_request(
                response.url,
                response.status_code,
                elapsed_ms,
                result,
                via_proxy
            )
            response.raise_for_status()
            return response
 
        except requests.exceptions.RequestException as e:
            if response is None:
                elapsed_ms = round((time.time() - start_time) * 1000, 2)

                self.log_request(
                    url,
                    None,
                    elapsed_ms,
                    type(e).__name__,
                    via_proxy
                )

                raise

    def log_request(self, url, status_code, elapsed_ms, result, via_proxy):
        self.network_log.append({
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'url': url,
            'status_code': status_code,
            'attempt': 1,
            'elapsed_ms': elapsed_ms,
            'wait_seconds': 0,
            'via_proxy': via_proxy,
            'result': result
        })

    def save_log(self):
        logs = pd.DataFrame(self.network_log)

        logs.to_csv(
            RESULTS_DIR / 'network_log.csv',
            index=False,
            encoding='utf-8-sig'
        )