"""Trích xuất dữ liệu từ GEE cho học máy: phường/xã × tháng mùa khô -> PostgreSQL (ML_ChuoiVung).

Khác với /api/scan (chỉ lưu trung bình toàn thành phố), ở đây mỗi (phường/xã, tháng) là một dòng
kèm các biến giải thích (NDBI, MNDWI, albedo, tỷ lệ xây dựng/cây xanh, độ cao, độ dốc).
TVDI được tính hai kiểu: biên khô/ướt riêng từng năm (TVDI) và biên GỘP nhiều năm (TVDI_Gop).
Chỉ TVDI_Gop so sánh được giữa các năm, nên các phân tích xu hướng/dự báo dùng TVDI_Gop.
"""
import ee
from sqlalchemy import text

from .. import gee_service as g
from ..db import engine
from ..indices import prep, tvdi_image, edge_stats, fit_edges
from . import store

BANDS = ["LST", "NDVI", "TVDI", "TVDI_GOP", "NDBI", "MNDWI", "ALBEDO", "BUILT", "TREES", "ELEV", "SLOPE"]
RED = ee.Reducer.mean().combine(ee.Reducer.count(), sharedInputs=True)


def pooled_edges(years, cloud=30):
    """Biên khô/ướt gộp: nối các khoảng NDVI (phân vị 99% LST) của mọi năm rồi hồi quy một lần."""
    roi, bins, tmins, used = g.OUTLINE.geometry(), [], [], []
    for y in years:
        try:
            comp = g._col(y, cloud).map(prep).median().clip(roi)
            b, t = edge_stats(comp.select("NDVI"), comp.select("LST"), roi)
        except Exception:                      # năm không có ảnh phù hợp: bỏ qua
            continue
        bins += b
        tmins.append(t)
        used.append(y)
    if not bins:
        raise ValueError("Không có năm nào đủ dữ liệu để xác định biên khô/ướt gộp.")
    e = fit_edges(bins, sorted(tmins)[len(tmins) // 2])      # Ts_min = trung vị các năm
    e.update(nam_tu=min(used), nam_den=max(used))
    return e


def _extra(img):
    """NDVI, LST (đã che mây) + NDBI, MNDWI, albedo (Liang 2001) trên cùng mặt nạ."""
    sr = img.select(["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]).multiply(0.0000275).add(-0.2)
    ndbi = sr.normalizedDifference(["SR_B6", "SR_B5"]).rename("NDBI")
    mndwi = sr.normalizedDifference(["SR_B3", "SR_B6"]).rename("MNDWI")
    alb = sr.expression("0.356*B + 0.130*R + 0.373*N + 0.085*S1 + 0.072*S2 - 0.0018",
                        {"B": sr.select("SR_B2"), "R": sr.select("SR_B4"), "N": sr.select("SR_B5"),
                         "S1": sr.select("SR_B6"), "S2": sr.select("SR_B7")}).rename("ALBEDO")
    base = prep(img)                                          # NDVI + LST, đã lọc QA_PIXEL/QA_RADSAT
    return base.addBands(ndbi.addBands(mndwi).addBands(alb).updateMask(base.select("NDVI").mask()))


def _static():
    dem = ee.Image("NASA/NASADEM_HGT/001").select("elevation")
    return dem.rename("ELEV").addBands(ee.Terrain.slope(dem).rename("SLOPE"))


def _landcover(year):
    """Xác suất 'xây dựng' và 'cây' trung bình mùa khô (Dynamic World, từ 2015) - lớp phủ thay đổi theo năm."""
    return (ee.ImageCollection("GOOGLE/DYNAMICWORLD/V1").filterBounds(g.OUTLINE.geometry())
            .filterDate(f"{year-1}-12-01", f"{year}-05-01").select(["built", "trees"]).mean()
            .rename(["BUILT", "TREES"]))


def ward_month_rows(year, cloud, pooled):
    d = g.year_data(year, cloud)                              # có cache; chứa biên khô/ướt riêng của năm
    col, static, lc, rows = g._col(year, cloud), _static(), _landcover(year), []
    for ym in sorted({m["properties"]["date"][:7] for m in d["meta"]}):
        y, mm = map(int, ym.split("-"))
        s0 = ee.Date.fromYMD(y, mm, 1)
        comp = col.filterDate(s0, s0.advance(1, "month")).map(_extra).median()
        nd, ls = comp.select("NDVI"), comp.select("LST")
        img = (comp.addBands(tvdi_image(nd, ls, d["edges"]))
               .addBands(tvdi_image(nd, ls, pooled).rename("TVDI_GOP"))
               .addBands(static).addBands(lc))
        fc = (img.reduceRegions(g.WARDS, RED, scale=60, tileScale=4)
              .map(lambda f: ee.Feature(None, f.toDictionary())).getInfo()["features"])   # bỏ hình học cho nhẹ
        for f in fc:
            p = f["properties"]
            gv = lambda b: p.get(f"{b}_mean")
            rows.append(dict(ma_vung=p.get("Code"), thang_nam=ym, nam=year,
                             ten_vung=(f"{p['Loai']} {p['Name']}" if p.get("Loai") else p.get("Name")),
                             loai_vung=p.get("Loai"), lst=gv("LST"), ndvi=gv("NDVI"), tvdi=gv("TVDI"),
                             tvdi_gop=gv("TVDI_GOP"), ndbi=gv("NDBI"), mndwi=gv("MNDWI"), albedo=gv("ALBEDO"),
                             built=gv("BUILT"), trees=gv("TREES"), elev=gv("ELEV"), slope=gv("SLOPE"),
                             so_pixel=int(p["LST_count"]) if p.get("LST_count") is not None else None))
    return rows


COLS = ["ma_vung", "thang_nam", "nam", "ten_vung", "loai_vung", "lst", "ndvi", "tvdi", "tvdi_gop", "ndbi",
        "mndwi", "albedo", "built", "trees", "elev", "slope", "so_pixel"]
UPSERT = text(
    f"INSERT INTO ML_ChuoiVung({','.join(COLS)},ma_chay) VALUES({','.join(':'+c for c in COLS)},:run) "
    f"ON CONFLICT (ma_vung, thang_nam) DO UPDATE SET "
    + ",".join(f"{c}=EXCLUDED.{c}" for c in COLS[2:]) + ",ma_chay=EXCLUDED.ma_chay,ngay_cap_nhat=NOW()")


def extract(start, end, cloud=30, progress=lambda msg: None):
    """Trích xuất các năm [start, end] -> ML_ChuoiVung. Trả về (ma_chay, số dòng)."""
    run = store.new_run("TRICH_XUAT", dict(start=start, end=end, cloud=cloud))
    n_rows, errors = 0, []
    try:
        progress("Đang xác định biên khô/ướt gộp nhiều năm...")
        pooled = pooled_edges(range(start, end + 1), cloud)
        with engine.begin() as c:
            c.execute(text("INSERT INTO ML_BienGop(ma_chay,a,b,ts_min,so_khoang,nam_tu,nam_den) VALUES(:r,:a,:b,:t,:k,:y0,:y1)"),
                      dict(r=run, a=pooled["a"], b=pooled["b"], t=pooled["tmin"], k=pooled["bins"],
                           y0=pooled["nam_tu"], y1=pooled["nam_den"]))
        for y in range(start, end + 1):
            progress(f"Đang trích xuất năm {y} ({y-start+1}/{end-start+1})...")
            try:
                rows = ward_month_rows(y, cloud, pooled)
                with engine.begin() as c:
                    if rows:
                        c.execute(UPSERT, [dict(r, run=run) for r in rows])
                n_rows += len(rows)
            except Exception as e:                            # một năm lỗi không làm hỏng các năm khác
                errors.append(f"{y}: {e}")
        store.finish_run(run, "Thành công" if not errors else "Một phần", "; ".join(errors)[:1000])
    except Exception as e:
        store.finish_run(run, "Thất bại", str(e)[:1000])
        raise
    return run, n_rows
