"""Phân tích thuần (không đụng CSDL): nhận bảng ML_ChuoiVung (DataFrame, cột chữ thường), trả về các DataFrame kết quả.
Mỗi hàm tương ứng một bảng ML_* trong sql/ml_schema.sql.

Quy ước: chỉ số TVDI dùng cột `tvdi_gop` (biên gộp, so sánh được giữa các năm).
"""
import math
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import silhouette_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

INDICES = ["lst", "ndvi", "tvdi_gop"]
FEATS = ["ndvi", "ndbi", "mndwi", "albedo", "built", "trees", "elev", "slope"]
NUM = ["lst", "ndvi", "tvdi_gop", "ndbi", "mndwi", "albedo", "built", "trees", "elev", "slope"]


def season_table(panel):
    """Trung bình mùa khô theo (phường/xã, năm)."""
    p = panel.copy()
    p["ten_vung"] = p["ten_vung"].fillna(p["ma_vung"])
    p["loai_vung"] = p["loai_vung"].fillna("")
    return (p.groupby(["ma_vung", "ten_vung", "loai_vung", "nam"], as_index=False)[NUM].mean())


# ---------- 1. Xu hướng: Mann–Kendall + độ dốc Sen ----------
def mk_sen(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~np.isnan(y)
    x, y = x[ok], y[ok]
    n = len(y)
    if n < 4:
        return None
    s, slopes = 0.0, []
    for i in range(n - 1):
        dy, dx = y[i + 1:] - y[i], x[i + 1:] - x[i]
        s += np.sign(dy).sum()
        slopes.extend(dy / dx)
    _, cnt = np.unique(y, return_counts=True)
    v = (n * (n - 1) * (2 * n + 5) - np.sum(cnt * (cnt - 1) * (2 * cnt + 5))) / 18       # có hiệu chỉnh số trùng
    if v <= 0:
        return None
    z = 0.0 if s == 0 else (s - np.sign(s)) / math.sqrt(v)
    return dict(sen=float(np.median(slopes)), z=float(z), p=float(math.erfc(abs(z) / math.sqrt(2))), n=n)


def _kl(sen, p, up_bad):
    if p >= 0.05:
        return "Không có ý nghĩa"
    return ("Tăng" if sen > 0 else "Giảm") + " có ý nghĩa"


def trend_table(season, indices=("lst", "ndvi", "tvdi_gop", "ndbi", "built")):
    """Mỗi phường/xã × chỉ số một dòng; thêm dòng TOAN_TP (trung bình các phường/xã mỗi năm)."""
    out = []
    city = season.groupby("nam", as_index=False)[list(indices)].mean()
    for k in indices:
        r = mk_sen(city["nam"], city[k])
        if r:
            out.append(dict(ma_vung="TOAN_TP", ten_vung="Toàn thành phố", chi_so=k, sen_nam=r["sen"], z=r["z"],
                            p=r["p"], n_nam=r["n"], ket_luan=_kl(r["sen"], r["p"], k)))
    for (mv, tv), d in season.groupby(["ma_vung", "ten_vung"]):
        d = d.sort_values("nam")
        for k in indices:
            r = mk_sen(d["nam"], d[k])
            if r:
                out.append(dict(ma_vung=mv, ten_vung=tv, chi_so=k, sen_nam=r["sen"], z=r["z"], p=r["p"],
                                n_nam=r["n"], ket_luan=_kl(r["sen"], r["p"], k)))
    return pd.DataFrame(out)


# ---------- 2. Tương quan giữa các phường/xã ----------
def correlation_table(season, targets=("lst", "tvdi_gop"), feats=FEATS):
    out = []
    groups = [(0, season)] + [(int(y), d) for y, d in season.groupby("nam")]       # nam = 0: gộp mọi năm
    for nam, d in groups:
        for t in targets:
            for f in feats:
                if f == t:
                    continue
                dd = d[[t, f]].dropna()
                if len(dd) < 10 or dd[f].std() == 0 or dd[t].std() == 0:
                    continue
                r = dd[t].corr(dd[f])
                out.append(dict(nam=nam, bien_y=t, bien_x=f, r=r, rho=dd[t].corr(dd[f], method="spearman"),
                                r2=r * r, n=len(dd)))
    return pd.DataFrame(out)


# ---------- 3. Phân cụm phường/xã ----------
CLUSTER_FEATS = ["lst", "ndvi", "tvdi_gop", "ndbi", "built", "albedo"]


def cluster_wards(season, trend, k_range=(3, 4, 5, 6), seed=0):
    w = season.groupby(["ma_vung", "ten_vung"], as_index=False)[CLUSTER_FEATS].mean().dropna()
    sen = (trend[(trend.chi_so == "lst") & (trend.ma_vung != "TOAN_TP")][["ma_vung", "sen_nam"]]
           .rename(columns={"sen_nam": "sen_lst"}))
    w = w.merge(sen, on="ma_vung", how="left")
    w["sen_lst"] = w["sen_lst"].fillna(0.0)
    if len(w) < max(k_range) + 2:
        return None, None
    X = StandardScaler().fit_transform(w[CLUSTER_FEATS + ["sen_lst"]])
    best = None
    for k in k_range:
        lab = KMeans(n_clusters=k, n_init=10, random_state=seed).fit_predict(X)
        sc = silhouette_score(X, lab)
        if best is None or sc > best[0]:
            best = (sc, k, lab)
    sc, k, lab = best
    w["cum"] = lab
    order = w.groupby("cum")["lst"].mean().sort_values().index.tolist()          # xếp từ mát đến nóng
    names = {}
    for rank, c in enumerate(order):
        names[c] = ("Mát – nhiều xanh" if rank == 0 else "Nóng – xây dựng dày" if rank == len(order) - 1
                    else f"Chuyển tiếp {rank}")
    w["ten_cum"] = w["cum"].map(names)
    w["cum"] = w["cum"].map({c: i + 1 for i, c in enumerate(order)})              # đánh số 1 = mát nhất
    wards = w[["ma_vung", "ten_vung", "cum", "ten_cum"]]
    prof = (w.groupby(["cum", "ten_cum"], as_index=False)
            .agg(so_vung=("ma_vung", "count"), lst=("lst", "mean"), ndvi=("ndvi", "mean"),
                 tvdi_gop=("tvdi_gop", "mean"), ndbi=("ndbi", "mean"), built=("built", "mean"),
                 albedo=("albedo", "mean"), sen_lst=("sen_lst", "mean")))
    prof["silhouette"] = sc
    return wards, prof


# ---------- 4. Bất thường theo lịch sử từng phường/xã ----------
def anomaly_table(season, indices=INDICES, min_years=4):
    out = []
    for k in indices:
        g = season.groupby("ma_vung")[k]
        mu, sd = g.transform("mean"), g.transform("std")
        cnt = g.transform("count")
        z = (season[k] - mu) / sd.replace(0, np.nan)
        d = season[["ma_vung", "ten_vung", "nam"]].assign(chi_so=k, gia_tri=season[k], z=z)[cnt >= min_years]
        out.append(d.dropna(subset=["z"]))
    d = pd.concat(out, ignore_index=True)
    a = d["z"].abs()
    d["muc"] = np.where(a >= 2, "Cực đoan", np.where(a >= 1.5, "Cao", "Bình thường"))
    return d


# ---------- 5. Độ bền điểm nóng ----------
def hotspot_persistence(season, top_frac=0.10):
    s = season.dropna(subset=["lst"]).copy()
    s["rank_pct"] = s.groupby("nam")["lst"].rank(pct=True, ascending=False)       # nhỏ = nóng
    s["top"] = (s["rank_pct"] <= top_frac).astype(int)
    d = (s.groupby(["ma_vung", "ten_vung"], as_index=False)
         .agg(so_nam=("nam", "nunique"), so_nam_top10=("top", "sum"), lst_tb=("lst", "mean")))
    d["ty_le"] = d["so_nam_top10"] / d["so_nam"]
    d["phan_loai"] = np.select([d.ty_le >= 0.7, d.ty_le >= 0.4, d.ty_le > 0],
                               ["Điểm nóng bền vững", "Nóng thường xuyên", "Nóng thỉnh thoảng"], "Không phải điểm nóng")
    return d.sort_values(["ty_le", "lst_tb"], ascending=False)


# ---------- 6. Yếu tố chi phối (mô hình cây + hoán vị, chia theo phường/xã) ----------
def drivers(season, targets=("lst", "tvdi_gop"), feats=FEATS, n_splits=5, seed=0):
    out = []
    for t in targets:
        d = season.dropna(subset=[t]).reset_index(drop=True)
        X, y, grp = d[feats], d[t].to_numpy(), d["ma_vung"].to_numpy()
        if d["ma_vung"].nunique() < n_splits * 2 or len(d) < 50:
            continue
        imps, sse, sst, n = [], 0.0, 0.0, 0
        for tr, te in GroupKFold(n_splits).split(X, y, grp):      # phường/xã trong tập kiểm tra chưa từng xuất hiện khi huấn luyện
            m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                              l2_regularization=1.0, random_state=seed).fit(X.iloc[tr], y[tr])
            p = m.predict(X.iloc[te])
            sse += float(((y[te] - p) ** 2).sum())
            sst += float(((y[te] - y[tr].mean()) ** 2).sum())
            n += len(te)
            pi = permutation_importance(m, X.iloc[te], y[te], n_repeats=5, random_state=seed, scoring="r2")
            imps.append(pi.importances_mean)
        imp = np.array(imps)
        r2cv, rmse = 1 - sse / sst, math.sqrt(sse / n)
        for j, f in enumerate(feats):
            out.append(dict(muc_tieu=t, bien=f, do_quan_trong=float(imp[:, j].mean()), do_lech=float(imp[:, j].std()),
                            r2_cv=r2cv, rmse_cv=rmse, n=n))
    return pd.DataFrame(out)


def run_all(panel):
    """Chạy toàn bộ phân tích. Trả về dict {tên_bảng: DataFrame}."""
    season = season_table(panel)
    trend = trend_table(season)
    wards, prof = cluster_wards(season, trend)
    res = dict(ml_xuhuong=trend, ml_tuongquan=correlation_table(season), ml_batthuong=anomaly_table(season),
               ml_diemnong=hotspot_persistence(season), ml_doquantrong=drivers(season))
    if wards is not None:
        res.update(ml_cum=wards, ml_cumhoso=prof)
    return res
