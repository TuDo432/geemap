/* ===== HỌC MÁY (Công cụ › Học máy) =====
   Chỉ ĐỌC kết quả do scripts/run_ml.py lưu vào PostgreSQL (bảng ML_*), qua /api/ml/*.
   Dùng chung: $, J, tbl, T, N, esc, fm, colorAt, sortKey (core.js) · go (nav.js) · loadRegions, addLayer, dropLayer, lastOutline (map.js).
   Nạp TRƯỚC main.js. */
let mlTab = 'trend', mlCache = {}, mlLayer = null;

const ML_IDX = {lst: 'LST', ndvi: 'NDVI', tvdi_gop: 'TVDI (biên gộp)', ndbi: 'NDBI', built: 'Tỷ lệ xây dựng'};
const ML_NAME = {lst: 'LST', ndvi: 'NDVI', tvdi_gop: 'TVDI', ndbi: 'NDBI', mndwi: 'MNDWI', albedo: 'Albedo', built: 'Xây dựng', trees: 'Cây xanh', elev: 'Độ cao', slope: 'Độ dốc'};
const ML_PAL = ['#2c7bb6', '#abd9e9', '#ffffbf', '#fdae61', '#d7191c'];                 // cụm: mát -> nóng
const ML_HOT = {'Điểm nóng bền vững': '#b2182b', 'Nóng thường xuyên': '#ef8a62', 'Nóng thỉnh thoảng': '#fddbc7', 'Không phải điểm nóng': '#e6e6e6'};
const ML_DESC = {
  trend: 'Xu hướng từng phường/xã theo Mann–Kendall và độ dốc Sen, tính trên giá trị trung bình mùa khô của từng năm (cần ít nhất 4 năm). TVDI dùng biên khô/ướt gộp nên so sánh được giữa các năm.',
  cum: 'Phân cụm K-means các phường/xã theo LST, NDVI, TVDI, NDBI, tỷ lệ xây dựng, albedo và xu hướng LST; số cụm chọn theo hệ số silhouette. Cụm 1 là mát nhất.',
  nong: 'Độ bền điểm nóng: số năm phường/xã nằm trong 10% nóng nhất thành phố. Điểm nóng bền vững là nơi tỷ lệ này từ 70% trở lên.',
  dq: 'Yếu tố liên quan nhất đến LST/TVDI giữa các phường/xã (gradient boosting, kiểm tra chéo theo phường/xã). Độ quan trọng là mức R² giảm khi xáo trộn biến đó. Đây là mối liên hệ thống kê, không phải quan hệ nhân quả.',
  tq: 'Tương quan Pearson (r), Spearman (rho) và R² giữa các phường/xã, gộp mọi năm.',
  bt: 'Giá trị bất thường so với lịch sử của chính từng phường/xã (z-score). Chỉ liệt kê mức Cao (|z| ≥ 1,5) và Cực đoan (|z| ≥ 2).'
};

const tx = (k, l) => ({k, l, f: v => v == null ? '–' : esc(v)});
const sw = c => `<span class="sw" style="background:${c}"></span>`;
const tb = (c, r) => r.length ? tbl(c, r) : '<div class="empty">Không có dữ liệu.</div>';
const fmtT = v => String(v || '').replace('T', ' ').slice(0, 16);
const pct = {f: v => v == null ? '–' : (100 * v).toFixed(0) + '%'};

function mlMsg(t, c = '') { const m = $('mlmsg'); m.className = 'msg ' + c; m.textContent = t; }
async function mlGet(u) { return mlCache[u] || (mlCache[u] = await J(u)); }

function setMl(t) {
  mlTab = t;
  document.querySelectorAll('#mlseg button').forEach(b => b.classList.toggle('on', b.dataset.t === t));
  drawMl();
}

/* gọi khi mở tab (nav.js › setTool) */
async function loadMl() {
  mlCache = {};
  $('mlSum').style.display = 'none';
  try {
    const s = await J('/api/ml/summary'), e = s.bien_gop;
    $('mlSum').style.display = 'block';
    $('mlSum').innerHTML = `<b>Lượt phân tích #${s.run.ma_chay}</b> (${fmtT(s.run.ket_thuc)}) · ${s.panel.n_vung} phường/xã · mùa khô ${s.panel.nam_tu}–${s.panel.nam_den}` +
      (e ? ` · biên gộp: Ts_max = ${e.a.toFixed(1)} ${e.b < 0 ? '−' : '+'} ${Math.abs(e.b).toFixed(1)}·NDVI, Ts_min = ${e.ts_min.toFixed(1)} °C` : '');
    drawMl();
  } catch (e) {
    mlMsg(e.message, 'err');
    $('mlDesc').textContent = '';
    $('mlw').innerHTML = '<div class="empty">Chưa có kết quả học máy. Chạy <code>python scripts/run_ml.py</code> rồi mở lại tab này.</div>';
  }
}

async function drawMl() {
  const t = mlTab, w = $('mlw'); sortKey = null;
  $('mlIdxL').style.display = t === 'trend' ? '' : 'none';
  $('mlYrL').style.display = t === 'bt' ? '' : 'none';
  $('mlPaint').style.display = (t === 'cum' || t === 'nong') ? '' : 'none';
  $('mlDesc').textContent = ML_DESC[t];
  mlMsg('Đang tải...');
  try {
    let h = '';
    if (t === 'trend') {
      const i = $('mlIdx').value, R = await mlGet('/api/ml/trend?index=' + i),
        city = R.find(r => r.ma_vung === 'TOAN_TP'), W = R.filter(r => r.ma_vung !== 'TOAN_TP'),
        up = W.filter(r => r.p < 0.05 && r.sen_nam > 0).length, dn = W.filter(r => r.p < 0.05 && r.sen_nam < 0).length;
      h = (city ? `<div class="ana-sum"><b>Toàn thành phố (${ML_IDX[i]}):</b> độ dốc Sen = ${fm(city.sen_nam, 4)}/năm, p = ${fm(city.p, 3)} → ${esc(city.ket_luan)}. ` +
        `Trong ${W.length} phường/xã: ${up} tăng có ý nghĩa, ${dn} giảm có ý nghĩa (p < 0,05).</div>` : '') +
        tb([tx('ten_vung', 'Phường/xã'), N('sen_nam', 'Độ dốc Sen / năm', 4), N('z', 'z', 2), N('p', 'p-value', 3), N('n_nam', 'Số năm', 0), tx('ket_luan', 'Kết luận')], W);
    } else if (t === 'cum') {
      const d = await mlGet('/api/ml/clusters'), k = Math.max(0, ...d.profile.map(p => p.cum)),
        col = c => colorAt(k > 1 ? (c - 1) / (k - 1) : 0, ML_PAL);
      if (!d.profile.length) { h = '<div class="empty">Không đủ phường/xã để phân cụm.</div>'; }
      else {
        h = `<div class="ana-sum">Chọn <b>${k}</b> cụm (silhouette = ${fm(d.profile[0].silhouette, 2)}).</div>` +
          tb([{k: 'cum', l: 'Màu', f: v => sw(col(v))}, N('cum', 'Cụm', 0), tx('ten_cum', 'Tên cụm'), N('so_vung', 'Số phường/xã', 0), N('lst', 'LST (°C)', 2), N('ndvi', 'NDVI'),
            N('tvdi_gop', 'TVDI'), N('ndbi', 'NDBI'), N('built', 'Xây dựng'), N('albedo', 'Albedo'), N('sen_lst', 'Sen LST/năm', 3)], d.profile) +
          '<h4 class="tx-t">Phường/xã theo cụm</h4>' +
          tb([{k: 'cum', l: 'Màu', f: v => sw(col(v))}, tx('ten_vung', 'Phường/xã'), tx('ten_cum', 'Cụm')], d.wards);
      }
    } else if (t === 'nong') {
      const R = await mlGet('/api/ml/hotspots'), n = {};
      R.forEach(r => n[r.phan_loai] = (n[r.phan_loai] || 0) + 1);
      h = `<div class="ana-sum">${Object.keys(ML_HOT).map(k => `${sw(ML_HOT[k])} ${k}: <b>${n[k] || 0}</b>`).join(' &nbsp; ')}</div>` +
        tb([tx('ten_vung', 'Phường/xã'), N('so_nam', 'Số năm', 0), N('so_nam_top10', 'Số năm trong top 10%', 0), Object.assign({k: 'ty_le', l: 'Tỷ lệ'}, pct),
          N('lst_tb', 'LST TB (°C)', 2), {k: 'phan_loai', l: 'Phân loại', f: v => v == null ? '–' : `${sw(ML_HOT[v] || '#ccc')} ${esc(v)}`}], R);
    } else if (t === 'dq') {
      const R = await mlGet('/api/ml/drivers'), bar = {k: 'do_quan_trong', l: 'Độ quan trọng', f: v => v == null ? '–' :
        `<span style="display:inline-block;height:10px;width:${Math.max(2, Math.min(140, v * 250))}px;background:#1a73e8;margin-right:6px"></span>${Number(v).toFixed(3)}`};
      for (const m of ['lst', 'tvdi_gop']) {
        const S = R.filter(r => r.muc_tieu === m);
        if (!S.length) continue;
        h += `<h4 class="tx-t">Yếu tố liên quan đến ${ML_NAME[m]} · R² kiểm tra chéo = ${fm(S[0].r2_cv, 2)}, RMSE = ${fm(S[0].rmse_cv, 2)}</h4>` +
          tb([{k: 'bien', l: 'Biến', f: v => ML_NAME[v] || esc(v)}, bar, N('do_lech', 'Độ lệch', 3)], S);
      }
      h = h || '<div class="empty">Chưa đủ dữ liệu để đánh giá (cần nhiều phường/xã và năm hơn).</div>';
    } else if (t === 'tq') {
      const R = await mlGet('/api/ml/correlation');
      h = tb([{k: 'bien_y', l: 'Biến phụ thuộc', f: v => ML_NAME[v] || esc(v)}, {k: 'bien_x', l: 'Biến giải thích', f: v => ML_NAME[v] || esc(v)},
        N('r', 'r', 3), N('rho', 'rho', 3), N('r2', 'R²', 3), N('n', 'n', 0)], R);
    } else {
      const A = await mlGet('/api/ml/anomalies'), ys = [...new Set(A.map(r => r.nam))].sort((a, b) => b - a), s = $('mlYr'), old = s.value;
      s.innerHTML = ys.map(y => `<option>${y}</option>`).join('');
      if (old && ys.includes(+old)) s.value = old;
      const y = +s.value || ys[0];
      h = ys.length ? tb([tx('ten_vung', 'Phường/xã'), {k: 'chi_so', l: 'Chỉ số', f: v => ML_NAME[v] || esc(v)}, N('gia_tri', 'Giá trị', 3), N('z', 'z', 2), tx('muc', 'Mức')],
        A.filter(r => r.nam === y)) : '<div class="empty">Không có giá trị bất thường.</div>';
    }
    w.innerHTML = h; mlMsg('');
  } catch (e) { mlMsg('Lỗi: ' + e.message, 'err'); }
}

/* tô màu phường/xã trên bản đồ theo cụm hoặc độ bền điểm nóng (ranh giới lấy từ /api/stats/regions, khóa là mã phường/xã) */
async function mlPaint() {
  if (!lastOutline) return mlMsg('Hãy bấm "Hiển thị bản đồ" ở mục Bản đồ trước.', 'err');
  mlMsg('Đang tải ranh giới phường/xã...');
  try {
    const R = await loadRegions();
    if (!R) return mlMsg('Chưa tải được ranh giới phường/xã.', 'err');
    const m = {}; let title;
    if (mlTab === 'cum') {
      const d = await mlGet('/api/ml/clusters'), k = Math.max(0, ...d.wards.map(x => x.cum));
      d.wards.forEach(x => m[x.ma_vung] = {c: colorAt(k > 1 ? (x.cum - 1) / (k - 1) : 0, ML_PAL), t: `Cụm ${x.cum}: ${x.ten_cum}`});
      title = 'cụm phường/xã';
    } else {
      (await mlGet('/api/ml/hotspots')).forEach(x => m[x.ma_vung] = {c: ML_HOT[x.phan_loai] || '#ccc', t: `${x.phan_loai} (${(100 * x.ty_le).toFixed(0)}% số năm trong top 10%)`});
      title = 'độ bền điểm nóng';
    }
    dropLayer(mlLayer);
    mlLayer = L.geoJSON(R.districts, {
      style: f => { const o = m[f.properties.code]; return o ? {color: '#333', weight: .6, fillColor: o.c, fillOpacity: .7} : {color: '#333', weight: .4, fillOpacity: 0}; },
      onEachFeature: (f, l) => { const o = m[f.properties.code]; l.bindPopup(`<b>${esc(f.properties.name)}</b><br>${o ? esc(o.t) : 'Không có dữ liệu học máy'}`); }
    });
    addLayer(mlLayer, 'Học máy · ' + title);
    mlMsg('Đã tô lên bản đồ.', 'ok');
    go('map');
  } catch (e) { mlMsg('Lỗi: ' + e.message, 'err'); }
}
