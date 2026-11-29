import sys, os, time, importlib.util
sys.path.insert(0, os.path.dirname(__file__))
from synth import make_panel
# nạp analysis.py trực tiếp (tránh import app.db cần PostgreSQL)
spec = importlib.util.spec_from_file_location("analysis", os.path.join(os.path.dirname(__file__), "..", "app", "ml", "analysis.py"))
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)

p = make_panel()
t = time.time(); res = A.run_all(p); print(f"run_all: {time.time()-t:.1f}s")
for k, v in res.items(): print(k, v.shape)
tr = res["ml_xuhuong"]
print("\nXu hướng toàn TP (kỳ vọng LST tăng ~0.08/năm):")
print(tr[tr.ma_vung == "TOAN_TP"].round(4).to_string(index=False))
c = res["ml_tuongquan"]; print("\nTương quan gộp LST (kỳ vọng built +, ndvi −):")
print(c[(c.nam == 0) & (c.bien_y == "lst")].round(3)[["bien_x", "r", "rho", "n"]].to_string(index=False))
print("\nHồ sơ cụm:"); print(res["ml_cumhoso"].round(3).to_string(index=False))
d = res["ml_doquantrong"]; print("\nYếu tố chi phối LST:"); print(d[d.muc_tieu == "lst"].sort_values("do_quan_trong", ascending=False).round(3).head(5).to_string(index=False))
print("\nĐiểm nóng:"); print(res["ml_diemnong"].phan_loai.value_counts().to_string())
print("\nBất thường:"); print(res["ml_batthuong"].muc.value_counts().to_string())
