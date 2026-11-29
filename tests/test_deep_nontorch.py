"""Kiểm tra phần không cần torch của deep.py bằng dự đoán giả (khí hậu + nhiễu), cùng kiểm tra chống rò rỉ."""
import sys, os, importlib.util, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from synth import make_panel
spec = importlib.util.spec_from_file_location("deep", os.path.join(os.path.dirname(__file__), "..", "app", "ml", "deep.py"))
d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)

panel = make_panel(n_wards=40)
D = d.Data(panel, L=2)
print("mảng A:", D.A.shape, "| năm", D.years[0], "-", D.years[-1], "| tỷ lệ NaN lst: %.3f" % np.isnan(D.A[..., 0]).mean())
st = D.fit_stats(2023)
tr = D.samples(st, [y for y in range(2016, 2024)])
va = D.samples(st, [2024, 2025]); te = D.samples(st, [2026])
print("X", tr["X"].shape, "S", tr["S"].shape, "Y", tr["Y"].shape, "| val", len(va["w"]), "test", len(te["w"]))
assert tr["X"].shape[1] == 2 * 5 and tr["X"].shape[2] == len(d.DYN) + 6

# chống rò rỉ: đổi toàn bộ dữ liệu năm 2024-2026 -> thống kê huấn luyện (clim, mu, sd) KHÔNG được đổi
p2 = panel.copy(); m = p2.nam >= 2024; p2.loc[m, ["lst","ndvi","tvdi_gop"]] += 50
st2 = d.Data(p2, 2).fit_stats(2023)
assert np.allclose(st["clim"], st2["clim"], equal_nan=True) and np.allclose(st["mu"], st2["mu"]), "RÒ RỈ!"
print("Chống rò rỉ: OK (thống kê chỉ từ năm <= 2023)")

# dự đoán giả = khí hậu với khoảng ±; đưa qua pred_frame / metrics_frame
for tag, S in (("KIEM_DINH", va), ("TEST", te)):
    base = S["clim"]; P = np.stack([base - 1, base, base + 1], axis=-1)
    m = d.metrics_frame(S, P, tag, 2023, len(tr["w"]), "demo", "x")
    print(tag); print(m[["chi_so","rmse","r2","rmse_naive","rmse_khihau","ky_nang","phu_ktc"]].round(3).to_string(index=False))
f = d.pred_frame(D, te, np.stack([te["clim"]-1, te["clim"], te["clim"]+1], axis=-1), "TEST")
print(f.shape, f.columns.tolist()); print(f.head(3).round(2).to_string(index=False))
assert (f.groupby(["ma_vung","chi_so"]).size() == 5).all()
# dự báo tương lai: năm trống
Df = d.Data(panel, 2, horizon=1); stf = Df.fit_stats(2026); fut = Df.samples(stf, [2027])
print("Tương lai: năm", Df.years[-1], "| mặt nạ thật =", fut["M"].sum(), "(phải = 0)"); assert fut["M"].sum() == 0
