(function(){
  var RTL=document.documentElement.dir==='rtl', EN=document.documentElement.lang==='en';
  var slides=[].slice.call(document.querySelectorAll('.slide')),cur=0;
  var L=EN?{ok:'✔ Well done! ',no:'✘ Try again'}:{ok:'✔ أحسنت! ',no:'✘ حاول مرة أخرى'};
  // ملاءمة اللوحة ١٦٠٠×٩٠٠ للشاشة
  function fit(){var k=Math.min(innerWidth/1600,innerHeight/900);document.getElementById('stage').style.setProperty('--k',k);}
  addEventListener('resize',fit);fit();
  function steps(s){return [].slice.call(s.querySelectorAll('.st'));}
  function go(i,back){
    i=Math.max(0,Math.min(slides.length-1,i));
    slides.forEach(function(s,k){s.classList.toggle('on',k===i);});
    steps(slides[i]).forEach(function(e){e.classList.toggle('in',!!back);});
    cur=i;
    var b=slides[i].querySelector('.bar i');if(b)b.style.width=((i+1)/slides.length*100)+'%';
    [].forEach.call(document.querySelectorAll('.menu a[data-i]'),function(a){a.classList.toggle('cur',+a.dataset.i<=i&&(!a.nextElementSibling||+a.nextElementSibling.dataset.i>i));});
    try{history.replaceState(null,'','#'+(i+1));}catch(e){}
  }
  function next(){var h=steps(slides[cur]).filter(function(e){return !e.classList.contains('in');});
    if(h.length){h[0].classList.add('in');tone('step');return;}
    if(cur<slides.length-1){go(cur+1);tone('slide');}}
  function prev(){var v=steps(slides[cur]).filter(function(e){return e.classList.contains('in');});
    if(v.length){v[v.length-1].classList.remove('in');return;}
    if(cur>0)go(cur-1,true);}
  // أسئلة الاختيار
  [].forEach.call(document.querySelectorAll('.q'),function(q){
    var ok=+q.dataset.ok,fb=q.nextElementSibling,bs=[].slice.call(q.querySelectorAll('.ch'));
    bs.forEach(function(b,i){b.addEventListener('click',function(e){e.stopPropagation();if(q.classList.contains('solved'))return;
      if(i===ok){q.classList.add('solved');b.classList.add('ok');bs.forEach(function(x){if(x!==b)x.classList.add('dim');});
        fb.className='fb ok';fb.textContent=L.ok+(fb.dataset.why||'');tone('ok');confetti();}
      else{b.classList.remove('no');void b.offsetWidth;b.classList.add('no');fb.className='fb no';fb.textContent=L.no;tone('no');}
    });});
  });
  [].forEach.call(document.querySelectorAll('.flip'),function(f){f.addEventListener('click',function(e){e.stopPropagation();if(!f.classList.contains('open')){f.classList.add('open');tone('ok');}});});
  // التحكم
  document.getElementById('next').onclick=function(e){e.stopPropagation();next();};
  document.getElementById('prev').onclick=function(e){e.stopPropagation();prev();};
  var menu=document.getElementById('menu');
  document.getElementById('mbtn').onclick=function(e){e.stopPropagation();menu.classList.toggle('on');};
  [].forEach.call(menu.querySelectorAll('a[data-i]'),function(a){a.onclick=function(e){e.preventDefault();go(+a.dataset.i);menu.classList.remove('on');};});
  document.getElementById('notesT').onchange=function(){document.body.classList.toggle('notes',this.checked);};
  document.getElementById('fsbtn').onclick=function(e){e.stopPropagation();
    if(document.fullscreenElement)document.exitFullscreen();else if(document.documentElement.requestFullscreen)document.documentElement.requestFullscreen();};
  var fwd=RTL?'ArrowLeft':'ArrowRight',bwd=RTL?'ArrowRight':'ArrowLeft';
  document.addEventListener('keydown',function(e){
    if(e.key===fwd||e.key===' '||e.key==='PageDown'||e.key==='Enter'){e.preventDefault();next();}
    else if(e.key===bwd||e.key==='PageUp'||e.key==='Backspace'){e.preventDefault();prev();}
    else if(e.key==='n'||e.key==='N'){var c=document.getElementById('notesT');c.checked=!c.checked;c.onchange();}
    else if(e.key==='Escape'){menu.classList.remove('on');}
  });
  var sx=null,sy=null,st=document.getElementById('stage');
  st.addEventListener('pointerdown',function(e){if(e.pointerType==='touch'){sx=e.clientX;sy=e.clientY;}});
  st.addEventListener('pointerup',function(e){if(sx==null)return;var dx=e.clientX-sx,dy=e.clientY-sy;sx=null;
    if(Math.abs(dx)>60&&Math.abs(dx)>Math.abs(dy)*1.3){((dx<0)===RTL)?next():prev();}});
  // أصوات مركّبة (لا ملفات)
  var AC=null;
  var tone=function(k){try{AC=AC||new(window.AudioContext||window.webkitAudioContext)();if(AC.state==='suspended')AC.resume();
    var seq={ok:[[1047,0],[1568,.09]],no:[[196,0],[165,.12]],step:[[880,0]],slide:[[660,0],[990,.05]]}[k]||[];
    seq.forEach(function(n){var o=AC.createOscillator(),g=AC.createGain(),t=AC.currentTime+n[1];
      o.type=k==='no'?'triangle':'sine';o.frequency.value=n[0];var v=k==='step'?.04:k==='slide'?.05:.14,d=k==='no'?.25:.35;
      g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(v,t+.01);g.gain.exponentialRampToValueAtTime(.0001,t+d);
      o.connect(g);g.connect(AC.destination);o.start(t);o.stop(t+d+.02);});}catch(e){}};
  var confetti=function(){if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    var c=document.getElementById('fx'),x=c.getContext('2d');c.width=innerWidth;c.height=innerHeight;
    var cols=['#1F5FAD','#E8A33B','#1E8A4C','#C2412D','#6B3FA0'],P=[];
    for(var i=0;i<110;i++)P.push({x:innerWidth/2,y:innerHeight*.45,vx:(Math.random()-.5)*16,vy:-Math.random()*15-4,r:Math.random()*7+4,c:cols[i%5],a:Math.random()*6});
    var t=0;(function f(){x.clearRect(0,0,c.width,c.height);P.forEach(function(p){p.vy+=.45;p.x+=p.vx;p.y+=p.vy;p.a+=.2;
      x.save();x.translate(p.x,p.y);x.rotate(p.a);x.fillStyle=p.c;x.fillRect(-p.r/2,-p.r/4,p.r,p.r/2);x.restore();});
      if(++t<90)requestAnimationFrame(f);else x.clearRect(0,0,c.width,c.height);})();};
  // لمسات المعلّم (تُفعَّل من التفضيلات فقط)
  var B=document.body;
  if(!B.dataset.sounds){var _t=tone;tone=function(){};}
  if(!B.dataset.celebrate){confetti=function(){};}
  var tb=document.getElementById('timerBtn');
  if(tb){var total=+tb.dataset.s,left=total,iv=null;
    function fmtT(x){var m=Math.floor(x/60),s=String(x%60).padStart(2,'0');var t=m+':'+s;return EN?t:t.replace(/\d/g,function(d){return '٠١٢٣٤٥٦٧٨٩'[d];});}
    tb.textContent='⏱ '+fmtT(left);
    tb.onclick=function(e){e.stopPropagation();
      if(iv){clearInterval(iv);iv=null;tb.classList.remove('run');return;}
      if(left<=0)left=total;tb.classList.add('run');
      iv=setInterval(function(){left--;tb.textContent='⏱ '+fmtT(left);if(left<=0){clearInterval(iv);iv=null;tb.classList.remove('run');tone('no');}},1000);};}
  var pb=document.getElementById('pickBtn'),pk=document.getElementById('pick');
  if(pb){pb.onclick=function(e){e.stopPropagation();var n=Math.floor(Math.random()*(+pb.dataset.n))+1;
      pk.querySelector('b').textContent=EN?n:String(n).replace(/\d/g,function(d){return '٠١٢٣٤٥٦٧٨٩'[d];});pk.classList.add('on');tone('ok');};
    pk.onclick=function(){pk.classList.remove('on');};}
  window.DECK={go:go,n:slides.length};
  var h=parseInt((location.hash||'').slice(1),10);go(h>0?h-1:0);
})();
