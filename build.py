#!/usr/bin/env python3
"""Build open lookups from postcodes, LSOAs and wards to Sheffield's 147 community-drawn neighbourhoods.

Standard library only. Run:  python3 build.py
Raw downloads are kept in ./cache so a rebuild does not ask the publishers again; delete it to refetch.

Method, in one line: every live Sheffield postcode is placed in the neighbourhood whose polygon
contains its ONS grid reference point, and the LSOA and ward lookups are counts of those postcodes.
See README.md for the limits.
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
UA = 'sheffield-neighbourhood-lookups build script'

BOUNDARY_COMMIT = '946d7481e9d90dc926c5ac3a9eac2e8992514a25'
BOUNDARY_URL = ('https://raw.githubusercontent.com/tomcwxyz/sheffield-neighbourhoods-boundaries/'
                + BOUNDARY_COMMIT + '/data/neighbourhoods.geojson')
ONS = 'https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/'
POSTCODES = ONS + 'ONSPD_Online_latest_Postcode_Centroids/FeatureServer/0'
WARD_NAMES = ONS + 'WD_MAY_2026_UK_NC/FeatureServer/0'
LSOA_NAMES = ONS + 'LSOA11_LSOA21_LAD22_EW_LU_v5/FeatureServer/0'
LSOA_CENTROIDS = ('https://services-eu1.arcgis.com/6BsumkdKnml1ntNV/arcgis/rest/services/'
                  '2021_LSOA_Population_Weighted_Centroid/FeatureServer/0')
# Sheffield's district code differs by vintage: E08000039 in the current postcode directory,
# E08000019 in the 2022 LSOA lookup. Both are Sheffield.
LAD_POSTCODES = 'E08000039'
LAD_LSOA_LOOKUP = 'E08000019'
PAGE = 2000


def get(url, name):
    """Fetch a URL once and keep the bytes in ./cache."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
        with open(path, 'wb') as f:
            f.write(data)
        time.sleep(0.5)
    with open(path, 'rb') as f:
        return f.read()


def query(service, name, where, fields, geometry=False, order=''):
    """Every feature of an ArcGIS query, page by page."""
    out, offset = [], 0
    while True:
        params = {'where': where, 'outFields': fields, 'returnGeometry': 'true' if geometry else 'false',
                  'outSR': 4326, 'resultOffset': offset, 'resultRecordCount': PAGE, 'f': 'json'}
        if order:
            params['orderByFields'] = order
        data = json.loads(get(service + '/query?' + urllib.parse.urlencode(params), '%s-%05d.json' % (name, offset)))
        if 'error' in data:
            sys.exit('%s: %s' % (name, data['error']))
        feats = data.get('features', [])
        out.extend(feats)
        if len(feats) < PAGE and not data.get('exceededTransferLimit'):
            return out
        offset += len(feats)


def in_ring(lng, lat, ring):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def in_polygons(lng, lat, polygons):
    """True when the point is inside any polygon's outer ring and outside its holes."""
    for rings in polygons:
        if in_ring(lng, lat, rings[0]) and not any(in_ring(lng, lat, hole) for hole in rings[1:]):
            return True
    return False


def write(name, header, rows):
    with open(os.path.join(HERE, name), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)
    return len(rows)


def share(n, total):
    return '%.3f' % (n / total) if total else ''


def main():
    # --- neighbourhoods -----------------------------------------------------------------
    geo = json.loads(get(BOUNDARY_URL, 'neighbourhoods-%s.geojson' % BOUNDARY_COMMIT[:7]))
    hoods = []
    for f in geo['features']:
        g = f['geometry']
        polygons = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        xs = [p[0] for rings in polygons for p in rings[0]]
        ys = [p[1] for rings in polygons for p in rings[0]]
        hoods.append({'name': f['properties']['name'].strip(), 'polygons': polygons,
                      'bbox': (min(xs), min(ys), max(xs), max(ys))})
    names = [h['name'] for h in hoods]
    if len(set(names)) != len(names):
        sys.exit('Neighbourhood names are not unique.')

    def locate(lng, lat):
        """Every neighbourhood containing the point, in source-file order."""
        hits = []
        for h in hoods:
            b = h['bbox']
            if b[0] <= lng <= b[2] and b[1] <= lat <= b[3] and in_polygons(lng, lat, h['polygons']):
                hits.append(h['name'])
        return hits

    # --- names ---------------------------------------------------------------------------
    lsoa_name = {}
    for f in query(LSOA_NAMES, 'lsoa-names', "LAD22CD='%s'" % LAD_LSOA_LOOKUP, 'LSOA21CD,LSOA21NM'):
        lsoa_name[f['attributes']['LSOA21CD']] = f['attributes']['LSOA21NM']

    # --- postcodes -----------------------------------------------------------------------
    feats = query(POSTCODES, 'postcodes', "LAD26CD='%s' AND DOTERM IS NULL" % LAD_POSTCODES,
                  'PCDS,DOINTR,USRTYPIND,GRIDIND,WD26CD,LSOA21CD,MSOA21CD,LAT,LONG', order='PCDS')
    ward_codes = sorted({f['attributes']['WD26CD'] for f in feats if f['attributes'].get('WD26CD')})
    ward_name = {}
    for f in query(WARD_NAMES, 'ward-names', "WD26CD IN ('%s')" % "','".join(ward_codes), 'WD26CD,WD26NM'):
        ward_name[f['attributes']['WD26CD']] = f['attributes']['WD26NM']

    pc_rows = []
    by_lsoa = defaultdict(Counter)
    by_ward = defaultdict(Counter)
    by_hood_ward = defaultdict(Counter)
    by_hood_lsoa = defaultdict(Counter)
    by_hood_msoa = defaultdict(Counter)
    stats = Counter()
    for f in feats:
        a = f['attributes']
        lat, lng = a.get('LAT'), a.get('LONG')
        grid = str(a.get('GRIDIND') or '')
        if lat is None or lng is None or grid == '9' or not (53.0 < lat < 54.0):
            stats['no_grid_reference'] += 1
            continue
        hits = locate(lng, lat)
        hood = hits[0] if hits else ''
        stats['placed' if hood else 'outside_every_boundary'] += 1
        if len(hits) > 1:
            stats['inside_more_than_one'] += 1
        ward, lsoa = a.get('WD26CD') or '', a.get('LSOA21CD') or ''
        if lsoa and lsoa not in lsoa_name:
            stats['lsoa_not_in_sheffield_lookup'] += 1
        pc_rows.append([a['PCDS'], hood, '; '.join(hits[1:]), lsoa, a.get('MSOA21CD') or '', ward, ward_name.get(ward, ''),
                        '%.6f' % lat, '%.6f' % lng, grid, 'large' if str(a.get('USRTYPIND')) == '1' else 'small'])
        key = hood or '(outside every boundary)'
        by_lsoa[lsoa][key] += 1
        by_ward[ward][key] += 1
        by_hood_ward[key][ward] += 1
        by_hood_lsoa[key][lsoa] += 1
        by_hood_msoa[key][a.get('MSOA21CD') or ''] += 1

    n_pc = write('postcode_to_neighbourhood.csv',
                 ['postcode', 'neighbourhood', 'also_inside', 'lsoa21cd', 'msoa21cd', 'ward_code', 'ward_name',
                  'latitude', 'longitude', 'grid_quality', 'user_type'], pc_rows)

    # --- LSOA 2021 -----------------------------------------------------------------------
    centroid = {}
    codes = sorted(lsoa_name)
    for i in range(0, len(codes), 100):
        chunk = codes[i:i + 100]
        for f in query(LSOA_CENTROIDS, 'lsoa-centroids-%03d' % i, "CODE IN ('%s')" % "','".join(chunk), 'CODE', geometry=True):
            centroid[f['attributes']['CODE']] = (f['geometry']['x'], f['geometry']['y'])

    lsoa_rows, lsoa_long = [], []
    for code in codes:
        counts = by_lsoa.get(code, Counter())
        total = sum(counts.values())
        best = counts.most_common(1)[0] if counts else ('', 0)
        c = centroid.get(code)
        hits = locate(c[0], c[1]) if c else []
        lsoa_rows.append([code, lsoa_name[code], hits[0] if hits else '', best[0], total, best[1], share(best[1], total),
                          len(counts), '%.6f' % c[1] if c else '', '%.6f' % c[0] if c else ''])
        for hood, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            lsoa_long.append([code, lsoa_name[code], hood, n, share(n, total)])
        if hits and best[0] and hits[0] != best[0]:
            stats['lsoa_centroid_and_postcodes_disagree'] += 1
    n_lsoa = write('lsoa21_to_neighbourhood.csv',
                   ['lsoa21cd', 'lsoa21nm', 'neighbourhood_by_centroid', 'neighbourhood_by_postcodes', 'postcodes',
                    'postcodes_in_best_fit', 'share_in_best_fit', 'neighbourhoods_touched',
                    'centroid_latitude', 'centroid_longitude'], lsoa_rows)
    write('lsoa21_neighbourhood_shares.csv', ['lsoa21cd', 'lsoa21nm', 'neighbourhood', 'postcodes', 'share_of_lsoa'], lsoa_long)

    # --- wards ---------------------------------------------------------------------------
    ward_long = []
    for ward in sorted(by_ward, key=lambda w: ward_name.get(w, w)):
        total = sum(by_ward[ward].values())
        for hood, n in sorted(by_ward[ward].items(), key=lambda kv: (-kv[1], kv[0])):
            ward_long.append([ward, ward_name.get(ward, ''), hood, n, share(n, total), share(n, sum(by_hood_ward[hood].values()))])
    n_ward = write('ward_to_neighbourhood.csv',
                   ['ward_code', 'ward_name', 'neighbourhood', 'postcodes', 'share_of_ward', 'share_of_neighbourhood'], ward_long)

    hood_rows = []
    for name in names:
        counts = by_hood_ward.get(name, Counter())
        total = sum(counts.values())
        best = counts.most_common(1)[0] if counts else ('', 0)
        hood_rows.append([name, total, best[0], ward_name.get(best[0], ''), share(best[1], total), len(counts)])
    write('neighbourhood_to_ward.csv',
          ['neighbourhood', 'postcodes', 'best_fit_ward_code', 'best_fit_ward_name', 'share_in_best_fit_ward', 'wards_touched'], hood_rows)

    # One compact file for anything that wants to say how official areas cut a neighbourhood.
    lsoa_total = {code: sum(c.values()) for code, c in by_lsoa.items()}
    official = {}
    for name in names:
        total = sum(by_hood_ward.get(name, Counter()).values())
        lsoas = by_hood_lsoa.get(name, Counter())
        official[name] = {
            'postcodes': total,
            'wards': [{'code': w, 'name': ward_name.get(w, ''), 'share': round(n / total, 3)} for w, n in by_hood_ward.get(name, Counter()).most_common()],
            'msoas': [{'code': m, 'share': round(n / total, 3)} for m, n in by_hood_msoa.get(name, Counter()).most_common() if m],
            'lsoas': len(lsoas),
            'lsoas_wholly_inside': sum(1 for code, n in lsoas.items() if lsoa_total.get(code) == n),
        }
    with open(os.path.join(HERE, 'neighbourhood_official_areas.json'), 'w', encoding='utf-8') as f:
        json.dump({'built': time.strftime('%Y-%m-%d'), 'boundary_commit': BOUNDARY_COMMIT, 'postcodes_as_at': 'November 2026',
                   'method': 'share of live postcodes whose ONS grid reference falls in the neighbourhood', 'neighbourhoods': official}, f, separators=(',', ':'))
        f.write('\n')

    summary = {
        'built': time.strftime('%Y-%m-%d'),
        'boundary_commit': BOUNDARY_COMMIT,
        'neighbourhoods': len(hoods),
        'neighbourhoods_with_no_postcode': sorted(n for n in names if not by_hood_ward.get(n)),
        'live_sheffield_postcodes_from_ons': len(feats),
        'postcode_rows': n_pc, 'lsoa_rows': n_lsoa, 'ward_rows': n_ward, 'wards': len(by_ward),
        'lsoas_with_no_centroid': sorted(c for c in codes if c not in centroid),
        'counts': dict(sorted(stats.items())),
    }
    with open(os.path.join(HERE, 'build-summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2)
        f.write('\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
