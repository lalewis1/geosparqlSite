# GeoSPARQL search

A single-page spatial search tool with a map, configurable SPARQL queries, and raw Turtle resource details. No predefined datasets or geometries.

## Run locally

Requires Python 3; no Python packages are needed.

```sh
python3 server.py
```

Open **http://localhost:8000**. If another server is using port 8000, stop it or choose another port:

```sh
python3 server.py --port 8080
```

With [go-task](https://taskfile.dev/) installed:

```sh
task                       # Start on port 8000
task serve PORT=8080        # Use a different port
```

OpenLayers loads from jsDelivr and map tiles load from OpenStreetMap, so internet access is needed for the map.

## Search

1. Enter a SPARQL endpoint in the settings panel.
2. Choose a query type, relationship, and result row limit.
3. Draw a rectangle using **Draw rectangle** or **Shift + drag**. Finishing a rectangle automatically searches.
4. Alternatively, select **Use map view**, then click **Search**.
5. Click a map feature or result to run `DESCRIBE` and view its raw Turtle response. Repeated clicks cycle through overlapping resources.

Drag normally to pan. **Fit results** frames returned geometries. Continent buttons provide quick navigation; the initial map view is Australia. Web Mercator cannot display the poles.

## Query modes

| Mode | Approach |
| --- | --- |
| GeoSPARQL filter functions | Evaluates `geof:` functions against WKT literals. Supports custom resource-to-geometry paths. |
| Jena spatial property function | Uses `spatial:intersectBox`; requires a compatible Jena spatial index and standard geometry pathways. |
| Lucene spatial index | Uses the `luc:query` extension with `s_intersects`. Requires a compatible configured index, not generic Jena text search. |
| GeoSPARQL relationship predicate | Uses `geo:` predicates with a WKT object, as supported by Jena query rewriting. |
| QLever GeoSPARQL filter | Supplies the area through `VALUES` and compares two distinct geometry variables. |
| QLever spatial search SERVICE | Uses QLever’s local `qlss:` spatial-search extension with `libspatialjoin`. |

Available relationships depend on the mode. QLever modes include Covers but not Disjoint. QLever SERVICE implements Within by reversing Contains. Endpoint versions and configuration determine which operations actually work.

Geometry retrieval defaults to `geo:hasGeometry` followed by `geo:asWKT`. Where supported, supply a custom SPARQL property path using the `geo:` prefix or full IRIs. Lucene provides a separate complete **Resource → WKT path**, defaulting to `geo:hasGeometry/geo:asWKT`; this controls map display, not which resources the index matches.

Expand **Generated SPARQL** to inspect or copy the query. Limits apply to result rows, not necessarily distinct resources. Indexed hits without retrievable WKT remain in the result list. Unsupported, invalid, or empty geometries are reported and skipped on the map. Display supports unqualified WKT/CRS84, EPSG:4326 with its latitude–longitude axis order, and EPSG:3857.

## Localhost proxy and CORS

The page automatically detects `server.py`. Cross-origin localhost endpoints, such as `http://localhost:3000/sparql`, are queried through its server-side proxy for both searches and DESCRIBE. The settings panel shows the active connection mode.

Other endpoints are queried directly by the browser and must allow CORS when cross-origin. If served using ordinary static hosting or `python3 -m http.server`, no proxy is available: a localhost endpoint on another port must explicitly allow CORS. HTTPS pages may also block direct HTTP endpoint requests.

The Python server:

- Binds to `127.0.0.1` and serves only the page and proxy routes.
- Accepts HTTP(S) loopback targets only; `localhost` targets use `127.0.0.1`. Use an explicit `[::1]` endpoint for IPv6-only services.
- Checks the request origin and a page-issued proxy token.
- Does not follow redirects or proxy to its own port.
- Uses a 60-second upstream socket timeout, a 2 MiB request limit, and a 32 MiB response limit.
- Does not forward browser cookies or support credentials embedded in endpoint URLs.

This is a local development server, not a production reverse proxy. Cancelling a browser request does not guarantee cancellation of the endpoint’s query execution.

## Tabs, persistence, and appearance

Use **Add**, **Rename**, and **Remove** to manage endpoint workspace tabs. Each tab saves its own endpoint, query settings, search area, map view, panel sizes, and search results in browser local storage. Switching tabs cancels pending browser requests.

Cached results restore without rerunning the search and show their original timestamp and request timing. Click **Search** to refresh them. DESCRIBE responses are fetched on selection rather than cached. **Clear** removes the current area and results; removing a tab deletes its saved workspace.

Storage belongs to the page’s origin: changing its hostname or port uses a different store. Results can exhaust browser storage; a warning appears if saving fails. Clear results in other tabs or reduce row limits to free space. Stored endpoint URLs, settings, and results are not encrypted; avoid putting secrets in URLs. Clearing browser site data removes saved workspaces.

Drag panel dividers to resize them, use arrow keys when a divider is focused, or double-click to reset. Narrow screens use a stacked layout. The **System / Light / Dark** selector remembers a global preference; dark mode uses a dark grayscale basemap while retaining colored result overlays.

Request timings measure browser elapsed time, including transfer, response parsing, and any proxy overhead—not endpoint execution time alone.

## Files

- `index.html` — interface, query generation, map, and browser persistence.
- `server.py` — local static server and loopback SPARQL proxy.
- `Taskfile.yaml` — optional go-task startup commands.
- `GeoSPARQL support - QLever Documentation.html` and its `_files/` directory — saved reference documentation, not runtime dependencies.
