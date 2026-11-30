/* ===== ĐIỀU HƯỚNG CHÍNH ===== */
const SS={
 get(k){try{return sessionStorage.getItem(k);}catch(e){return null;}},
 set(k,v){try{sessionStorage.setItem(k,v);}catch(e){}},
 del(k){try{sessionStorage.removeItem(k);}catch(e){}}
};
let toolTab=SS.get('tool')||'charts';
function enter(v='map'){$('cover').style.display='none';$('app').style.display='flex';SS.set('inApp','1');go(v);}
function leave(){$('app').style.display='none';$('cover').style.display='flex';SS.del('inApp');SS.del('view');}
function go(v){
 if(!isAdmin()&&['auto','users'].includes(v))v='map';          // Tự động hóa + Quản lý người dùng: chỉ Admin
 if(!hasAcc()&&['stats','tools'].includes(v))v='map';          // Thống kê + Công cụ: cần tài khoản (Thành viên hoặc Admin)
 SS.set('view',v);
 clearInterval(auTimer);
 document.querySelectorAll('.view').forEach(e=>e.classList.toggle('on',e.id==='v-'+v));
 document.querySelectorAll('header [data-v]').forEach(b=>b.classList.toggle('on',b.dataset.v===v));
 if(v==='map'){initMap();map.invalidateSize();setTimeout(()=>map&&map.invalidateSize(),100);}
 if(v==='series')drawSeries();
 if(v==='users')loadUsers();
 if(v==='auto'){loadAuto();auTimer=setInterval(loadAuto,15000);}
 if(v==='tools')setTool(toolTab);}

/* thang màu nổi trên bản đồ: bấm để mở rộng / thu nhỏ (nhớ trạng thái) */
function toggleScale(on){const p=$('scalePanel'),b=$('scaleBtn');
 on=typeof on==='boolean'?on:!p.classList.contains('on');
 p.classList.toggle('on',on);b.setAttribute('aria-expanded',on);$('scaleArrow').textContent=on?'–':'+';
 try{localStorage.setItem('scaleOn',on?'1':'0');}catch(e){}}

/* trang Công cụ (biểu đồ so sánh · kiểm chứng & dự báo · dữ liệu & xuất file · lịch sử & ảnh · phân tích) */
function setTool(t){toolTab=t;SS.set('tool',t);
 document.querySelectorAll('#toolseg button').forEach(b=>b.classList.toggle('on',b.dataset.t===t));
 document.querySelectorAll('.tool-pane').forEach(p=>p.classList.toggle('on',p.id==='tp-'+t));
 if(t==='valid')valid();
 if(t==='ana'){loadRegions();drawAna();}   // tải phường/xã theo nhu cầu; có cache thì lấy ngay
 if(t==='hist')loadRuns();
 if(t==='ml')loadMl();}