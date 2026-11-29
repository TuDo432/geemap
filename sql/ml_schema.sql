-- ml_schema.sql (PostgreSQL). Chạy SAU progis_2 / progis_1 / progis_bosung. Chạy lại nhiều lần được.
-- Nguyên tắc: mỗi lần trích xuất / phân tích / huấn luyện là một "lượt chạy" (ML_LichSuChay);
-- mọi bảng kết quả gắn Ma_Chay nên tra ngược được kết quả cũ, không ghi đè.

CREATE TABLE IF NOT EXISTS ML_LichSuChay (
    Ma_Chay    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Loai       VARCHAR(20) NOT NULL,              -- TRICH_XUAT | PHAN_TICH | HUAN_LUYEN
    Bat_Dau    TIMESTAMP DEFAULT NOW(),
    Ket_Thuc   TIMESTAMP,
    Trang_Thai VARCHAR(20) DEFAULT 'Đang chạy',
    Tham_So    JSONB,
    Ghi_Chu    TEXT
);

-- 1) Dữ liệu GEE: phường/xã × tháng (mùa khô T12–T4). Đây là "kho" cho mọi phân tích và huấn luyện.
CREATE TABLE IF NOT EXISTS ML_ChuoiVung (
    Ma_Vung   VARCHAR(30) NOT NULL,
    Thang_Nam VARCHAR(7)  NOT NULL,               -- 'YYYY-MM'
    Nam       INT NOT NULL,                       -- năm của mùa khô (T12 năm trước → T4)
    Ten_Vung  VARCHAR(120),                       -- "Phường X" (khớp tên lớp ranh giới trên bản đồ)
    Loai_Vung VARCHAR(20),
    LST DOUBLE PRECISION, NDVI DOUBLE PRECISION,
    TVDI DOUBLE PRECISION,                        -- biên khô/ướt riêng của từng năm
    TVDI_Gop DOUBLE PRECISION,                    -- biên khô/ướt GỘP nhiều năm -> so sánh được giữa các năm
    NDBI DOUBLE PRECISION, MNDWI DOUBLE PRECISION, ALBEDO DOUBLE PRECISION,
    Built DOUBLE PRECISION, Trees DOUBLE PRECISION,   -- Dynamic World, trung bình mùa khô
    Elev DOUBLE PRECISION, Slope DOUBLE PRECISION,    -- NASADEM
    So_Pixel  INT,
    Ma_Chay   INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE SET NULL,
    Ngay_Cap_Nhat TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (Ma_Vung, Thang_Nam)
);
CREATE INDEX IF NOT EXISTS IX_MLCV_Nam ON ML_ChuoiVung (Nam);

CREATE TABLE IF NOT EXISTS ML_BienGop (           -- biên khô/ướt gộp đã dùng (để tái lập TVDI_Gop)
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    A DOUBLE PRECISION, B DOUBLE PRECISION, Ts_Min DOUBLE PRECISION, So_Khoang INT,
    Nam_Tu INT, Nam_Den INT
);

-- 2) Kết quả phân tích (mỗi bảng = một đoạn dữ liệu phân tích hiển thị trên hệ thống)
CREATE TABLE IF NOT EXISTS ML_XuHuong (           -- Mann–Kendall + độ dốc Sen theo từng phường/xã
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), Chi_So VARCHAR(12),
    Sen_Nam DOUBLE PRECISION, Z DOUBLE PRECISION, P DOUBLE PRECISION, N_Nam INT, Ket_Luan VARCHAR(40)
);
CREATE TABLE IF NOT EXISTS ML_TuongQuan (         -- tương quan giữa các phường/xã theo năm (Nam = 0: gộp mọi năm)
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Nam INT, Bien_Y VARCHAR(12), Bien_X VARCHAR(12),
    R DOUBLE PRECISION, Rho DOUBLE PRECISION, R2 DOUBLE PRECISION, N INT
);
CREATE TABLE IF NOT EXISTS ML_Cum (               -- phân cụm phường/xã (K-means, K chọn theo silhouette)
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), Cum INT, Ten_Cum VARCHAR(60)
);
CREATE TABLE IF NOT EXISTS ML_CumHoSo (           -- hồ sơ trung bình từng cụm
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Cum INT, Ten_Cum VARCHAR(60), So_Vung INT, Silhouette DOUBLE PRECISION,
    LST DOUBLE PRECISION, NDVI DOUBLE PRECISION, TVDI_Gop DOUBLE PRECISION, NDBI DOUBLE PRECISION,
    Built DOUBLE PRECISION, Albedo DOUBLE PRECISION, Sen_LST DOUBLE PRECISION
);
CREATE TABLE IF NOT EXISTS ML_BatThuong (         -- z-score của từng phường/xã so với lịch sử của chính nó
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), Nam INT, Chi_So VARCHAR(12),
    Gia_Tri DOUBLE PRECISION, Z DOUBLE PRECISION, Muc VARCHAR(30)
);
CREATE TABLE IF NOT EXISTS ML_DiemNong (          -- độ bền điểm nóng: số năm nằm trong 10% nóng nhất
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), So_Nam INT, So_Nam_Top10 INT,
    Ty_Le DOUBLE PRECISION, LST_TB DOUBLE PRECISION, Phan_Loai VARCHAR(30)
);
CREATE TABLE IF NOT EXISTS ML_DoQuanTrong (       -- yếu tố chi phối (HistGradientBoosting + hoán vị, chia theo phường/xã)
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Muc_Tieu VARCHAR(12), Bien VARCHAR(12), Do_Quan_Trong DOUBLE PRECISION, Do_Lech DOUBLE PRECISION,
    R2_CV DOUBLE PRECISION, RMSE_CV DOUBLE PRECISION, N INT
);

-- 3) Học sâu: mô hình, đường huấn luyện, dự báo
CREATE TABLE IF NOT EXISTS ML_MoHinh (
    Ma_MoHinh INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ten_MoHinh VARCHAR(60), Giai_Doan VARCHAR(12),     -- KIEM_DINH | TEST | DU_BAO
    Chi_So VARCHAR(12), Nam_Train_Den INT, Nam_Danh_Gia VARCHAR(20), So_Mau_Train INT,
    RMSE DOUBLE PRECISION, MAE DOUBLE PRECISION, R2 DOUBLE PRECISION,
    RMSE_Naive DOUBLE PRECISION, RMSE_KhiHau DOUBLE PRECISION,
    Ky_Nang DOUBLE PRECISION,                          -- 1 - RMSE/RMSE_baseline tốt nhất (>0: thắng baseline)
    Phu_KTC DOUBLE PRECISION,                          -- tỷ lệ giá trị thật nằm trong khoảng [q10, q90]
    Tham_So JSONB
);
CREATE TABLE IF NOT EXISTS ML_HuanLuyen (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Epoch INT, Loss_Train DOUBLE PRECISION, Loss_Val DOUBLE PRECISION
);
CREATE TABLE IF NOT EXISTS ML_DuBao (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), Nam INT, Thang_Nam VARCHAR(7), Chi_So VARCHAR(12),
    Loai_DL VARCHAR(12),                               -- KIEM_DINH | TEST | DU_BAO
    Thuc DOUBLE PRECISION, Du_Bao DOUBLE PRECISION, Can_Duoi DOUBLE PRECISION, Can_Tren DOUBLE PRECISION,
    Naive DOUBLE PRECISION, Khi_Hau DOUBLE PRECISION
);
CREATE INDEX IF NOT EXISTS IX_MLDB_Chay ON ML_DuBao (Ma_Chay, Loai_DL, Chi_So);
