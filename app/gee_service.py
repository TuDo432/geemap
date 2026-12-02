import logging, os, time, urllib.request, urllib.error
from sqlalchemy import text
from datetime import datetime, timezone
import ee
from dotenv import load_dotenv
from .indices import L8, L9, INDICES, VIS, prep, fit_edges, edge_stats, tvdi_image
from .db import engine
load_dotenv()
ee.Initialize(project=os.getenv("GEE_PROJECT"))
log = logging.getLogger("uvicorn.error")

GRID = ee.FeatureCollection(os.getenv("GEE_ASSET"))
OUTLINE = ee.FeatureCollection(os.getenv("GEE_OUTLINE"))      # ranh giới TP.HCM sau sáp nhập, không gồm Côn Đảo (shapefile 34 tỉnh/thành)
WARDS = ee.FeatureCollection(os.getenv("GEE_WARDS"))          # 167 phường/xã (shapefile phường/xã)
ZONE = "TP.HCM"                                               # mã vùng duy nhất; phải khớp các giá trị trong index.html
GROUPS = (("Phường", "Các phường (đô thị)"), ("Xã", "Các xã (ngoại thành)"))   # nhóm so sánh trong biểu đồ/bảng thống kê
STATS = (ee.Reducer.mean().combine(ee.Reducer.minMax(), sharedInputs=True)
         .combine(ee.Reducer.stdDev(), sharedInputs=True).combine(ee.Reducer.count(), sharedInputs=True))
KEYS = ("mean", "min", "max", "stdDev", "count")
STATS_X = (STATS.combine(ee.Reducer.median(), sharedInputs=True)
           .combine(ee.Reducer.percentile([25, 75]), sharedInputs=True))
KEYS_X = KEYS + ("median", "p25", "p75")

_cache, TTL = {}, 2 * 3600
def _get(key):
    hit = _cache.get(key)
    return hit[1] if hit and time.time() - hit[0] < TTL else None
def _put(key, val):
    _cache[key] = (time.time(), val); return val

def outline():
    return _get("outline") or _put("outline", OUTLINE.getInfo())

def area_km2():
    return OUTLINE.geometry().area(maxError=100).divide(1e6).getInfo()

def _col(year, cloud_max):
    return (ee.ImageCollection(L8).merge(ee.ImageCollection(L9))
            .filterBounds(OUTLINE.geometry()).filterDate(f"{year-1}-12-01", f"{year}-05-01")
            .filter(ee.Filter.lt("CLOUD_COVER", cloud_max)))

def year_data(year, cloud_max=30):
    """Composite mùa khô của một năm (12/năm-1 -> 4/năm) + biên khô/ướt + thống kê toàn thành phố."""
    key = ("year", year, cloud_max)
    if (hit := _get(key)):
        return hit
    roi = OUTLINE.geometry()
    col = _col(year, cloud_max)
    meta = ee.FeatureCollection(col.map(lambda i: ee.Feature(None, {
        "id": i.get("system:index"), "sat": i.get("SPACECRAFT_ID"),
        "date": i.get("DATE_ACQUIRED"), "cloud": i.get("CLOUD_COVER")}))).getInfo()["features"]
    if not meta:
        raise ValueError(f"Năm {year}: không có ảnh Landsat 8/9 phù hợp (mùa khô 12/{year-1}–4/{year}). Hãy tăng ngưỡng mây.")

    comp = col.map(prep).median().clip(roi)                      # ghép ảnh (composite) cả mùa khô
    bins, tmin = edge_stats(comp.select("NDVI"), comp.select("LST"), roi)
    edges = fit_edges(bins, tmin)
    img = comp.addBands(tvdi_image(comp.select("NDVI"), comp.select("LST"), edges))

    raw = img.reduceRegion(reducer=STATS_X, geometry=roi, scale=90, maxPixels=1e10,
                           tileScale=4, bestEffort=True).getInfo() or {}
    city = {b: {k: raw.get(f"{b}_{k}") for k in KEYS_X} for b in INDICES}
    corr = comp.select(["NDVI", "LST"]).reduceRegion(reducer=ee.Reducer.pearsonsCorrelation(), geometry=roi,
                scale=120, maxPixels=1e10, bestEffort=True, tileScale=4).getInfo() or {}
    return _put(key, {"img": img, "n_images": len(meta), "meta": meta, "edges": edges, "city": city, "r": corr.get("correlation"),
                      "bins": bins, "tmin": tmin})

def _show(band, index_code, classes):
    lo, hi, pal = VIS[index_code]
    if classes:
        c = ee.Image(0)
        for lo_c, _, _ in classes[1:]:
            c = c.add(band.gte(lo_c))
        return c, {"min": 0, "max": len(classes) - 1, "palette": [x[2] for x in classes]}
    return band, {"min": lo, "max": hi, "palette": pal}

def grid_stats(index_code, year, cloud_max=30):
    key = ("grid", index_code, year, cloud_max)
    if (hit := _get(key)):
        return hit
    band = year_data(year, cloud_max)["img"].select(index_code).rename("v")
    return _put(key, band.reduceRegions(collection=GRID, reducer=STATS, scale=60, tileScale=4).getInfo())

def map_layer(index_code, year, cloud_max=30, classes=None):
    """classes = [(nguong_duoi, nguong_tren, mau_hex)] từ PhanCap_UHI_Khohan; None = hiển thị liên tục."""
    key = ("map", index_code, year, cloud_max, bool(classes))
    if (hit := _get(key)):
        return hit
    d = year_data(year, cloud_max)
    show, vis = _show(d["img"].select(index_code), index_code, classes)
    lo, hi, pal = VIS[index_code]
    return _put(key, {"tile_url": show.getMapId(vis)["tile_fetcher"].url_format,
                      "geojson": grid_stats(index_code, year, cloud_max), "city": d["city"][index_code],
                      "n_images": d["n_images"], "edges": d["edges"], "r": d["r"], "outline": outline(),
                      "vis": {"min": lo, "max": hi, "palette": pal}})

def _flat(c):
    return [c] if isinstance(c[0], (int, float)) else [p for x in c for p in _flat(x)]

def _thumb(image, params, tries=5, timeout=240):
    """Tạo URL thumbnail rồi tải về; gặp 429/5xx hoặc lỗi mạng thì chờ rồi thử lại (GEE hay trả 502 tạm thời)."""
    last = None
    for i in range(tries):
        try:
            url = image.getThumbURL(params)
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, ee.EEException) as e:
            msg = str(e).lower()
            if isinstance(e, ee.EEException) and not any(s in msg for s in ("timed out", "502", "503", "504", "unavailable", "too many", "internal error")):
                raise
            last = e
        log.warning("Thumbnail lỗi (%s), thử lại lần %d/%d", last, i + 1, tries)
        time.sleep(4 * (2 ** i))          # 4, 8, 16, 32 giây
    raise last


def snapshot_png(index_code, year, cloud_max=30, classes=None, size=1024):
    """Ảnh PNG bản đồ (nền trong suốt ngoài ranh giới) dùng làm bằng chứng màu sắc."""
    show, vis = _show(year_data(year, cloud_max)["img"].select(index_code), index_code, classes)
    data = _thumb(show.visualize(**vis),
                  {"region": OUTLINE.geometry().bounds(), "dimensions": size, "format": "png"})
    pts = _flat(outline()["features"][0]["geometry"]["coordinates"])
    bbox = ",".join(str(round(v, 5)) for v in (min(p[0] for p in pts), min(p[1] for p in pts),
                                               max(p[0] for p in pts), max(p[1] for p in pts)))
    return data, vis, bbox

def month_data(year, cloud_max=30):
    """Chuỗi theo tháng trong mùa khô: composite từng tháng, TVDI dùng biên khô/ướt của cả mùa."""
    key = ("month", year, cloud_max)
    if (hit := _get(key)):
        return hit
    d, roi, col, out = year_data(year, cloud_max), OUTLINE.geometry(), _col(year, cloud_max), []
    pooled = pooled_edges(cloud_max)
    for ym in sorted({m["properties"]["date"][:7] for m in d["meta"]}):
        y, mm = map(int, ym.split("-"))
        s0 = ee.Date.fromYMD(y, mm, 1)
        comp = col.filterDate(s0, s0.advance(1, "month")).map(prep).median().clip(roi)
        ndvi, lst = comp.select("NDVI"), comp.select("LST")
        full = (ndvi.addBands(lst).addBands(tvdi_image(ndvi, lst, d["edges"]))
                .addBands(tvdi_image(ndvi, lst, pooled).rename("TVDI_GOP")))
        r = full.reduceRegion(reducer=STATS, geometry=roi, scale=90, maxPixels=1e10,
                              tileScale=4, bestEffort=True).getInfo() or {}
        out.append({"ym": ym, "n": sum(m["properties"]["date"][:7] == ym for m in d["meta"]),
                    "gop": r.get("TVDI_GOP_mean"),
                    "stats": {b: {k: r.get(f"{b}_{k}") for k in KEYS} for b in INDICES}})
    return _put(key, out)

def geotiff_url(index_code, year, cloud_max=30, scale=120):
    img = year_data(year, cloud_max)["img"].select(index_code).toFloat()
    return img.getDownloadURL({"region": OUTLINE.geometry().bounds(), "scale": scale, "crs": "EPSG:4326",
                               "format": "GEO_TIFF", "name": f"{index_code}_{year}"})


# ---------- thống kê theo khu vực / biểu đồ so sánh (tài liệu "Thống kê dữ liệu VT" và "Các loại biểu đồ") ----------
def zones():
    """Nhóm so sánh: hợp các phường / hợp các xã (cột `Loai` trong shapefile phường/xã). Không dùng địa giới tỉnh cũ."""
    if (h := _get("zones")):
        return h
    fs = [ee.Feature(WARDS.filter(ee.Filter.eq("Loai", loai)).geometry().dissolve(maxError=20), {"Zone": label})
          for loai, label in GROUPS]
    return _put("zones", ee.FeatureCollection(fs))

def zone_stats(year, cloud_max=30):
    key = ("zones", year, cloud_max)
    if (hit := _get(key)):
        return hit
    d = year_data(year, cloud_max)
    feats = d["img"].reduceRegions(collection=zones(), reducer=STATS_X, scale=90, tileScale=4).getInfo()["features"]
    rows = [{"zone": "Toàn thành phố", **{b: d["city"][b] for b in INDICES}}]
    for f in feats:
        p = f["properties"]
        rows.append({"zone": p["Zone"], **{b: {k: p.get(f"{b}_{k}") for k in KEYS_X} for b in INDICES}})
    return _put(key, {"rows": rows, "r": d["r"], "n_images": d["n_images"]})

def triangle_points(year, cloud_max=30):
    d = year_data(year, cloud_max)
    pts = d["img"].select(["NDVI", "LST"]).sample(region=OUTLINE.geometry(), scale=120, numPixels=4000,
                                                   seed=11, tileScale=4).getInfo()["features"]
    return {"pts": [[round(p["properties"]["NDVI"], 3), round(p["properties"]["LST"], 2)] for p in pts
                    if p["properties"].get("NDVI") is not None and p["properties"].get("LST") is not None],
            "edges": d["edges"]}

def histogram(index_code, year, cloud_max=30, bins=40):
    lo, hi, _ = VIS[index_code]
    r = year_data(year, cloud_max)["img"].select(index_code).reduceRegion(
        reducer=ee.Reducer.fixedHistogram(lo, hi, bins), geometry=OUTLINE.geometry(), scale=90,
        maxPixels=1e10, bestEffort=True, tileScale=4).getInfo()
    return [{"x": a, "n": b} for a, b in (r.get(index_code) or next(iter(r.values())))]

WC = {10: "Rừng/cây gỗ", 20: "Cây bụi", 30: "Đồng cỏ", 40: "Đất nông nghiệp", 50: "Đất xây dựng/đô thị",
      60: "Đất trống", 80: "Mặt nước", 90: "Đất ngập nước", 95: "Rừng ngập mặn"}

def class_stats(year, cloud_max=30):
    """Thống kê theo nhóm lớp phủ (ESA WorldCover 2021, dùng chung cho mọi năm)."""
    key = ("lulc", year, cloud_max)
    if (hit := _get(key)):
        return hit
    wc = ee.ImageCollection("ESA/WorldCover/v200").first().select("Map").rename("cls")
    img, out = year_data(year, cloud_max)["img"], {}
    red = (ee.Reducer.mean().combine(ee.Reducer.stdDev(), sharedInputs=True)
           .combine(ee.Reducer.count(), sharedInputs=True).group(groupField=1, groupName="cls"))
    for b in INDICES:
        gr = img.select(b).addBands(wc).reduceRegion(reducer=red, geometry=OUTLINE.geometry(), scale=90,
                                                     maxPixels=1e10, bestEffort=True, tileScale=4).get("groups").getInfo()
        for g_ in gr:
            c = int(g_["cls"])
            out.setdefault(c, {"cls": c, "ten": WC.get(c, f"Lớp {c}")})[b] = {"mean": g_["mean"], "std": g_["stdDev"], "n": g_["count"]}
    return _put(key, sorted(out.values(), key=lambda v: v["cls"]))


# ---------- ranh giới khu vực / phường-xã + thống kê (chọn vùng trên bản đồ) ----------
def _districts():
    """167 phường/xã của TP.HCM sau sáp nhập (shapefile phường/xã, ma_tinh = 79, không gồm Côn Đảo)."""
    return WARDS

def _pack(info):
    out = []
    for f in info["features"]:
        p = f["properties"]
        name = f"{p['Loai']} {p['Name']}" if p.get("Loai") else ZONE
        out.append({"type": "Feature", "geometry": f["geometry"], "properties": {
            "zone": ZONE, "name": name, "code": p.get("Code"),
            "stats": {b: {k: p.get(f"{b}_{k}") for k in KEYS} for b in INDICES}}})
    return {"type": "FeatureCollection", "features": out}

def region_stats(year, cloud_max=30):
    """Đa giác + thống kê LST/NDVI/TVDI cho TP.HCM (1 đối tượng "provinces") và từng phường/xã ("districts")."""
    key = ("regions", year, cloud_max)
    if (hit := _get(key)):
        return hit
    img = year_data(year, cloud_max)["img"]
    def run(fc, scale, tol=None):
        if tol:
            fc = fc.map(lambda f: ee.Feature(f).simplify(tol))
        return _pack(img.reduceRegions(collection=fc, reducer=STATS, scale=scale, tileScale=4).getInfo())
    return _put(key, {"provinces": run(OUTLINE, 90, 20), "districts": run(_districts(), 60)})


# ---------- tự động hóa: theo dõi ảnh mới + chụp nhanh "hiện tại" ----------
def invalidate(year):
    """Xóa cache của một năm để lần quét tới lấy dữ liệu mới từ GEE."""
    for k in [k for k in _cache if isinstance(k, tuple) and year in k[1:3]]:
        _cache.pop(k, None)

def _day(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).date().isoformat() if ms else None

def scene_signature(year, cloud_max=30):
    """Số ảnh trong cửa sổ mùa khô của `year` + ngày ảnh L8/9 mới nhất phủ vùng (90 ngày qua)."""
    roi, now = OUTLINE.geometry(), ee.Date(int(time.time() * 1000))
    season = _col(year, cloud_max)
    recent = (ee.ImageCollection(L8).merge(ee.ImageCollection(L9)).filterBounds(roi)
              .filterDate(now.advance(-90, "day"), now))
    r = ee.Dictionary({"n": season.size(), "any_last": recent.aggregate_max("system:time_start"),
                       "any_n": recent.size()}).getInfo()
    return {"n": int(r.get("n") or 0), "any_last": _day(r.get("any_last")), "any_n": int(r.get("any_n") or 0)}

def recent_data(days=60, cloud_max=60):
    """Thông số 'hiện tại': ghép ảnh `days` ngày gần nhất (không phụ thuộc mùa khô)."""
    key = ("recent", days, cloud_max)
    if (hit := _get(key)):
        return hit
    roi, end = OUTLINE.geometry(), ee.Date(int(time.time() * 1000))
    col = (ee.ImageCollection(L8).merge(ee.ImageCollection(L9)).filterBounds(roi)
           .filterDate(end.advance(-days, "day"), end).filter(ee.Filter.lt("CLOUD_COVER", cloud_max)))
    meta = [f["properties"] for f in ee.FeatureCollection(col.map(lambda i: ee.Feature(None, {
        "date": i.get("DATE_ACQUIRED")}))).getInfo()["features"]]
    if not meta:
        raise ValueError(f"Không có ảnh Landsat 8/9 (mây < {cloud_max}%) trong {days} ngày gần nhất.")
    comp = col.map(prep).median().clip(roi)
    try:
        edges = fit_edges(*edge_stats(comp.select("NDVI"), comp.select("LST"), roi))
        img = comp.addBands(tvdi_image(comp.select("NDVI"), comp.select("LST"), edges))
    except ValueError:                      # quá ít ảnh để xác định biên khô/ướt -> bỏ TVDI
        img = comp
    raw = img.reduceRegion(reducer=STATS, geometry=roi, scale=90, maxPixels=1e10,
                           tileScale=4, bestEffort=True).getInfo() or {}
    dates = sorted(m["date"] for m in meta)
    return _put(key, {"img": img,
                      "city": {b: {k: raw.get(f"{b}_{k}") for k in KEYS} for b in INDICES},
                      "n_images": len(meta), "from": dates[0], "to": dates[-1]})


def recent_png(index_code, days=60, cloud_max=60, size=800):
    """PNG bản đồ chỉ số của ảnh ghép 'hiện tại' (nền trong suốt ngoài ranh giới). """
    key = ("rpng", index_code, days, cloud_max, size)
    if (hit := _get(key)):
        return hit
    img = recent_data(days, cloud_max)["img"]
    if index_code not in img.bandNames().getInfo():
        raise ValueError(f"Không có băng {index_code} (quá ít ảnh để xác định biên khô/ướt).")
    show, vis = _show(img.select(index_code), index_code, None)
    data = _thumb(show.visualize(**vis),
                  {"region": OUTLINE.geometry().bounds(), "dimensions": size, "format": "png"})
    return _put(key, data)

def recent_grid(days=60, cloud_max=60):
    """Vector ô lưới + giá trị trung bình LST/NDVI/TVDI của ảnh ghép 'hiện tại'."""
    key = ("rgrid", days, cloud_max)
    if (hit := _get(key)):
        return hit
    img = recent_data(days, cloud_max)["img"]
    bands = [b for b in INDICES if b in img.bandNames().getInfo()]
    return _put(key, img.select(bands).reduceRegions(collection=GRID, reducer=ee.Reducer.mean(),
                                                     scale=60, tileScale=4).getInfo())


# ---------- TVDI biên khô/ướt GỘP (cố định): dùng cho chuỗi thời gian và học máy ----------
REF_YEARS = (2016, 2025)      # giai đoạn dùng để xác định biên; năm 2026 trở đi dùng lại đúng biên này

def pooled_edges(cloud_max=30):
    """Biên gộp: nối các khoảng NDVI (phân vị 99% LST) của mọi năm tham chiếu rồi hồi quy một lần.
    Tính một lần, lưu vào TVDI_BienGop; các lần sau đọc lại từ CSDL nên số liệu cũ không bị đổi khi thêm năm mới."""
    key = ("pooled", cloud_max)
    if (hit := _get(key)):
        return hit
    try:
        with engine.connect() as c:
            row = c.execute(text("SELECT A,B,Ts_Min,So_Khoang,Nam_Tu,Nam_Den FROM TVDI_BienGop WHERE Nguong_May=:m"),
                            dict(m=cloud_max)).first()
    except Exception:
        log.exception("Không đọc được TVDI_BienGop (đã chạy sql/webgis_schema.sql chưa?)")
        row = None
    if row:
        return _put(key, dict(a=row[0], b=row[1], tmin=row[2], bins=row[3], nam_tu=row[4], nam_den=row[5]))
    bins, tmins, used = [], [], []
    for y in range(REF_YEARS[0], REF_YEARS[1] + 1):
        try:
            d = year_data(y, cloud_max)
        except ValueError:                       # năm không có ảnh phù hợp: bỏ qua
            continue
        bins += d["bins"]; tmins.append(d["tmin"]); used.append(y)
    if not used:
        raise ValueError("Không có năm tham chiếu nào đủ dữ liệu để xác định biên gộp.")
    e = fit_edges(bins, sorted(tmins)[len(tmins) // 2])        # Ts_min = trung vị các năm
    e.update(nam_tu=min(used), nam_den=max(used))
    try:
        with engine.begin() as c:
            c.execute(text("INSERT INTO TVDI_BienGop(Nguong_May,A,B,Ts_Min,So_Khoang,Nam_Tu,Nam_Den) "
                           "VALUES(:m,:a,:b,:t,:k,:y0,:y1) ON CONFLICT (Nguong_May) DO NOTHING"),
                      dict(m=cloud_max, a=e["a"], b=e["b"], t=e["tmin"], k=e["bins"], y0=e["nam_tu"], y1=e["nam_den"]))
    except Exception:
        log.exception("Không lưu được TVDI_BienGop")
    return _put(key, e)

def tvdi_gop_mean(year, cloud_max=30):
    """TVDI trung bình toàn thành phố của composite mùa khô, tính bằng biên gộp (cùng thang cho mọi năm)."""
    key = ("gop", year, cloud_max)
    if (hit := _get(key)) is not None:
        return hit
    img = year_data(year, cloud_max)["img"]
    t = tvdi_image(img.select("NDVI"), img.select("LST"), pooled_edges(cloud_max))
    r = t.reduceRegion(reducer=ee.Reducer.mean(), geometry=OUTLINE.geometry(), scale=90, maxPixels=1e10,
                       tileScale=4, bestEffort=True).getInfo() or {}
    return _put(key, r.get("TVDI"))
