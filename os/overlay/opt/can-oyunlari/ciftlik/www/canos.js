/* CAN OS sürümü için küçük uyarlama katmanı (three.min.js'den hemen sonra yüklenir).
   - Donanımı algılar (yazılım GL / çekirdek / bellek), kaliteyi ona göre seçer; sabit değer yok.
   - Otomatik modda kare süresi kötüyse kaliteyi bir kademe düşürür ve sonraki açılışta oradan başlar.
   - Reklam/uygulama içi satın alma yok: ödüller anında verilir.
   - Masaüstü: E/Enter = eylem, tekerlek = yakınlaştır, Esc = paneli kapat, sol alttan kalite ve çıkış. */
(function(){
 var KEY='canos_kalite',SEC='canos_kalite_sec',dpr=window.devicePixelRatio||1,NM=['Düşük','Orta','Yüksek'];
 function ls(k,v){try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){return null}}
 function gpuAd(){try{var c=document.createElement('canvas'),g=c.getContext('webgl')||c.getContext('experimental-webgl');if(!g)return'';
  var e=g.getExtension('WEBGL_debug_renderer_info'),s=e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):'';var l=g.getExtension('WEBGL_lose_context');if(l)l.loseContext();return String(s)}catch(x){return''}}
 var gpu=gpuAd(),soft=/llvmpipe|swiftshader|softpipe|software|basic render/i.test(gpu),
  cores=navigator.hardwareConcurrency||2,mem=navigator.deviceMemory||4;
 // 0 düşük (yazılım GL / zayıf), 1 orta, 2 yüksek
 var det=soft?0:(cores<=2||mem<=2)?1:2,sec=ls(SEC)||'auto',tier=det,saved=parseInt(ls(KEY),10);
 if(sec==='auto'&&saved>=0&&saved<tier)tier=saved;
 if(/^[0-2]$/.test(sec))tier=+sec;
 var q=/[?&]kalite=([0-2])/.exec(location.search);if(q){tier=+q[1];sec='auto'}
 var C=window.CANOS={gpu:gpu,tier:tier,det:det,R:null,
  get pr(){return[1,Math.min(dpr,1.25),Math.min(dpr,1.5)][this.tier]},
  get shadow(){return this.tier>0},get sh(){return[512,1024,2048][this.tier]},get aa(){return this.tier>1}};
 var O=THREE.WebGLRenderer;
 THREE.WebGLRenderer=function(o){o=Object.assign({},o,{antialias:C.aa,powerPreference:'high-performance'});var r=new O(o),sm=r.shadowMap,en=sm.enabled,ty=sm.type,spr=r.setPixelRatio.bind(r);
  Object.defineProperty(sm,'enabled',{get:function(){return en&&C.shadow},set:function(v){en=v}});
  Object.defineProperty(sm,'type',{get:function(){return C.tier>1?ty:THREE.PCFShadowMap},set:function(v){ty=v}});
  r.setPixelRatio=function(v){spr(Math.min(v,C.pr))};C.R=r;return r};
 THREE.WebGLRenderer.prototype=O.prototype;
 // ödüllü reklam yok: anında ver (ciftlik.html showAd)
 window.showRewardedAd=function(cb){cb(true)};
 function apply(){ // kademe değişince canlı uygula
  try{var L=window.SUN||(typeof SUN!=='undefined'?SUN:null)||(typeof sun!=='undefined'?sun:null);if(L&&L.shadow){L.shadow.mapSize.set(C.sh,C.sh);if(L.shadow.map){L.shadow.map.dispose();L.shadow.map=null}}}catch(e){}
  if(C.R){C.R.setPixelRatio(dpr);C.R.shadowMap.needsUpdate=true}window.dispatchEvent(new Event('resize'));label()}
 // kare süresi izleme (yalnız otomatik mod): 45 fps altı kalırsa bir kademe düş
 var n=0,t0=0,bad=0;function tick(t){if(document.hidden||sec!=='auto'){t0=0;n=0}else{if(!t0){t0=t;n=0}n++;if(t-t0>3000){var ms=(t-t0)/n;t0=t;n=0;bad=ms>24?bad+1:0;
   if(bad>=2&&C.tier>0){C.tier--;bad=0;ls(KEY,String(C.tier));apply()}}}requestAnimationFrame(tick)}
 requestAnimationFrame(tick);
 // sol alt: kalite + çıkış
 var kb,cb;function label(){if(kb)kb.textContent='Kalite: '+(sec==='auto'?'Otomatik · ':'')+NM[C.tier]}
 function ui(){var d=document.createElement('div');d.style.cssText='position:fixed;left:10px;bottom:calc(env(safe-area-inset-bottom,0px) + 10px);display:flex;gap:6px;z-index:5;opacity:.75;font:600 12px system-ui,sans-serif';
  function mk(t){var b=document.createElement('button');b.type='button';b.textContent=t;b.style.cssText='font:inherit;border:0;border-radius:10px;padding:7px 10px;background:rgba(20,28,18,.72);color:#fff;cursor:pointer';return b}
  kb=mk('');cb=mk('✕ Çık');d.appendChild(kb);d.appendChild(cb);document.body.appendChild(d);label();
  kb.onclick=function(){var o=['auto','0','1','2'],i=(o.indexOf(sec)+1)%4;sec=o[i];ls(SEC,sec);if(sec==='auto'){var s=parseInt(ls(KEY),10);C.tier=(s>=0&&s<det)?s:det}else C.tier=+sec;apply()};
  cb.onclick=function(){try{if(typeof Backend!=='undefined'&&Backend.s)Backend.save()}catch(e){}try{if(typeof save==='function')save()}catch(e){}window.close()}}
 if(document.body)ui();else addEventListener('DOMContentLoaded',ui);
 addEventListener('pagehide',function(){try{if(typeof Backend!=='undefined'&&Backend.s)Backend.save()}catch(e){}});
 // masaüstü tuşları
 addEventListener('keydown',function(e){var a=document.getElementById('act');if((e.key==='e'||e.key==='E'||e.key==='Enter')&&a&&!e.repeat&&e.target.tagName!=='BUTTON')a.click();
  if(e.key==='Escape'){var p=document.getElementById('pn');if(p&&p.style.display==='block')p.style.display='none'}});
 addEventListener('wheel',function(e){var b=document.getElementById(e.deltaY<0?'zi':'zo');if(b&&!(e.target.closest&&e.target.closest('#pn')))b.click()},{passive:true});
 document.addEventListener('contextmenu',function(e){e.preventDefault()});

 // açık dünya (index.html): rastgele pazar olayları, mısır satış fiyatı geçici değişir
 function pazar(){var top=document.querySelector('.top');if(!top||!/Açık Dünya/.test(document.title))return;
  var chip=document.createElement('span');chip.className='chip';chip.style.display='none';top.insertBefore(chip,document.getElementById('snd'));
  var EV=[['📈 Mısır talebi arttı',1.5,60],['🚚 Toptancı alıyor',2,40],['📉 Pazar durgun',.7,60],['🌽 Bol hasat yılı: fiyat düştü',.8,90]],end=0,next=Date.now()+150000+Math.random()*120000;
  setInterval(function(){if(document.hidden||typeof msg!=='function')return;var n=Date.now();
   if(window.PX&&n>end){window.PX=1;chip.style.display='none';msg('Pazar normale döndü')}
   else if(window.PX)chip.textContent='Mısır ×'+window.PX+' · '+Math.ceil((end-n)/1000)+' sn';
   if(!window.PX&&n>next){var e=EV[Math.random()*EV.length|0];window.PX=e[1];end=n+e[2]*1000;next=end+180000+Math.random()*180000;chip.style.display='';chip.textContent='Mısır ×'+e[1]+' · '+e[2]+' sn';msg(e[0]+': mısır satışı ×'+e[1]+' ('+e[2]+' sn)');if(e[1]>1&&typeof SFX!=='undefined')SFX.coin()}},1000);}
 if(document.body)pazar();else addEventListener('DOMContentLoaded',pazar);
})();
