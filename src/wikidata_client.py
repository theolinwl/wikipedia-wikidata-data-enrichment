import pywikibot


class WikidataClient:
    def __init__(self):
        self.site = pywikibot.Site('ru', 'wikipedia')
        self.repo = self.site.data_repository()

    def get_item(self, wiki_title):
        page = pywikibot.Page(self.site, wiki_title)
        item = pywikibot.ItemPage.fromPage(page)
        item.get()

        return {
            'wiki_title': wiki_title,
            'qid': item.id,
            'labels': item.labels.get('ru'),
            'description': item.descriptions.get('ru'),
            **self.get_country(item),
            **self.get_population(item),
            **self.get_coordinates(item)

        }

    def get_country(self, item):
        claim = item.get_best_claim('P17')

        if not claim:
            return {
                'country_qid': None,
                'country_name': None
            }

        country_item = claim.getTarget()
        country_item.get()

        return {
            'country_qid': country_item.id,
            'country_name': country_item.labels.get('ru')
        }

    def get_population(self, item):
        claims = item.claims.get('P1082', [])

        valid_claims = [
            claim for claim in claims
            if claim.getRank() != 'deprecated'
        ]

        dated_claims = []
        for claim in valid_claims:
            dates = claim.qualifiers.get('P585', [])

            if dates:
                date = dates[0].getTarget().toTimestr()
                dated_claims.append((claim, date))

        if dated_claims:
            target_claim, population_date = max(
                dated_claims,
                key=lambda x: x[1]
            )
        elif valid_claims:
            target_claim = valid_claims[0]
            population_date = None
        else:
            return {
                'population': None,
                'population_date': None
            }

        return {
            'population': int(target_claim.getTarget().amount),
            'population_date': population_date
        }

    def get_coordinates(self, item):
        claims = item.claims.get('P625', [])
        if not claims:
            return {
                'latitude': None,
                'longitude': None
            }

        target_coord = claims[0].getTarget()

        return {
            'latitude': target_coord.lat,
            'longitude': target_coord.lon
        }