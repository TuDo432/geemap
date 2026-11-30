"""API ĐỌC kết quả học máy do scripts/run_ml.py lưu vào PostgreSQL (bảng ML_*).
Không huấn luyện, không gọi GEE: chỉ SELECT nên nhanh và an toàn. Cột PostgreSQL luôn chữ thường nên
JSON trả về dùng tên chữ thường (ma_vung, ten_vung, sen_nam, ...). Quyền: Thành viên + Admin (xem auth.MEMBER_GET).
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from ..db import engine

router = APIRouter(prefix="/api/ml")
TREND_INDICES = ("lst", "ndvi", "tvdi_gop", "ndbi", "built")


def _rows(sql, **p):
    try:
        with engine.connect() as c:
            return [dict(r._mapping) for r in c.execute(text(sql), p)]
    except Exception as e:
        msg = str(getattr(e, "orig", e)).splitlines()[0]
        raise HTTPException(500, f"Lỗi CSDL học máy: {msg} (đã chạy sql/webgis_schema.sql chưa?)")


def _run(run: Optional[int]) -> int:
    """Lượt PHAN_TICH thành công mới nhất (hoặc lượt do người dùng chỉ định)."""
    if run:
        return run
    r = _rows("SELECT ma_chay FROM ML_LichSuChay WHERE loai='PHAN_TICH' AND trang_thai='Thành công' "
              "ORDER BY ma_chay DESC LIMIT 1")
    if not r:
        raise HTTPException(404, "Chưa có kết quả học máy. Hãy chạy: python scripts/run_ml.py")
    return r[0]["ma_chay"]


@router.get("/summary")
def summary(run: Optional[int] = None):
    rid = _run(run)
    info = _rows("SELECT ma_chay,bat_dau,ket_thuc,trang_thai,tham_so FROM ML_LichSuChay WHERE ma_chay=:r", r=rid)
    panel = _rows("SELECT COUNT(DISTINCT ma_vung) AS n_vung, MIN(nam) AS nam_tu, MAX(nam) AS nam_den, "
                  "COUNT(*) AS n_dong FROM ML_ChuoiVung")
    edge = _rows("SELECT a,b,ts_min,nam_tu,nam_den FROM ML_BienGop ORDER BY ma_chay DESC LIMIT 1")
    return {"run": info[0] if info else {"ma_chay": rid}, "panel": panel[0], "bien_gop": edge[0] if edge else None}


@router.get("/trend")
def trend(index: str = "lst", run: Optional[int] = None):
    if index not in TREND_INDICES:
        raise HTTPException(400, f"Chỉ số không hợp lệ: {index}")
    return _rows("SELECT ma_vung,ten_vung,chi_so,sen_nam,z,p,n_nam,ket_luan FROM ML_XuHuong "
                 "WHERE ma_chay=:r AND chi_so=:i ORDER BY sen_nam DESC", r=_run(run), i=index)


@router.get("/clusters")
def clusters(run: Optional[int] = None):
    rid = _run(run)
    return {"wards": _rows("SELECT ma_vung,ten_vung,cum,ten_cum FROM ML_Cum WHERE ma_chay=:r ORDER BY cum,ten_vung", r=rid),
            "profile": _rows("SELECT cum,ten_cum,so_vung,silhouette,lst,ndvi,tvdi_gop,ndbi,built,albedo,sen_lst "
                             "FROM ML_CumHoSo WHERE ma_chay=:r ORDER BY cum", r=rid)}


@router.get("/hotspots")
def hotspots(run: Optional[int] = None):
    return _rows("SELECT ma_vung,ten_vung,so_nam,so_nam_top10,ty_le,lst_tb,phan_loai FROM ML_DiemNong "
                 "WHERE ma_chay=:r ORDER BY ty_le DESC, lst_tb DESC", r=_run(run))


@router.get("/drivers")
def drivers(run: Optional[int] = None):
    return _rows("SELECT muc_tieu,bien,do_quan_trong,do_lech,r2_cv,rmse_cv,n FROM ML_DoQuanTrong "
                 "WHERE ma_chay=:r ORDER BY muc_tieu, do_quan_trong DESC", r=_run(run))


@router.get("/correlation")
def correlation(run: Optional[int] = None):
    """Tương quan giữa các phường/xã, gộp mọi năm (nam = 0)."""
    return _rows("SELECT bien_y,bien_x,r,rho,r2,n FROM ML_TuongQuan WHERE ma_chay=:r AND nam=0 "
                 "ORDER BY bien_y, ABS(r) DESC", r=_run(run))


@router.get("/anomalies")
def anomalies(run: Optional[int] = None):
    """Chỉ các dòng 'Cao' hoặc 'Cực đoan' (|z| ≥ 1,5) so với lịch sử của chính phường/xã."""
    return _rows("SELECT ma_vung,ten_vung,nam,chi_so,gia_tri,z,muc FROM ML_BatThuong "
                 "WHERE ma_chay=:r AND muc<>'Bình thường' ORDER BY nam DESC, ABS(z) DESC LIMIT 5000", r=_run(run))
