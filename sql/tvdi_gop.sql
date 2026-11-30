-- tvdi_gop.sql (PostgreSQL). Chạy SAU progis_2 / progis_1 / progis_bosung (và ml_schema.sql). Chạy lại nhiều lần được.
-- TVDI biên GỘP: một đường biên khô/ướt cố định (hồi quy trên các năm 2016–2025) -> so sánh được giữa các năm.
-- Bản đồ từng năm vẫn dùng biên riêng của năm đó (cột TVDI_TrungBinh cũ), không đổi.

ALTER TABLE ChiSo_MoiTruong_TheoNam   ADD COLUMN IF NOT EXISTS TVDI_Gop DECIMAL(4,3);
ALTER TABLE ChiSo_MoiTruong_TheoThang ADD COLUMN IF NOT EXISTS TVDI_Gop DECIMAL(4,3);

-- Biên gộp đã chốt, mỗi ngưỡng mây một dòng. Muốn tính lại: DELETE FROM TVDI_BienGop WHERE Nguong_May = 30;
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
