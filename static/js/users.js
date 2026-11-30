/* ===== QUẢN LÝ NGƯỜI DÙNG (chỉ Admin): duyệt đăng ký, khóa/mở khóa, đặt lại mật khẩu, xóa ===== */
let usRows=[],usS='CHO_DUYET';
const US={CHO_DUYET:['Chờ duyệt','#f9a825'],DA_DUYET:['Đã duyệt','#2e7d32'],TU_CHOI:['Từ chối','#c62828'],KHOA:['Đã khóa','#607d8b']};
const usReq=(u,method='POST',body)=>J(u,{method,headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined});

function usBtn(id,act,label){return `<button type="button" class="tool" onclick="usAct(${id},'${act}')">${label}</button>`;}
const UC=[
 T('Ma_TaiKhoan','#'),
 {k:'Ten_DangNhap',l:'Tên đăng nhập',f:v=>`<b>${esc(v)}</b>`},
 {k:'Ho_Ten',l:'Họ tên',f:v=>esc(v)||'–'},
 {k:'Email',l:'Email',f:v=>esc(v)||'–'},
 {k:'Don_Vi',l:'Đơn vị',f:v=>esc(v)||'–'},
 {k:'Ly_Do',l:'Lý do xin dùng',f:v=>esc(v)||'–'},
 T('Ngay_Dang_Ky','Đăng ký lúc'),
 {k:'Trang_Thai',l:'Trạng thái',f:v=>{const s=US[v]||[v,'#607d8b'];return `<span class="badge" style="background:${s[1]}">${s[0]}</span>`;}},
 T('Nguoi_Duyet','Người duyệt'),
 T('Lan_DN_Cuoi','Đăng nhập gần nhất'),
 {k:'Ma_TaiKhoan',l:'Thao tác',f:id=>{const r=usRows.find(x=>x.Ma_TaiKhoan===id);if(!r)return '';
  const b={CHO_DUYET:usBtn(id,'approve','✔ Duyệt')+usBtn(id,'reject','✖ Từ chối'),
   DA_DUYET:usBtn(id,'lock','Khóa')+usBtn(id,'pw','Đặt lại MK'),
   TU_CHOI:usBtn(id,'approve','Duyệt lại'),
   KHOA:usBtn(id,'unlock','Mở khóa')+usBtn(id,'pw','Đặt lại MK')}[r.Trang_Thai]||'';
  return `<span class="us-act">${b}${usBtn(id,'del','Xóa')}</span>`;}}
];

function usDraw(){
 const n=s=>usRows.filter(r=>r.Trang_Thai===s).length;
 document.querySelectorAll('#usSeg button').forEach(b=>{
  b.classList.toggle('on',b.dataset.s===usS);
  const s=b.dataset.s,lab=b.dataset.l;b.textContent=`${lab} (${s?n(s):usRows.length})`;});
 const R=usS?usRows.filter(r=>r.Trang_Thai===usS):usRows;sortKey=null;
 $('usW').innerHTML=R.length?tbl(UC,R).replace('<table>','<table class="v">'):'<div class="empty">Không có tài khoản nào ở mục này.</div>';
}
function usSet(s){usS=s;usDraw();}

function usCount(){
 const b=document.querySelector('header [data-v=users]');if(!b)return;
 const n=usRows.filter(r=>r.Trang_Thai==='CHO_DUYET').length;
 b.textContent=n?`Người dùng (${n} chờ duyệt)`:'Người dùng';
}
async function usBadge(){            // gọi khi đăng nhập Admin và mỗi 60 giây
 if(!isAdmin())return;
 try{usRows=await J('/api/admin/users');usCount();}catch(e){}
}
setInterval(usBadge,60000);

async function loadUsers(){
 if(!isAdmin())return;
 const m=$('usMsg');m.className='msg tx-status';m.textContent='';
 try{usRows=await J('/api/admin/users');usDraw();usCount();}
 catch(e){m.className='msg tx-status err';m.textContent='Lỗi: '+e.message+' (đã chạy sql/webgis_schema.sql chưa?)';}
}

async function usAct(id,act){
 if(needAdmin())return;
 const r=usRows.find(x=>x.Ma_TaiKhoan===id),m=$('usMsg');m.className='msg tx-status';
 try{
  if(act==='del'){if(!confirm(`Xóa vĩnh viễn tài khoản "${r.Ten_DangNhap}"?`))return;await usReq(`/api/admin/users/${id}`,'DELETE');}
  else if(act==='pw'){const p=prompt(`Mật khẩu mới cho "${r.Ten_DangNhap}" (8–100 ký tự):`);if(!p)return;
   await usReq(`/api/admin/users/${id}/password`,'POST',{password:p});m.className='msg tx-status ok';m.textContent='Đã đặt lại mật khẩu.';}
  else{if((act==='reject'||act==='lock')&&!confirm(`${act==='lock'?'Khóa':'Từ chối'} tài khoản "${r.Ten_DangNhap}"?`))return;
   await usReq(`/api/admin/users/${id}/${act}`);}
  await loadUsers();
 }catch(e){m.className='msg tx-status err';m.textContent='Lỗi: '+e.message;}
}
