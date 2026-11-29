"""Học sâu: GRU nhiều đầu ra dự báo mùa khô KẾ TIẾP của từng phường/xã.

Bài toán
  Đầu vào : L mùa khô liền trước (mỗi mùa 5 tháng T12,T1,...,T4) của 8 biến (LST, NDVI, TVDI_gop, NDBI, MNDWI,
            albedo, built, trees) + 1 kênh "tháng này có quan sát hay không" + one-hot tháng trong mùa,
            kèm đặc trưng tĩnh (độ cao, độ dốc, phường/xã).
  Đầu ra  : 5 tháng × 3 chỉ số (LST, NDVI, TVDI_gop) × 3 phân vị (q10, q50, q90)  -> dự báo kèm khoảng bất định.
  Hàm mất : pinball (quantile) có mặt nạ cho tháng bị mây che.

Chống rò rỉ: chuẩn hóa và "khí hậu" (trung bình từng tháng) chỉ tính từ các năm <= train_to; chia theo THỜI GIAN.
Baseline luôn được tính cùng lúc: (1) mùa trước cùng tháng ("naive"), (2) trung bình các năm huấn luyện ("khí hậu").
Chỉ có ý nghĩa khi mô hình thắng cả hai baseline trên năm kiểm tra.

torch được nạp lười: phần chuẩn bị dữ liệu / đánh giá chạy được khi chưa cài torch.
"""
import copy
import math
import warnings
import numpy as np
import pandas as pd

MONTHS = ["12", "01", "02", "03", "04"]
DYN = ["lst", "ndvi", "tvdi_gop", "ndbi", "mndwi", "albedo", "built", "trees"]
TGT = ["lst", "ndvi", "tvdi_gop"]           # đứng đầu DYN
QS = (0.1, 0.5, 0.9)
NT = len(TGT)


class Data:
    """Mảng A[phường/xã, năm, tháng(5), biến]; năm = năm của mùa khô. horizon>0: thêm năm trống để dự báo tương lai."""

    def __init__(self, panel, L=2, horizon=0):
        p = panel.copy()
        p["mm"] = p["thang_nam"].str[5:7]
        p = p[p["mm"].isin(MONTHS)].copy()
        p["mi"] = p["mm"].map({m: i for i, m in enumerate(MONTHS)})
        self.L = L
        self.wards = sorted(p["ma_vung"].unique())
        self.ten = p.groupby("ma_vung")["ten_vung"].first().reindex(self.wards).fillna("").tolist()
        self.years = list(range(int(p["nam"].min()), int(p["nam"].max()) + 1 + horizon))
        wi, yi = {w: i for i, w in enumerate(self.wards)}, {y: i for i, y in enumerate(self.years)}
        A = np.full((len(self.wards), len(self.years), 5, len(DYN)), np.nan)
        A[p["ma_vung"].map(wi).to_numpy(int), p["nam"].map(yi).to_numpy(int), p["mi"].to_numpy(int), :] = p[DYN].to_numpy(float)
        self.A = A
        st = p.groupby("ma_vung").agg(elev=("elev", "mean"), slope=("slope", "mean"),
                                       loai=("loai_vung", lambda s: float((s == "Phường").mean()))).reindex(self.wards)
        S = st.to_numpy(float)
        self.S = np.where(np.isnan(S), np.nanmean(S, axis=0), S)

    def first_target_year(self):
        return self.years[0] + self.L

    def fit_stats(self, train_to):
        """Khí hậu từng (phường/xã, tháng), trung bình/độ lệch chuẩn từng biến: CHỈ từ các năm <= train_to."""
        idx = [i for i, y in enumerate(self.years) if y <= train_to]
        T = self.A[:, idx]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            clim = np.nanmean(T, axis=1)                                   # (W,5,F)
            gm = np.nanmean(clim, axis=0)                                  # (5,F) dự phòng khi cả phường/xã trống
            fm = np.nanmean(T.reshape(-1, T.shape[-1]), axis=0)            # (F,) dự phòng cuối
            mu = fm
            sd = np.nanstd(T.reshape(-1, T.shape[-1]), axis=0)
        gm = np.where(np.isnan(gm), fm, gm)
        clim = np.where(np.isnan(clim), gm[None], clim)
        sd = np.where((sd < 1e-6) | np.isnan(sd), 1.0, sd)
        smu, ssd = self.S.mean(0), self.S.std(0)
        return dict(clim=clim, mu=mu, sd=sd, smu=smu, ssd=np.where(ssd < 1e-6, 1.0, ssd))

    def samples(self, st, target_years):
        """Mỗi (phường/xã, năm đích) là một mẫu. Năm đích cần có đủ L năm đứng trước trong mảng."""
        W, F = len(self.wards), len(DYN)
        AF = np.where(np.isnan(self.A), st["clim"][:, None], self.A)       # điền tháng thiếu bằng khí hậu
        obs = (~np.isnan(self.A[..., 0])).astype(float)
        Z = (AF - st["mu"]) / st["sd"]
        oh = np.broadcast_to(np.eye(5), (W, 5, 5))
        Sz = (self.S - st["smu"]) / st["ssd"]
        out = {k: [] for k in ("X", "S", "Y", "M", "raw", "naive", "clim", "w", "ty")}
        for ty in target_years:
            j = self.years.index(ty)
            if j - self.L < 0:
                continue
            seq = np.concatenate([np.concatenate([Z[:, jj], obs[:, jj, :, None], oh], axis=2)
                                  for jj in range(j - self.L, j)], axis=1)             # (W, L*5, F+6)
            raw = self.A[:, j, :, :NT]                                                 # (W,5,3), có thể NaN
            out["X"].append(seq)
            out["S"].append(Sz)
            out["raw"].append(raw)
            out["M"].append((~np.isnan(raw)).astype(float))
            out["Y"].append(np.nan_to_num((raw - st["mu"][:NT]) / st["sd"][:NT]))
            out["naive"].append(AF[:, j - 1, :, :NT])
            out["clim"].append(st["clim"][:, :, :NT])
            out["w"].append(np.arange(W))
            out["ty"].append(np.full(W, ty))
        if not out["X"]:
            raise ValueError("Không có mẫu nào: kiểm tra số năm dữ liệu so với cửa sổ L.")
        return {k: np.concatenate(v, axis=0) for k, v in out.items()}


# ---------------------------------------------------------------------------------------------------------
# Đánh giá / bảng kết quả (không cần torch)
# ---------------------------------------------------------------------------------------------------------
def score(y, p):
    ok = ~np.isnan(y) & ~np.isnan(p)
    if ok.sum() < 5:
        return dict(rmse=np.nan, mae=np.nan, r2=np.nan)
    e, yy = p[ok] - y[ok], y[ok]
    ss = ((yy - yy.mean()) ** 2).sum()
    return dict(rmse=float(math.sqrt((e ** 2).mean())), mae=float(np.abs(e).mean()),
                r2=float(1 - (e ** 2).sum() / ss) if ss > 0 else np.nan)


def pred_frame(D, S, P, loai):
    """P: (N,5,3,3) đã khử chuẩn hóa. Trả về bảng dạng dài cho ML_DuBao."""
    rows = []
    N = len(S["w"])
    for n in range(N):
        w, ty = int(S["w"][n]), int(S["ty"][n])
        for mi in range(5):
            tm = f"{ty-1}-12" if mi == 0 else f"{ty}-{MONTHS[mi]}"
            for k, name in enumerate(TGT):
                y = S["raw"][n, mi, k]
                rows.append(dict(ma_vung=D.wards[w], ten_vung=D.ten[w], nam=ty, thang_nam=tm, chi_so=name, loai_dl=loai,
                                 thuc=None if np.isnan(y) else float(y), du_bao=float(P[n, mi, k, 1]),
                                 can_duoi=float(P[n, mi, k, 0]), can_tren=float(P[n, mi, k, 2]),
                                 naive=float(S["naive"][n, mi, k]), khi_hau=float(S["clim"][n, mi, k])))
    return pd.DataFrame(rows)


def metrics_frame(S, P, giai_doan, train_to, n_train, name, years_label):
    rows = []
    for k, idx in enumerate(TGT):
        y = S["raw"][:, :, k]
        m = score(y, P[:, :, k, 1])
        mn, mc = score(y, S["naive"][:, :, k]), score(y, S["clim"][:, :, k])
        ok = ~np.isnan(y)
        cov = float(((y >= P[:, :, k, 0]) & (y <= P[:, :, k, 2]))[ok].mean()) if ok.any() else np.nan
        base = np.nanmin([mn["rmse"], mc["rmse"]])
        rows.append(dict(ten_mohinh=name, giai_doan=giai_doan, chi_so=idx, nam_train_den=train_to,
                         nam_danh_gia=years_label, so_mau_train=n_train, rmse=m["rmse"], mae=m["mae"], r2=m["r2"],
                         rmse_naive=mn["rmse"], rmse_khihau=mc["rmse"],
                         ky_nang=(1 - m["rmse"] / base) if base and not np.isnan(base) else np.nan, phu_ktc=cov))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------------------
# Mạng nơ-ron (cần torch)
# ---------------------------------------------------------------------------------------------------------
def _build_net(d_in, d_stat, hid=32, drop=0.2):
    import torch.nn as nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.gru = nn.GRU(d_in, hid, batch_first=True)
            self.stat = nn.Sequential(nn.Linear(d_stat, 16), nn.ReLU())
            self.head = nn.Sequential(nn.Dropout(drop), nn.Linear(hid + 16, 64), nn.ReLU(),
                                      nn.Linear(64, 5 * NT * len(QS)))

        def forward(self, x, s):
            import torch
            _, h = self.gru(x)
            z = torch.cat([h[-1], self.stat(s)], dim=1)
            return self.head(z).view(-1, 5, NT, len(QS))

    return Net()


def _pinball(pred, y, m):
    import torch
    q = torch.tensor(QS, dtype=pred.dtype, device=pred.device)
    e = y.unsqueeze(-1) - pred
    l = torch.maximum(q * e, (q - 1) * e)
    w = m.unsqueeze(-1)
    return (l * w).sum() / (w.sum() * len(QS) + 1e-9)


def _train_one(tr, va, seed, epochs, hid, device, lr=3e-3, wd=1e-3, patience=20, batch=64, fixed_epochs=None):
    import torch
    torch.manual_seed(seed)
    np.random.seed(seed)
    T = lambda d: [torch.tensor(d[k], dtype=torch.float32, device=device) for k in ("X", "S", "Y", "M")]
    Xt, St, Yt, Mt = T(tr)
    V = T(va) if va is not None else None
    net = _build_net(Xt.shape[2], St.shape[1], hid).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=wd)
    best, best_state, best_ep, hist = math.inf, None, 0, []
    for ep in range(1, (fixed_epochs or epochs) + 1):
        net.train()
        perm = torch.randperm(len(Xt), device=device)
        for i in range(0, len(Xt), batch):
            b = perm[i:i + batch]
            opt.zero_grad()
            _pinball(net(Xt[b], St[b]), Yt[b], Mt[b]).backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
        net.eval()
        with torch.no_grad():
            ltr = _pinball(net(Xt, St), Yt, Mt).item()
            lva = _pinball(net(V[0], V[1]), V[2], V[3]).item() if V else float("nan")
        hist.append((ep, ltr, lva))
        if V is not None and fixed_epochs is None:
            if lva < best - 1e-5:
                best, best_state, best_ep = lva, copy.deepcopy(net.state_dict()), ep
            elif ep - best_ep >= patience:
                break
    if best_state is not None:
        net.load_state_dict(best_state)
    return net, hist, (best_ep if best_state is not None else len(hist))


def _predict(nets, d, st, device):
    import torch
    X = torch.tensor(d["X"], dtype=torch.float32, device=device)
    S = torch.tensor(d["S"], dtype=torch.float32, device=device)
    outs = []
    for net in nets:
        net.eval()
        with torch.no_grad():
            outs.append(net(X, S).cpu().numpy())
    P = np.sort(np.mean(outs, axis=0), axis=-1)                       # đảm bảo q10 <= q50 <= q90
    return P * st["sd"][:NT][None, None, :, None] + st["mu"][:NT][None, None, :, None]


def _cat(*ds):
    return {k: np.concatenate([d[k] for d in ds], axis=0) for k in ds[0]}


def run_experiment(panel, L=2, train_to=2023, val_to=2025, test_year=2026, n_seeds=5, epochs=200, hid=32,
                   device="cpu", log=print):
    """Huấn luyện theo thời gian: nhãn <= train_to để học, (train_to, val_to] để dừng sớm/kiểm định, test_year để thử thật."""
    D = Data(panel, L)
    st = D.fit_stats(train_to)
    ok = lambda ys: [y for y in ys if y - L >= D.years[0] and y in D.years]
    tr_y = ok(range(D.years[0], train_to + 1))
    va_y = ok(range(train_to + 1, val_to + 1))
    te_y = ok([test_year])
    tr = D.samples(st, tr_y)
    va = D.samples(st, va_y) if va_y else None
    te = D.samples(st, te_y) if te_y else None
    log(f"Mẫu huấn luyện {len(tr['w'])} ({tr_y[0]}–{tr_y[-1]}), kiểm định {0 if va is None else len(va['w'])}, "
        f"test {0 if te is None else len(te['w'])}")
    nets, hist0, eps = [], None, []
    for s in range(n_seeds):
        net, h, be = _train_one(tr, va, s, epochs, hid, device)
        nets.append(net)
        eps.append(be)
        hist0 = hist0 or h
        log(f"  seed {s}: dừng ở epoch tốt nhất {be}")
    name, mets, preds = f"GRU-{hid}x{n_seeds}", [], []
    for tag, d, ys in (("KIEM_DINH", va, va_y), ("TEST", te, te_y)):
        if d is None:
            continue
        P = _predict(nets, d, st, device)
        lab = f"{ys[0]}–{ys[-1]}" if len(ys) > 1 else str(ys[0])
        mets.append(metrics_frame(d, P, tag, train_to, len(tr["w"]), name, lab))
        preds.append(pred_frame(D, d, P, tag))
    return dict(metrics=pd.concat(mets, ignore_index=True) if mets else pd.DataFrame(),
                preds=pd.concat(preds, ignore_index=True) if preds else pd.DataFrame(),
                history=pd.DataFrame(hist0, columns=["epoch", "loss_train", "loss_val"]),
                best_epoch=int(np.median(eps)),
                params=dict(L=L, hid=hid, n_seeds=n_seeds, train_to=train_to, val_to=val_to, test_year=test_year,
                            quantiles=list(QS), device=device))


def run_forecast(panel, L=2, epochs=60, n_seeds=5, hid=32, device="cpu", log=print):
    """Huấn luyện lại trên TOÀN BỘ nhãn đã có (số epoch cố định, thường lấy từ best_epoch của run_experiment)
    rồi dự báo mùa khô của năm kế tiếp sau năm cuối cùng trong dữ liệu."""
    last = int(panel["nam"].max())
    D = Data(panel, L, horizon=1)
    st = D.fit_stats(last)
    tr = D.samples(st, [y for y in D.years if y <= last and y - L >= D.years[0]])
    fut = D.samples(st, [last + 1])
    nets = [_train_one(tr, None, s, epochs, hid, device, fixed_epochs=epochs)[0] for s in range(n_seeds)]
    log(f"Dự báo mùa khô {last+1} (T12/{last}–T4/{last+1}) từ {len(tr['w'])} mẫu huấn luyện")
    P = _predict(nets, fut, st, device)
    return pred_frame(D, fut, P, "DU_BAO"), last + 1, len(tr["w"])
