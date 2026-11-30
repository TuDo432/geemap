# WebGIS theo dõi nhiệt độ, thảm xanh và khô hạn TP. Hồ Chí Minh

Ứng dụng web dùng ảnh Landsat 8/9 xử lý trên Google Earth Engine (GEE) để tính **LST** (nhiệt độ bề mặt), **NDVI** (thực vật) và **TVDI** (khô hạn) cho mùa khô (tháng 12 đến tháng 4) từ 2016 đến nay, hiển thị đến cấp phường/xã của TP.HCM sau sáp nhập 01/07/2025 (không gồm Côn Đảo).

Tài liệu này hướng dẫn **tải dự án về máy và chạy**.

---

## 1. Yêu cầu

- Python 3.10 trở lên
- PostgreSQL 15 trở lên (bắt buộc từ bản 15 vì schema dùng `NULLS NOT DISTINCT`)
- Tài khoản Google Earth Engine đã đăng ký và có một Google Cloud project dùng được cho Earth Engine
- Hai shapefile hành chính mới (xem mục 5): 34 tỉnh/thành và phường/xã
- Kết nối Internet (bản đồ nền Esri/OpenStreetMap, thư viện giao diện và GEE đều tải qua mạng)

## 2. Tải dự án và cài thư viện

```bash
git clone <đường-dẫn-repo> geemap
cd geemap

python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
```

Cài thư viện (nếu thư mục dự án có `requirements.txt` thì chạy `pip install -r requirements.txt`, nếu không thì cài trực tiếp):

```bash
pip install fastapi uvicorn earthengine-api sqlalchemy psycopg2-binary python-dotenv \
            pandas numpy scikit-learn matplotlib shapely pydantic
```

Phần học sâu (`app/ml/deep.py`) cần thêm `torch`, nhưng giao diện web không dùng đến nên có thể bỏ qua.

## 3. Đăng nhập Google Earth Engine

```bash
earthengine authenticate
```

Làm theo hướng dẫn trên trình duyệt. Ghi lại tên Google Cloud project của bạn (dùng cho `GEE_PROJECT` ở mục 6).

## 4. Tạo cơ sở dữ liệu PostgreSQL

```bash
createdb geegis
psql -d geegis -f sql/webgis_schema.sql
```

File này chạy lại nhiều lần được, không xóa dữ liệu đã có. Sau khi chạy, cơ sở dữ liệu có sẵn khu vực nghiên cứu, 9 mức phân cấp LST/TVDI, cấu hình tự động mặc định và danh mục thông số kỹ thuật.

## 5. Chuẩn bị dữ liệu ranh giới

1. Đặt 2 shapefile hành chính vào thư mục `data/shp/`. Tên file `.shp` phải chứa lần lượt `tỉnh_thành` (34 tỉnh/thành) và `phường_xã` (phường/xã). Mỗi shapefile cần đủ các file đi kèm (`.shx`, `.dbf`).
2. Chuyển sang GeoJSON:

   ```bash
   python scripts/shp_to_geojson.py --shp-dir data/shp
   ```

   Mặc định loại đặc khu Côn Đảo. Thêm `--co-con-dao` nếu muốn giữ.
3. Đưa dữ liệu lên Earth Engine và dựng lưới 0,05° (khoảng 5,5 km). Cần có `.env` với `GEE_PROJECT` (mục 6) trước khi chạy:

   ```bash
   python scripts/build_boundary.py
   ```

   Lệnh này in ra 3 đường dẫn asset (`hcm_outline`, `hcm_wards`, `hcm_grid`) để điền vào `.env`. Quá trình đợi GEE xử lý, có thể mất vài phút.

## 6. Tạo file `.env`

Tạo file `.env` ở thư mục gốc của dự án:

```ini
DB_URL=postgresql+psycopg2://<user>:<mat_khau>@localhost:5432/geegis
GEE_PROJECT=<ten_project_gee>
GEE_ASSET=projects/<ten_project_gee>/assets/hcm_grid
GEE_OUTLINE=projects/<ten_project_gee>/assets/hcm_outline
GEE_WARDS=projects/<ten_project_gee>/assets/hcm_wards
ADMIN_USER=<ten_admin>
ADMIN_PASS_HASH=<xem bước dưới>
AUTH_SECRET=<chuoi_ngau_nhien_dai>
SESSION_HOURS=8
COOKIE_SECURE=0
```

- `AUTH_SECRET`: nên đặt, nếu không mọi phiên đăng nhập mất mỗi lần khởi động lại server.
- `COOKIE_SECURE`: đặt `1` khi chạy qua HTTPS.

Tạo mật khẩu Admin:

```bash
python scripts/make_admin_hash.py
```

Dán dòng `ADMIN_PASS_HASH=...` vừa in ra vào `.env`.

## 7. Kiểm tra toàn bộ chuỗi (khuyến nghị)

```bash
python scripts/smoke_test.py 2025
```

Script kiểm tra lần lượt: `.env`, PostgreSQL, GEE, tính thử 1 năm, lưu vào cơ sở dữ liệu và đọc lại. In `TẤT CẢ OK` là sẵn sàng chạy. Bước tính có thể mất 1 đến 3 phút.

## 8. Chạy web

```bash
python -m uvicorn app.main:app
```

Mở http://127.0.0.1:8000.

Lần đầu, đăng nhập Admin, vào **Bản đồ › Quét chuỗi thời gian** và bấm **Quét & lưu** để nạp số liệu các năm. Lần đầu mỗi năm tính trên GEE có thể mất 1 đến 3 phút.

## 9. Phân quyền

| Vai trò | Quyền |
|---|---|
| Khách | Xem bản đồ và chuỗi thời gian |
| Thành viên | Đăng ký trên web, được Admin duyệt; dùng thêm thống kê, công cụ, xuất dữ liệu |
| Admin | Toàn quyền: quét dữ liệu, tự động hóa, quản lý người dùng |

Tài khoản Admin nằm trong `.env`, tài khoản Thành viên nằm trong bảng `TaiKhoan`.

## 10. Phân tích học máy (tùy chọn)

Chạy ngoài web:

```bash
python scripts/run_ml.py
```

Bước trích xuất từ GEE (167 phường/xã nhân từng tháng, từng năm) khá chậm, chỉ cần chạy lại khi có thêm năm mới. Muốn phân tích lại từ dữ liệu đã có:

```bash
python scripts/run_ml.py --skip-extract
```

Kết quả hiển thị ở **Công cụ › Học máy**.

## 11. Xử lý sự cố

| Triệu chứng | Cách xử lý |
|---|---|
| `syntax error ... NULLS NOT DISTINCT` | PostgreSQL cũ hơn 15, hãy nâng cấp |
| `relation ... does not exist` | Chưa chạy `sql/webgis_schema.sql`, hoặc `DB_URL` trỏ nhầm database |
| Không đăng nhập được Admin | Kiểm tra `ADMIN_USER` và `ADMIN_PASS_HASH` trong `.env`, rồi khởi động lại server. Sai quá 5 lần sẽ bị khóa 1 phút |
| Phường/xã không hiện | Kiểm tra `GEE_WARDS` trong `.env` và asset `hcm_wards` đã tải xong trên Earth Engine |
| Không có ảnh Landsat cho một năm | Tăng ngưỡng mây ("Mây tối đa") |
| Bản đồ nền không tải | Kiểm tra kết nối mạng, hoặc chọn nền khác ở góc trên bên phải bản đồ |

## 12. Xóa sạch cơ sở dữ liệu và làm lại

**Cảnh báo: lệnh dưới xóa toàn bộ dữ liệu.** Sau đó chạy lại bước 4.

```sql
DROP VIEW  IF EXISTS vw_LichSu_QuetChiTiet, vw_KetQua_TheoLuotQuet;
DROP TABLE IF EXISTS
    ML_DuBao, ML_HuanLuyen, ML_MoHinh, ML_DoQuanTrong, ML_DiemNong, ML_BatThuong, ML_CumHoSo, ML_Cum,
    ML_TuongQuan, ML_XuHuong, ML_BienGop, ML_ChuoiVung, ML_LichSuChay,
    TaiKhoan, TuDong_ChupNhanh, TuDong_NhatKy, TuDong_CauHinh,
    Anh_KetQua, KetQua_Vung, HeSo_TinhToan, KetQua_ThongKe, LuotQuet_ThamSo,
    NhatKy_ThaoTac, ChiTiet_BaoCao, BaoCao_ThongKe, TVDI_BienGop,
    ChiSo_MoiTruong_TheoThang, ChiSo_MoiTruong_TheoNam, Anh_VeTinh, LichSu_QuetDuLieu,
    ThongSo_KyThuat, PhanCap_UHI_Khohan, RanhGioi_HanhChinh CASCADE;
```

Riêng biên TVDI gộp (tính một lần rồi lưu) muốn tính lại thì chạy: `DELETE FROM TVDI_BienGop WHERE Nguong_May = 30;`

## Nguồn dữ liệu

Landsat 8/9 Collection 2 Level-2 (USGS) xử lý trên Google Earth Engine. Kết quả là số liệu hỗ trợ theo dõi, không thay thế đo đạc thực địa.
