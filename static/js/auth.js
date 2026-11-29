/* ===== ĐĂNG NHẬP, ĐĂNG KÝ & PHÂN QUYỀN (nạp ngay SAU core.js, TRƯỚC nav.js) =====
   3 vai trò: 'user' (Khách) · 'member' (Thành viên đã được duyệt) · 'admin'.
   Lớp này chỉ để giao diện gọn: backend (app/auth.py) mới là chốt chặn thật. */
let ROLE='user';
const isAdmin=()=>ROLE==='admin';
const hasAcc=()=>ROLE==='admin'||ROLE==='member';     // có tài khoản hợp lệ
function needAdmin(){if(isAdmin())return false;alert('Chức năng này chỉ dành cho Admin.');return true;}
function needAcc(){if(hasAcc())return false;alert('Hãy đăng nhập bằng tài khoản đã được Admin duyệt để dùng chức năng này.');return true;}

/* Lưu danh sách lựa chọn gốc một lần, để đăng nhập lại vẫn thấy đủ */
const OPT0={};
function gateOptions(){
 const rules={dtab:['dist','img','hist'],liveU:['dist'],u3:['ward']};   // cần dữ liệu phường/xã hoặc tra cứu -> cần tài khoản
 for(const id in rules){const el=$(id);if(!el)continue;
  if(!OPT0[id])OPT0[id]=el.innerHTML;
  const old=el.value;el.innerHTML=OPT0[id];
  if(!hasAcc())[...el.options].forEach(o=>{if(rules[id].includes(o.value))o.remove();});
  if([...el.options].some(o=>o.value===old))el.value=old;}
}

async function refreshAuth(){
 try{const d=await J('/api/auth/me');ROLE=d.role;}catch(e){ROLE='user';}
 applyRole();
}
function applyRole(){
 gateOptions();
 document.body.classList.toggle('is-admin',isAdmin());
 document.body.classList.toggle('has-acc',hasAcc());
 const b=$('roleBadge'),a=$('roleBtn');
 if(b){b.textContent=isAdmin()?'Admin':ROLE==='member'?'Thành viên':'Khách';
  b.style.background=isAdmin()?'#2e7d32':ROLE==='member'?'#1a73e8':'#607d8b';}
 if(a)a.textContent=hasAcc()?'Đăng xuất':'Đăng nhập / Đăng ký';
 if(typeof usBadge==='function')usBadge();
}

/* ---------- modal đăng nhập / đăng ký ---------- */
function showReg(on){
 $('lgCard').style.display=on?'none':'';
 $('regCard').style.display=on?'block':'none';
 $('lgMsg').textContent='';$('regMsg').textContent='';$('regMsg').className='msg';
 (on?$('rgName'):$('lgUser')).focus();
}
function openLogin(){
 if(hasAcc()){enter();return;}                         // đã có phiên -> vào thẳng
 $('lgMsg').textContent='';$('lgPass').value='';
 togglePwd(false);showReg(false);
 $('loginModal').classList.add('on');
 document.documentElement.classList.add('lg-open');
 $('lgUser').focus();
}
function closeLogin(){
 $('loginModal').classList.remove('on');
 document.documentElement.classList.remove('lg-open');
}

function togglePwd(force){
 const p=$('lgPass'),eye=$('lgEye');if(!p||!eye)return;
 const show=(force===undefined||force===null)?p.type==='password':!!force;
 p.type=show?'text':'password';
 eye.classList.toggle('show',show);
 eye.setAttribute('aria-pressed',show?'true':'false');
 eye.setAttribute('aria-label',show?'Ẩn mật khẩu':'Hiện mật khẩu');
}

async function doLogin(ev){
 if(ev)ev.preventDefault();
 const u=$('lgUser').value.trim(),p=$('lgPass').value,m=$('lgMsg');
 if(!u&&!p)return asGuest();                          // bỏ trống = Khách
 const btn=$('lgGo');btn.disabled=true;m.className='msg';m.textContent='Đang kiểm tra...';
 try{
  await J('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:u,password:p})});
  await refreshAuth();closeLogin();enter();
 }catch(e){m.className='msg err';m.textContent=e.message;}   // gồm cả "đang chờ Admin duyệt / bị khóa"
 finally{btn.disabled=false;}
}

async function doRegister(ev){
 ev.preventDefault();
 const m=$('regMsg'),btn=$('regGo'),v=id=>$(id).value.trim();
 if($('rgPass').value!==$('rgPass2').value){m.className='msg err';m.textContent='Hai mật khẩu không khớp.';return;}
 btn.disabled=true;m.className='msg';m.textContent='Đang gửi...';
 try{
  const d=await J('/api/auth/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
   username:v('rgUser'),password:$('rgPass').value,full_name:v('rgName'),email:v('rgMail'),org:v('rgOrg'),reason:v('rgWhy')})});
  m.className='msg ok';m.textContent=d.detail;
  ['rgUser','rgPass','rgPass2','rgName','rgMail','rgOrg','rgWhy'].forEach(i=>$(i).value='');
 }catch(e){m.className='msg err';m.textContent=typeof e.message==='string'?e.message:'Dữ liệu không hợp lệ.';}
 finally{btn.disabled=false;}
}

async function asGuest(){
 try{await fetch('/api/auth/logout',{method:'POST'});}catch(e){}
 await refreshAuth();closeLogin();enter();
}
async function roleAction(){
 if(hasAcc()){try{await fetch('/api/auth/logout',{method:'POST'});}catch(e){}await refreshAuth();leave();}
 else{leave();openLogin();}
}
/* Tab/Shift+Tab quẩn trong modal; Esc đóng */
document.addEventListener('keydown',e=>{
 const md=$('loginModal');if(!md||!md.classList.contains('on'))return;
 if(e.key==='Escape'){closeLogin();return;}
 if(e.key!=='Tab')return;
 const f=[...md.querySelectorAll('button,input,[href],select,textarea')].filter(el=>!el.disabled&&el.offsetParent!==null);
 if(!f.length)return;
 const first=f[0],last=f[f.length-1];
 if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}
 else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}
});
window.addEventListener('load',async()=>{
 await refreshAuth();
 if(SS.get('inApp')==='1')enter(SS.get('view')||'map');   // F5: quay lại đúng mục đang xem
});
