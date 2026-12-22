# Sheffield neighbourhood lookups

Lookups from postcodes, 2021 LSOAs and council wards to the 147 community-drawn Sheffield neighbourhoods.

The neighbourhood boundaries were drawn and named by people who live in Sheffield, and brought together by Citizen Network and Data for Action. They are published at [tomcwxyz/sheffield-neighbourhoods-boundaries](https://github.com/tomcwxyz/sheffield-neighbourhoods-boundaries) under CC BY 4.0. That repository holds the shapes. This one adds the tables that let you join other data to them: a postcode, a census area or a ward goes in, a neighbourhood comes out.

I built these for [Sheffield Events](https://sheff.events/areas/), which uses the same boundaries. They are offered back in case they save somebody else the work.

Built on 21 December 2026 from boundary file version `946d748` (16 December 2025).

## What is here

| File | Rows | One row is |
|---|---|---|
| `postcode_to_neighbourhood.csv` | 11,835 | A live Sheffield postcode and the neighbourhood its grid reference falls in |
| `lsoa21_to_neighbourhood.csv` | 343 | A 2021 LSOA and its best fit neighbourhood, by two methods |
| `lsoa21_neighbourhood_shares.csv` | 777 | An LSOA and one neighbourhood it touches, with the share of its postcodes there |
| `ward_to_neighbourhood.csv` | 244 | A ward and one neighbourhood it touches, with shares in both directions |
| `neighbourhood_to_ward.csv` | 147 | A neighbourhood and its best fit ward |
| `neighbourhood_official_areas.json` | 147 | A neighbourhood with every ward and MSOA that cuts it, and how many LSOAs it touches |
| `build-summary.json` | | Counts from the last build |
| `build.py` | | The script that makes all of the above |

Neighbourhood names are exactly as they appear in the boundary file, so they join straight back to it.

## How it works

1. Every live postcode in Sheffield is taken from the ONS Postcode Directory with its grid reference point.
2. Each point is tested against the 147 polygons. The postcode belongs to the neighbourhood that contains it.
3. The LSOA and ward tables are counts of those postcodes. If 31 of an LSOA's 34 postcodes fall in Greenhill, its best fit is Greenhill with a share of 0.912.

The LSOA table also gives a second answer, `neighbourhood_by_centroid`: the neighbourhood that contains the ONS population-weighted centre of the LSOA. That is the usual way to fit census figures to other shapes, so both are there for you to choose from.

## What the build found

- **16 postcodes sit outside every boundary.** They are left blank, not forced into the nearest neighbourhood: S11 7TW, S11 7TY, S3 8SE, S35 0BS, S35 0BT, S35 0BX, S35 0BY, S35 0ES, S35 0ET, S35 0EU, S35 0EW, S35 0EX, S36 3ZA, S36 4GX, S36 4GZ and S6 6GL.
- **Nine of those, the S35 0B and S35 0E postcodes, are in LSOA E01007421,** which is not in the 2022 list of Sheffield LSOAs. The current directory places them in Sheffield's Stocksbridge and Upper Don ward. They are in the postcode table but have no row in the LSOA tables.
- **No postcode point falls inside more than one neighbourhood.** The `also_inside` column is there in case a later version of the boundaries overlaps.
- **Every neighbourhood contains at least one postcode.** Four have fewer than ten: Dungworth, Hill Top, Midhopestones and Ringinglow.
- **104 of the 343 LSOAs sit wholly inside one neighbourhood.** For the rest, the middle LSOA has 84% of its postcodes in its best fit neighbourhood.
- **The two LSOA methods disagree for 27 LSOAs.** Two LSOAs have a centre that falls outside every boundary.
- **70 of the 147 neighbourhoods sit wholly inside one ward.** The other 77 cross a ward line.

## Limits

- A postcode is a point here, not an area. A postcode whose addresses straddle a boundary is counted on one side only.
- Shares are shares of postcodes, not of people or homes. A postcode can be one house or a block of flats. 636 of the postcodes are large user postcodes, which belong to a single organisation; they are marked in `user_type` so you can leave them out.
- 25 postcodes have a grid reference that ONS marks as less exact than the rest (`grid_quality` other than 1).
- Postcodes change. This is a snapshot of the directory as at November 2026.
- The boundaries are, in their makers' words, not "the final answer". If a boundary moves, these tables need rebuilding.
- Sheffield's district code differs between sources: E08000039 in the current postcode directory and E08000019 in the 2022 LSOA lookup. Both are Sheffield. The script uses each where it applies.

## Sources and licences

| Used for | Source | Licence |
|---|---|---|
| Neighbourhood boundaries | [Sheffield neighbourhoods boundaries](https://github.com/tomcwxyz/sheffield-neighbourhoods-boundaries), Data for Action, commit `946d748` | CC BY 4.0 |
| Postcodes, their points, wards and LSOAs | [ONS Postcode Directory, latest centroids](https://www.arcgis.com/home/item.html?id=729f9e1900944180a38d8a9f8e604e77), as at November 2026 | Open Government Licence v3.0 |
| Ward names | ONS Wards (May 2026) names and codes | Open Government Licence v3.0 |
| LSOA names | ONS LSOA (2011) to LSOA (2021) to Local Authority District (2022) lookup, version 5 | Open Government Licence v3.0 |
| LSOA centres | [ONS 2021 LSOA population-weighted centroids](https://www.data.gov.uk/dataset/fd25915d-e22e-4de5-b868-a7c69d20c2de/2021-lower-layer-super-output-area-population-weighted-centroid1) | Open Government Licence v3.0 |

The ONS terms are at [ons.gov.uk/methodology/geography/licences](https://www.ons.gov.uk/methodology/geography/licences). No Northern Ireland postcodes are used.

## Using these tables

The lookups are licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). You can share and adapt them for any purpose with credit. See `LICENCE.md` for the credit lines to carry, which include the ones the sources ask for.

## Rebuilding

```bash
python3 build.py
```

It needs Python 3 and nothing else. Downloads are kept in `cache/`; delete that folder to fetch fresh copies. The script asks for about fifteen small files and waits between requests.

## Corrections

If a row is wrong, the cause is one of three things: the boundary, the postcode's grid reference, or my method. Tell me which postcode or area and what you expected, and I will check all three.
