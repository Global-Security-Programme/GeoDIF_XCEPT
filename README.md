# GeoDIF – XCEPT web maps

Interactive maps of illicit flows and security in conflict-affected borderlands
(Global Security Programme, Pembroke College, University of Oxford; XCEPT).
Built with MapLibre GL JS (open source), served by GitHub Pages.

## Layout

```
index.html                 landing page: one card per country

Afghanistan/               same layout as Somalia (maps 1 and 2) and same table format;
                           tables: afghanistan_map_unique_connections.csv, afghanistan_map_locations.csv,
                           outline.geojson = Natural Earth Afghanistan; cover.jpeg = image.jpg in black and white

Colombia/                  same layout as Somalia (maps 1 and 2); tables are the two
                           "... XCEPT.xlsx" files, outline.geojson = Natural Earth Colombia

Iraq/                      same layout as Somalia (maps 1 and 2); tables: syria-iraq-...-unique-all-info-v2-2.xlsx
                           (flows across the wider Middle East), outline.geojson = Natural Earth Iraq;
                           map 1 draws the flows as curves, like map 2

Myanmar/                   same layout as Somalia (maps 1 and 2; Golden Triangle case);
                           tables: myanmar_map_unique_connections.csv, myanmar_map_locations.csv
                           (the "...-unique-all-info" exports, renamed), outline.geojson =
                           Natural Earth Myanmar; cover.jpeg = Bagan, in black and white

Somalia/
    index.html             the country page (cover, text, the maps in frames)
    cover.jpeg             cover photo (to add)
    data/                  the country's tables (.csv) and the .geojson files made from them
                           (outline.geojson = Somalia's outer border, Natural Earth Somalia + Somaliland merged)
    map1/, map2/           one folder per map, each with its own index.html
                           (Somalia has no seizure or socioeconomic data, so only maps 1 and 2:
                            global connections, and types of illicit flows with UCDP conflict)

shared/                    used by every single country:
  basemap/                 world countries and place names (Natural Earth)
  conflict/                UCDP GED 26.1 conflict events, 2015–2025, worldwide (tiles, .pmtiles)
  fonts/                   label fonts for the maps
  images/                  logos (oxenXceptLogos.png)
  js/info.js               hover-box text
  js/conflict-layer.js     conflict heatmap of every event (maps 2 and 5)
  js/detail-basemap.js     OpenStreetMap basemap; "relief: true" adds mountains and sea depth
                           (Terrain Tiles on AWS, free; on map 1 only, so far Afghanistan)
  vendor/                  MapLibre GL JS, PMTiles reader
scripts/
  make_map_data.py              tables -> .geojson, for any country
  download_ucdp_ged.R           downloads UCDP GED 26.1 and keeps 2015–2025
  make_ucdp_events.R            one row per event -> ucdp_events_2015_2025.csv
  make_ucdp_tiles.py            csv -> shared/conflict/ucdp_events_2015_2025.pmtiles (needs tippecanoe)
```

Addresses: `global-security-programme.github.io/GeoDIF_XCEPT/<Country>/`, and each map on its own at
`…/<Country>/map1/`.

## Updating a country's data

Replace the tables in `<Country>/data/`, then from the repo root:

```
python scripts/make_map_data.py <Country>      # Somalia, Colombia, Myanmar, Iraq or Afghanistan
```

The hover boxes show the same fields, in the same order, in every country (fields a country's
table doesn't have are left out):

- Locations: Case, Location, (Geographic level), Location type, Role in illicit flows, Actors,
  Illicit flow type, (Illicit flow description), Border proximity, Within 50 km of a border,
  Within 100 km of a border. The two in brackets are only in Somalia's and Afghanistan's tables.
- Flows: Case, From, To, Illicit flow type, Illicit flow description, Mode of transport, Means of transport.

They are set at the top of `scripts/make_map_data.py` (LOCATION_FIELDS, FLOW_FIELDS); each country's
own column names are renamed to these there too. Other columns (IDs, sources, notes) stay in the tables only.

## Adding a country

1. Copy `Somalia/` to `<NewCountry>/` and put the new tables and cover photo in it.
2. Add the table names to `COUNTRIES` at the top of `scripts/make_map_data.py` and run it.
3. In each map's `index.html`, change the country settings (country outline, start view).
4. In `<NewCountry>/index.html`, change the country name and text.
5. Add a card to the landing page `index.html`.
