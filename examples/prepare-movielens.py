#!/usr/bin/env python3
"""Convert MovieLens (ml-latest-small) into examples/data/movielens.js.

The data is from GroupLens Research, University of Minnesota, under the
MovieLens usage license (research use, no commercial use, redistribution
under the same conditions, cite Harper & Konstan 2015); see
examples/data/MOVIELENS-LICENSE.txt. To rebuild:

    curl -sSfL -o ml-latest-small.zip \
      https://files.grouplens.org/datasets/movielens/ml-latest-small.zip
    python3 examples/prepare-movielens.py ml-latest-small.zip > examples/data/movielens.js

The output is a script that sets `movieLensFilms`, so the example also
works when opened as a file. One item per film:

- title: the title without the year
- genres: the genres (a set; '(no genres listed)' counts as missing)
- year: the release year, from the title
- rating: the mean rating, 0.5 to 5 stars
- ratings: the number of ratings
- stars: the distinct star values the film received (a set of numbers)
- rated: the date of the first rating
- tags: the users' tags, lower-cased (a set)
"""

import csv
import datetime
import io
import json
import re
import sys
import zipfile
from collections import defaultdict


def rows(archive, name):
    with archive.open(f'ml-latest-small/{name}') as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding='utf-8'))


def main():
    archive = zipfile.ZipFile(sys.argv[1])
    stars = defaultdict(list)
    first = {}
    for r in rows(archive, 'ratings.csv'):
        stars[r['movieId']].append(float(r['rating']))
        t = int(r['timestamp'])
        first[r['movieId']] = min(t, first.get(r['movieId'], t))
    tags = defaultdict(list)
    for r in rows(archive, 'tags.csv'):
        tag = r['tag'].strip().lower()
        if tag and tag not in tags[r['movieId']]:
            tags[r['movieId']].append(tag)
    films = []
    for m in rows(archive, 'movies.csv'):
        mid = m['movieId']
        match = re.match(r'^(.*?)\s*\((\d{4})\)\s*$', m['title'].strip())
        title, year = (match.group(1), int(match.group(2))) if match else (m['title'].strip(), None)
        genres = [g for g in m['genres'].split('|') if g and g != '(no genres listed)']
        given = stars.get(mid, [])
        film = {
            'id': int(mid),
            'title': title,
            'genres': genres,
            'year': year,
            'rating': round(sum(given) / len(given), 2) if given else None,
            'ratings': len(given),
            'stars': sorted(set(given)),
            'rated': datetime.datetime.fromtimestamp(first[mid], datetime.timezone.utc).date().isoformat() if mid in first else None,
            'tags': tags.get(mid, []),
        }
        films.append({k: v for k, v in film.items() if v not in (None, [], '')})
    sys.stdout.write('// MovieLens ml-latest-small (GroupLens Research, University of Minnesota), made by\n')
    sys.stdout.write('// examples/prepare-movielens.py. Research use only, under the MovieLens usage license:\n')
    sys.stdout.write('// see examples/data/MOVIELENS-LICENSE.txt.\n')
    sys.stdout.write('var movieLensFilms = ')
    json.dump(films, sys.stdout, ensure_ascii=False, separators=(',', ':'))
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()
