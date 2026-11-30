/* ===== CHUỖI THỜI GIAN, ĐỐI CHIẾU DỮ LIỆU ĐỘC LẬP, ƯỚC LƯỢNG NGOẠI SUY =====
   Vẽ biểu đồ Chart.js khổ lớn trong thẻ có tiêu đề; typography do main.js đặt mặc định chung. */
let mode='year',chart;
const SE_T={year:['Biểu đồ theo mùa khô (nhiều năm)','Bảng số liệu theo mùa khô'],
 month:['Biểu đồ theo tháng','Bảng số liệu theo tháng'],
 combo:['Kết hợp: cột NDVI + đường LST · TVDI','Bảng số liệu theo mùa khô']};

async function loadAll(){try{yearRows=await (await fetch('/api/timeseries')).json();monthRows=await (await fetch('/api/monthly')).json();}catch(e){}
 if(tab==='year')render();drawSeries();valid();
 if(toolTab==='ana'&&isAdmin())drawAna();}

function setMode(m){mode=m;for(const [id,k] of [['mY','year'],['mM','month'],['mC','combo']])$(id).classList.toggle('on',m===k);drawSeries();}

/* ước lượng ngoại suy tuyến tính trên chính chuỗi đã quét (không phải số liệu quan trắc) */
function forecast(){const x=yearRows.map(r=>r.Nam),L=x[x.length-1],o={};for(const k in K)o[k]=ols(x,yearRows.map(r=>+r[K[k]]));
 return [1,2,3].map(h=>{const yv=L+h,r={y:yv};for(const k in K){const v=o[k].a+o[k].b*yv;r[k]=k==='LST'?v:Math.max(0,Math.min(1,v));r[k+'sd']=1.96*o[k].sd;}return r;});}

/* Thông báo "chưa có dữ liệu" theo vai trò: Khách không có quyền quét nên không chỉ họ tới đó */
function openScan(){go('map');toggleConsole(true);const f=$('f-scan');if(f){f.open=true;try{f.scrollIntoView({block:'nearest'});}catch(e){}}}
function emptyMsg(isY){
 if(!isAdmin())return isY
  ?'Dữ liệu chuỗi thời gian chưa được quản trị viên cập nhật. Bạn vẫn xem được bản đồ từng năm ở mục Bản đồ.'
  :'Dữ liệu theo tháng chưa được quản trị viên cập nhật.';
 return isY
  ?'Chưa có dữ liệu. <a href="#" onclick="openScan();return false">Mở mục Quét chuỗi thời gian →</a>'
  :'Chưa có dữ liệu theo tháng. <a href="#" onclick="openScan();return false">Quét lại ở chế độ “Chuỗi năm + chuỗi tháng” →</a> (nếu báo thiếu bảng, chạy sql/webgis_schema.sql).';
}

function drawSeries(){
 const isY=mode!=='month',R=isY?yearRows:monthRows;chart&&chart.destroy();chart=null;
 const T=SE_T[mode]||SE_T.year;$('seChartT').textContent=T[0];$('seTabT').textContent=T[1];
 if(!R.length){$('smsg2').textContent='';$('stw').innerHTML=`<div class="empty">${emptyMsg(isY)}</div>`;return;}
 $('smsg2').textContent='';const g=k=>R.map(r=>r[k]==null?null:+r[k]);let labels=R.map(r=>isY?String(r.Nam):r.Thang_Nam);
 const ds=[['LST (°C)','LST_TrungBinh','#d32f2f','y'],['NDVI','NDVI_TrungBinh','#2e7d32','y1'],['TVDI','TVDI_TrungBinh','#f9a825','y1']].map(([l,k,c,ax])=>({label:l,data:g(k),borderColor:c,backgroundColor:c,yAxisID:ax,tension:.2}));
 if(mode==='combo'){ds[1].type='bar';ds[1].backgroundColor='#81c784aa';}   /* biểu đồ kết hợp: cột NDVI + đường LST, TVDI */
 if(mode==='year'&&R.length>=4){const f=forecast(),n=R.length;labels=[...labels,...f.map(r=>String(r.y))];ds.forEach(d=>d.data.push(null,null,null));
  [['LST','#d32f2f','y'],['NDVI','#2e7d32','y1'],['TVDI','#f9a825','y1']].forEach(([k,c,ax],i)=>ds.push({label:k+' (ngoại suy)',borderColor:c,backgroundColor:c,borderDash:[6,4],pointStyle:'triangle',pointRadius:4,
   data:[...Array(n-1).fill(null),ds[i].data[n-1],...f.map(r=>r[k])]}));}
 const ax=(t)=>({title:{display:true,text:t,font:{size:14.5,weight:'700'},color:'#0b2a4a'},ticks:{font:{size:14},color:'#33475c'},grid:{color:'#e6ecf3'}});
 chart=new Chart($('chart'),{type:'line',data:{labels,datasets:ds},options:{responsive:true,maintainAspectRatio:false,
  interaction:{mode:'index',intersect:false},
  plugins:{legend:{position:'top',align:'start',labels:{usePointStyle:true,boxWidth:9,padding:18,font:{size:14.5,weight:'600'},color:'#22303d'}},
   tooltip:{backgroundColor:'#0b2a4a',padding:12,cornerRadius:10,usePointStyle:true,titleFont:{size:15,weight:'700'},bodyFont:{size:14}}},
  scales:{x:{grid:{display:false},ticks:{font:{size:14},color:'#33475c',maxRotation:0,autoSkip:true}},
   y:{position:'left',...ax('LST (°C)')},
   y1:{position:'right',min:0,max:1,grid:{drawOnChartArea:false},...ax('NDVI · TVDI')}}}});
 sortKey=null;$('stw').innerHTML=tbl(isY?YC:MC,R);}


/* ===== ĐỐI CHIẾU VỚI DỮ LIỆU ĐỘC LẬP TRÊN GEE (MODIS, ERA5-Land, CHIRPS) — chỉ Admin =====
   Backend: /api/validate (theo pixel/ô lưới, một năm) và /api/validate/city (trung bình toàn thành phố, từng năm). */
let vCh=[];
const vf=(v,d=3)=>v==null||Number.isNaN(v)?'–':Number(v).toFixed(d);
function vCanvases(id,n,minw=340){
 $(id).innerHTML=Array.from({length:n},(_,i)=>`<div style="flex:1 1 ${minw}px;max-width:480px"><canvas id="${id}${i}"></canvas></div>`).join('');
 return [...Array(n).keys()].map(i=>$(id+i));}

/* nhận xét tự sinh: chỉ dùng đại lượng tính từ số liệu, không có mốc "đạt/không đạt" cố định */
function vRemark(c,m){
 const d=c.idx==='LST'?2:3;
 if(c.mode==='agree')return `RMSE = ${vf(m.rmse/m.sd_ref,2)} × độ lệch chuẩn của tham chiếu; bias = ${vf(m.bias,d)} (${vf(100*Math.abs(m.bias)/m.sd_ref,0)}% SD); độ dốc ${vf(m.slope,2)} (${m.slope>1?'web biến thiên mạnh hơn':'web biến thiên yếu hơn'} tham chiếu)`;
 const same=c.expect<0?m.r<0:m.r>0,sig=m.ci&&(m.ci[0]>0||m.ci[1]<0);
 return `r ${m.r<0?'âm':'dương'}: ${same?'cùng chiều':'NGƯỢC chiều'} kỳ vọng vật lý (TVDI cao ↔ đất khô/ít mưa); ${sig?'có':'không'} ý nghĩa thống kê (khoảng tin cậy 95% ${sig?'không chứa':'chứa'} 0)`;
}

/* run=false: chỉ vẽ phần ước lượng + gợi ý (gọi tự động khi mở tab); run=true: chạy đối chiếu thật (Admin) */
async function valid(run){
 if(run&&needAdmin())return;
 drawForecast();
 const w=$('vtab'),m=$('vmsg'),b=$('vbtn');
 if(!w||!m||!b)return;
 if(!run){if(!w.innerHTML.trim())w.innerHTML='<div class="empty">Chọn năm rồi bấm "Đối chiếu" để so sánh với MODIS, ERA5-Land, CHIRPS trên GEE.</div>';return;}
 b.disabled=true;m.className='msg';m.textContent='Đang lấy dữ liệu tham chiếu từ GEE (lần đầu có thể mất vài phút)...';
 try{
  const D=await J(`/api/validate?year=${$('vy').value}&cloud=${$('c').value}`);
  vCh.forEach(c=>c.destroy());vCh=[];
  const ok=D.cases.filter(c=>c.m);
  w.innerHTML='<table class="v"><thead><tr><th>Chỉ số</th><th>Dữ liệu tham chiếu độc lập</th><th>Lưới</th><th>n</th><th>r [KTC 95%]</th><th>R²</th><th>RMSE</th><th>MAE</th><th>Bias</th><th>Nhận xét (tính từ số liệu)</th></tr></thead><tbody>'+
   D.cases.map(c=>{const x=c.m,d=c.idx==='LST'?2:3;
    if(!x)return `<tr><td><b>${c.idx}</b></td><td>${c.ref}</td><td>${c.res}</td><td colspan="7" class="err">${esc(c.error||'Không có dữ liệu')}</td></tr>`;
    const ag=c.mode==='agree';
    return `<tr><td><b>${c.idx}</b></td><td><b>${c.title}</b><br>${c.ref}</td><td>${c.res}</td><td>${x.n}</td>`+
     `<td>${vf(x.r)} [${x.ci?vf(x.ci[0],2)+' ; '+vf(x.ci[1],2):'–'}]</td><td>${vf(x.r2)}</td>`+
     `<td>${ag?vf(x.rmse,d)+' '+c.unit:'–'}</td><td>${ag?vf(x.mae,d)+' '+c.unit:'–'}</td><td>${ag?vf(x.bias,d)+' '+c.unit:'–'}</td><td>${vRemark(c,x)}</td></tr>`;}).join('')+'</tbody></table>';
  const cs=vCanvases('vsc',ok.length);
  ok.forEach((c,i)=>{const P=c.scatter.map(p=>({x:p[1],y:p[0]})),xs=P.map(p=>p.x),x0=Math.min(...xs),x1=Math.max(...xs),q=c.m;
   const ds=[{label:'Pixel / ô lưới',data:P,pointRadius:2,backgroundColor:'#1a73e8aa'}];
   if(c.mode==='agree')ds.push({type:'line',label:'Đường 1 : 1',data:[{x:x0,y:x0},{x:x1,y:x1}],borderColor:'#000',borderDash:[5,4],pointRadius:0});
   ds.push({type:'line',label:'Hồi quy',data:[{x:x0,y:q.intercept+q.slope*x0},{x:x1,y:q.intercept+q.slope*x1}],borderColor:'#d32f2f',pointRadius:0});
   vCh.push(new Chart(cs[i],{type:'scatter',data:{datasets:ds},options:{plugins:{title:{display:true,text:`${c.title} · ${D.year}`}},
    scales:{x:{title:{display:true,text:c.ref_label}},y:{title:{display:true,text:'Landsat (web) · '+c.idx}}}}}));});
  m.className='msg ok';m.textContent=`Năm ${D.year}: ${D.n_images} ảnh Landsat 8/9; ${ok.length}/${D.cases.length} bộ tham chiếu có kết quả.`;
 }catch(e){m.className='msg err';m.textContent='Lỗi: '+e.message;}finally{b.disabled=false;}
}

/* đối chiếu chuỗi năm: trung bình toàn thành phố của web vs MODIS trên cùng tập pixel hợp lệ (chỉ LST, NDVI;
   TVDI không đưa vào vì mỗi năm có biên khô/ướt riêng nên không cùng thang giữa các năm) */
async function validSeries(){
 if(needAdmin())return;
 const m=$('vmsg'),b=$('vbtn2'),ys=yearRows.length?yearRows.map(r=>r.Nam):Array.from({length:Y-2015},(_,i)=>2016+i),R=[];
 b.disabled=true;m.className='msg';
 try{
  for(const y of ys){m.textContent=`Đang đối chiếu năm ${y} (${R.length+1}/${ys.length})...`;
   try{R.push(await J(`/api/validate/city?year=${y}&cloud=${$('c').value}`));}catch(e){R.push({year:y,error:e.message});}}
  const G=R.filter(r=>!r.error&&r.LST&&r.LST.web!=null&&r.LST.ref!=null&&r.NDVI&&r.NDVI.web!=null&&r.NDVI.ref!=null),bad=R.length-G.length;
  vCh.forEach(c=>c.destroy());vCh=[];
  if(G.length<4){$('vtab').innerHTML='<div class="empty">Cần tối thiểu 4 năm có đủ dữ liệu để đối chiếu chuỗi.</div>';m.className='msg err';m.textContent=R.filter(r=>r.error).map(r=>r.year+': '+r.error).join(' | ');return;}
  const rows=['LST','NDVI'].map(k=>{const web=G.map(r=>r[k].web),ref=G.map(r=>r[k].ref),n=G.length,d=web.map((v,i)=>v-ref[i]);
   let same=0;for(let i=1;i<n;i++)if(Math.sign(web[i]-web[i-1])===Math.sign(ref[i]-ref[i-1]))same++;
   return {k,n,r:pearson(ref,web),rmse:Math.sqrt(d.reduce((s,v)=>s+v*v,0)/n),bias:d.reduce((s,v)=>s+v,0)/n,dir:`${same}/${n-1} năm`,web,ref};});
  $('vtab').innerHTML='<table class="v"><thead><tr><th>Chỉ số</th><th>Tham chiếu</th><th>Số năm</th><th>r (TB năm)</th><th>RMSE</th><th>Bias</th><th>Năm biến động cùng chiều</th></tr></thead><tbody>'+
   rows.map(x=>`<tr><td><b>${x.k}</b></td><td>${x.k==='LST'?'MODIS MOD11A1 (cùng ngày)':'MODIS MOD13Q1'}</td><td>${x.n}</td><td>${vf(x.r)}</td><td>${vf(x.rmse,x.k==='LST'?2:3)}</td><td>${vf(x.bias,x.k==='LST'?2:3)}</td><td>${x.dir}</td></tr>`).join('')+'</tbody></table>';
  const cs=vCanvases('vsc',2,420);
  rows.forEach((x,i)=>vCh.push(new Chart(cs[i],{type:'line',data:{labels:G.map(r=>String(r.year)),datasets:[
   {label:'Landsat (web)',data:x.web,borderColor:'#d32f2f',backgroundColor:'#d32f2f'},
   {label:x.k==='LST'?'MODIS MOD11A1':'MODIS MOD13Q1',data:x.ref,borderColor:'#1565c0',backgroundColor:'#1565c0'}]},
   options:{plugins:{title:{display:true,text:`${x.k} trung bình toàn thành phố theo năm (cùng pixel hợp lệ)`}}}})));
  m.className='msg ok';m.textContent=`Đã đối chiếu ${G.length} năm`+(bad?` (bỏ ${bad} năm lỗi/thiếu dữ liệu)`:'')+'.';
 }catch(e){m.className='msg err';m.textContent='Lỗi: '+e.message;}finally{b.disabled=false;}
}

/* bảng ước lượng ngoại suy 3 năm: hồi quy tuyến tính trên chính chuỗi đã quét */
function drawForecast(){
 const el=$('ftab');if(!el)return;
 if(yearRows.length<4){el.innerHTML='<div class="empty">Cần tối thiểu 4 năm dữ liệu (quét ở mục Bản đồ).</div>';return;}
 const f=(v,n)=>Number(v).toFixed(n);
 el.innerHTML='<table><thead><tr><th>Năm</th><th>LST (°C)</th><th>NDVI</th><th>TVDI</th></tr></thead><tbody>'+
  forecast().map(q=>`<tr><td>${q.y}</td><td>${f(q.LST,2)} ± ${f(q.LSTsd,2)}</td><td>${f(q.NDVI,3)} ± ${f(q.NDVIsd,3)}</td><td>${f(q.TVDI,3)} ± ${f(q.TVDIsd,3)}</td></tr>`).join('')+'</tbody></table>';
}

/* ===== ĐỐI CHIẾU TOÀN BỘ: bước 1 (chuỗi năm) + bước 2 (theo pixel, mọi năm) — chỉ Admin ===== */
let vAllRows=[];
const VPC=[T('nam','Năm'),T('idx','Chỉ số'),T('ref','Tham chiếu'),N('n','n',0),T('rci','r [KTC 95%]'),N('r2','R²'),
 N('rmse','RMSE',3),N('mae','MAE',3),N('bias','Bias',3),T('nx','Nhận xét')];
const VPX=[{k:'nam',l:'Nam'},{k:'idx',l:'Chi_so'},{k:'ref',l:'Tham_chieu'},{k:'n',l:'n'},{k:'r',l:'r'},{k:'rlo',l:'r_KTC_thap'},
 {k:'rhi',l:'r_KTC_cao'},{k:'r2',l:'R2'},{k:'rmse',l:'RMSE'},{k:'mae',l:'MAE'},{k:'bias',l:'Bias'},{k:'slope',l:'Do_doc'},{k:'nx',l:'Nhan_xet'}];
const vTbl=(c,r)=>{sortKey=null;return tbl(c,r).replace('<table>','<table class="v">');};
function vExport(){csv('doi_chieu_pixel_moi_nam.csv',VPX,vAllRows);}

async function validAll(){
 if(needAdmin())return;
 const m=$('vmsg'),btns=['vbtn','vbtn2','vbtn3'].map($),cloud=$('c').value,
  ys=yearRows.length?yearRows.map(r=>r.Nam):Array.from({length:Y-2015},(_,i)=>2016+i),S=[],cases=[];
 btns.forEach(b=>b.disabled=true);m.className='msg';
 vCh.forEach(c=>c.destroy());vCh=[];vAllRows=[];$('vsc').innerHTML='';$('vtab').innerHTML='';$('vtab2').innerHTML='';
 try{
  /* ---- BƯỚC 1: chuỗi năm, Landsat so với MODIS ---- */
  for(let i=0;i<ys.length;i++){
   m.textContent=`Bước 1/2 · chuỗi năm: năm ${ys[i]} (${i+1}/${ys.length})...`;
   try{S.push(await J(`/api/validate/city?year=${ys[i]}&cloud=${cloud}`));}catch(e){S.push({year:ys[i],error:e.message});}}
  const G=S.filter(r=>!r.error&&r.LST&&r.LST.web!=null&&r.LST.ref!=null&&r.NDVI&&r.NDVI.web!=null&&r.NDVI.ref!=null),bad=S.length-G.length;
  if(G.length>=4){
   const rows=['LST','NDVI'].map(k=>{const web=G.map(r=>r[k].web),ref=G.map(r=>r[k].ref),n=G.length,d=web.map((v,i)=>v-ref[i]);
    let same=0;for(let i=1;i<n;i++)if(Math.sign(web[i]-web[i-1])===Math.sign(ref[i]-ref[i-1]))same++;
    return {k,n,r:pearson(ref,web),rmse:Math.sqrt(d.reduce((s,v)=>s+v*v,0)/n),bias:d.reduce((s,v)=>s+v,0)/n,dir:`${same}/${n-1} năm`,web,ref};});
   $('vtab').innerHTML='<h4 class="tx-t">Bước 1 · Đối chiếu chuỗi năm (trung bình toàn thành phố)</h4>'+
    '<table class="v"><thead><tr><th>Chỉ số</th><th>Tham chiếu</th><th>Số năm</th><th>r (TB năm)</th><th>RMSE</th><th>Bias</th><th>Năm biến động cùng chiều</th></tr></thead><tbody>'+
    rows.map(x=>`<tr><td><b>${x.k}</b></td><td>${x.k==='LST'?'MODIS MOD11A1 (cùng ngày)':'MODIS MOD13Q1'}</td><td>${x.n}</td><td>${vf(x.r)}</td><td>${vf(x.rmse,x.k==='LST'?2:3)}</td><td>${vf(x.bias,x.k==='LST'?2:3)}</td><td>${x.dir}</td></tr>`).join('')+'</tbody></table>';
   const cs=vCanvases('vsc',2,420);
   rows.forEach((x,i)=>vCh.push(new Chart(cs[i],{type:'line',data:{labels:G.map(r=>String(r.year)),datasets:[
    {label:'Landsat (web)',data:x.web,borderColor:'#d32f2f',backgroundColor:'#d32f2f'},
    {label:x.k==='LST'?'MODIS MOD11A1':'MODIS MOD13Q1',data:x.ref,borderColor:'#1565c0',backgroundColor:'#1565c0'}]},
    options:{plugins:{title:{display:true,text:`${x.k} trung bình toàn thành phố theo năm (cùng pixel hợp lệ)`}}}})));
  }else{
   $('vtab').innerHTML='<div class="empty">Bước 1: cần tối thiểu 4 năm có đủ dữ liệu để đối chiếu chuỗi.'+(bad?' Lỗi: '+esc(S.filter(r=>r.error).map(r=>r.year+': '+r.error).join(' | ')):'')+'</div>';
  }

  /* ---- BƯỚC 2: theo pixel, từng năm, 5 bộ tham chiếu ---- */
  for(let i=0;i<ys.length;i++){
   m.textContent=`Bước 2/2 · theo pixel: năm ${ys[i]} (${i+1}/${ys.length}), lần đầu mỗi năm có thể mất vài phút...`;
   try{const D=await J(`/api/validate?year=${ys[i]}&cloud=${cloud}`);D.cases.forEach(c=>cases.push({year:ys[i],c}));}
   catch(e){cases.push({year:ys[i],err:e.message});}}
  vAllRows=cases.filter(x=>x.c).map(({year,c})=>{const x=c.m,d=c.idx==='LST'?2:3;
   if(!x)return {nam:year,idx:c.idx,ref:c.title,nx:c.error||'Không đủ cặp pixel'};
   return {nam:year,idx:c.idx,ref:c.title,n:x.n,r:x.r,rlo:x.ci?x.ci[0]:null,rhi:x.ci?x.ci[1]:null,rci:`${vf(x.r)} [${x.ci?vf(x.ci[0],2)+' ; '+vf(x.ci[1],2):'–'}]`,
    r2:x.r2,rmse:c.mode==='agree'?x.rmse:null,mae:c.mode==='agree'?x.mae:null,bias:c.mode==='agree'?x.bias:null,slope:x.slope,nx:vRemark(c,x)};});
  /* tổng hợp theo từng cặp đối chiếu */
  const byK={};cases.filter(x=>x.c&&x.c.m).forEach(({year,c})=>{(byK[c.kind]=byK[c.kind]||{c,L:[]}).L.push(c.m);});
  const sum=Object.values(byK).map(({c,L})=>{const rs=L.map(q=>q.r),n=L.length,avg=a=>a.reduce((s,v)=>s+v,0)/a.length,d=c.idx==='LST'?2:3;
   let kq;
   if(c.mode==='agree')kq=`Bias TB ${vf(avg(L.map(q=>q.bias)),d)} ${c.unit}; RMSE TB ${vf(avg(L.map(q=>q.rmse)),d)} ${c.unit}; độ dốc TB ${vf(avg(L.map(q=>q.slope)),2)}`;
   else{const ok=L.filter(q=>c.expect<0?q.r<0:q.r>0).length;kq=`${ok}/${n} năm có r cùng chiều kỳ vọng vật lý`;}
   return {ten:c.title,ny:n,rm:avg(rs),rmin:Math.min(...rs),rmax:Math.max(...rs),kq};});
  const fail=cases.filter(x=>x.err||(x.c&&!x.c.m));
  $('vtab2').innerHTML='<h4 class="tx-t">Bước 2 · Tổng hợp theo từng cặp đối chiếu (mọi năm)</h4>'+
   (sum.length?vTbl([T('ten','Cặp đối chiếu'),N('ny','Số năm',0),N('rm','r trung bình'),N('rmin','r nhỏ nhất'),N('rmax','r lớn nhất'),T('kq','Kết quả tính từ số liệu')],sum):'<div class="empty">Không có kết quả nào.</div>')+
   '<h4 class="tx-t">Bước 2 · Chi tiết từng năm</h4>'+
   (vAllRows.length?vTbl(VPC,[...vAllRows].sort((a,b)=>String(a.idx+a.ref).localeCompare(String(b.idx+b.ref))||a.nam-b.nam)):'')+
   '<div class="au-vecrow"><button class="tool" onclick="vExport()">⬇ Tải CSV đối chiếu theo pixel (mọi năm)</button></div>';
  m.className=fail.length?'msg err':'msg ok';
  m.textContent=`Hoàn tất ${ys.length} năm · bước 1: ${G.length} năm đủ dữ liệu · bước 2: ${vAllRows.filter(r=>r.r!=null).length}/${ys.length*5} cặp có kết quả`+
   (fail.length?` · ${fail.length} mục lỗi: `+fail.slice(0,3).map(x=>`${x.year}: ${x.err||'thiếu cặp pixel'}`).join(' | '):'')+'.';
 }catch(e){m.className='msg err';m.textContent='Lỗi: '+e.message;}
 finally{btns.forEach(b=>b.disabled=false);}
}