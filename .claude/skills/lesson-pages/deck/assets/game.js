(function(){
  var G=window.GAME,S=G.style||{},EN=G.lang==='en';
  var T=EN?{turn:'Turn: ',show:'Show answer',right:'✔ Correct',wrong:'✘ Wrong',next:'Next',ans:'Answer: ',win:'Winner',tie:'Draw!',again:'Play again',spin:'Spin',pts:'pts',over:'Game over',reached:'You reached ',
           letters:['A','B','C','D']}:{turn:'الدور: ',show:'أظهر الإجابة',right:'✔ صحيح',wrong:'✘ خطأ',next:'التالي',ans:'الإجابة: ',win:'الفائز',tie:'تعادل!',again:'العب من جديد',spin:'أدِر العجلة',pts:'نقطة',over:'انتهت اللعبة',reached:'وصلت إلى ',
           letters:['أ','ب','جـ','د']};
  function ar(n){return EN?String(n):String(n).replace(/\d/g,function(d){return '٠١٢٣٤٥٦٧٨٩'[d];});}
  function $(id){return document.getElementById(id);}
  function fit(){var k=Math.min(innerWidth/1600,innerHeight/900);$('stage').style.setProperty('--k',k);document.querySelector('.qbox').style.setProperty('--k',Math.min(1,k*1.05));}
  addEventListener('resize',fit);
  var Q=G.questions,used={},cur=null,turn=0,lad=0,done=false;
  var teams=(S.team_names||[]).slice(0,S.teams||2);
  for(var i=teams.length;i<(S.teams||2);i++)teams.push((EN?'Team ':'الفريق ')+ar(i+1));
  var cols=S.team_colors||['#2F5F9E','#B8562A','#2E7D4F','#6B3FA0'];
  if((S.theme||'plain')==='plain'&&!S.team_colors)cols=['#4A5568','#8A6D3B','#3F6B5A','#6A4E7A'];
  teams=teams.map(function(n,i){return{n:n,c:cols[i%cols.length],s:0};});
  var LV=[100,200,300,500,1000,2000,4000,8000,16000,32000,64000,125000,250000,500000,1000000];function lv(i){return LV[Math.min(i,LV.length-1)];}
  function pts(i){var p=Q[i].points||1;return (S.double_hard&&Q[i].hard)?p*2:p;}
  // أصوات واحتفال (اختياريان)
  var AC=null;function tone(k){if(!S.sounds)return;try{AC=AC||new(window.AudioContext||window.webkitAudioContext)();
    ({ok:[[1047,0],[1568,.09]],no:[[196,0],[165,.12]],tick:[[880,0]],win:[[784,0],[988,.12],[1175,.24],[1568,.36]]}[k]||[]).forEach(function(n){var o=AC.createOscillator(),g=AC.createGain(),t=AC.currentTime+n[1];
      o.type=k==='no'?'triangle':'sine';o.frequency.value=n[0];g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(k==='tick'?.04:.14,t+.01);g.gain.exponentialRampToValueAtTime(.0001,t+.35);
      o.connect(g);g.connect(AC.destination);o.start(t);o.stop(t+.4);});}catch(e){}}
  function confetti(){if(!S.celebrate||matchMedia('(prefers-reduced-motion: reduce)').matches)return;var c=$('fx'),x=c.getContext('2d');c.width=innerWidth;c.height=innerHeight;
    var P=[];for(var i=0;i<140;i++)P.push({x:innerWidth/2,y:innerHeight*.4,vx:(Math.random()-.5)*18,vy:-Math.random()*16-4,r:Math.random()*8+4,c:cols[i%4],a:Math.random()*6});
    var t=0;(function f(){x.clearRect(0,0,c.width,c.height);P.forEach(function(p){p.vy+=.45;p.x+=p.vx;p.y+=p.vy;p.a+=.2;x.save();x.translate(p.x,p.y);x.rotate(p.a);x.fillStyle=p.c;x.fillRect(-p.r/2,-p.r/4,p.r,p.r/2);x.restore();});
      if(++t<100)requestAnimationFrame(f);else x.clearRect(0,0,c.width,c.height);})();}
  // الفرق
  function scores(){var h='';if(S.mode==='ladder'){$('teams').innerHTML='';return;}
    teams.forEach(function(t,i){h+='<div class="team'+(i===turn?' turn':'')+'" style="--tc:'+t.c+'"><span class="n" style="color:'+t.c+'">'+t.n+'</span><span class="s">'+ar(t.s)+'</span><span class="ctl"><button data-t="'+i+'" data-d="-1">−</button><button data-t="'+i+'" data-d="1">+</button></span></div>';});
    $('teams').innerHTML=h;[].forEach.call(document.querySelectorAll('.team button'),function(b){b.onclick=function(){teams[+b.dataset.t].s=Math.max(0,teams[+b.dataset.t].s+(+b.dataset.d));scores();};});}
  // لوحة الأسئلة
  function board(){var n=Q.length,c=n<=6?3:n<=8?4:n<=12?4:5,h='';
    for(var i=0;i<n;i++)h+='<button class="tile'+(used[i]?' used':'')+'" data-i="'+i+'"'+(used[i]?' disabled':'')+'>'+ar(i+1)+(S.double_hard&&Q[i].hard?'<small>×'+ar(2)+'</small>':'')+'</button>';
    var b=$('board');b.style.gridTemplateColumns='repeat('+c+',1fr)';b.innerHTML=h;
    [].forEach.call(b.querySelectorAll('.tile'),function(t){t.onclick=function(){open(+t.dataset.i);};});}
  // العجلة
  var rot=0;function wheel(){var left=Q.map(function(q,i){return i;}).filter(function(i){return !used[i];}),w=$('wheel');
    if(!left.length)return;var seg=360/left.length,g=[],h='';
    left.forEach(function(q,k){g.push(cols[k%cols.length]+' '+(k*seg)+'deg '+((k+1)*seg)+'deg');
      var a=(k+.5)*seg-90;h+='<span style="transform:rotate('+a+'deg) translate(210px) rotate('+(-a)+'deg) translate(-50%,-50%)">'+ar(q+1)+'</span>';});
    w.style.background='conic-gradient('+g.join(',')+')';w.innerHTML=h;w.dataset.left=JSON.stringify(left);}
  function spin(){var left=JSON.parse($('wheel').dataset.left||'[]');if(!left.length)return;var k=Math.floor(Math.random()*left.length),seg=360/left.length;
    rot+=360*5+(360-(k+.5)*seg)-(rot%360);$('wheel').style.transform='rotate('+rot+'deg)';tone('tick');
    setTimeout(function(){open(left[k]);},matchMedia('(prefers-reduced-motion: reduce)').matches?50:4100);}
  // السلّم
  function ladder(){var h='';Q.forEach(function(q,i){h+='<div class="'+(i<lad?'done':i===lad?'now':'')+'">'+ar(i+1)+' · '+ar(lv(i))+'</div>';});$('ladder').innerHTML=h;}
  // نافذة السؤال
  var iv=null;
  function open(i){cur=i;var q=Q[i],m=$('modal');$('qno').innerHTML=(S.mode==='ladder'?'':'<span>'+T.turn+teams[turn].n+'</span>')+'<span>'+(S.mode==='ladder'?ar(lv(i)):ar(pts(i))+' '+T.pts)+'</span>';
    $('qtext').innerHTML=q.q;$('ans').innerHTML=T.ans+(q.choices?q.choices[q.answer]:q.answer);$('ans').classList.remove('on');
    var chs=$('chs');chs.innerHTML='';
    if(q.choices){q.choices.forEach(function(c,k){var b=document.createElement('button');b.className='ch';b.innerHTML='<span class="l">'+T.letters[k]+'</span><span>'+c+'</span>';
        b.onclick=function(){if(chs.dataset.done)return;judge(k===q.answer,b);};chs.appendChild(b);});}
    chs.dataset.done='';$('show').hidden=!!q.choices;$('yes').hidden=true;$('no').hidden=true;$('next').hidden=true;
    m.classList.add('on');clock(q);}
  function clock(q){clearInterval(iv);var c=$('clock');if(!S.timer){c.textContent='';return;}var left=+S.timer;c.textContent=ar(left);
    iv=setInterval(function(){left--;c.textContent=ar(Math.max(0,left));if(left<=5&&left>0)tone('tick');if(left<=0){clearInterval(iv);judge(false,null,true);}},1000);}
  function judge(ok,btn,timeout){clearInterval(iv);var q=Q[cur],chs=$('chs');chs.dataset.done='1';
    if(btn)btn.classList.add(ok?'ok':'no');
    if(q.choices&&!ok){var bs=chs.querySelectorAll('.ch');if(bs[q.answer])bs[q.answer].classList.add('ok');}
    $('ans').classList.add('on');$('show').hidden=true;$('yes').hidden=true;$('no').hidden=true;$('next').hidden=false;
    if(ok){tone('ok');confetti();if(S.mode!=='ladder')teams[turn].s+=pts(cur);}else tone('no');
    $('next').dataset.ok=ok?'1':'';}
  $('show').onclick=function(){$('ans').classList.add('on');$('show').hidden=true;$('yes').hidden=false;$('no').hidden=false;};
  $('yes').onclick=function(){judge(true);};$('no').onclick=function(){judge(false);};
  $('next').onclick=function(){var ok=!!this.dataset.ok;$('modal').classList.remove('on');used[cur]=true;
    if(S.mode==='ladder'){if(!ok){end(T.over,T.reached+ar(lad>0?lv(lad-1):0));return;}lad++;ladder();if(lad>=Q.length){end(T.win,'🏆 '+ar(lv(Q.length-1)));}return;}
    turn=(turn+1)%teams.length;scores();if(S.mode==='wheel')wheel();else board();
    if(Object.keys(used).length>=Q.length){var best=Math.max.apply(null,teams.map(function(t){return t.s;})),w=teams.filter(function(t){return t.s===best;});
      end(w.length>1?T.tie:T.win,w.map(function(t){return t.n;}).join(' · ')+' — '+ar(best));}};
  function end(h,p){$('wtitle').textContent=h;$('wtext').textContent=p;$('win').classList.add('on');tone('win');confetti();}
  $('again').onclick=function(){location.reload();};
  if(S.mode==='wheel'){$('wheelwrap').hidden=false;$('spin').textContent=T.spin;$('spin').onclick=spin;wheel();}
  else if(S.mode==='ladder'){$('ladwrap').hidden=false;ladder();$('ladgo').onclick=function(){open(lad);};}
  else{$('board').hidden=false;board();}
  scores();fit();
})();
