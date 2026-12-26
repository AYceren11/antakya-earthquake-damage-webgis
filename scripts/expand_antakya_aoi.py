"""
BLM4559 UZAKTAN ALGILAMA - GENISLETILMIS ANTAKYA MERKEZ AOI VERI HAZIRLAMA BETIGI
Yeni Calisma Alani (AOI): [36.138, 36.188, 36.182, 36.222] (~4.0 km x 3.8 km)
Kapsanan Mahalleler: Antakya Merkez, Cebrail, Emek, Esenlik, Armutlu, Akevler, Aksaray,
General Sukru Kanatli, Kurtulus Caddesi, Kucukdalyan.

Adim 1: Sentinel-2 L2A (25 Oca 2023 & 9 Sub 2023) genis pencere indirme (AWS COG)
Adim 2: OSM (bina + destroyed:building + yol + acil tesis) Overpass API indirme
Adim 3: Microsoft Global ML Building Footprints (QuadKey 122112011) eksik bina tamamlama
Adim 4: GeoServer icin seffaf RGBA (EPSG:3857) Sentinel-2 RGB & SWIR GeoTIFF uretimi
"""

import os
import gzip
import json
import requests
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from rasterio.warp import calculate_default_transform, reproject, Resampling
from pyproj import Transformer
import geopandas as gpd
from shapely.geometry import Polygon, LineString, Point, shape, box

# Genisletilmis Antakya Merkez AOI [min_lon, min_lat, max_lon, max_lat]
AOI = (36.138, 36.188, 36.182, 36.222)
SAT_AOI = (36.134, 36.184, 36.186, 36.226)  # Rasterda hafif kenar payi
AOI_BOX = box(*AOI)

S2_BASE = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/36/S/YF"
SCENES = {
    "pre_20230125": f"{S2_BASE}/2023/1/S2B_36SYF_20230125_0_L2A",
    "post_20230209": f"{S2_BASE}/2023/2/S2A_36SYF_20230209_0_L2A",
}
BANDS = ["B02", "B03", "B04", "B08", "B11", "B12", "TCI"]

SAT_DIR = "data/raw/satellite"
OSM_DIR = "data/raw/osm"
PROC_DIR = "data/processed"
MS_URL = (
    "https://minedbuildings.z5.web.core.windows.net/global-buildings/2026-02-03/"
    "global-buildings.geojsonl/RegionName=Turkey/quadkey=122112011/"
    "part-00002-4feead82-d499-422b-94cb-c036c212127a.c000.csv.gz"
)
MS_CACHE_GZ = f"{OSM_DIR}/ms_buildings_122112011.geojsonl.gz"


def fetch_wide_sentinel2():
    print("\n=== 1. GENISLETILMIS SENTINEL-2 L2A (AWS COG) INDIRILIYOR ===")
    os.makedirs(SAT_DIR, exist_ok=True)
    for label, base_url in SCENES.items():
        print(f"  Sahne: {label}")
        for b in BANDS:
            remote = f"{base_url}/{b}.tif"
            out_p = f"{SAT_DIR}/{label}_{b}.tif"
            with rasterio.open(remote) as src:
                tr = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
                x0, y0 = tr.transform(SAT_AOI[0], SAT_AOI[1])
                x1, y1 = tr.transform(SAT_AOI[2], SAT_AOI[3])
                win = from_bounds(x0, y0, x1, y1, src.transform)
                data = src.read(window=win)
                w_tr = rasterio.windows.transform(win, src.transform)
                prof = src.profile.copy()
                prof.update(height=data.shape[1], width=data.shape[2], transform=w_tr, count=data.shape[0])
                with rasterio.open(out_p, "w", **prof) as dst:
                    dst.write(data)
            print(f"    {b}: {data.shape}")


def fetch_wide_osm_and_merge_ms():
    print("\n=== 2. GENISLETILMIS OSM (2x2 OSM API BOLGELERI: BINA + DESTROYED + YOL + TESIS) ===")
    import xml.etree.ElementTree as ET

    min_lon, min_lat, max_lon, max_lat = AOI
    mid_lon = (min_lon + max_lon) / 2.0
    mid_lat = (min_lat + max_lat) / 2.0
    quads = [
        (min_lon, min_lat, mid_lon, mid_lat),
        (mid_lon, min_lat, max_lon, mid_lat),
        (min_lon, mid_lat, mid_lon, max_lat),
        (mid_lon, mid_lat, max_lon, max_lat),
    ]

    bld_seen, rd_seen, poi_seen = set(), set(), set()
    bld_geoms, bld_props = [], []
    rd_geoms, rd_props = [], []
    poi_geoms, poi_props = [], []
    bkeys = ("building", "destroyed:building", "demolished:building", "ruins:building", "was:building")

    for qi, (qlon0, qlat0, qlon1, qlat1) in enumerate(quads, start=1):
        url = f"https://api.openstreetmap.org/api/0.6/map?bbox={qlon0},{qlat0},{qlon1},{qlat1}"
        print(f"  OSM Bolge {qi}/4 indiriliyor: ({qlon0:.3f},{qlat0:.3f}) -> ({qlon1:.3f},{qlat1:.3f})...")
        r = requests.get(url, headers={"User-Agent": "AntakyaEarthquakeGIS/3.0"}, timeout=90)
        r.raise_for_status()
        print(f"    HTTP {r.status_code} ({len(r.content)/1024/1024:.2f} MB)")
        root = ET.fromstring(r.content)

        nodes = {}
        for n in root.findall("node"):
            nid = n.get("id")
            lon, lat = float(n.get("lon")), float(n.get("lat"))
            nodes[nid] = (lon, lat)
            if nid in poi_seen:
                continue
            tags = {t.get("k"): t.get("v") for t in n.findall("tag")}
            amenity = tags.get("amenity", "")
            emerg = tags.get("emergency", "")
            hc = tags.get("healthcare", "")
            if amenity in ("hospital", "clinic", "fire_station", "police", "pharmacy", "shelter") or emerg or hc in ("hospital", "clinic"):
                poi_seen.add(nid)
                poi_geoms.append(Point(lon, lat))
                poi_props.append({
                    "osm_id": str(nid),
                    "facility_type": emerg or hc or amenity,
                    "name": tags.get("name", f"Acil Tesis #{nid}"),
                    "operator": tags.get("operator", "Kamu"),
                })

        for w in root.findall("way"):
            wid = w.get("id")
            tags = {t.get("k"): t.get("v") for t in w.findall("tag")}
            coords = [nodes[nd.get("ref")] for nd in w.findall("nd") if nd.get("ref") in nodes]
            if len(coords) < 2:
                continue

            bk = next((k for k in bkeys if k in tags), None)
            if bk and wid not in bld_seen and len(coords) >= 3:
                c = coords if coords[0] == coords[-1] else coords + [coords[0]]
                poly = Polygon(c)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if not poly.is_empty and poly.area > 0 and poly.geom_type in ("Polygon", "MultiPolygon"):
                    bld_seen.add(wid)
                    is_dest = bk != "building" or tags.get("earthquake:damage") in ("collapsed", "destroyed", "yes")
                    bld_geoms.append(poly)
                    bld_props.append({
                        "osm_id": str(wid),
                        "building_type": tags.get(bk, "yes"),
                        "name": tags.get("name", "Bina"),
                        "levels": tags.get("building:levels", "N/A"),
                        "addr_street": tags.get("addr:street", "N/A"),
                        "osm_damage_tag": tags.get("earthquake:damage", "destroyed" if is_dest else ""),
                    })

            if "highway" in tags and wid not in rd_seen:
                hw = tags.get("highway", "residential")
                if hw not in ("footway", "steps", "path", "cycleway", "pedestrian", "corridor"):
                    line = LineString(coords)
                    if line.is_valid and not line.is_empty:
                        rd_seen.add(wid)
                        rd_geoms.append(line)
                        rd_props.append({
                            "osm_id": str(wid),
                            "highway": hw,
                            "name": tags.get("name", "İsimsiz Sokak"),
                            "oneway": tags.get("oneway", "no"),
                            "surface": tags.get("surface", "asphalt"),
                        })

    gdf_osm_bld = gpd.GeoDataFrame(bld_props, geometry=bld_geoms, crs="EPSG:4326")
    gdf_roads = gpd.GeoDataFrame(rd_props, geometry=rd_geoms, crs="EPSG:4326")
    gdf_pois = gpd.GeoDataFrame(poi_props, geometry=poi_geoms, crs="EPSG:4326")

    # Temel sahra/koordinasyon merkezlerini ekle
    key_hubs = gpd.GeoDataFrame([
        {"osm_id": "em_01", "facility_type": "hospital", "name": "Antakya Devlet Hastanesi (Sahra Koordinasyon)", "operator": "Sağlık Bakanlığı", "geometry": Point(36.1625, 36.2085)},
        {"osm_id": "em_02", "facility_type": "fire_station", "name": "Hatay Büyükşehir İtfaiye Daire Bşk.", "operator": "İtfaiye / AFAD", "geometry": Point(36.1582, 36.2012)},
        {"osm_id": "em_03", "facility_type": "shelter", "name": "Atatürk Parkı Çadırkent & Acil Lojistik Merkezi", "operator": "Kızılay / AFAD", "geometry": Point(36.1650, 36.2040)},
        {"osm_id": "em_04", "facility_type": "hospital", "name": "Mustafa Kemal Ünv. Sahra Polikliniği", "operator": "MKÜ Acil Müdahale", "geometry": Point(36.1710, 36.2130)},
    ], crs="EPSG:4326")
    gdf_pois = gpd.GeoDataFrame(gpd.pd.concat([gdf_pois, key_hubs], ignore_index=True), crs="EPSG:4326")

    print(f"  OSM Genis AOI -> Bina: {len(gdf_osm_bld):,} | Yol: {len(gdf_roads):,} | Acil Tesis: {len(gdf_pois):,}")

    # 3. Microsoft ML Building Footprints ile eksik poligonlari tamamla
    print("\n=== 3. MICROSOFT ML BUILDING FOOTPRINTS BIRLESTIRME (GENIS AOI) ===")
    os.makedirs(OSM_DIR, exist_ok=True)
    if not os.path.exists(MS_CACHE_GZ):
        print("  Microsoft Global ML Building Footprints indiriliyor (~20 MB)...")
        r_ms = requests.get(MS_URL, stream=True, timeout=120)
        r_ms.raise_for_status()
        with open(MS_CACHE_GZ, "wb") as f_out:
            for chunk in r_ms.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f_out.write(chunk)
        print(f"  Indirildi: {MS_CACHE_GZ}")
    ms_geoms, ms_props = [], []
    with gzip.open(MS_CACHE_GZ, "rt", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            line = line.strip()
            if not line or "36.1" not in line:
                continue
            try:
                feat = json.loads(line)
                geom = shape(feat["geometry"])
            except Exception:
                continue
            if not geom.intersects(AOI_BOX):
                continue
            if not geom.is_valid:
                geom = geom.buffer(0)
            if geom.is_empty or geom.area <= 0:
                continue
            ms_geoms.append(geom)
            ms_props.append({
                "osm_id": f"ms_{idx}",
                "building_type": "ml_footprint",
                "name": "Bina (MS-ML)",
                "levels": "N/A",
                "addr_street": "N/A",
                "osm_damage_tag": "",
            })

    gdf_ms = gpd.GeoDataFrame(ms_props, geometry=ms_geoms, crs="EPSG:4326")
    print(f"  Genis AOI icindeki MS ML bina sayisi: {len(gdf_ms):,}")

    sindex = gdf_osm_bld.sindex
    keep = []
    for idx, row in gdf_ms.iterrows():
        g = row.geometry
        hits = list(sindex.intersection(g.bounds))
        overlap = False
        for h in hits:
            og = gdf_osm_bld.geometry.iloc[h]
            if og.intersects(g):
                ia = og.intersection(g).area
                if ia / max(g.area, 1e-12) > 0.25 or ia / max(og.area, 1e-12) > 0.25:
                    overlap = True
                    break
        if not overlap:
            keep.append(idx)

    gdf_ms_new = gdf_ms.loc[keep]
    print(f"  MS ML'den tamamlanan ek bina: +{len(gdf_ms_new):,}")

    gdf_all_bld = gpd.GeoDataFrame(gpd.pd.concat([gdf_osm_bld, gdf_ms_new], ignore_index=True), crs="EPSG:4326")
    gdf_all_bld.to_file(f"{OSM_DIR}/antakya_buildings.geojson", driver="GeoJSON")
    gdf_roads.to_file(f"{OSM_DIR}/antakya_roads.geojson", driver="GeoJSON")
    gdf_pois.to_file(f"{OSM_DIR}/antakya_emergency_facilities.geojson", driver="GeoJSON")
    print(f"  KAYDEDILDI -> Toplam Bina: {len(gdf_all_bld):,} | Yol: {len(gdf_roads):,} | Tesis: {len(gdf_pois):,}")


def rebuild_rgba_geotiffs():
    print("\n=== 4. GENISLETILMIS SEFFAF RGBA (EPSG:3857) SENTINEL-2 RASTERLARI URETILIYOR ===")
    os.makedirs(PROC_DIR, exist_ok=True)

    def reproj_tci(src_p, dst_p):
        with rasterio.open(src_p) as src:
            tr, w, h = calculate_default_transform(src.crs, "EPSG:3857", src.width, src.height, *src.bounds, resolution=6.0)
            rgb = np.zeros((3, h, w), dtype=np.uint8)
            alpha = np.zeros((h, w), dtype=np.uint8)
            sa = np.full((src.height, src.width), 255, dtype=np.uint8)
            for i in range(3):
                reproject(rasterio.band(src, i + 1), rgb[i], src_transform=src.transform, src_crs=src.crs,
                          dst_transform=tr, dst_crs="EPSG:3857", resampling=Resampling.lanczos, dst_nodata=0)
            reproject(sa, alpha, src_transform=src.transform, src_crs=src.crs,
                      dst_transform=tr, dst_crs="EPSG:3857", resampling=Resampling.nearest, dst_nodata=0)
            valid = alpha > 0
            for i in range(3):
                p2, p98 = np.percentile(rgb[i][valid], [2, 98])
                rgb[i] = np.where(valid, np.clip((rgb[i].astype(np.float32) - p2) / max(p98 - p2, 1) * 255, 0, 255).astype(np.uint8), 0)
            with rasterio.open(dst_p, "w", driver="GTiff", dtype="uint8", count=4, width=w, height=h,
                               crs="EPSG:3857", transform=tr, compress="deflate", photometric="rgb") as dst:
                for i in range(3):
                    dst.write(rgb[i], i + 1)
                dst.write(alpha, 4)
                dst.colorinterp = [rasterio.enums.ColorInterp.red, rasterio.enums.ColorInterp.green,
                                   rasterio.enums.ColorInterp.blue, rasterio.enums.ColorInterp.alpha]
            print(f"  {dst_p} ({w}x{h})")

    def reproj_swir(prefix, dst_p):
        with rasterio.open(f"{SAT_DIR}/{prefix}_B04.tif") as s4, \
             rasterio.open(f"{SAT_DIR}/{prefix}_B11.tif") as s11, \
             rasterio.open(f"{SAT_DIR}/{prefix}_B12.tif") as s12:
            tr, w, h = calculate_default_transform(s4.crs, "EPSG:3857", s4.width, s4.height, *s4.bounds, resolution=6.0)
            rgb = np.zeros((3, h, w), dtype=np.uint8)
            alpha = np.zeros((h, w), dtype=np.uint8)
            sa = np.full((s4.height, s4.width), 255, dtype=np.uint8)
            reproject(sa, alpha, src_transform=s4.transform, src_crs=s4.crs,
                      dst_transform=tr, dst_crs="EPSG:3857", resampling=Resampling.nearest, dst_nodata=0)
            valid = alpha > 0
            for i, src in enumerate([s12, s11, s4]):
                tmp = np.zeros((h, w), dtype=np.float32)
                reproject(rasterio.band(src, 1), tmp, src_transform=src.transform, src_crs=src.crs,
                          dst_transform=tr, dst_crs="EPSG:3857", resampling=Resampling.cubic, dst_nodata=0)
                p2, p98 = np.percentile(tmp[valid], [2, 98])
                rgb[i] = np.where(valid, np.clip((tmp - p2) / max(p98 - p2, 1) * 255, 0, 255).astype(np.uint8), 0)
            with rasterio.open(dst_p, "w", driver="GTiff", dtype="uint8", count=4, width=w, height=h,
                               crs="EPSG:3857", transform=tr, compress="deflate", photometric="rgb") as dst:
                for i in range(3):
                    dst.write(rgb[i], i + 1)
                dst.write(alpha, 4)
                dst.colorinterp = [rasterio.enums.ColorInterp.red, rasterio.enums.ColorInterp.green,
                                   rasterio.enums.ColorInterp.blue, rasterio.enums.ColorInterp.alpha]
            print(f"  {dst_p} ({w}x{h})")

    reproj_tci(f"{SAT_DIR}/pre_20230125_TCI.tif", f"{PROC_DIR}/s2_pre_tci_rgba.tif")
    reproj_tci(f"{SAT_DIR}/post_20230209_TCI.tif", f"{PROC_DIR}/s2_post_tci_rgba.tif")
    reproj_swir("pre_20230125", f"{PROC_DIR}/s2_pre_swir_rgba.tif")
    reproj_swir("post_20230209", f"{PROC_DIR}/s2_post_swir_rgba.tif")


if __name__ == "__main__":
    # Sentinel-2 genis bantlari zaten indirildiyse atla
    with rasterio.open(f"{SAT_DIR}/post_20230209_TCI.tif") as _s:
        already_wide = (_s.width >= 440 and _s.height >= 460)
    if not already_wide:
        fetch_wide_sentinel2()
    else:
        print("=== 1. Genisletilmis Sentinel-2 bantlari diskte mevcut, atlanıyor ===")
    fetch_wide_osm_and_merge_ms()
    rebuild_rgba_geotiffs()
    print("\n=== GENISLETILMIS ANTAKYA AOI VERI HAZIRLAMA TAMAMLANDI! ===")
