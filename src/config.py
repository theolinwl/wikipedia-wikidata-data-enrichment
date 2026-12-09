from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / 'data' / 'raw'
PROCESSED_DIR = ROOT / 'data' / 'processed'
RESULTS_DIR = ROOT / 'results'

USER_AGENT = 'WikiLab4/1.0 (https://github.com/theolinwl/wikipedia-wikidata-data-enrichment)'
STUDENT_GROUP = 'ID23-3 Data Engineering'
MAX_ATTEMPTS = 3
