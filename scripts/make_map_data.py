"""
Turn a country's three GeoDIF tables into the GeoJSON files its maps read.

  <connections table> -> connections_unique.geojson   (flows: maps 1-5)
  <locations table>   -> locations.geojson            (locations: maps 2, 5)
  <seizures table>    -> seizures.geojson             (seizures: maps 3-5; optional)

The hover boxes show the same fields, in the same order, in every country:
LOCATION_FIELDS and FLOW_FIELDS below. Each country's own column names are
renamed to these ("rename" in COUNTRIES); a field a country's table does not
have is left out of its hover boxes (e.g. Actors for Myanmar). Other columns
(IDs, sources, notes...) are not copied into the map files.
Values are tidied the same way everywhere: Yes/No, several values separated
by commas ("drugs, weapons"), accents repaired.
Extra fields, for the maps only (not shown in the hover boxes):
  "_type" = the flow type in lower case: the maps colour by it.
  "_loc"  = the location type reduced to one of three, for the dot size:
            "trafficking hub", "insufficient geographical accuracy" or "single-flow site"
            (cells like "trafficking hub; route location" count as a hub).
            Older tables (Colombia, Myanmar, Iraq: "old_terms") use other words, recoded
            here, in "_loc" and in the hover box alike (see OLD_TERMS):
              empty -> "insufficient geographical accuracy" (not drawn on map 2)
              "trafficking location" -> "single-flow site"
              "trafficking hub" -> "trafficking hub"
  "_level" (flows only) = "national" if BOTH ends of the flow are locations whose
            "Geographic level" is "country" in the locations table, otherwise
            "subnational" (at least one end at state/province or locality level).
            The ends are found by name: "From"/"To" = "Location" (case and spaces ignored).

Run from the repo root, naming the country folder:
    python scripts/make_map_data.py Somalia      (or Colombia, Myanmar, Iraq, Afghanistan)
Needs: openpyxl, only for .xlsx tables  (uv pip install openpyxl)

To add a country: put its tables in <Country>/data/ and add one entry to COUNTRIES.
"""
import csv
import json
import sys

# I. What the hover boxes show, in this order, for every country -------------
LOCATION_FIELDS = ["Case", "Location", "Geographic level", "Location type", "Role in illicit flows",
                   "Actors", "Illicit flow type", "Illicit flow description",
                   "Border proximity", "Within 50 km of a border", "Within 100 km of a border"]
FLOW_FIELDS     = ["Case", "From", "To", "Illicit flow type", "Illicit flow description",
                   "Mode of transport", "Means of transport"]
# (Only the locations tables of Somalia and Afghanistan have "Geographic level" and "Illicit flow description".)

# Column names used by the Myanmar and Iraq tables ("...-unique-all-info" format)
ALL_INFO_NAMES = {"case": "Case", "flow_type": "Illicit flow type",
                  "flow_specific": "Illicit flow description",
                  "transportation_mode": "Mode of transport",
                  "transportation_specific": "Means of transport",
                  "from_location": "From", "from_lat": "from_latitude", "from_lon": "From_longitude",
                  "to_location": "To", "to_lat": "to_latitude", "to_lon": "to_longitude",
                  "location": "Location", "lat": "latitude", "lon": "longitude",
                  "location_category": "Location type",
                  "location_role": "Role in illicit flows",
                  "location_actors": "Actors",
                  "border_proximity": "Border proximity",
                  "border_proximity_50km": "Within 50 km of a border",
                  "border_proximity_100km": "Within 100 km of a border"}

# II. Countries: the input tables of each (.csv or .xlsx) ---------------------
COUNTRIES = {
    "Somalia":   {"connections": "somalia_map_unique_connections.csv",
                  "locations":   "somalia_map_locations.csv"},      # no seizures table for Somalia
    # Colombia's tables use other column names: "rename" maps them to the names above
    # (upper/lower case ignored). They have no "Geographic level" column, so a location
    # whose name has no comma ("Brazil", "Central America") counts as country level:
    # see "level_from_name".
    "Colombia":  {"connections": "Colombia Unique Connections XCEPT.xlsx",
                  "locations":   "Colombia Locations XCEPT.xlsx",
                  "rename": {"case": "Case", "location": "Location", "lat": "latitude", "lon": "longitude",
                             "illicit flow type": "Illicit flow type",
                             "location type": "Location type", "role in illicit flows": "Role in illicit flows",
                             "border proximity": "Border proximity",
                             "within 50km of a border": "Within 50 km of a border",
                             "within 100km of a border": "Within 100 km of a border",
                             "from_lat": "from_latitude", "from_lon": "From_longitude",
                             "to_lat": "to_latitude", "to_lon": "to_longitude",
                             "flow_specific": "Illicit flow description"},
                  "level_from_name": True, "old_terms": True},
    # Myanmar (Golden Triangle case): the "...-unique-all-info" tables, with their own column
    # names, renamed to the ones above. No "Geographic level" column either (see Colombia).
    # Old location categories, recoded (see OLD_TERMS): "trafficking hub" -> dot;
    # "trafficking location" -> single-flow site ("X"); empty -> insufficient
    # geographical accuracy (not drawn).
    # Rows with an empty From or To (one-ended records) have no line and are skipped.
    "Myanmar":   {"connections": "myanmar_map_unique_connections.csv",
                  "locations":   "myanmar_map_locations.csv",
                  "rename": ALL_INFO_NAMES,
                  "level_from_name": True, "old_terms": True},
    # Iraq ("Middle East" case: Syria, Iraq and their neighbours): same table format as Myanmar.
    # No "Geographic level" column either (see Colombia).
    "Iraq":      {"connections": "syria-iraq-connections-unique-all-info-v2-2.xlsx",
                  "locations":   "syria-iraq-locations-unique-all-info-v2-2.xlsx",
                  "rename": ALL_INFO_NAMES,
                  "level_from_name": True, "old_terms": True},
    # Afghanistan: same table format and column names as Somalia, so nothing to rename
    "Afghanistan": {"connections": "afghanistan_map_unique_connections.csv",
                    "locations":   "afghanistan_map_locations.csv"},   # no seizures table
}
RENAME = {}              # column names of the country being run (set in V. Run)
LEVEL_FROM_NAME = False
OLD_TERMS = False

# The older tables' "Location type" words -> the current ones (for "old_terms" countries)
OLD_LOCATION_TERMS = {"":                     "insufficient geographical accuracy",
                      "trafficking location": "single-flow site",
                      "trafficking hub":      "trafficking hub"}

# III. Helpers ----------------------------------------------------------------
def read_csv(path):
    """CSV as a list of dicts. Works for UTF-8 files and for Excel's Windows encoding."""
    raw = open(path, "rb").read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    rows = [r for r in csv.DictReader(text.splitlines()) if any((v or "").strip() for v in r.values())]
    return [{column_name(k): v for k, v in r.items() if column_name(k)} for r in rows]

def column_name(name):
    """Column name as the maps expect it. Tables saved from R (write.csv) write
    "Location.type" for "Location type" and add an unnamed row-number column:
    dots become spaces, and the unnamed column is dropped (empty name)."""
    return (name or "").strip().replace(".", " ")

def read_xlsx(path):
    """First sheet as a list of dicts, skipping empty rows."""
    import openpyxl
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
    rows = [r for r in ws.iter_rows(values_only=True) if any(v not in (None, "") for v in r)]
    header = [str(h).strip() for h in rows[0]]
    return [dict(zip(header, r)) for r in rows[1:]]

def read_table(path):
    rows = read_csv(path) if path.lower().endswith(".csv") else read_xlsx(path)
    return [{RENAME.get(k.lower(), k): v for k, v in r.items()} for r in rows]

def fix_text(text):
    """Repair accents garbled by a wrong encoding: "CuraÃ§ao" -> "Curaçao", "â€“" -> "–"."""
    if "Ã" in text or "â€" in text:
        try:
            return text.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return text

def is_country_level(name):
    """Without a "Geographic level" column: a name with no comma is a country or a region."""
    return "," not in clean("", name)

YES_NO_COLUMNS = {"Border proximity", "Within 50 km of a border", "Within 100 km of a border"}

def clean(col, value):
    """Text for the hover box: no hard spaces, 0/1 shown as No/Yes, empty or R's "NA" -> ''."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    value = fix_text(str(value).replace("\xa0", " ").strip())
    if value == "NA":
        return ""
    if col in YES_NO_COLUMNS and value in ("0", "1"):
        return "Yes" if value == "1" else "No"
    if col in YES_NO_COLUMNS and value.lower() in ("yes", "no"):
        return value.capitalize()
    return value.replace("; ", ", ").replace(";", ", ")   # several values: "drugs; weapons" -> "drugs, weapons"

def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def get(row, name):
    """Column value, ignoring upper/lower case in the column name
    (Colombia writes from_latitude and From_longitude, Costa Rica From_latitude)."""
    for k, v in row.items():
        if k.lower() == name.lower():
            return v
    return None

def write(features, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features}, f, ensure_ascii=False)
    print(f"{len(features):4d} features -> {path}")

def location_class(value):
    """One of three location classes from a "Location type" cell that may list several."""
    v = value.lower()
    if "trafficking hub" in v:
        return "trafficking hub"
    if "insufficient geographical accuracy" in v:
        return "insufficient geographical accuracy"
    return "single-flow site"

def shown(row, fields):
    """The hover-box fields of one row, in the standard order (those the table has)."""
    have = {k.lower(): k for k in row}
    return {f: clean(f, row[have[f.lower()]]) for f in fields if f.lower() in have}

# IV. Points: locations and seizures ----------------------------------------
def points(src, out):
    features, skipped = [], []
    for row in read_table(src):
        lon, lat = number(get(row, "longitude")), number(get(row, "latitude"))
        if None in (lon, lat):
            skipped.append(row); continue
        props = shown(row, LOCATION_FIELDS)
        props["_type"] = clean("", get(row, "Illicit flow type")).lower()
        loc_type = clean("", get(row, "Location type"))
        if OLD_TERMS:                                  # older tables: recode to the current words
            if loc_type.lower() not in OLD_LOCATION_TERMS:
                sys.exit(f'Unknown "Location type" {loc_type!r} for {props.get("Location")!r}: add it to OLD_LOCATION_TERMS')
            loc_type = OLD_LOCATION_TERMS[loc_type.lower()]
            if "Location type" in props:
                props["Location type"] = loc_type      # the hover box shows the current word too
        props["_loc"] = location_class(loc_type)
        features.append({"type": "Feature", "properties": props,
                         "geometry": {"type": "Point", "coordinates": [lon, lat]}})
    write(features, out)
    if skipped:
        print("     skipped (no coordinates):", [clean("", next(iter(r.values()))) for r in skipped])

# V. Lines: connections -------------------------------------------------------
COORDS = ("from_latitude", "from_longitude", "to_latitude", "to_longitude")
APPROX = "insufficient geographical accuracy"

def name_key(value):
    """Place name for matching From/To with Location: lower case, single spaces."""
    return " ".join(clean("", value).lower().split())

def approx_places(locations_src):
    """Names of all country-level locations ("Geographic level" = country),
    and the names of all locations (to spot From/To names missing from the table)."""
    rows = read_table(locations_src)
    if LEVEL_FROM_NAME:
        approx = {name_key(r.get("Location")) for r in rows if is_country_level(r.get("Location"))}
    else:
        approx = {name_key(r.get("Location")) for r in rows if clean("", r.get("Geographic level")).lower() == "country"}
    every = {name_key(r.get("Location")) for r in rows}
    return approx, every

def connections(src, out, approx=frozenset(), every=None):
    features, skipped, missing = [], [], set()
    for row in read_table(src):
        a = (number(get(row, "From_longitude")), number(get(row, "From_latitude")))
        b = (number(get(row, "To_longitude")), number(get(row, "To_latitude")))
        if None in a or None in b:
            skipped.append(f'{clean("", row.get("From"))} -> {clean("", row.get("To")) or "(no To)"}'); continue
        props = shown(row, FLOW_FIELDS)
        props["_type"] = props["Illicit flow type"].lower()
        ends = [name_key(props["From"]), name_key(props["To"])]
        props["_level"] = "national" if all(e in approx for e in ends) else "subnational"
        if every is not None:
            missing.update(props[k] for k, e in zip(("From", "To"), ends) if e not in every)
        features.append({"type": "Feature", "properties": props,
                         "geometry": {"type": "LineString", "coordinates": [list(a), list(b)]}})
    write(features, out)
    levels = [f["properties"]["_level"] for f in features]
    print(f"     national: {levels.count('national')}, subnational: {levels.count('subnational')}")
    if missing:
        print("     WARNING - not in the locations table (counted as subnational):", "; ".join(sorted(missing)))
    if skipped:
        print(f"     skipped {len(skipped)} rows (missing coordinates, e.g. no From or no To):",
              "; ".join(skipped[:10]) + (" ..." if len(skipped) > 10 else ""))

# VI. Run ----------------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COUNTRIES:
        sys.exit("Usage: python scripts/make_map_data.py <country>   (one of: " + ", ".join(COUNTRIES) + ")")
    country = sys.argv[1]
    files = COUNTRIES[country]
    RENAME = {k.lower(): v for k, v in files.get("rename", {}).items()}
    LEVEL_FROM_NAME = files.get("level_from_name", False)
    OLD_TERMS = files.get("old_terms", False)
    data = f"{country}/data/"
    approx, every = approx_places(data + files["locations"])
    connections(data + files["connections"], data + "connections_unique.geojson", approx, every)
    points(data + files["locations"], data + "locations.geojson")
    if "seizures" in files:                      # optional: not every country has seizure data
        points(data + files["seizures"], data + "seizures.geojson")
