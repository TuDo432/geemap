#!/usr/bin/env python3
"""Tự động sửa các file có sẵn để tích hợp "TVDI biên gộp" + tab "Học máy".

Cách dùng (đặt file này ở THƯ MỤC GỐC của dự án, cạnh thư mục app/ và static/):
    python apply_patch.py --dry-run     # chỉ kiểm tra, không ghi gì
    python apply_patch.py               # áp dụng thật (mỗi file được sao lưu thành <tên>.bak_tvdi)

An toàn:
  - Mỗi chỗ sửa phải tìm thấy ĐÚNG 1 vị trí; không thấy hoặc thấy nhiều hơn 1 -> báo lỗi và KHÔNG ghi gì cả.
  - File .py sau khi sửa được kiểm tra cú pháp trước khi ghi.
  - Chạy lại nhiều lần được: chỗ nào đã sửa rồi thì bỏ qua.
  - Giữ nguyên kiểu xuống dòng (CRLF/LF) của file gốc.
"""
import argparse, ast, os, re, shutil, sys

OPS = []   # mỗi phần tử: dict(file, old, new, check, regex=False, append=False)


def op(file, old, new, check, regex=False):
    OPS.append(dict(file=file, old=old, new=new, check=check, regex=regex, append=False))


def append(file, new, check):
    OPS.append(dict(file=file, old=None, new=new, check=check, regex=False, append=True))


# =====================================================================================================
# app/gee_service.py
# =====================================================================================================
G = "app/gee_service.py"
op(G, "import os, time, urllib.request\n",
   "import logging, os, time, urllib.request\nfrom sqlalchemy import text\n", "from sqlalchemy import text")
op(G, "from .indices import L8, L9, INDICES, VIS, prep, fit_edges, edge_stats, tvdi_image\n",
   "from .indices import L8, L9, INDICES, VIS, prep, fit_edges, edge_stats, tvdi_image\nfrom .db import engine\n",
   "from .db import engine")
op(G, 'ee.Initialize(project=os.getenv("GEE_PROJECT"))\n',
   'ee.Initialize(project=os.getenv("GEE_PROJECT"))\nlog = logging.getLogger("uvicorn.error")\n',
   'log = logging.getLogger("uvicorn.error")')
op(G, '    return _put(key, {"img": img, "n_images": len(meta), "meta": meta, "edges": edges, "city": city, "r": corr.get("correlation")})',
   '    return _put(key, {"img": img, "n_images": len(meta), "meta": meta, "edges": edges, "city": city, "r": corr.get("correlation"),\n'
   '                      "bins": bins, "tmin": tmin})',
   '"bins": bins, "tmin": tmin')
op(G, '    d, roi, col, out = year_data(year, cloud_max), OUTLINE.geometry(), _col(year, cloud_max), []\n',
   '    d, roi, col, out = year_data(year, cloud_max), OUTLINE.geometry(), _col(year, cloud_max), []\n'
   '    pooled = pooled_edges(cloud_max)\n',
   "pooled = pooled_edges(cloud_max)")
op(G, '        full = ndvi.addBands(lst).addBands(tvdi_image(ndvi, lst, d["edges"]))\n',
   '        full = (ndvi.addBands(lst).addBands(tvdi_image(ndvi, lst, d["edges"]))\n'
   '                .addBands(tvdi_image(ndvi, lst, pooled).rename("TVDI_GOP")))\n',
   '.rename("TVDI_GOP")')
op(G, '        out.append({"ym": ym, "n": sum(m["properties"]["date"][:7] == ym for m in d["meta"]),\n',
   '        out.append({"ym": ym, "n": sum(m["properties"]["date"][:7] == ym for m in d["meta"]),\n'
   '                    "gop": r.get("TVDI_GOP_mean"),\n',
   '"gop": r.get("TVDI_GOP_mean")')
append(G, '''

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
        log.exception("Không đọc được TVDI_BienGop (đã chạy sql/tvdi_gop.sql chưa?)")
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
''', "def pooled_edges(cloud_max=30):")

# =====================================================================================================
# app/main.py
# =====================================================================================================
M = "app/main.py"
op(M, "from . import auth", "from .ml import api as ml_api\nfrom . import auth", "from .ml import api as ml_api")
op(M, "app.include_router(auth.router)",
   "app.include_router(ml_api.router)                     # /api/ml/* (chỉ đọc kết quả học máy)\napp.include_router(auth.router)",
   "app.include_router(ml_api.router)")
op(M, "Ma_KhuVuc,Ma_LuotQuet)\nVALUES(:nam,:lst,:ndvi,:tvdi,:lmin,:lmax,:kv,:run)",
   "Ma_KhuVuc,Ma_LuotQuet,TVDI_Gop)\nVALUES(:nam,:lst,:ndvi,:tvdi,:lmin,:lmax,:kv,:run,:gop)",
   ":kv,:run,:gop)")
op(M, 'Ngay_CapNhat=NOW(), Ma_LuotQuet=EXCLUDED.Ma_LuotQuet""")',
   'Ngay_CapNhat=NOW(), Ma_LuotQuet=EXCLUDED.Ma_LuotQuet, TVDI_Gop=EXCLUDED.TVDI_Gop""")',
   "TVDI_Gop=EXCLUDED.TVDI_Gop")
op(M, 'def _save_year(run_id, y, d):\n    city = d["city"]\n',
   'def _save_year(run_id, y, d, cloud=30):\n    city = d["city"]\n'
   '    try:                                  # TVDI biên gộp (so sánh được giữa các năm) cho chuỗi thời gian\n'
   '        gop = g.tvdi_gop_mean(y, cloud)\n'
   '        gop = None if gop is None else round(gop, 3)\n'
   '    except Exception:\n'
   '        log.exception(f"Không tính được TVDI biên gộp năm {y}"); gop = None\n',
   "def _save_year(run_id, y, d, cloud=30):")
op(M, 'lmin=v("LST", "min", 2), lmax=v("LST", "max", 2), run=run_id, kv=REGION)',
   'lmin=v("LST", "min", 2), lmax=v("LST", "max", 2), run=run_id, kv=REGION, gop=gop)',
   "kv=REGION, gop=gop)")
op(M, 'd = g.year_data(y, cloud); _save_year(run_id, y, d); JOB["ok"] += 1',
   'd = g.year_data(y, cloud); _save_year(run_id, y, d, cloud); JOB["ok"] += 1',
   "_save_year(run_id, y, d, cloud)")
op(M, 'tvdi=round(r["stats"]["TVDI"]["mean"], 3), n=r["n"], kv=REGION) for r in ok]',
   'tvdi=round(r["stats"]["TVDI"]["mean"], 3), n=r["n"], kv=REGION,\n'
   '                   gop=None if r.get("gop") is None else round(r["gop"], 3)) for r in ok]',
   'gop=None if r.get("gop") is None')
op(M, "INSERT INTO ChiSo_MoiTruong_TheoThang(Thang_Nam,Nam,LST_TrungBinh,NDVI_TrungBinh,TVDI_TrungBinh,SoAnh,Ma_KhuVuc)",
   "INSERT INTO ChiSo_MoiTruong_TheoThang(Thang_Nam,Nam,LST_TrungBinh,NDVI_TrungBinh,TVDI_TrungBinh,SoAnh,Ma_KhuVuc,TVDI_Gop)",
   "SoAnh,Ma_KhuVuc,TVDI_Gop)")
op(M, '"VALUES(:ym,:y,:lst,:ndvi,:tvdi,:n,:kv)"', '"VALUES(:ym,:y,:lst,:ndvi,:tvdi,:n,:kv,:gop)"', ":n,:kv,:gop)")
# timeseries(): TVDI biên gộp trả dưới tên cũ TVDI_TrungBinh; biên riêng đổi thành TVDI_Nam. (report() không bị đụng tới)
op(M, r'"SELECT Nam,LST_TrungBinh,NDVI_TrungBinh,TVDI_TrungBinh,LST_Min,LST_Max "\s*\n\s*'
      r'"FROM ChiSo_MoiTruong_TheoNam WHERE Ma_KhuVuc=:k ORDER BY Nam"\), dict\(k=REGION\)\)\]',
   '"SELECT Nam,LST_TrungBinh,NDVI_TrungBinh,TVDI_Gop AS TVDI_TrungBinh,TVDI_TrungBinh AS TVDI_Nam,LST_Min,LST_Max "\n'
   '            "FROM ChiSo_MoiTruong_TheoNam WHERE Ma_KhuVuc=:k AND TVDI_Gop IS NOT NULL ORDER BY Nam"), dict(k=REGION))]',
   "TVDI_Gop AS TVDI_TrungBinh,TVDI_TrungBinh AS TVDI_Nam", regex=True)
op(M, '"SELECT Thang_Nam,Nam,LST_TrungBinh,NDVI_TrungBinh,TVDI_TrungBinh,SoAnh "',
   '"SELECT Thang_Nam,Nam,LST_TrungBinh,NDVI_TrungBinh,TVDI_Gop AS TVDI_TrungBinh,SoAnh "',
   "TVDI_Gop AS TVDI_TrungBinh,SoAnh")
op(M, '"FROM ChiSo_MoiTruong_TheoThang WHERE Ma_KhuVuc=:k ORDER BY Thang_Nam"',
   '"FROM ChiSo_MoiTruong_TheoThang WHERE Ma_KhuVuc=:k AND TVDI_Gop IS NOT NULL ORDER BY Thang_Nam"',
   "AND TVDI_Gop IS NOT NULL ORDER BY Thang_Nam")

# =====================================================================================================
# app/auth.py · app/db.py · app/ml/features.py
# =====================================================================================================
op("app/auth.py", '"/api/geotiff", "/api/cartomap")', '"/api/geotiff", "/api/cartomap", "/api/ml/")', '"/api/ml/"')
op("app/db.py", '"d_lst": "D_LST",', '"tvdi_gop": "TVDI_Gop", "tvdi_nam": "TVDI_Nam",\n    "d_lst": "D_LST",', '"tvdi_nam": "TVDI_Nam"')
op("app/ml/features.py", "pooled = pooled_edges(range(start, end + 1), cloud)", "pooled = g.pooled_edges(cloud)",
   "pooled = g.pooled_edges(cloud)")

# =====================================================================================================
# static/js/nav.js · static/index.html
# =====================================================================================================
op("static/js/nav.js", "if(t==='hist')loadRuns();}", "if(t==='hist')loadRuns();\n if(t==='ml')loadMl();}", "if(t==='ml')loadMl();")

H = "static/index.html"
op(H, """<button data-t="ana" onclick="setTool('ana')">Phân tích &amp; đánh giá</button></div></div>""",
   """<button data-t="ana" onclick="setTool('ana')">Phân tích &amp; đánh giá</button>
   <button data-t="ml" onclick="setTool('ml')">Học máy</button></div></div>""", """data-t="ml" onclick="setTool('ml')">""")

ML_PANE = """  <div class="tool-pane" id="tp-ml"><div class="pg">
   <div class="seg wrap seg-stats" id="mlseg">
    <button data-t="trend" class="on" onclick="setMl('trend')">Xu hướng</button>
    <button data-t="cum" onclick="setMl('cum')">Phân cụm</button>
    <button data-t="nong" onclick="setMl('nong')">Điểm nóng bền vững</button>
    <button data-t="dq" onclick="setMl('dq')">Yếu tố chi phối</button>
    <button data-t="tq" onclick="setMl('tq')">Tương quan</button>
    <button data-t="bt" onclick="setMl('bt')">Bất thường</button></div>
   <div class="row row-stat">
    <label id="mlIdxL">Chỉ số<select id="mlIdx" onchange="drawMl()"><option value="lst">LST</option><option value="ndvi">NDVI</option><option value="tvdi_gop">TVDI (biên gộp)</option><option value="ndbi">NDBI</option><option value="built">Tỷ lệ xây dựng</option></select></label>
    <label id="mlYrL" style="display:none">Năm<select id="mlYr" onchange="drawMl()"></select></label>
    <button class="b alt btn-flush" id="mlPaint" onclick="mlPaint()" style="display:none">Tô lên bản đồ</button></div>
   <div class="msg" id="mlmsg"></div><div class="msg msg-desc" id="mlDesc"></div>
   <div id="mlSum" class="ana-sum" style="display:none"></div>
   <div id="mlw" class="tw mt-8" style="max-height:65vh"></div>
  </div></div>
"""
# chèn khung tab ngay trước </section> đóng mục Công cụ (</section> đứng liền trước </main>)
op(H, r"(</section>)(\s*</main>)", lambda m: ML_PANE + m.group(1) + m.group(2), 'id="tp-ml"', regex=True)
op(H, '<script src="/static/js/main.js?v=7"></script>',
   '<script src="/static/js/ml.js?v=1"></script>\n<script src="/static/js/main.js?v=7"></script>', "/static/js/ml.js?v=1")
op(H, "/static/js/nav.js?v=6", "/static/js/nav.js?v=7", "/static/js/nav.js?v=7")
op(H, "Mùa khô được tổng hợp từ T12 năm trước đến T4 nên giá trị theo mùa chính là giá trị của năm.",
   "Mùa khô được tổng hợp từ T12 năm trước đến T4 nên giá trị theo mùa chính là giá trị của năm. "
   "TVDI trong chuỗi dùng biên khô/ướt gộp 2016–2025 nên so sánh được giữa các năm; bản đồ từng năm dùng biên riêng của năm đó.",
   "biên khô/ướt gộp 2016–2025")


# =====================================================================================================
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="thư mục gốc dự án (mặc định: thư mục hiện tại)")
    ap.add_argument("--dry-run", action="store_true", help="chỉ kiểm tra, không ghi file")
    a = ap.parse_args()

    files = {}
    for o in OPS:
        files.setdefault(o["file"], []).append(o)
    results, errors = {}, []
    for rel, ops in files.items():
        path = os.path.join(a.root, *rel.split("/"))
        if not os.path.isfile(path):
            errors.append(f"[{rel}] không thấy file (chạy lệnh ở thư mục gốc dự án, hoặc dùng --root)."); continue
        raw = open(path, "rb").read()
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        changed = 0
        for k, o in enumerate(ops, 1):
            if o["check"] in text:
                print(f"  = [{rel}] #{k}: đã áp dụng trước đó, bỏ qua"); continue
            if o["append"]:
                text = text.rstrip("\n") + "\n" + o["new"]; changed += 1; continue
            if o["regex"]:
                n = len(re.findall(o["old"], text))
                if n != 1:
                    errors.append(f"[{rel}] #{k}: tìm thấy {n} vị trí (cần đúng 1) cho mẫu: {o['old'][:90]}..."); continue
                text = re.sub(o["old"], o["new"], text, count=1); changed += 1
            else:
                n = text.count(o["old"])
                if n != 1:
                    errors.append(f"[{rel}] #{k}: tìm thấy {n} vị trí (cần đúng 1) cho đoạn: {o['old'][:90]!r}"); continue
                text = text.replace(o["old"], o["new"], 1); changed += 1
        if rel.endswith(".py"):
            try:
                ast.parse(text)
            except SyntaxError as e:
                errors.append(f"[{rel}] sau khi sửa bị lỗi cú pháp dòng {e.lineno}: {e.msg}")
        results[rel] = (path, text, crlf, changed)

    if errors:
        print("\nCÓ LỖI, CHƯA GHI GÌ CẢ:")
        for e in errors:
            print("  ✗", e)
        print("\nGửi nguyên thông báo này cho mình kèm đoạn code tại chỗ đó để mình chỉnh script.")
        sys.exit(1)

    for rel, (path, text, crlf, changed) in results.items():
        print(f"  {'(thử) ' if a.dry_run else ''}{rel}: {changed} chỗ sửa")
        if a.dry_run or not changed:
            continue
        shutil.copyfile(path, path + ".bak_tvdi")
        with open(path, "wb") as f:
            f.write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("\nKiểm tra xong, mọi vị trí đều khớp." if a.dry_run else
          "\nĐã sửa xong. File gốc được sao lưu thành *.bak_tvdi (xóa đi khi đã chạy ổn).")


if __name__ == "__main__":
    main()
