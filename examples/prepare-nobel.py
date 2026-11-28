#!/usr/bin/env python3
"""Convert the Nobel Prize API's laureates into examples/data/nobel.js.

The data is from api.nobelprize.org (Nobel Prize Outreach), released under
CC0. To rebuild:

    curl -sSfL -o laureates.json \
      'https://api.nobelprize.org/2.1/laureates?limit=1100&format=json'
    python3 examples/prepare-nobel.py laureates.json > examples/data/nobel.js

The output is a script that sets `nobelLaureates`, rather than JSON, so the
example also works when opened as a file (browsers do not let file:// pages
fetch JSON).

One item per laureate (person or organisation), with set-valued fields where
a laureate has several prizes or affiliations:

- category: the prize categories (a set: Marie Curie has two)
- laureate: 'man', 'woman' or 'organisation'
- awarded: the award years (a set of numbers)
- age: exact age in years at the first award, from the birth date and the
  date of the award (people with a full birth date)
- share: the portion of each prize, '1', '1/2', '1/3' or '1/4' (a set)
- prize: prize money received, in million SEK adjusted to today's value
- born: the birthplace (or, for organisations, where they were founded)
- continent: the continent of the birthplace
- affiliation: the cities of the affiliations at the time of the awards
"""

import datetime
import json
import sys
from fractions import Fraction


def en(v):
    return v.get('en') if isinstance(v, dict) else None


def location(place):
    """{lat, lon} of a place's present-day city, or None."""
    city = (place or {}).get('cityNow') or {}
    try:
        return {'lat': round(float(city['latitude']), 3), 'lon': round(float(city['longitude']), 3)}
    except (KeyError, TypeError, ValueError):
        return None


def date(text):
    """A full ISO date ('1943-11-07'), or None for partial ones ('1917-00-00')."""
    try:
        return datetime.date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def unique(values):
    out = []
    for v in values:
        if v is not None and v not in out:
            out.append(v)
    return out


def convert(laureate):
    prizes = laureate['nobelPrizes']
    is_org = 'orgName' in laureate
    origin = laureate.get('founded' if is_org else 'birth') or {}
    place = origin.get('place') or {}
    years = unique(int(p['awardYear']) for p in prizes)
    item = {
        'id': int(laureate['id']),
        'name': en(laureate.get('orgName')) if is_org else en(laureate.get('knownName')),
        'category': unique(en(p['category']) for p in prizes),
        'laureate': 'organisation' if is_org else {'male': 'man', 'female': 'woman'}.get(laureate.get('gender')),
        'awarded': years,
        'share': unique(p.get('portion') for p in prizes),
        'prize': round(sum(float(Fraction(p['portion'])) * p.get('prizeAmountAdjusted', 0) for p in prizes) / 1e6, 2),
        'born': location(place),
        'continent': en(place.get('continent')),
        'affiliation': unique(location(a) for p in prizes for a in p.get('affiliations', [])),
    }
    born_on = date(origin.get('date'))
    awarded_on = min(filter(None, (date(p.get('dateAwarded')) for p in prizes)), default=None)
    if not is_org and born_on and awarded_on:
        item['age'] = round((awarded_on - born_on).days / 365.2425, 2)
    return {k: v for k, v in item.items() if v not in (None, [], '')}


def main():
    with open(sys.argv[1], encoding='utf-8') as f:
        laureates = json.load(f)['laureates']
    items = sorted((convert(l) for l in laureates), key=lambda it: (min(it['awarded']), it['id']))
    sys.stdout.write('// Nobel laureates from api.nobelprize.org (CC0), made by examples/prepare-nobel.py.\n')
    sys.stdout.write('var nobelLaureates = ')
    json.dump(items, sys.stdout, ensure_ascii=False, separators=(',', ':'))
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()
