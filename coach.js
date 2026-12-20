// ChessLab: play the coach, adaptive Elo estimate (loaded after review.js)
const C={id:null,delta:0,st:null,poll:null,rid:null,busy:false,over:false};

function cpStop(){if(C.poll){clearInterval(C.poll);C.poll=null;}}
function cpShow(part){show("cpSetup",part==="setup");show("cpPlay",part==="play");show("cpEnd",part==="end");}

async function cpOpen(){
  cpStop();C.busy=false;C.over=false;
  S.mode="coach_idle";S.arrows=[];S.danger=[];S.mateSq=[];S.last=null;S.sel=null;S.targets=[];
  show("bw",false);show("status",false);show("coachw",true);cpShow("setup");
  await cpStats();
}
async function cpStats(){
  let r;try{r=await api("/api/coach/stats",{});}catch(e){r={error:String(e)};}
  if(r.error){$("cpInfo").textContent="Error: "+r.error;return;}
  C.st=r;cpInfoUpdate();
  show("cpSeeds",r.games===0);
}
function cpOppElo(){
  const st=C.st;if(!st)return 0;
  return Math.max(st.min,Math.min(st.max,st.auto+C.delta));
}
function cpInfoUpdate(){
  const st=C.st;
  $("cpInfo").innerHTML="Your estimated level: <b>"+st.elo+"</b> "+(st.games<10?"(provisional, "+st.games+" games)":"("+st.games+" games)")+
    "<br>Coach plays at about <b>"+cpOppElo()+"</b>"+(C.delta?" (auto "+(C.delta>0?"+":"")+C.delta+")":" (auto)");
  $("cpElo").textContent="Coach "+cpOppElo();
  [800,1200,1600,2000].forEach((v,i)=>$("cpS"+(i+1)).classList.toggle("sel",st.games===0&&st.elo===v));
}
function cpApply(st){
  C.id=st.id;
  S.fen=st.fen;S.me=st.me;S.legal=st.legal||{};
  S.last=st.last?[st.last.slice(0,2),st.last.slice(2,4)]:null;
  S.danger=st.chk?[st.chk]:[];S.mateSq=(st.mate&&st.chk)?[st.chk]:[];
  S.arrows=[];S.sel=null;S.targets=[];S.badge=null;
  render();
}
async function cpStart(color){
  setStatusSafe("Starting...");
  let st;try{st=await api("/api/coach/new",{color:color,delta:C.delta});}catch(e){st={error:String(e)};}
  if(st.error){$("cpInfo").textContent="Error: "+st.error;return;}
  show("bw",true);show("status",true);cpShow("play");C.over=false;C.busy=false;
  cpApply(st);S.mode="coach";
  setStatus("You are "+(st.me==="white"?"White":"Black")+" vs Coach ("+st.opp+"). "+(st.me==="white"?"Your move.":"Coach opened. Your move."));
}
function setStatusSafe(t){$("cpInfo").textContent=t;}
function cpTap(name){
  if(C.busy||C.over)return;
  const sq=parseFEN(S.fen);
  if(S.sel&&S.legal[S.sel]&&S.legal[S.sel].includes(name)){cpMove(S.sel,name);return;}
  if(isMine(S.me,sq[name])){S.sel=name;S.targets=S.legal[name]||[];}else{S.sel=null;S.targets=[];}
  render();
}
async function cpMove(from,to){
  const piece=parseFEN(S.fen)[from];
  let uci=from+to;
  if(piece&&piece.toLowerCase()==="p"&&(to[1]==="8"||to[1]==="1"))uci+="q";
  S.sel=null;S.targets=[];C.busy=true;S.mode="coachbusy";
  setStatus("Coach is thinking...");
  let st;try{st=await api("/api/coach/move",{id:C.id,uci:uci});}catch(e){st={error:String(e)};}
  if(st.error){C.busy=false;S.mode="coach";setStatus("Error: "+st.error);render();return;}
  S.fen=st.after_fen;S.last=[from,to];S.danger=[];S.mateSq=[];render();
  setTimeout(()=>{
    cpApply(st);C.busy=false;
    if(st.over){cpEnd(st);return;}
    S.mode="coach";
    setStatus((st.reply?"Coach played "+st.reply.san+". ":"")+"Your move."+(st.chk?" You are in check!":""));
  },st.reply?450:0);
}
async function cpResign(){
  if(C.over||!C.id||C.busy)return;
  let st;try{st=await api("/api/coach/resign",{id:C.id});}catch(e){st={error:String(e)};}
  if(st.error){setStatus("Error: "+st.error);return;}
  cpApply(st);cpEnd(st);
}
function cpQuit(){cpStop();C.over=true;C.id=null;cpOpen();}

function cpEnd(st){
  C.over=true;S.mode="coach_end";cpStop();
  const f=st.final;
  const title=f.score===1?"You won \u{1F3C6}":f.score===0?"You lost":"Draw \u{1F91D}";
  const who=f.winner==="white"?"White won":f.winner==="black"?"Black won":"Draw";
  const res=f.result==="1/2-1/2"?"½-½":f.result;
  const d=f.elo_after-f.elo_before;
  const card=$("cpResult");
  card.className="card "+(f.score===1?"ok":f.score===0?"bad":"info");
  card.innerHTML='<div class="bigres">'+res+'</div><div class="msg" style="text-align:center">'+title+'</div>'+
    '<div class="small" style="text-align:center">'+who+" by "+esc(f.reason)+"</div>"+
    '<div style="text-align:center;margin-top:8px">Level estimate: <b>'+f.elo_before+" → "+f.elo_after+"</b> ("+(d>=0?"+":"")+d+")"+(f.games<10?' <span class="small">provisional</span>':"")+"</div>";
  $("cpCounts").innerHTML='<div class="small">Analyzing your game...</div>';
  $("cpOpenRv").disabled=true;
  show("cpPlay",false);show("cpEnd",true);
  setStatus(res+" · "+who);
  cpAnalyze(f.pgn,f.result,st.me);
}
async function cpAnalyze(pgn,result,me){
  let r;try{r=await api("/api/review/start",{text:pgn});}catch(e){r={error:String(e)};}
  if(r.error){$("cpCounts").innerHTML='<div class="small">Review failed: '+esc(r.error)+"</div>";return;}
  C.rid=r.id;
  C.poll=setInterval(async()=>{
    let s;try{s=await api("/api/review/status",{id:C.rid});}catch(e){return;}
    if(s.status==="error"||s.error){cpStop();$("cpCounts").innerHTML='<div class="small">Review failed.</div>';return;}
    $("cpCounts").innerHTML='<div class="small">Analyzing your game '+s.done+"/"+s.total+"...</div>";
    if(s.status==="done"){
      cpStop();
      let g;try{g=await api("/api/review/game",{id:C.rid});}catch(e){return;}
      const ms=g.moves.filter(m=>m.color===me);
      const c=t=>ms.filter(m=>m.tag===t).length;
      $("cpCounts").innerHTML='<div class="card"><b>Your moves</b><div style="margin-top:6px">✨ Brilliant '+c("brilliant")+" &middot; ❗ Great "+c("great")+
        "<br>?! "+c("inaccuracy")+" &middot; ? "+c("mistake")+" &middot; ?? "+c("blunder")+"</div>"+
        '<div class="small" style="margin-top:6px">Accuracy: '+(g.acc&&g.acc[me]!==undefined?g.acc[me]:"?")+"%</div></div>";
      $("cpOpenRv").disabled=false;
    }
  },1500);
}
async function cpOpenReview(){
  if(!C.rid)return;
  cpStop();show("coachw",false);show("rvw",true);show("rvIn",false);show("rvMain",true);
  R.id=C.rid;await rvLoad();
}

$("cpMinus").onclick=()=>{C.delta-=100;if(C.st&&C.st.auto+C.delta<C.st.min)C.delta=C.st.min-C.st.auto;cpInfoUpdate();};
$("cpPlus").onclick=()=>{C.delta+=100;if(C.st&&C.st.auto+C.delta>C.st.max)C.delta=C.st.max-C.st.auto;cpInfoUpdate();};
$("cpW").onclick=()=>cpStart("white");$("cpB").onclick=()=>cpStart("black");$("cpR").onclick=()=>cpStart("random");
$("cpResign").onclick=cpResign;$("cpQuit").onclick=cpQuit;
$("cpAgain").onclick=cpOpen;$("cpOpenRv").onclick=cpOpenReview;
["cpS1","cpS2","cpS3","cpS4"].forEach((id,i)=>{
  $(id).onclick=async()=>{
    const e=[800,1200,1600,2000][i];
    const r=await api("/api/coach/seed",{elo:e});
    if(!r.error){C.st=r;C.delta=0;cpInfoUpdate();$("cpInfo").insertAdjacentHTML("beforeend","<br><b>Starting level set to "+e+"</b>");}
  };
});

// ================= Trainer: the coach judges every move; undo allowed =================
const TR={id:null,lv:"normal",over:false,busy:false,hint:0,pgn:null};
const TRL={best:"Best",good:"Good",inaccuracy:"Inaccuracy ?!",mistake:"Mistake ?",blunder:"Blunder ??"};
function trShow(p){show("trSetup",p==="setup");show("trPlay",p==="play");}
function trOpen(){
  S.mode="tr_idle";S.arrows=[];S.danger=[];S.mateSq=[];S.last=null;S.sel=null;S.targets=[];S.hintSq=null;
  TR.over=false;TR.busy=false;
  show("bw",false);show("status",false);show("trw",true);trShow("setup");
}
function trLevel(lv,id){
  TR.lv=lv;["trL1","trL2","trL3"].forEach(x=>$(x).classList.toggle("sel",x===id));
}
function trOpening(o){
  const c=$("trOpen");
  if(!o){c.innerHTML="";return;}
  let h="";
  if(o.name)h+="<div><b>Opening:</b> "+esc(o.name)+"</div>";
  if(o.book&&o.book.length)h+="<div class='small'>Book moves here: "+o.book.map(esc).join(", ")+"</div>";
  if(!o.in_book)h+="<div class='small'>Out of the book: from here it is real chess, think for yourself.</div>";
  else if(!o.name&&(!o.book||!o.book.length))h="";
  c.innerHTML=h;c.className="card"+(h?"":" hidden");
}
function trApply(st){
  TR.id=st.id;
  S.fen=st.fen;S.me=st.me;S.legal=st.legal||{};
  S.last=st.last?[st.last.slice(0,2),st.last.slice(2,4)]:null;
  S.danger=st.chk?[st.chk]:[];S.mateSq=(st.mate&&st.chk)?[st.chk]:[];
  S.arrows=[];S.sel=null;S.targets=[];S.badge=null;S.hintSq=null;TR.hint=0;
  trOpening(st.opening);
  trAlert(st.alert);
  $("trUndo").disabled=!st.can_undo;
  render();
}
function trAlert(kind){
  const c=$("trAlert");
  if(!kind){c.className="card bad hidden";c.innerHTML="";show("trMate",false);return;}
  c.className="card "+(kind==="for"?"ok":"bad");
  c.innerHTML=kind==="for"?"<b>Ooh! There is a forced ending here.</b> A forced mate for you. Can you find it? The Mate hint only tells you how many moves.":"<b>Careful!</b> The coach sees a forced mate against you unless you defend precisely.";
  show("trMate",true);
}
async function trMateHint(){
  if(!TR.id||TR.busy||TR.over)return;
  let r;try{r=await api("/api/coach/thint",{id:TR.id,level:"mate"});}catch(e){r={error:String(e)};}
  if(r.error){setStatus(r.error);return;}
  const n=Math.abs(r.mate);
  trVerdictCard(r.mate>0?"ok":"bad","<div class='msg'>"+(r.mate>0?"Mate in "+n+" move"+(n>1?"s":""):"Mate against you in "+n+" move"+(n>1?"s":""))+"</div><div class='small'>"+(r.mate>0?"Only the count. Find the line yourself.":"If you do not defend, it ends in that many moves.")+"</div>");
}
function trStartFrom(fen,color){
  show("studyHome",false);show("trw",true);show("coachw",false);
  S.arrows=[];S.hintSq=null;
  trStart(color,fen);
}
function trVerdictCard(cls,html){const v=$("trVerdict");v.className="card "+cls;v.innerHTML=html;}
async function trStart(color,fen){
  let st;try{st=await api("/api/coach/tnew",{color:color,level:TR.lv,fen:fen||null});}catch(e){st={error:String(e)};}
  if(st.error){setStatus("Error: "+st.error);return;}
  show("bw",true);show("status",true);trShow("play");show("trReview",false);
  TR.over=false;TR.busy=false;trApply(st);S.mode="trainer";
  trVerdictCard("info","<div class='msg'>Your move</div><div class='small'>You are "+(st.me==="white"?"White":"Black")+" vs Coach ("+st.opp+"). I will judge every move you play. Wrong move? Press Undo.</div>");
  $("trUndo").classList.remove("pri");
  setStatus("Training: "+(st.me==="white"?"White":"Black")+" vs Coach ("+st.opp+")");
}
function trTap(name){
  if(TR.busy||TR.over)return;
  const sq=parseFEN(S.fen);
  if(S.sel&&S.legal[S.sel]&&S.legal[S.sel].includes(name)){trMove(S.sel,name);return;}
  if(isMine(S.me,sq[name])){S.sel=name;S.targets=S.legal[name]||[];}else{S.sel=null;S.targets=[];}
  render();
}
async function trMove(from,to){
  const piece=parseFEN(S.fen)[from];
  let uci=from+to;
  if(piece&&piece.toLowerCase()==="p"&&(to[1]==="8"||to[1]==="1"))uci+="q";
  S.sel=null;S.targets=[];S.hintSq=null;S.arrows=[];TR.busy=true;S.mode="trbusy";
  setStatus("Coach is judging your move...");
  let st;try{st=await api("/api/coach/tmove",{id:TR.id,uci:uci});}catch(e){st={error:String(e)};}
  if(st.error){TR.busy=false;S.mode="trainer";setStatus("Error: "+st.error);render();return;}
  S.fen=st.after_fen;S.last=[from,to];S.danger=[];S.mateSq=[];render();
  const v=st.verdict,bad=["inaccuracy","mistake","blunder"].includes(v.tag);
  const cls=v.tag==="best"||v.tag==="good"?"ok":bad&&v.tag!=="inaccuracy"?"bad":"info";
  let h="<div class='msg'>"+esc(st.your_san)+" &middot; "+TRL[v.tag]+"</div>";
  if(v.msg)h+="<div>"+esc(v.msg)+"</div>";
  h+="<div class='small'>Win chance "+v.wb+"% &rarr; "+v.wa+"%"+(v.loss?" (-"+v.loss+")":"")+"</div>";
  if(v.best_san&&bad)h+="<div>Best was <b>"+esc(v.best_san)+"</b>. Press Undo and try again, or keep going.</div>";
  if(v.key&&v.key.length)h+="<div style=\"margin-top:6px\"><b>Key squares (amber on the board):</b><ul style=\"margin:4px 0 0 18px;padding:0\">"+v.key.map(k=>"<li>"+esc(k.text)+"</li>").join("")+"</ul></div>";
  trVerdictCard(cls,h);
  $("trUndo").classList.toggle("pri",bad);
  setTimeout(()=>{
    trApply(st);TR.busy=false;
    if(v.key&&v.key.length){S.miss=v.key.map(k=>k.sq);render();}
    if(st.over){trEnd(st);return;}
    S.mode="trainer";
    setStatus((st.reply?"Coach played "+st.reply.san+". ":"")+"Your move."+(st.chk?" You are in check!":""));
  },st.reply?450:0);
}
function trEnd(st){
  TR.over=true;S.mode="tr_end";TR.pgn=st.final.pgn;
  const f=st.final,res=f.result==="1/2-1/2"?"½-½":f.result;
  const who=f.winner==="white"?"White won":f.winner==="black"?"Black won":"Draw";
  $("trVerdict").insertAdjacentHTML("beforeend","<div class='bigres'>"+res+"</div><div class='small' style='text-align:center'>"+who+" by "+esc(f.reason)+". Undo the last move if you want to try again.</div>");
  show("trReview",true);setStatus(res+" · "+who);
}
async function trUndo(){
  if(TR.busy||!TR.id)return;
  let st;try{st=await api("/api/coach/tundo",{id:TR.id});}catch(e){st={error:String(e)};}
  if(st.error){setStatus("Error: "+st.error);return;}
  TR.over=false;show("trReview",false);trApply(st);S.mode="trainer";
  trVerdictCard("info","<div class='msg'>Move taken back</div><div class='small'>Try a different move.</div>");
  $("trUndo").classList.remove("pri");setStatus("Your move.");
}
async function trHint(best){
  if(TR.busy||TR.over||!TR.id)return;
  TR.hint=best?2:TR.hint+1;
  let r;try{r=await api("/api/coach/thint",{id:TR.id,level:TR.hint>=2?2:1});}catch(e){r={error:String(e)};}
  if(r.error){setStatus("Error: "+r.error);return;}
  if(TR.hint>=2&&r.uci){
    S.hintSq=null;S.arrows=[{a:{from:r.uci.slice(0,2),to:r.uci.slice(2,4),mine:true,n:"★"},op:0.95}];
    trVerdictCard("info","<div class='msg'>Coach suggests "+esc(r.san)+"</div>");
  }else{
    S.hintSq=r.from;
    trVerdictCard("info","<div class='msg'>Hint</div><div>Move your <b>"+esc(r.piece)+"</b>. Press Hint again to see the move.</div>");
  }
  render();
}
function trQuit(){TR.id=null;TR.busy=false;trOpen();}
async function trReview(){
  if(!TR.pgn)return;
  show("trw",false);show("rvw",true);show("rvIn",true);show("rvMain",false);S.mode="review";
  await rvStart(TR.pgn);
}
$("trL1").onclick=()=>trLevel("easy","trL1");$("trL2").onclick=()=>trLevel("normal","trL2");$("trL3").onclick=()=>trLevel("hard","trL3");
$("trW").onclick=()=>trStart("white");$("trB").onclick=()=>trStart("black");$("trR").onclick=()=>trStart("random");
$("trMate").onclick=trMateHint;$("trUndo").onclick=trUndo;$("trHint").onclick=()=>trHint(false);$("trBest").onclick=()=>trHint(true);
$("trQuit").onclick=trQuit;$("trReview").onclick=trReview;

// ===== visible feedback for every button press =====
if(document.addEventListener)document.addEventListener("click",e=>{
  const b=e.target&&e.target.closest?e.target.closest("button"):null;
  if(!b)return;
  b.classList.add("flash");setTimeout(()=>b.classList.remove("flash"),350);
},true);
