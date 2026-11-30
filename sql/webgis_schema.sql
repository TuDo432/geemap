CREATE TABLE IF NOT EXISTS RanhGioi_HanhChinh (
    Ma_KhuVuc      VARCHAR(20) PRIMARY KEY,
    Ten_KhuVuc     VARCHAR(100) NOT NULL,
    QuocGia        VARCHAR(50)  NOT NULL DEFAULT 'Vietnam',
    DienTich_Km2   DOUBLE PRECISION,
    ToaDo_TrungTam VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS PhanCap_UHI_Khohan (
    Ma_PhanCap  INT PRIMARY KEY,
    Loai_Chiso  VARCHAR(10) NOT NULL,
    Nguong_Duoi DOUBLE PRECISION NOT NULL,
    Nguong_Tren DOUBLE PRECISION NOT NULL,
    Ten_MucDo   VARCHAR(50) NOT NULL,
    Ma_Mau_Hex  VARCHAR(10)
);

CREATE TABLE IF NOT EXISTS ThongSo_KyThuat (
    Ma_ThongSo      VARCHAR(50) PRIMARY KEY,
    Nhom            VARCHAR(30)  NOT NULL,
    Ten_ThongSo     VARCHAR(150) NOT NULL,
    GiaTri          VARCHAR(500) NOT NULL,
    DonVi           VARCHAR(30),
    MoTa            VARCHAR(500),
    Nguon_ThamChieu VARCHAR(200),
    Ngay_CapNhat    TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS LichSu_QuetDuLieu (
    Ma_LuotQuet           INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ThoiGian_Quet         TIMESTAMP DEFAULT NOW(),
    Nam_BatDau            INT NOT NULL,
    Nam_KetThuc           INT NOT NULL,
    SoLuong_Nam_ThanhCong INT DEFAULT 0,
    TrangThai             VARCHAR(50) DEFAULT 'Thành công',
    ThoiGian_XuLy_Giay    DOUBLE PRECISION,
    NguoiThucHien         VARCHAR(100) DEFAULT 'System_User',
    Che_Do                VARCHAR(10) NOT NULL DEFAULT 'NAM',
    Thang_BatDau          VARCHAR(7),
    Thang_KetThuc         VARCHAR(7),
    Nguong_May_Max        INT,
    Ghi_Chu               VARCHAR(500)
);

CREATE TABLE IF NOT EXISTS Anh_VeTinh (
    Ma_Anh       VARCHAR(100) PRIMARY KEY,
    Loai_VeTinh  VARCHAR(20) NOT NULL,
    Ngay_ThuNhan DATE NOT NULL,
    Nam_GiamSat  INT NOT NULL,
    Mua_GiamSat  VARCHAR(20) DEFAULT 'Mùa khô',
    TyLe_May     DOUBLE PRECISION,
    Ma_KhuVuc    VARCHAR(20),
    CONSTRAINT FK_AnhVeTinh_RanhGioi
        FOREIGN KEY (Ma_KhuVuc) REFERENCES RanhGioi_HanhChinh(Ma_KhuVuc) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ChiSo_MoiTruong_TheoNam (
    Ma_ThongKe     INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Nam            INT UNIQUE NOT NULL,
    LST_TrungBinh  DECIMAL(5,2) NOT NULL,
    NDVI_TrungBinh DECIMAL(4,3) NOT NULL,
    TVDI_TrungBinh DECIMAL(4,3) NOT NULL,
    TVDI_Gop       DECIMAL(4,3),
    LST_Min        DECIMAL(5,2),
    LST_Max        DECIMAL(5,2),
    Ngay_CapNhat   TIMESTAMP DEFAULT NOW(),
    Ma_KhuVuc      VARCHAR(20) DEFAULT 'HCM_ROI',
    Ma_LuotQuet    INT NULL,
    CONSTRAINT FK_ChiSo_RanhGioi
        FOREIGN KEY (Ma_KhuVuc) REFERENCES RanhGioi_HanhChinh(Ma_KhuVuc),
    CONSTRAINT FK_ChiSo_LichSuQuet
        FOREIGN KEY (Ma_LuotQuet) REFERENCES LichSu_QuetDuLieu(Ma_LuotQuet) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS ChiSo_MoiTruong_TheoThang (
    Thang_Nam      VARCHAR(7) PRIMARY KEY,
    Nam            INT NOT NULL,
    LST_TrungBinh  DECIMAL(5,2),
    NDVI_TrungBinh DECIMAL(4,3),
    TVDI_TrungBinh DECIMAL(4,3),
    TVDI_Gop       DECIMAL(4,3),
    SoAnh          INT,
    Ma_KhuVuc      VARCHAR(20) DEFAULT 'HCM_ROI',
    CONSTRAINT FK_Thang_ChiSo FOREIGN KEY (Nam)
        REFERENCES ChiSo_MoiTruong_TheoNam(Nam) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS TVDI_BienGop (
    Nguong_May INT PRIMARY KEY,
    A          DOUBLE PRECISION NOT NULL,
    B          DOUBLE PRECISION NOT NULL,
    Ts_Min     DOUBLE PRECISION NOT NULL,
    So_Khoang  INT,
    Nam_Tu     INT,
    Nam_Den    INT,
    Ngay_Tao   TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS BaoCao_ThongKe (
    Ma_BaoCao     INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ten_BaoCao    VARCHAR(200) NOT NULL,
    Ngay_Tao      TIMESTAMP DEFAULT NOW(),
    DinhDang_File VARCHAR(10) DEFAULT 'CSV',
    DuongDan_File VARCHAR(500),
    GhiChu        TEXT,
    Ma_LuotQuet   INT REFERENCES LichSu_QuetDuLieu(Ma_LuotQuet) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS ChiTiet_BaoCao (
    Ma_ChiTiet        INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ma_BaoCao         INT NOT NULL,
    Nam               INT NOT NULL,
    LST_TrungBinh     DECIMAL(5,2),
    NDVI_TrungBinh    DECIMAL(4,3),
    TVDI_TrungBinh    DECIMAL(4,3),
    DanhGia_MoiTruong VARCHAR(200),
    CONSTRAINT FK_ChiTietBaoCao_BaoCao
        FOREIGN KEY (Ma_BaoCao) REFERENCES BaoCao_ThongKe(Ma_BaoCao) ON DELETE CASCADE,
    CONSTRAINT FK_ChiTietBaoCao_ChiSo
        FOREIGN KEY (Nam) REFERENCES ChiSo_MoiTruong_TheoNam(Nam)
);

CREATE TABLE IF NOT EXISTS NhatKy_ThaoTac (
    Ma_NhatKy  INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ThoiGian   TIMESTAMP DEFAULT NOW(),
    HanhDong   VARCHAR(100) NOT NULL,
    ChiSo_Chon VARCHAR(20),
    Nam_Chon   INT,
    DiaChi_IP  VARCHAR(50)
);

CREATE TABLE IF NOT EXISTS LuotQuet_ThamSo (
    Ma_LuotQuet        INT NOT NULL,
    Ma_ThongSo         VARCHAR(50) NOT NULL,
    GiaTri_TaiThoiDiem VARCHAR(500) NOT NULL,
    CONSTRAINT PK_LuotQuet_ThamSo PRIMARY KEY (Ma_LuotQuet, Ma_ThongSo),
    CONSTRAINT FK_LQTS_LuotQuet FOREIGN KEY (Ma_LuotQuet) REFERENCES LichSu_QuetDuLieu(Ma_LuotQuet) ON DELETE CASCADE,
    CONSTRAINT FK_LQTS_ThongSo  FOREIGN KEY (Ma_ThongSo)  REFERENCES ThongSo_KyThuat(Ma_ThongSo)
);

CREATE TABLE IF NOT EXISTS KetQua_ThongKe (
    Ma_KetQua     INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ma_LuotQuet   INT NOT NULL,
    Nam           INT NOT NULL,
    Thang_Nam     VARCHAR(7) NULL,
    Chi_So        VARCHAR(10) NOT NULL,
    TrungBinh     DOUBLE PRECISION,
    Gia_Tri_Min   DOUBLE PRECISION,
    Gia_Tri_Max   DOUBLE PRECISION,
    Do_Lech_Chuan DOUBLE PRECISION,
    So_Pixel      BIGINT,
    So_Anh        INT NULL,
    Trung_Vi      DOUBLE PRECISION,
    Q1            DOUBLE PRECISION,
    Q3            DOUBLE PRECISION,
    Ngay_Tao      TIMESTAMP DEFAULT NOW(),
    CONSTRAINT CK_KQTK_ChiSo CHECK (Chi_So IN ('NDVI','LST','TVDI')),
    CONSTRAINT FK_KQTK_LuotQuet FOREIGN KEY (Ma_LuotQuet) REFERENCES LichSu_QuetDuLieu(Ma_LuotQuet) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS UQ_KQTK
    ON KetQua_ThongKe(Ma_LuotQuet, Chi_So, Nam, Thang_Nam) NULLS NOT DISTINCT;

CREATE TABLE IF NOT EXISTS HeSo_TinhToan (
    Ma_HeSo     INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ma_LuotQuet INT NOT NULL,
    Nam         INT NOT NULL,
    Thang_Nam   VARCHAR(7) NULL,
    Ten_HeSo    VARCHAR(40) NOT NULL,
    GiaTri      DOUBLE PRECISION NULL,
    DonVi       VARCHAR(20) NULL,
    GhiChu      VARCHAR(200) NULL,
    CONSTRAINT FK_HeSo_LuotQuet FOREIGN KEY (Ma_LuotQuet) REFERENCES LichSu_QuetDuLieu(Ma_LuotQuet) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS UQ_HeSo
    ON HeSo_TinhToan(Ma_LuotQuet, Nam, Thang_Nam, Ten_HeSo) NULLS NOT DISTINCT;

CREATE TABLE IF NOT EXISTS KetQua_Vung (
    Ma_KetQuaVung INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ma_LuotQuet   INT NOT NULL,
    Nam           INT NOT NULL,
    Thang_Nam     VARCHAR(7) NULL,
    Chi_So        VARCHAR(10) NOT NULL,
    Loai_Vung     VARCHAR(20) NOT NULL DEFAULT 'Ô lưới',
    Ma_Vung       VARCHAR(30) NOT NULL,
    Ten_Vung      VARCHAR(100) NULL,
    TrungBinh     DOUBLE PRECISION,
    Gia_Tri_Min   DOUBLE PRECISION,
    Gia_Tri_Max   DOUBLE PRECISION,
    Do_Lech_Chuan DOUBLE PRECISION,
    So_Pixel      INT,
    Ma_PhanCap    INT NULL,
    Muc_Do        VARCHAR(50) NULL,
    Ma_Mau_Hex    VARCHAR(10) NULL,
    Gi_Z          DOUBLE PRECISION,
    Gi_Nhom       VARCHAR(50),
    CONSTRAINT CK_KQV_ChiSo CHECK (Chi_So IN ('NDVI','LST','TVDI')),
    CONSTRAINT FK_KQV_LuotQuet FOREIGN KEY (Ma_LuotQuet) REFERENCES LichSu_QuetDuLieu(Ma_LuotQuet) ON DELETE CASCADE,
    CONSTRAINT FK_KQV_PhanCap  FOREIGN KEY (Ma_PhanCap)  REFERENCES PhanCap_UHI_Khohan(Ma_PhanCap)
);
CREATE UNIQUE INDEX IF NOT EXISTS UQ_KQV
    ON KetQua_Vung(Ma_LuotQuet, Chi_So, Nam, Thang_Nam, Ma_Vung) NULLS NOT DISTINCT;

CREATE TABLE IF NOT EXISTS Anh_KetQua (
    Ma_AnhKetQua   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ma_LuotQuet    INT NOT NULL,
    Nam            INT NOT NULL,
    Thang_Nam      VARCHAR(7) NULL,
    Chi_So         VARCHAR(10) NOT NULL,
    Che_Do_HienThi VARCHAR(20) NOT NULL DEFAULT 'Liên tục',
    Gia_Tri_Min    DOUBLE PRECISION NULL,
    Gia_Tri_Max    DOUBLE PRECISION NULL,
    Bang_Mau_JSON  TEXT NULL,
    Rong_px        INT NULL,
    Cao_px         INT NULL,
    BBox           VARCHAR(120) NULL,
    Dinh_Dang      VARCHAR(10) NOT NULL DEFAULT 'PNG',
    DuongDan_File  VARCHAR(500) NULL,
    NoiDung_Anh    BYTEA NULL,
    Ma_Hash        CHAR(64) NULL,
    Ngay_Tao       TIMESTAMP DEFAULT NOW(),
    CONSTRAINT CK_AKQ_ChiSo CHECK (Chi_So IN ('NDVI','LST','TVDI')),
    CONSTRAINT FK_AKQ_LuotQuet FOREIGN KEY (Ma_LuotQuet) REFERENCES LichSu_QuetDuLieu(Ma_LuotQuet) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS UQ_AKQ
    ON Anh_KetQua(Ma_LuotQuet, Chi_So, Nam, Thang_Nam, Che_Do_HienThi) NULLS NOT DISTINCT;

CREATE TABLE IF NOT EXISTS TuDong_CauHinh (
    Khoa   VARCHAR(30)  PRIMARY KEY,
    GiaTri VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS TuDong_NhatKy (
    Ma_NhatKy_TD     INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ThoiGian         TIMESTAMP   NOT NULL DEFAULT NOW(),
    Nguon            VARCHAR(20) NOT NULL,
    Su_Kien          VARCHAR(20) NOT NULL,
    Nam              INT,
    So_Anh_MuaKho    INT,
    So_Anh_Moi       INT,
    Ngay_Anh_MoiNhat DATE,
    Ma_LuotQuet      INT REFERENCES LichSu_QuetDuLieu(Ma_LuotQuet) ON DELETE SET NULL,
    TrangThai        VARCHAR(30),
    Muc_Do           VARCHAR(20),
    D_LST            DOUBLE PRECISION,
    D_NDVI           DOUBLE PRECISION,
    D_TVDI           DOUBLE PRECISION,
    GhiChu           TEXT
);
CREATE INDEX IF NOT EXISTS IX_TDNK_ThoiGian ON TuDong_NhatKy (ThoiGian DESC);
CREATE INDEX IF NOT EXISTS IX_TDNK_Nam      ON TuDong_NhatKy (Nam, Ma_NhatKy_TD DESC);

CREATE TABLE IF NOT EXISTS TuDong_ChupNhanh (
    Ma_ChupNhanh     INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ThoiGian         TIMESTAMP NOT NULL DEFAULT NOW(),
    Ngay_BatDau      DATE,
    Ngay_KetThuc     DATE,
    Ngay_Anh_MoiNhat DATE,
    So_Anh           INT,
    LST_TB           DOUBLE PRECISION,
    LST_Min          DOUBLE PRECISION,
    LST_Max          DOUBLE PRECISION,
    LST_DoLech       DOUBLE PRECISION,
    NDVI_TB          DOUBLE PRECISION,
    TVDI_TB          DOUBLE PRECISION,
    Muc_LST          VARCHAR(100),
    Muc_TVDI         VARCHAR(100)
);
CREATE INDEX IF NOT EXISTS IX_TDCN_ThoiGian ON TuDong_ChupNhanh (ThoiGian DESC);

CREATE TABLE IF NOT EXISTS TaiKhoan (
    Ma_TaiKhoan   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ten_DangNhap  VARCHAR(30)  NOT NULL,
    Mat_Khau_Hash VARCHAR(300) NOT NULL,
    Ho_Ten        VARCHAR(100) NOT NULL,
    Email         VARCHAR(150),
    Don_Vi        VARCHAR(150),
    Ly_Do         VARCHAR(500),
    Trang_Thai    VARCHAR(12)  NOT NULL DEFAULT 'CHO_DUYET',
    Ngay_Dang_Ky  TIMESTAMP    NOT NULL DEFAULT NOW(),
    Nguoi_Duyet   VARCHAR(50),
    Ngay_Duyet    TIMESTAMP,
    Ghi_Chu       VARCHAR(300),
    Lan_DN_Cuoi   TIMESTAMP,
    CONSTRAINT CK_TaiKhoan_TT CHECK (Trang_Thai IN ('CHO_DUYET','DA_DUYET','TU_CHOI','KHOA'))
);
CREATE UNIQUE INDEX IF NOT EXISTS UQ_TaiKhoan_Ten ON TaiKhoan (lower(Ten_DangNhap));
CREATE INDEX        IF NOT EXISTS IX_TaiKhoan_TT  ON TaiKhoan (Trang_Thai);

CREATE TABLE IF NOT EXISTS ML_LichSuChay (
    Ma_Chay    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Loai       VARCHAR(20) NOT NULL,
    Bat_Dau    TIMESTAMP DEFAULT NOW(),
    Ket_Thuc   TIMESTAMP,
    Trang_Thai VARCHAR(20) DEFAULT 'Đang chạy',
    Tham_So    JSONB,
    Ghi_Chu    TEXT
);

CREATE TABLE IF NOT EXISTS ML_ChuoiVung (
    Ma_Vung   VARCHAR(30) NOT NULL,
    Thang_Nam VARCHAR(7)  NOT NULL,
    Nam       INT NOT NULL,
    Ten_Vung  VARCHAR(120),
    Loai_Vung VARCHAR(20),
    LST DOUBLE PRECISION, NDVI DOUBLE PRECISION,
    TVDI DOUBLE PRECISION,
    TVDI_Gop DOUBLE PRECISION,
    NDBI DOUBLE PRECISION, MNDWI DOUBLE PRECISION, ALBEDO DOUBLE PRECISION,
    Built DOUBLE PRECISION, Trees DOUBLE PRECISION,
    Elev DOUBLE PRECISION, Slope DOUBLE PRECISION,
    So_Pixel  INT,
    Ma_Chay   INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE SET NULL,
    Ngay_Cap_Nhat TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (Ma_Vung, Thang_Nam)
);
CREATE INDEX IF NOT EXISTS IX_MLCV_Nam ON ML_ChuoiVung (Nam);

CREATE TABLE IF NOT EXISTS ML_BienGop (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    A DOUBLE PRECISION, B DOUBLE PRECISION, Ts_Min DOUBLE PRECISION, So_Khoang INT,
    Nam_Tu INT, Nam_Den INT
);

CREATE TABLE IF NOT EXISTS ML_XuHuong (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), Chi_So VARCHAR(12),
    Sen_Nam DOUBLE PRECISION, Z DOUBLE PRECISION, P DOUBLE PRECISION, N_Nam INT, Ket_Luan VARCHAR(40)
);
CREATE TABLE IF NOT EXISTS ML_TuongQuan (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Nam INT, Bien_Y VARCHAR(12), Bien_X VARCHAR(12),
    R DOUBLE PRECISION, Rho DOUBLE PRECISION, R2 DOUBLE PRECISION, N INT
);
CREATE TABLE IF NOT EXISTS ML_Cum (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), Cum INT, Ten_Cum VARCHAR(60)
);
CREATE TABLE IF NOT EXISTS ML_CumHoSo (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Cum INT, Ten_Cum VARCHAR(60), So_Vung INT, Silhouette DOUBLE PRECISION,
    LST DOUBLE PRECISION, NDVI DOUBLE PRECISION, TVDI_Gop DOUBLE PRECISION, NDBI DOUBLE PRECISION,
    Built DOUBLE PRECISION, Albedo DOUBLE PRECISION, Sen_LST DOUBLE PRECISION
);
CREATE TABLE IF NOT EXISTS ML_BatThuong (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), Nam INT, Chi_So VARCHAR(12),
    Gia_Tri DOUBLE PRECISION, Z DOUBLE PRECISION, Muc VARCHAR(30)
);
CREATE TABLE IF NOT EXISTS ML_DiemNong (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), So_Nam INT, So_Nam_Top10 INT,
    Ty_Le DOUBLE PRECISION, LST_TB DOUBLE PRECISION, Phan_Loai VARCHAR(30)
);
CREATE TABLE IF NOT EXISTS ML_DoQuanTrong (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Muc_Tieu VARCHAR(12), Bien VARCHAR(12), Do_Quan_Trong DOUBLE PRECISION, Do_Lech DOUBLE PRECISION,
    R2_CV DOUBLE PRECISION, RMSE_CV DOUBLE PRECISION, N INT
);

CREATE TABLE IF NOT EXISTS ML_MoHinh (
    Ma_MoHinh INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ten_MoHinh VARCHAR(60), Giai_Doan VARCHAR(12),
    Chi_So VARCHAR(12), Nam_Train_Den INT, Nam_Danh_Gia VARCHAR(20), So_Mau_Train INT,
    RMSE DOUBLE PRECISION, MAE DOUBLE PRECISION, R2 DOUBLE PRECISION,
    RMSE_Naive DOUBLE PRECISION, RMSE_KhiHau DOUBLE PRECISION,
    Ky_Nang DOUBLE PRECISION,
    Phu_KTC DOUBLE PRECISION,
    Tham_So JSONB
);
CREATE TABLE IF NOT EXISTS ML_HuanLuyen (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Epoch INT, Loss_Train DOUBLE PRECISION, Loss_Val DOUBLE PRECISION
);
CREATE TABLE IF NOT EXISTS ML_DuBao (
    Ma_Chay INT REFERENCES ML_LichSuChay(Ma_Chay) ON DELETE CASCADE,
    Ma_Vung VARCHAR(30), Ten_Vung VARCHAR(120), Nam INT, Thang_Nam VARCHAR(7), Chi_So VARCHAR(12),
    Loai_DL VARCHAR(12),
    Thuc DOUBLE PRECISION, Du_Bao DOUBLE PRECISION, Can_Duoi DOUBLE PRECISION, Can_Tren DOUBLE PRECISION,
    Naive DOUBLE PRECISION, Khi_Hau DOUBLE PRECISION
);
CREATE INDEX IF NOT EXISTS IX_MLDB_Chay ON ML_DuBao (Ma_Chay, Loai_DL, Chi_So);

CREATE OR REPLACE VIEW vw_KetQua_TheoLuotQuet AS
SELECT Ma_LuotQuet, Nam, Thang_Nam,
  MAX(CASE WHEN Chi_So='LST'  THEN TrungBinh END)     AS LST_TB,
  MAX(CASE WHEN Chi_So='LST'  THEN Gia_Tri_Min END)   AS LST_Min,
  MAX(CASE WHEN Chi_So='LST'  THEN Gia_Tri_Max END)   AS LST_Max,
  MAX(CASE WHEN Chi_So='LST'  THEN Do_Lech_Chuan END) AS LST_DoLech,
  MAX(CASE WHEN Chi_So='NDVI' THEN TrungBinh END)     AS NDVI_TB,
  MAX(CASE WHEN Chi_So='NDVI' THEN Do_Lech_Chuan END) AS NDVI_DoLech,
  MAX(CASE WHEN Chi_So='TVDI' THEN TrungBinh END)     AS TVDI_TB,
  MAX(CASE WHEN Chi_So='TVDI' THEN Do_Lech_Chuan END) AS TVDI_DoLech,
  MAX(So_Anh) AS So_Anh
FROM KetQua_ThongKe GROUP BY Ma_LuotQuet, Nam, Thang_Nam;

CREATE OR REPLACE VIEW vw_LichSu_QuetChiTiet AS
SELECT l.Ma_LuotQuet, l.ThoiGian_Quet, l.Che_Do, l.Nam_BatDau, l.Nam_KetThuc, l.Thang_BatDau, l.Thang_KetThuc,
       l.Nguong_May_Max, l.SoLuong_Nam_ThanhCong, l.TrangThai, l.ThoiGian_XuLy_Giay, l.NguoiThucHien, l.Ghi_Chu,
       (SELECT COUNT(DISTINCT Nam) FROM KetQua_ThongKe k WHERE k.Ma_LuotQuet=l.Ma_LuotQuet) AS So_Nam_CoSoLieu,
       (SELECT COUNT(*) FROM KetQua_Vung v WHERE v.Ma_LuotQuet=l.Ma_LuotQuet)               AS So_Dong_Vung,
       (SELECT COUNT(*) FROM Anh_KetQua a WHERE a.Ma_LuotQuet=l.Ma_LuotQuet)                AS So_Anh_BanDo,
       (SELECT COUNT(*) FROM LuotQuet_ThamSo p WHERE p.Ma_LuotQuet=l.Ma_LuotQuet)           AS So_ThongSo_DaLuu
FROM LichSu_QuetDuLieu l;

INSERT INTO RanhGioi_HanhChinh (Ma_KhuVuc, Ten_KhuVuc, DienTich_Km2, ToaDo_TrungTam)
VALUES ('HCM_ROI', 'TP. Hồ Chí Minh (sau sáp nhập, không gồm Côn Đảo)', 2095.0, '10.77, 106.69')
ON CONFLICT (Ma_KhuVuc) DO UPDATE SET Ten_KhuVuc = EXCLUDED.Ten_KhuVuc;

INSERT INTO PhanCap_UHI_Khohan (Ma_PhanCap, Loai_Chiso, Nguong_Duoi, Nguong_Tren, Ten_MucDo, Ma_Mau_Hex) VALUES
 (1, 'TVDI', 0.0, 0.2,  'Không khô hạn',      '#0000FF'),
 (2, 'TVDI', 0.2, 0.4,  'Khô hạn nhẹ',        '#00FF00'),
 (3, 'TVDI', 0.4, 0.6,  'Khô hạn vừa',        '#FFFF00'),
 (4, 'TVDI', 0.6, 0.8,  'Khô hạn nặng',       '#FFA500'),
 (5, 'TVDI', 0.8, 1.0,  'Khô hạn rất nặng',   '#FF0000'),
 (6, 'LST',  0.0, 28.0, 'Nhiệt độ thấp',      '#0000FF'),
 (7, 'LST',  28.0, 32.0,'Nhiệt độ trung bình','#FFFF00'),
 (8, 'LST',  32.0, 36.0,'Đảo nhiệt nhẹ',      '#FFA500'),
 (9, 'LST',  36.0, 50.0,'Đảo nhiệt mạnh',     '#FF0000')
ON CONFLICT (Ma_PhanCap) DO NOTHING;

INSERT INTO TuDong_CauHinh (Khoa, GiaTri) VALUES
 ('BAT','0'), ('CHU_KY_GIO','12'), ('MAY_MAX','30'), ('CUA_SO_NGAY','60')
ON CONFLICT (Khoa) DO NOTHING;

INSERT INTO ThongSo_KyThuat (Ma_ThongSo,Nhom,Ten_ThongSo,GiaTri,DonVi,MoTa,Nguon_ThamChieu) VALUES
 ('DL_LANDSAT8','Dữ liệu','Bộ ảnh Landsat 8','LANDSAT/LC08/C02/T1_L2',NULL,'Collection 2 Level-2 (phản xạ bề mặt + nhiệt độ bề mặt)','Đề cương 6.1'),
 ('DL_LANDSAT9','Dữ liệu','Bộ ảnh Landsat 9','LANDSAT/LC09/C02/T1_L2',NULL,'Từ 10/2021','Đề cương 6.1'),
 ('DL_ROI','Dữ liệu','Khu vực nghiên cứu',
   'Ranh giới TP.HCM sau sáp nhập 01/07/2025 (shapefile 34 tỉnh/thành, ma_tinh = 79), bỏ đặc khu Côn Đảo; chia theo 167 phường/xã (shapefile phường/xã)',
   NULL,'Chỉ dùng ranh giới hành chính mới; không dùng địa giới tỉnh cũ','Shapefile 34 tỉnh/thành + phường/xã'),
 ('DL_MUA_KHO','Dữ liệu','Mùa khô','01/12 năm trước → 30/04',NULL,'Mỗi năm một composite mùa khô','Đề cương 6.2'),
 ('DL_NAM','Dữ liệu','Giai đoạn','2016–2026','năm',NULL,'Đề cương 1'),
 ('DL_MAY_MD','Dữ liệu','Ngưỡng mây cảnh mặc định','30','%','Lọc CLOUD_COVER < ngưỡng','Đề cương 6.2'),
 ('DL_PGP_QUANG','Dữ liệu','Độ phân giải băng quang học','30','m',NULL,'USGS'),
 ('DL_PGP_NHIET','Dữ liệu','Độ phân giải băng nhiệt TIRS (ST_B10)','100 (nội suy về 30)','m',NULL,'USGS'),
 ('TX_QA_PIXEL','Tiền xử lý','Mặt nạ QA_PIXEL','Loại bit 0–4: fill, dilated cloud, cirrus, cloud, cloud shadow',NULL,'bitwiseAnd(31) = 0','Đề cương 6.2'),
 ('TX_QA_RADSAT','Tiền xử lý','Mặt nạ bão hòa bức xạ','QA_RADSAT = 0',NULL,NULL,'Đề cương 6.2'),
 ('TX_GHEP','Tiền xử lý','Phương pháp ghép ảnh','Median composite',NULL,NULL,NULL),
 ('TX_LST_HOPLE','Tiền xử lý','Khoảng LST hợp lệ','10 < LST < 70','°C','Loại giá trị bất thường',NULL),
 ('CT_SR_SCALE','Công thức','Hệ số nhân phản xạ bề mặt','0.0000275',NULL,NULL,'USGS Landsat C2 L2'),
 ('CT_SR_OFFSET','Công thức','Độ lệch phản xạ bề mặt','-0.2',NULL,NULL,'USGS Landsat C2 L2'),
 ('CT_ST_SCALE','Công thức','Hệ số nhân nhiệt độ bề mặt','0.00341802',NULL,NULL,'USGS Landsat C2 L2'),
 ('CT_ST_OFFSET','Công thức','Độ lệch nhiệt độ bề mặt','149.0','K',NULL,'USGS Landsat C2 L2'),
 ('CT_KELVIN','Công thức','Hằng số đổi Kelvin → Celsius','273.15',NULL,NULL,NULL),
 ('CT_NDVI','Công thức','NDVI','(SR_B5 − SR_B4) / (SR_B5 + SR_B4)',NULL,NULL,'Đề cương 6.4'),
 ('CT_LST','Công thức','LST','ST_B10 × 0.00341802 + 149.0 − 273.15','°C',NULL,'Đề cương 6.5 / 7.5'),
 ('CT_TVDI','Công thức','TVDI','(Ts − Ts_min) / (Ts_max − Ts_min), Ts_max = a + b·NDVI',NULL,NULL,'Sandholt 2002; Đề cương 7.6'),
 ('TV_BUOC_NDVI','TVDI','Bước khoảng NDVI khi tìm biên khô','0.05',NULL,NULL,NULL),
 ('TV_NDVI_KHOANG','TVDI','Khoảng NDVI dùng để hồi quy','0 ≤ NDVI < 0.9',NULL,'Bỏ mặt nước (NDVI < 0)',NULL),
 ('TV_PV_KHO','TVDI','Phân vị LST xác định biên khô','99','%',NULL,NULL),
 ('TV_PV_UOT','TVDI','Phân vị LST xác định biên ướt (Ts_min)','1','%','Biên ướt là hằng số',NULL),
 ('TV_MIN_PIXEL','TVDI','Số pixel tối thiểu mỗi khoảng NDVI','200','pixel',NULL,NULL),
 ('TV_SCALE','TVDI','Độ phân giải tính biên khô/ướt','120','m',NULL,NULL),
 ('TK_SCALE_TP','Thống kê','Độ phân giải thống kê toàn thành phố','90','m',NULL,NULL),
 ('TK_SCALE_VUNG','Thống kê','Độ phân giải thống kê theo vùng/ô lưới','60','m',NULL,NULL),
 ('TK_BUOC_LUOI','Thống kê','Kích thước ô lưới','0.05','độ (~5,5 km)',NULL,NULL),
 ('TK_CHISO','Thống kê','Đại lượng thống kê','Mean, Min, Max, StdDev, số pixel hợp lệ',NULL,NULL,'Đề cương 7.8'),
 ('TK_CRS','Thống kê','Hệ tọa độ','EPSG:4326',NULL,NULL,NULL)
ON CONFLICT (Ma_ThongSo) DO UPDATE SET
    Nhom=EXCLUDED.Nhom, Ten_ThongSo=EXCLUDED.Ten_ThongSo, GiaTri=EXCLUDED.GiaTri, DonVi=EXCLUDED.DonVi,
    MoTa=EXCLUDED.MoTa, Nguon_ThamChieu=EXCLUDED.Nguon_ThamChieu, Ngay_CapNhat=NOW();