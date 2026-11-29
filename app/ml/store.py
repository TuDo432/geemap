"""Đọc/ghi PostgreSQL cho phần học máy. Cột PostgreSQL luôn chữ thường nên mọi DataFrame dùng tên chữ thường."""
import json
import numpy as np
import pandas as pd
from sqlalchemy import text
from ..db import engine


def new_run(loai, tham_so=None):
    with engine.begin() as c:
        return c.execute(text("INSERT INTO ML_LichSuChay(loai,tham_so) VALUES(:l, CAST(:t AS JSONB)) RETURNING ma_chay"),
                         dict(l=loai, t=json.dumps(tham_so or {}))).scalar()


def finish_run(run, status, note=""):
    with engine.begin() as c:
        c.execute(text("UPDATE ML_LichSuChay SET ket_thuc=NOW(), trang_thai=:s, ghi_chu=:n WHERE ma_chay=:r"),
                  dict(s=status, n=note, r=run))


def load_panel():
    df = pd.read_sql(text("SELECT * FROM ML_ChuoiVung ORDER BY ma_vung, thang_nam"), engine)
    df.columns = [c.lower() for c in df.columns]
    return df


def save_df(table, df, run, **const):
    """Ghi DataFrame vào bảng, gắn ma_chay. NaN/inf -> NULL."""
    if df is None or len(df) == 0:
        return 0
    d = df.copy().replace([np.inf, -np.inf], np.nan)
    d["ma_chay"] = run
    for k, v in const.items():
        d[k] = v
    d = d.astype(object).where(pd.notna(d), None)
    d.to_sql(table.lower(), engine, if_exists="append", index=False, method="multi", chunksize=2000)
    return len(d)


MODEL_COLS = ["ten_mohinh", "giai_doan", "chi_so", "nam_train_den", "nam_danh_gia", "so_mau_train", "rmse", "mae", "r2",
              "rmse_naive", "rmse_khihau", "ky_nang", "phu_ktc"]


def save_models(run, metrics_df, tham_so):
    """ML_MoHinh: mỗi dòng = (giai đoạn × chỉ số). tham_so lưu dạng JSONB."""
    if metrics_df is None or len(metrics_df) == 0:
        return 0
    d = metrics_df.reindex(columns=MODEL_COLS).astype(object)
    d = d.where(pd.notna(d), None)
    sql = text(f"INSERT INTO ML_MoHinh(ma_chay,{','.join(MODEL_COLS)},tham_so) "
               f"VALUES(:run,{','.join(':'+c for c in MODEL_COLS)},CAST(:ts AS JSONB))")
    ts = json.dumps(tham_so, ensure_ascii=False)
    with engine.begin() as c:
        c.execute(sql, [dict(r, run=run, ts=ts) for r in d.to_dict("records")])
    return len(d)
