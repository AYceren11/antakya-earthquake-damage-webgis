# Antakya Post-Earthquake Damage Detection & Emergency Response Web GIS Portal

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![PostGIS](https://img.shields.io/badge/PostGIS-3.4-336791?logo=postgresql&logoColor=white)
![GeoServer](https://img.shields.io/badge/GeoServer-2.25.2-0092C8)
![Flask](https://img.shields.io/badge/Flask-REST_API-000000?logo=flask&logoColor=white)
![Leaflet](https://img.shields.io/badge/Leaflet-1.9-199900?logo=leaflet&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-Ready-2496ED?logo=docker&logoColor=white)

An end-to-end, **100% open-source Remote Sensing and Spatial Web GIS platform** for rapid post-earthquake building damage assessment and emergency response coordination, applied to **Hatay / Antakya Center** following the **February 6, 2023 Kahramanmaraş earthquakes**.

The system combines **multi-sensor satellite change detection** (**Sentinel-2 L2A + 0.3 m Esri Wayback VHR**), **live PostGIS spatial SQL analytics** (12 m debris impact buffers, road blockage detection, K-NN nearest emergency hub routing, and DBSCAN search-and-rescue sector clustering), and **GeoServer OGC WMS/WFS** publishing inside an interactive **Leaflet.js** decision-support portal.

---

## Interface Gallery

### 1. Live Web GIS Decision-Support Portal (Antakya Center)
Live PostGIS KPI dashboard, GeoServer dynamic `CQL_FILTER` controls, multi-sensor satellite switcher, and color-coded damage classification across **21,499 buildings**:

![Live Web GIS Portal Overview](docs/screenshots/portal_overview.png)

### 2. Interactive Before / After Earthquake Swipe (0.3 m VHR)
Split-screen curtain comparison contrasting pre-earthquake (January 2023) and post-earthquake imagery across Antakya Center (also supports live switching to GeoServer **Sentinel-2 RGB** and **Sentinel-2 SWIR** WMS layers):

![Interactive Before and After Earthquake Swipe](docs/screenshots/swipe_before_after.png)

### 3. Live PostGIS Click-to-Identify & K-NN Evacuation Route
Clicking any building queries PostGIS (`/api/identify`) in real time to return its damage probability, `ΔAlbedo`, `ΔSWIR`, and dynamically draws a **dashed K-NN evacuation vector** to the nearest field hospital or emergency hub:

![Click-to-Identify Popup and K-NN Evacuation Line](docs/screenshots/identify_knn_popup.png)

### 4. Dynamic GeoServer `CQL_FILTER`, 12 m Debris Buffers & DBSCAN Sectors
Server-side WMS filtering (`Collapsed / Heavy Damage` only) overlaid with **12 m `ST_Buffer` debris zones**, **blocked vs. open road segments (`ST_Intersects`)**, and **22 prioritized DBSCAN search-and-rescue sectors**:

![Dynamic CQL Filter, Debris Buffers and DBSCAN Sectors](docs/screenshots/cql_collapsed_debris.png)

### 5. Neighborhood-Level Multi-Sensor Classification Detail (Cebrail & Center)
Close-up alignment of **Collapsed / Heavy Damage (red)**, **Partial Damage (orange)**, and **Intact (green)** building footprints validated against 0.3 m post-earthquake imagery:

![Cebrail and Antakya Center Classification Detail](docs/screenshots/damage_detail_cebrail.png)

---

## Key Results (Antakya Center — ~4.0 km × 3.8 km AOI)

| Metric | Result | Method |
|---|---|---|
| **Total Analyzed Buildings** | `21,499` | OpenStreetMap (`15,743`) + Microsoft Global ML Footprints (`+5,756`) |
| **Collapsed / Heavy Damage** | `5,272` (`24.5%`) | Multi-Sensor Fusion Score `≥ 45%` |
| **Partial Damage** | `4,490` (`20.9%`) | Multi-Sensor Fusion Score `30% – 45%` |
| **Intact / Minor Damage** | `11,737` (`54.6%`) | Multi-Sensor Fusion Score `< 30%` |
| **Debris-Blocked Road Network** | `1,446 / 2,016` (`284.59 km`) | PostGIS `ST_Buffer(12m)` × `ST_Intersects` |
| **Avg. Nearest Emergency Hub Distance** | `262.5 m` | PostGIS `CROSS JOIN LATERAL` + GIST K-NN (`<->`) |
| **Priority Search-and-Rescue Sectors** | `22` Sectors | PostGIS `ST_ClusterDBSCAN(eps=75m, minpoints=25)` |
| **Independent HOTOSM Validation** | `624 / 795` (**`78.5%`**) | Recall on crowd-verified destroyed building ground truth |

---

## System Architecture

```text
[1. Open Geospatial Data Sources]
  Sentinel-2 L2A (AWS COG) + 0.3m Esri Wayback + OpenStreetMap API + Microsoft ML Footprints
          │
          ▼
[2. Python Remote Sensing Pipeline]  (scripts/expand_antakya_aoi.py → pipeline_01_spectral_and_load_postgis.py)
  Median/MAD Radiometric Normalization → ΔAlbedo / ΔSWIR / 6-Band CVA + Parallax-Invariant VHR Fusion
          │
          ▼
[3. PostgreSQL 16 + PostGIS 3.4 (Docker :5433)]  (sql/init_postgis.sql + postgis_spatial_analysis.sql)
  EPSG:32636 (UTM 36N) + GIST Indexes → ST_Buffer(12m) → ST_Intersects → K-NN (<->) → ST_ClusterDBSCAN
          │                                                    │
          ▼                                                    ▼
[4. GeoServer 2.25.2 (Docker :8080)]                   [5a. Flask REST API (:5050)]
  5 Vector WMS/WFS + 5 Raster WMS + 6 SLDs              /api/health, /api/stats, /api/identify, /api/search
          │                                                    │
          └──────────────────────────┬─────────────────────────┘
                                     ▼
                    [5b. Leaflet.js Interactive Web GIS Portal (app/static/index.html)]
```

---

## Open Data Sources

| Data Layer | Source | Resolution / Coverage |
|---|---|---|
| **Multispectral Satellite (Pre & Post)** | ESA Copernicus Sentinel-2 L2A (AWS Public COG Archive) | `2023-01-25` & `2023-02-09` — 10 m (`B02,B03,B04,B08,TCI`) & 20 m (`B11,B12`) |
| **Very High Resolution Imagery (VHR)** | Esri World Imagery Wayback (`11475` / `37965`) | 0.3 m pre- & post-earthquake structural change & swipe verification |
| **Buildings, Roads & Emergency POIs** | OpenStreetMap API v0.6 | `15,743` buildings (including `destroyed:building` recovery), `2,016` roads, `77` facilities |
| **Missing Building Footprints** | Microsoft Global ML Building Footprints (`QuadKey 122112011`) | `+5,756` non-overlapping ML building polygons filling OSM gaps |

---

## Methodology

### 1. Multi-Sensor Building Damage Scoring
1. **Radiometric Normalization:** Band-wise **Median / MAD** normalization aligns post-earthquake imagery to pre-earthquake radiometry, removing winter haze and solar-angle drift (`-27%` blue-band bias between Jan 25 and Feb 9).
2. **Sentinel-2 Spectral Change (`25%` weight):**
   - Broadband Albedo: `Albedo = 0.356·B2 + 0.130·B4 + 0.373·B8 + 0.085·B11 + 0.072·B12`
   - `ΔAlbedo`, `ΔSWIR (B11–B12)` (sensitive to crushed concrete/lime rubble dust), and 6-band **Change Vector Analysis (CVA)** aggregated per building footprint via vectorized rasterization (`rasterio.features.rasterize` + `np.bincount`, `< 1 s` for `21,499` polygons).
3. **Parallax-Invariant 0.3 m VHR Structural Change (`75%` weight):**
   - Avoids pixel-exact off-nadir building-lean false positives by combining roof **Sobel edge-density loss** (`36%`), polygon mean **RGB color shift** (`30%`), `3×3` smoothed color difference (`22%`), and brightness jump (`12%`).
4. **Fusion & Thresholding:** `Final Score = 0.75 · VHR + 0.25 · S2` (`≥ 45%` Collapsed/Heavy, `30%–45%` Partial, `< 30%` Intact).

### 2. PostGIS Spatial SQL Analytics ([sql/postgis_spatial_analysis.sql](sql/postgis_spatial_analysis.sql))
All metric computations run in **UTM Zone 36N (`EPSG:32636`)** using **GIST** spatial indexes and **Materialized Views**, then project to **WGS84 (`EPSG:4326`)** for GeoServer OGC publishing:
- `ST_Buffer(geom, 12.0)` — Generates 12 m collapse debris impact envelopes around heavily damaged structures.
- `ST_Intersects` & `ST_Length` — Flags obstructed road segments intersecting debris zones and computes total blocked length (`km`).
- `CROSS JOIN LATERAL ... ORDER BY b.geom <-> t.geom LIMIT 1` — Computes exact K-NN nearest emergency facility and evacuation distance (`m`) per building.
- `ST_ClusterDBSCAN(eps := 75, minpoints := 25)` & `ST_ConvexHull` — Groups high-density collapse zones into prioritized search-and-rescue operational sectors.

---

## Portal Capabilities

- **Interactive Before / After Swipe:** Smooth split-screen curtain supporting `0.3m VHR`, `Sentinel-2 RGB`, and `Sentinel-2 SWIR` layers.
- **Server-Side GeoServer `CQL_FILTER`:** Instant WMS filtering by damage severity without reloading vector geometries in the browser.
- **Live Click-to-Identify (`/api/identify`):** Displays building spectral metrics and renders the live PostGIS K-NN evacuation polyline to the nearest hospital/hub.
- **Live Building & Street Search (`/api/search`):** Queries PostGIS directly by OSM ID, building name, or street name with fly-to highlighting.
- **DBSCAN Sector Quick Navigation:** One-click fly-to focus across all 22 priority search-and-rescue sectors.
- **Dynamic Raster & Overlay Controls:** `ΔAlbedo` heatmap opacity slider and toggleable `12 m Debris Impact Buffers`, road status, and WFS emergency POIs.

---

## Getting Started

### Prerequisites
- **Docker Desktop** (Docker Compose v2)
- **Python 3.11+**

### 1. Install Python Dependencies
```powershell
pip install -r requirements.txt
```

### 2. Download Raw Open Data (First Run Only)
Automatically fetches Sentinel-2 L2A (AWS COG), OpenStreetMap vectors, and Microsoft Global ML Building Footprints for Antakya:
```powershell
python scripts\expand_antakya_aoi.py
```

### 3. Launch the Full Stack with One Command
With Docker Desktop running:
```powershell
.\run_project.ps1
```
This script automatically executes:
1. `docker compose up -d` — Starts **PostGIS (`5433`)** and **GeoServer (`8080`)**.
2. `scripts/pipeline_01_spectral_and_load_postgis.py` — Runs multi-sensor damage detection, loads `21,499` buildings into PostGIS, and executes all spatial SQL materialized views.
3. `scripts/pipeline_02_publish_geoserver.py` — Publishes the `antakya_gis` workspace, PostGIS DataStore, 6 SLD styles, 5 vector WMS/WFS layers, and 5 GeoTIFF WMS raster layers via GeoServer REST API.
4. `app/server.py` — Starts the live Web GIS portal at **`http://localhost:5050`**.

> **Subsequent Launches:** Because PostGIS and GeoServer persist all data in Docker volumes, later runs only require `docker compose up -d` followed by `python app\server.py`.

### Service Endpoints
- **Live Web GIS Portal:** `http://localhost:5050`
- **GeoServer Admin UI:** `http://localhost:8080/geoserver/web/` (`admin` / `geoserver`)
- **OGC WMS GetCapabilities:** `http://localhost:8080/geoserver/antakya_gis/wms?service=WMS&version=1.3.0&request=GetCapabilities`
- **PostGIS Database:** `localhost:5433` — DB: `antakya_gis` (`gis_admin` / `antakya2023`)

---

## Project Structure

```text
├── app/
│   ├── server.py                                # Flask REST API & live PostGIS endpoints (:5050)
│   └── static/index.html                        # Leaflet.js Web GIS decision-support interface
├── data/processed/
│   └── *.sld                                    # GeoServer SLD styling rules (6 stylesheets)
├── docs/screenshots/                            # Live Web GIS portal screenshots
├── scripts/
│   ├── expand_antakya_aoi.py                    # Sentinel-2, OSM & Microsoft ML data downloader
│   ├── pipeline_01_spectral_and_load_postgis.py # Multi-sensor fusion & PostGIS SQL loader
│   └── pipeline_02_publish_geoserver.py         # GeoServer REST API automated publisher
├── sql/
│   ├── init_postgis.sql                         # PostGIS schema & GIST spatial indexes
│   └── postgis_spatial_analysis.sql             # ST_Buffer, ST_Intersects, K-NN & DBSCAN SQL
├── docker-compose.yml                           # PostgreSQL 16/PostGIS 3.4 + GeoServer 2.25.2
├── requirements.txt                             # Python dependencies
└── run_project.ps1                              # End-to-end startup script
```

---

## Author
**Ayşe Ceren Şenel** — Computer Engineering, Ankara University
