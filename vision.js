// ChessLab vision drills (loaded after the main script; shares its globals)
const V={pOk:0,pTot:0,sOk:0,sMiss:0,left:30,target:"",tm:null,best:0,pos:null,done:false};
const EMPTY="8/8/8/8/8/8/8/8 w - - 0 1";
const PRAISE_V=["Sharp eyes \u{1F440}\u{1F525}","Clean. Nothing escapes you \u{1F60E}","Perfect read \u{1F451}"];
const ROAST_V=["Your eyes need a coffee ☕","Pieces were hanging, my friend \u{1F926}","Blind as a bat \u{1F987} Look again."];
const rnd=a=>a[Math.floor(Math.random()*a.length)];

function vstop(){if(V.tm){clearInterval(V.tm);V.tm=null;}}
function vui(mode){
  vstop();
  show("train",false);show("viz",true);show("ptop",false);
  S.sel=null;S.targets=[];S.last=null;S.badge=null;S.hintSq=null;S.danger=[];S.arrows=[];
  S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];S.hideLbl=false;
  show("vres",false);
  $("vhead").textContent=mode==="prise"?"En prise: tap every piece that can be won":"Squares: tap the named square";
}

// ---- En prise ----
async function startPrise(){
  vui("prise");S.mode="busy";V.done=false;
  $("bV1").textContent="Done";$("bV1").disabled=false;$("bV2").textContent="Skip";
  $("vq").textContent="Loading...";$("vq").style.fontSize="15px";$("vq").style.textAlign="left";setStatus("Loading a position...");
  let p;
  try{p=await api("/api/prise",{});}catch(e){p={error:String(e)};}
  if(p.error){setStatus("Error: "+p.error);S.mode="idle";return;}
  V.pos=p;S.fen=p.fen;S.me=p.me;S.legal={};S.mode="prise";
  $("vq").textContent="Count the whole exchange: attackers vs defenders. Pieces of both colors.";
  setStatus("You are "+(p.me==="white"?"White":"Black")+". Tap hanging pieces, then Done.  ("+V.pOk+"/"+V.pTot+")");
  render();
}
function priseTap(name){
  if(V.done)return;
  const p=parseFEN(S.fen)[name];
  if(!p||p.toLowerCase()==="k")return;
  const i=S.picked.indexOf(name);
  if(i>=0)S.picked.splice(i,1);else S.picked.push(name);
  render();
}
function priseDone(){
  if(S.mode!=="prise"||V.done)return;
  V.done=true;V.pTot++;
  const t=V.pos.targets.map(x=>x.sq);
  S.good=S.picked.filter(x=>t.includes(x));
  S.miss=t.filter(x=>!S.picked.includes(x));
  S.wrongSq=S.picked.filter(x=>!t.includes(x));
  S.picked=[];
  const perfect=!S.miss.length&&!S.wrongSq.length;
  if(perfect)V.pOk++;
  const why=V.pos.targets.map(x=>"<div class='small'><b>"+x.sq+"</b> "+x.color+" "+x.name+": "+x.why+"</div>").join("");
  const c=$("vres");c.className="card "+(perfect?"ok":"bad");
  c.innerHTML='<div class="msg"></div>'+
    '<div class="small">Found '+S.good.length+"/"+t.length+(S.wrongSq.length?", false alarms: "+S.wrongSq.length:"")+"</div>"+why;
  c.querySelector(".msg").textContent=perfect?rnd(PRAISE_V):rnd(ROAST_V);
  show("vres",true);
  $("bV1").disabled=true;$("bV2").textContent="Next ➜";
  setStatus("Green = found, red outline = missed, red = false alarm.  ("+V.pOk+"/"+V.pTot+")");
  render();
}

// ---- Squares ----
function startCoords(){
  vui("coords");S.mode="coords";S.fen=EMPTY;S.hideLbl=true;
  V.sOk=0;V.sMiss=0;V.left=30;
  $("bV1").textContent="Flip board";$("bV1").disabled=false;$("bV2").textContent="Restart";
  $("vq").textContent="";
  nextSquare();tickStatus();render();
  V.tm=setInterval(()=>{V.left--;if(V.left<=0){coordsEnd();return;}tickStatus();},1000);
}
function tickStatus(){setStatus("Time "+V.left+"s · Score "+V.sOk+" · Misses "+V.sMiss);}
function nextSquare(){
  let s;do{s="abcdefgh"[Math.floor(Math.random()*8)]+(1+Math.floor(Math.random()*8));}while(s===V.target);
  V.target=s;$("vq").textContent=s;
  $("vq").style.fontSize="44px";$("vq").style.textAlign="center";
}
function coordTap(name){
  if(S.mode!=="coords")return;
  if(name===V.target){V.sOk++;S.good=[name];S.wrongSq=[];S.miss=[];nextSquare();}
  else{V.sMiss++;S.wrongSq=[name];S.miss=[V.target];S.good=[];}
  tickStatus();render();
  setTimeout(()=>{if(S.mode==="coords"){S.good=[];S.wrongSq=[];S.miss=[];render();}},450);
}
function coordsEnd(){
  vstop();S.mode="coords_done";S.good=[];S.wrongSq=[];S.miss=[];
  const tot=V.sOk+V.sMiss,acc=tot?Math.round(100*V.sOk/tot):0;
  const nb=V.sOk>V.best;if(nb)V.best=V.sOk;
  $("vq").textContent="";
  const c=$("vres");c.className="card "+(acc>=90?"ok":"info");
  c.innerHTML='<div class="msg"></div><div class="small">Correct '+V.sOk+" · Misses "+V.sMiss+" · Accuracy "+acc+"% · Best "+V.best+"</div>";
  c.querySelector(".msg").textContent=nb?"New record: "+V.sOk+" squares \u{1F525}":"Time. "+V.sOk+" squares.";
  show("vres",true);setStatus("Round over. Restart for another.");render();
}
function vBtn1(){
  if(S.mode==="prise")priseDone();
  else if(S.mode==="coords"||S.mode==="coords_done"){S.me=S.me==="white"?"black":"white";render();}
}
function vBtn2(){
  if(S.mode==="prise")startPrise();
  else if(S.mode==="coords"||S.mode==="coords_done")startCoords();
}
$("bV1").onclick=vBtn1;$("bV2").onclick=vBtn2;
