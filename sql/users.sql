-- users.sql (PostgreSQL). Chạy 1 lần SAU progis_2.sql; chạy lại nhiều lần được.
-- Tài khoản Thành viên. Admin vẫn lấy từ .env (ADMIN_USER / ADMIN_PASS_HASH), không nằm trong bảng này.
CREATE TABLE IF NOT EXISTS TaiKhoan (
    Ma_TaiKhoan   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    Ten_DangNhap  VARCHAR(30)  NOT NULL,
    Mat_Khau_Hash VARCHAR(300) NOT NULL,           -- pbkdf2:200000:salt:hash (cùng định dạng ADMIN_PASS_HASH)
    Ho_Ten        VARCHAR(100) NOT NULL,
    Email         VARCHAR(150),
    Don_Vi        VARCHAR(150),
    Ly_Do         VARCHAR(500),                    -- lý do xin dùng hệ thống (Admin đọc khi duyệt)
    Trang_Thai    VARCHAR(12)  NOT NULL DEFAULT 'CHO_DUYET',
    Ngay_Dang_Ky  TIMESTAMP    NOT NULL DEFAULT NOW(),
    Nguoi_Duyet   VARCHAR(50),
    Ngay_Duyet    TIMESTAMP,
    Ghi_Chu       VARCHAR(300),
    Lan_DN_Cuoi   TIMESTAMP,
    CONSTRAINT CK_TaiKhoan_TT CHECK (Trang_Thai IN ('CHO_DUYET','DA_DUYET','TU_CHOI','KHOA'))
);
CREATE UNIQUE INDEX IF NOT EXISTS UQ_TaiKhoan_Ten ON TaiKhoan (lower(Ten_DangNhap));
CREATE INDEX IF NOT EXISTS IX_TaiKhoan_TT ON TaiKhoan (Trang_Thai);
