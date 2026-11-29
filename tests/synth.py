"""Dữ liệu giả lập có quy luật biết trước để kiểm tra code (KHÔNG phải số liệu thật)."""
import numpy as np
import pandas as pd


def make_panel(n_wards=60, y0=2014, y1=2026, seed=1, miss=0.08):
    rng = np.random.default_rng(seed)
    built = rng.beta(2, 3, n_wards)                       # tỷ lệ xây dựng từng phường/xã
    elev = rng.gamma(2, 5, n_wards)
    phuong = rng.random(n_wards) < 0.6
    rows = []
    month_eff = {12: -0.6, 1: -0.3, 2: 0.3, 3: 1.0, 4: 1.6}   # tháng 3-4 nóng hơn
    for y in range(y0, y1 + 1):
        enso = rng.normal(0, 0.5)                          # cú sốc chung của cả năm
        for w in range(n_wards):
            b = min(1.0, built[w] + 0.01 * (y - y0))        # đô thị hóa chậm
            for m, me in month_eff.items():
                ndvi = 0.65 - 0.5 * b + rng.normal(0, 0.03) - 0.02 * (m in (3, 4))
                lst = 28 + 6 * b - 5 * (ndvi - 0.3) + 0.08 * (y - y0) + enso + me + rng.normal(0, 0.4)
                tvdi = np.clip(0.25 + 0.5 * (lst - 28) / 10 - 0.3 * ndvi + rng.normal(0, 0.03), 0, 1)
                if rng.random() < miss:                     # tháng bị mây che hoàn toàn
                    lst = ndvi = tvdi = np.nan
                yr = y - 1 if m == 12 else y
                rows.append(dict(ma_vung=f"W{w:03d}", ten_vung=f"{'Phường' if phuong[w] else 'Xã'} {w}",
                                 loai_vung="Phường" if phuong[w] else "Xã", nam=y,
                                 thang_nam=f"{yr}-{m:02d}", lst=lst, ndvi=ndvi, tvdi=tvdi, tvdi_gop=tvdi,
                                 ndbi=0.3 * b - 0.1 + rng.normal(0, .02), mndwi=-0.3 + rng.normal(0, .03),
                                 albedo=0.12 + 0.05 * b + rng.normal(0, .01), built=b, trees=0.5 - 0.4 * b,
                                 elev=elev[w], slope=elev[w] / 10, so_pixel=500))
    return pd.DataFrame(rows)
