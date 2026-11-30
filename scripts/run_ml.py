"""Chạy phân tích học máy OFFLINE (không chạy trong web): GEE -> ML_ChuoiVung -> phân tích -> ML_* (PostgreSQL).

Cách chạy (tại thư mục gốc, sau khi đã chạy sql/ml_schema.sql và sql/tvdi_gop.sql):
    python scripts/run_ml.py                        # trích xuất 2016 -> năm hiện tại rồi phân tích
    python scripts/run_ml.py --skip-extract         # chỉ phân tích lại từ dữ liệu đã có trong ML_ChuoiVung
    python scripts/run_ml.py --start 2016 --end 2025 --cloud 30

Bước trích xuất (GEE) chậm nhất (167 phường/xã × từng tháng × từng năm), chỉ cần chạy lại khi có thêm năm mới.
Bước phân tích (Mann–Kendall/Sen, tương quan, K-means, bất thường, điểm nóng bền vững, yếu tố chi phối) chỉ mất vài phút.
"""
import argparse, os, sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=int, default=2016)
    ap.add_argument("--end", type=int, default=date.today().year)
    ap.add_argument("--cloud", type=int, default=30, help="ngưỡng mây tối đa (%%), phải khớp với biên gộp đã lưu")
    ap.add_argument("--skip-extract", action="store_true", help="bỏ qua bước lấy dữ liệu từ GEE")
    a = ap.parse_args()

    from app.ml import store, analysis          # import muộn: bước phân tích không cần khởi tạo GEE

    if not a.skip_extract:
        from app.ml import features
        print(f"[1/2] Trích xuất GEE {a.start}–{a.end} (mây < {a.cloud}%) ...")
        run, n = features.extract(a.start, a.end, a.cloud, progress=lambda m: print("   ", m))
        print(f"      Xong lượt #{run}: {n} dòng phường/xã × tháng.")
    else:
        print("[1/2] Bỏ qua trích xuất, dùng dữ liệu có sẵn trong ML_ChuoiVung.")

    panel = store.load_panel()
    if panel.empty:
        sys.exit("ML_ChuoiVung đang trống: hãy chạy lại không có --skip-extract.")
    ys = sorted(panel["nam"].unique())
    print(f"[2/2] Phân tích: {panel['ma_vung'].nunique()} phường/xã, mùa khô {ys[0]}–{ys[-1]} ({len(ys)} năm).")
    if len(ys) < 4:
        print("      CẢNH BÁO: dưới 4 năm nên Mann–Kendall sẽ không có kết quả.")

    run = store.new_run("PHAN_TICH", dict(start=int(ys[0]), end=int(ys[-1]), cloud=a.cloud, so_nam=len(ys)))
    try:
        res = analysis.run_all(panel)
        for table, df in res.items():
            n = store.save_df(table, df, run)
            print(f"      {table:16s} {n:6d} dòng")
        store.finish_run(run, "Thành công", "")
    except Exception as e:
        store.finish_run(run, "Thất bại", str(e)[:1000])
        raise
    print(f"Xong. Lượt phân tích #{run}. Mở web › Công cụ › Học máy để xem.")


if __name__ == "__main__":
    main()
