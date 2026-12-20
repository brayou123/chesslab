
rep("""function firstResult(res){
  S.res=res;S.tot++;
  const good=res.verdict!=="wrong";
  if(good)S.ok++;
  $("sc").textContent=S.ok+"/"+S.tot;
  showCard(res,good?"ok":"bad");""", """function firstResult(res){
  S.res=res;
  const good=res.verdict!=="wrong";
  if(S.retry){
    S.streak=good?S.streak+1:0;
    showCard(res,good?"ok":"bad");
    if(good){
      setCard("ok",S.streak>=2?"Locked in: "+S.streak+" in a row \\u{1F512}\\u{1F525}":"Correct. Do it once more to make sure it sticks.",'<div>Best: <b>'+res.best_san+'</b></div>');
      setStatus("Retry streak: "+S.streak);endPuzzle(false);return;
    }
    setStatus("Wrong again. Watch how it hurts:");endPuzzle(true);return;
  }
  S.tot++;
  if(good)S.ok++;
  $("sc").textContent=S.ok+"/"+S.tot;
  showCard(res,good?"ok":"bad");""")
rep('  $("bPun").style.display=', '  $("bRetry").style.display=S.puz?"":"none";\n  $("bPun").style.display=')
rep("function noteFor(st){", """function retry(){
  if(!S.puz)return;
  stopPlay();S.rev=null;S.res=null;S.retry=true;
  S.fen=S.puz.fen;S.me=S.puz.me;S.legal=S.puz.legal;
  S.sel=null;S.targets=[];S.last=null;S.badge=null;S.hintSq=null;S.hintLvl=0;S.danger=[];S.arrows=[];S.contN=0;
  show("result",false);show("rev",false);show("after",false);show("ctl2",false);show("ctl",true);
  $("opts").classList.add("hidden");$("opts").innerHTML="";
  S.mode="solve";setStatus("Again, from scratch. Find it."+(S.streak?" Streak: "+S.streak:""));render();
}

function noteFor(st){""")
rep("""function openReview(start,list,title,auto,msg,wait){
  stopPlay();
  S.rev={start,list,i:0,title};show("rev",true);goStep(0);
  if(auto){
    setStatus(msg);
    S.auto=setTimeout(()=>{S.auto=null;if(S.rev&&S.rev.i===0)togglePlay();},wait);
  }
}""", """function revealArrows(list,done){
  let k=0;
  const tick=()=>{
    S.rtimer=null;
    if(!S.rev||S.rev.i!==0)return;
    if(k>=list.length){S.rtimer=setTimeout(done,1300);return;}
    const st=list[k++];
    const x={a:{from:st.uci.slice(0,2),to:st.uci.slice(2,4),mine:st.mine,n:st.n},op:0.9};
    S.arrows.push(x);
    $("arrows").insertAdjacentHTML("beforeend",arrowSvg(S.me,x.a,x.op,true));
    $("note").textContent=noteFor(st);
    S.rtimer=setTimeout(tick,900);
  };
  S.rtimer=setTimeout(tick,500);
}

function openReview(start,list,title,auto,msg,wait){
  stopPlay();
  S.rev={start,list,i:0,title};show("rev",true);goStep(0,auto);
  if(auto){
    setStatus(msg);
    revealArrows(list,()=>{S.rtimer=null;if(S.rev&&S.rev.i===0)togglePlay();});
  }
}""")
rep("function goStep(i){", "function goStep(i,reveal){")
rep("""    S.arrows=R.list.map(st=>arr(st,0.9));
    $("note").textContent="Whole line: "+""", """    S.arrows=reveal?[]:R.list.map(st=>arr(st,0.9));
    $("note").textContent=(reveal?"Arrows coming one by one... ":"")+"Whole line: "+""")
rep("""  if(S.auto){clearTimeout(S.auto);S.auto=null;}
  if(S.timer){clearInterval(S.timer);S.timer=null;}
  $("rPlay")""", """  if(S.auto){clearTimeout(S.auto);S.auto=null;}
  if(S.rtimer){clearTimeout(S.rtimer);S.rtimer=null;}
  if(S.timer){clearInterval(S.timer);S.timer=null;}
  $("rPlay")""")
rep("  if(S.auto){clearTimeout(S.auto);S.auto=null;}\n  if(S.rev.i>=S.rev.list.length)goStep(0);",
    "  if(S.auto){clearTimeout(S.auto);S.auto=null;}\n  if(S.rtimer){clearTimeout(S.rtimer);S.rtimer=null;}\n  if(S.rev.i>=S.rev.list.length)goStep(0);")
rep("async function next(){\n  stopPlay();", "async function next(){\n  stopPlay();S.retry=false;S.streak=0;")
rep('if(p.stats)$("st").innerHTML=', 'if(p.stats&&S.mode!=="prise")$("st").innerHTML=')
rep("""$("bHint").onclick=hint;""", """function goHome(){
  stopPlay();if(typeof vstop==="function")vstop();
  S.mode="idle";S.retry=false;S.hideLbl=false;S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];
  show("home",true);show("stage",false);show("hdr",false);
}
function openMode(m){
  show("home",false);show("stage",true);show("hdr",true);
  S.hideLbl=false;S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];S.arrows=[];
  if(m==="rescue"){show("train",true);show("viz",false);show("ptop",true);next();}
  else if(m==="prise")startPrise();
  else startCoords();
}
$("bHome").onclick=goHome;
$("mRescue").onclick=()=>openMode("rescue");
$("mPrise").onclick=()=>openMode("prise");
$("mCoords").onclick=()=>openMode("coords");
$("bRetry").onclick=retry;
$("bHint").onclick=hint;""")
rep("$(\"rPlay\").onclick=togglePlay;$(\"rSpeed\").onclick=cycleSpeed;\nnext();\n</script>",
    "$(\"rPlay\").onclick=togglePlay;$(\"rSpeed\").onclick=cycleSpeed;\n</script>\n<script src=\"/vision.js\"></script>\n<script>goHome();</script>")

open("app.py", "w", encoding="utf-8").write(src)
print("patched OK")

rep("""function firstResult(res){
  S.res=res;S.tot++;
  const good=res.verdict!=="wrong";
  if(good)S.ok++;
  $("sc").textContent=S.ok+"/"+S.tot;
  showCard(res,good?"ok":"bad");""", """function firstResult(res){
  S.res=res;
  const good=res.verdict!=="wrong";
  if(S.retry){
    S.streak=good?S.streak+1:0;
    showCard(res,good?"ok":"bad");
    if(good){
      setCard("ok",S.streak>=2?"Locked in: "+S.streak+" in a row \\u{1F512}\\u{1F525}":"Correct. Do it once more to make sure it sticks.",'<div>Best: <b>'+res.best_san+'</b></div>');
      setStatus("Retry streak: "+S.streak);endPuzzle(false);return;
    }
    setStatus("Wrong again. Watch how it hurts:");endPuzzle(true);return;
  }
  S.tot++;
  if(good)S.ok++;
  $("sc").textContent=S.ok+"/"+S.tot;
  showCard(res,good?"ok":"bad");""")
rep('  $("bPun").style.display=', '  $("bRetry").style.display=S.puz?"":"none";\n  $("bPun").style.display=')
rep("function noteFor(st){", """function retry(){
  if(!S.puz)return;
  stopPlay();S.rev=null;S.res=null;S.retry=true;
  S.fen=S.puz.fen;S.me=S.puz.me;S.legal=S.puz.legal;
  S.sel=null;S.targets=[];S.last=null;S.badge=null;S.hintSq=null;S.hintLvl=0;S.danger=[];S.arrows=[];S.contN=0;
  show("result",false);show("rev",false);show("after",false);show("ctl2",false);show("ctl",true);
  $("opts").classList.add("hidden");$("opts").innerHTML="";
  S.mode="solve";setStatus("Again, from scratch. Find it."+(S.streak?" Streak: "+S.streak:""));render();
}

function noteFor(st){""")
rep("""function openReview(start,list,title,auto,msg,wait){
  stopPlay();
  S.rev={start,list,i:0,title};show("rev",true);goStep(0);
  if(auto){
    setStatus(msg);
    S.auto=setTimeout(()=>{S.auto=null;if(S.rev&&S.rev.i===0)togglePlay();},wait);
  }
}""", """function revealArrows(list,done){
  let k=0;
  const tick=()=>{
    S.rtimer=null;
    if(!S.rev||S.rev.i!==0)return;
    if(k>=list.length){S.rtimer=setTimeout(done,1300);return;}
    const st=list[k++];
    const x={a:{from:st.uci.slice(0,2),to:st.uci.slice(2,4),mine:st.mine,n:st.n},op:0.9};
    S.arrows.push(x);
    $("arrows").insertAdjacentHTML("beforeend",arrowSvg(S.me,x.a,x.op,true));
    $("note").textContent=noteFor(st);
    S.rtimer=setTimeout(tick,900);
  };
  S.rtimer=setTimeout(tick,500);
}

function openReview(start,list,title,auto,msg,wait){
  stopPlay();
  S.rev={start,list,i:0,title};show("rev",true);goStep(0,auto);
  if(auto){
    setStatus(msg);
    revealArrows(list,()=>{S.rtimer=null;if(S.rev&&S.rev.i===0)togglePlay();});
  }
}""")
rep("function goStep(i){", "function goStep(i,reveal){")
rep("""    S.arrows=R.list.map(st=>arr(st,0.9));
    $("note").textContent="Whole line: "+""", """    S.arrows=reveal?[]:R.list.map(st=>arr(st,0.9));
    $("note").textContent=(reveal?"Arrows coming one by one... ":"")+"Whole line: "+""")
rep("""  if(S.auto){clearTimeout(S.auto);S.auto=null;}
  if(S.timer){clearInterval(S.timer);S.timer=null;}
  $("rPlay")""", """  if(S.auto){clearTimeout(S.auto);S.auto=null;}
  if(S.rtimer){clearTimeout(S.rtimer);S.rtimer=null;}
  if(S.timer){clearInterval(S.timer);S.timer=null;}
  $("rPlay")""")
rep("  if(S.auto){clearTimeout(S.auto);S.auto=null;}\n  if(S.rev.i>=S.rev.list.length)goStep(0);",
    "  if(S.auto){clearTimeout(S.auto);S.auto=null;}\n  if(S.rtimer){clearTimeout(S.rtimer);S.rtimer=null;}\n  if(S.rev.i>=S.rev.list.length)goStep(0);")
rep("async function next(){\n  stopPlay();", "async function next(){\n  stopPlay();S.retry=false;S.streak=0;")
rep('if(p.stats)$("st").innerHTML=', 'if(p.stats&&S.mode!=="prise")$("st").innerHTML=')
rep("""$("bHint").onclick=hint;""", """function goHome(){
  stopPlay();if(typeof vstop==="function")vstop();
  S.mode="idle";S.retry=false;S.hideLbl=false;S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];
  show("home",true);show("stage",false);show("hdr",false);
}
function openMode(m){
  show("home",false);show("stage",true);show("hdr",true);
  S.hideLbl=false;S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];S.arrows=[];
  if(m==="rescue"){show("train",true);show("viz",false);show("ptop",true);next();}
  else if(m==="prise")startPrise();
  else startCoords();
}
$("bHome").onclick=goHome;
$("mRescue").onclick=()=>openMode("rescue");
$("mPrise").onclick=()=>openMode("prise");
$("mCoords").onclick=()=>openMode("coords");
$("bRetry").onclick=retry;
$("bHint").onclick=hint;""")
rep("$(\"rPlay\").onclick=togglePlay;$(\"rSpeed\").onclick=cycleSpeed;\nnext();\n</script>",
    "$(\"rPlay\").onclick=togglePlay;$(\"rSpeed\").onclick=cycleSpeed;\n</script>\n<script src=\"/vision.js\"></script>\n<script>goHome();</script>")

open("app.py", "w", encoding="utf-8").write(src)
print("patched OK")
