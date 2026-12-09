import pywikibot
from datetime import datetime, timezone
from pywikibot import exceptions as pwb_exc


def format_wbtime(t):
    """WbTime -> '2025-01-01' / '2021-10' / '2018' по точности значения."""
    p = pywikibot.WbTime.PRECISION
    if t.precision >= p['day']:
        return f'{t.year:04d}-{t.month:02d}-{t.day:02d}'
    if t.precision == p['month']:
        return f'{t.year:04d}-{t.month:02d}'
    return f'{t.year:04d}'


class WikidataClient:
    def __init__(self):
        self.site = pywikibot.Site('ru', 'wikipedia')
        self.repo = self.site.data_repository()

    def get_item(self, wiki_title):
        result = {
            'wiki_title': wiki_title, 'qid': None, 'labels': None,
            'description': None, 'country_qid': None, 'country_name': None,
            'population': None, 'population_date': None,
            'latitude': None, 'longitude': None, 'instance_of_qids': None,
            'retrieved_at': datetime.now(timezone.utc).isoformat(),
            'status': 'ok', 'error_reason': None
        }

        try:
            page = pywikibot.Page(self.site, wiki_title)
            item = pywikibot.ItemPage.fromPage(page)
            item.get()
        except pwb_exc.NoPageError:
            result.update(
                status='no_item',
                error_reason='Нет статьи или элемента Wikidata'
            )
            return result
        except pwb_exc.IsRedirectPageError:
            result.update(
                status='redirect', error_reason='Страница является редиректом'
            )
            return result
        except pwb_exc.Error as e:
            result.update(status='error', error_reason=str(e))
            return result

        result.update(
            qid=item.id,
            labels=item.labels.get('ru'),
            description=item.descriptions.get('ru'),
            **self.get_country(item),
            **self.get_population(item),
            **self.get_coordinates(item)
        )
        return result

    def get_country(self, item):
        claim = item.get_best_claim('P17')

        if claim is None or claim.getTarget() is None:
            return {'country_qid': None, 'country_name': None}

        country_item = claim.getTarget()
        country_item.get()

        return {
            'country_qid': country_item.id,
            'country_name': country_item.labels.get('ru')
        }

    def get_population(self, item):
        dated = []
        for claim in item.claims.get('P1082', []):
            if claim.getRank() == 'deprecated':
                continue
            qualifiers = claim.qualifiers.get('P585', [])
            when = qualifiers[0].getTarget() if qualifiers else None
            if when is None or claim.getTarget() is None:
                continue
            dated.append((claim, when))

        if not dated:
            return {'population': None, 'population_date': None}

        claim, when = max(
            dated,
            key=lambda x: (x[1].year, x[1].month, x[1].day)
        )
        return {
            'population': int(claim.getTarget().amount),
            'population_date': format_wbtime(when)
        }

    def get_coordinates(self, item):
        claim = item.get_best_claim('P625')

        if claim is None or claim.getTarget() is None:
            return {
                'latitude': None,
                'longitude': None
            }

        coord = claim.getTarget()
        return {
            'latitude': coord.lat,
            'longitude': coord.lon
        }
