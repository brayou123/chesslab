// ChessLab Game Review (loaded after the main script and vision.js)
const R={id:null,g:null,p:0,flip:false,base:"white",poll:null,timers:[],items:[],mode:"user"};
const TAGL={brilliant:"✨ Brilliant",great:"❗ Great",best:"Best",good:"Good",inaccuracy:"Inaccuracy ?!",mistake:"Mistake ?",blunder:"Blunder ??"};
const SYM={brilliant:"!!",great:"!",best:"",good:"",inaccuracy:"?!",mistake:"?",blunder:"??"};
const esc=t=>String(t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

function rvClear(){R.timers.forEach(clearTimeout);R.timers=[];}
function rvStop(){rvClear();if(R.poll){clearInterval(R.poll);R.poll=null;}}
function rvOpen(){
  rvStop();
  S.mode="review";S.arrows=[];S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];S.last=null;S.badge=null;S.danger=[];
  show("bw",false);show("status",false);show("rvw",true);show("rvIn",true);show("rvMain",false);
  $("rvMsg").textContent="";
}
function rvMsg(t){const e=$("rvMsg");e.textContent=t;if(e.scrollIntoView)e.scrollIntoView({block:"center"});}

async function rvStart(text,deep){
  rvMsg("Starting...");
  let r;try{r=await api("/api/review/start",{text:text,deep:!!deep});}catch(e){r={error:String(e)};}
  if(r.error){rvMsg("Error: "+r.error);return;}
  R.id=r.id;rvMsg("Analyzing...");
  if(R.poll)clearInterval(R.poll);
  R.poll=setInterval(async()=>{
    let st;try{st=await api("/api/review/status",{id:R.id});}catch(e){return;}
    if(st.error&&st.status!=="error"){rvMsg("Error: "+st.error);rvStop();return;}
    if(st.status==="error"){rvMsg("Error: "+st.error);rvStop();return;}
    rvMsg("Analyzing "+st.done+"/"+st.total+" positions...");
    if(st.status==="done"){rvStop();rvLoad();}
  },1500);
}

async function rvLoad(){
  let g;try{g=await api("/api/review/game",{id:R.id});}catch(e){g={error:String(e)};}
  if(g.error){rvMsg("Error: "+g.error);return;}
  R.g=g;R.base=g.me||"white";R.flip=false;
  show("rvIn",false);show("rvMain",true);show("bw",true);show("status",true);
  setStatus(g.white+" vs "+g.black+"  "+g.result);
  rvBuildMoves();rvBuildSummary();goPly(0);
}

function rvBuildMoves(){
  const box=$("rvMoves");box.innerHTML="";
  R.g.moves.forEach((m,i)=>{
    const s=document.createElement("span");
    s.className="mv tg-"+m.tag;
    s.textContent=(m.color==="white"?m.num+". ":"")+m.san+SYM[m.tag]+" ";
    s.onclick=()=>goPly(i+1);
    box.appendChild(s);
  });
}
function rvBuildSummary(){
  const g=R.g,rows=[];
  ["white","black"].forEach(c=>{
    const ms=g.moves.filter(m=>m.color===c);
    if(!ms.length)return;
    const cnt=t=>ms.filter(m=>m.tag===t).length;
    rows.push("<div><b>"+(c==="white"?"White":"Black")+"</b> accuracy "+(g.acc&&g.acc[c]!==undefined?g.acc[c]:"?")+"% &middot; \u2728 "+cnt("brilliant")+" &middot; \u2757 "+cnt("great")+" &middot; ?? "+cnt("blunder")+" &middot; ? "+cnt("mistake")+" &middot; ?! "+cnt("inaccuracy")+"</div>");
  });
  $("rvSum").innerHTML=rows.join("")||"<div class='small'>Single position</div>";
}

function goPly(p){
  const g=R.g;if(!g)return;
  const n=g.moves.length;R.p=Math.max(0,Math.min(n,p));rvClear();
  S.fen=R.p?g.moves[R.p-1].fen_after:g.start;
  S.arrows=[];S.last=null;S.badge=null;S.danger=[];S.mateSq=[];S.sel=null;S.targets=[];S.miss=[];
  if(R.p){const m=g.moves[R.p-1];S.miss=(m.key||[]).map(k=>k.sq);S.last=[m.uci.slice(0,2),m.uci.slice(2,4)];if(m.chk){S.danger=[m.chk];if(m.mate)S.mateSq=[m.chk];}}
  S.me=R.flip?(R.base==="white"?"black":"white"):R.base;
  render();rvCard();rvBar();rvHi();
}
function rvBar(){
  const g=R.g;const w=R.p?g.moves[R.p-1].wpw:g.root.wpw;
  $("rvBarIn").style.width=w+"%";
}
function rvHi(){
  const kids=$("rvMoves").children;
  for(let i=0;i<kids.length;i++){kids[i].classList.toggle("cur",i===R.p-1);}
}
function rvCard(){
  const g=R.g,c=$("rvCard");
  if(!R.p){
    c.className="card info";
    c.innerHTML='<div class="msg">Start position</div><div class="small">'+esc(g.white)+" vs "+esc(g.black)+" &middot; "+esc(g.date)+" &middot; "+esc(g.result)+"</div>"+
      (g.root.best_san?'<div>Best here: <b>'+esc(g.root.best_san)+'</b> (eval '+esc(g.root.ev)+')</div>':"");
    return;
  }
  const m=g.moves[R.p-1];
  const good=m.tag==="brilliant"||m.tag==="great"||m.tag==="best";
  c.className="card "+((m.tag==="blunder"||m.tag==="mistake")?"bad":good?"ok":"info");
  let h='<div class="msg">'+m.num+(m.color==="white"?". ":"... ")+esc(m.san)+" &middot; "+TAGL[m.tag]+"</div>";
  if(m.msg)h+="<div>"+esc(m.msg)+"</div>";
  h+='<div class="small">Win chance '+m.wb+"% &rarr; "+m.wa+"%"+(m.loss?" (-"+m.loss+")":"")+" &middot; eval "+esc(m.ev)+"</div>";
  if(!good&&m.best_san)h+="<div>Best was <b>"+esc(m.best_san)+"</b></div>";
  if(m.key&&m.key.length)h+="<div style=\"margin-top:6px\"><b>Key squares (amber on the board):</b><ul style=\"margin:4px 0 0 18px;padding:0\">"+m.key.map(k=>"<li>"+esc(k.text)+"</li>").join("")+"</ul></div>";
  c.innerHTML=h;
}

function rvReveal(list,fen){
  rvClear();
  S.fen=fen;S.arrows=[];S.last=null;render();
  list.forEach((st,k)=>{
    R.timers.push(setTimeout(()=>{
      const x={a:{from:st.uci.slice(0,2),to:st.uci.slice(2,4),mine:st.mine,n:st.n},op:0.9};
      S.arrows.push(x);
      $("arrows").insertAdjacentHTML("beforeend",arrowSvg(S.me,x.a,x.op,true));
    },400+k*850));
  });
}
function rvBest(){
  const g=R.g;if(!g)return;
  if(!R.p){if(g.root.best_pv.length)rvReveal(g.root.best_pv,g.start);return;}
  const m=g.moves[R.p-1];
  if(m.best_pv.length)rvReveal(m.best_pv,m.fen_before);
}
function rvPun(){
  const g=R.g;if(!g||!R.p)return;
  const m=g.moves[R.p-1];
  if(!m.punish.length){$("rvCard").insertAdjacentHTML("beforeend","<div class='small'>Nothing to punish here.</div>");return;}
  rvReveal(m.punish,m.fen_after);
}

function rvShare(){
  const g=R.g;if(!g)return;
  const m=R.p?g.moves[R.p-1]:null;
  const W=640,B=560,sq=B/8,ox=(W-B)/2,oy=80;
  const cv=document.createElement("canvas");cv.width=W;cv.height=B+150;
  const x=cv.getContext("2d");
  x.fillStyle="#14161a";x.fillRect(0,0,W,cv.height);
  x.textAlign="center";x.textBaseline="middle";
  x.fillStyle=(m&&m.tag==="brilliant")?"#26c9c3":"#e8e9ec";x.font="bold 34px sans-serif";
  x.fillText(m?TAGL[m.tag].replace(/ [?!]+$/,""):"Position",W/2,40);
  const pos=parseFEN(S.fen);
  order(S.me).forEach((name,i)=>{
    const cx=ox+(i%8)*sq,cy=oy+Math.floor(i/8)*sq,f="abcdefgh".indexOf(name[0]),r=+name[1];
    x.fillStyle=((f+r)%2===1)?"#a67c52":"#ecd9b8";x.fillRect(cx,cy,sq,sq);
    if(S.last&&(S.last[0]===name||S.last[1]===name)){x.fillStyle="rgba(106,168,255,.45)";x.fillRect(cx,cy,sq,sq);}
    const p=pos[name];
    if(p){
      x.font=Math.round(sq*0.82)+"px 'Segoe UI Symbol','Noto Sans Symbols 2','DejaVu Sans',sans-serif";
      const t=GLYPH[p.toLowerCase()]+"︎";
      if(p===p.toUpperCase()){x.lineWidth=3;x.strokeStyle="#000";x.strokeText(t,cx+sq/2,cy+sq/2+2);x.fillStyle="#fff";}
      else{x.lineWidth=1.5;x.strokeStyle="#fff";x.strokeText(t,cx+sq/2,cy+sq/2+2);x.fillStyle="#16161a";}
      x.fillText(t,cx+sq/2,cy+sq/2+2);
    }
  });
  x.fillStyle="#e8e9ec";x.font="bold 26px sans-serif";
  x.fillText(m?(m.num+(m.color==="white"?". ":"... ")+m.san):"",W/2,oy+B+34);
  x.fillStyle="#8d93a1";x.font="20px sans-serif";
  x.fillText(g.white+" vs "+g.black,W/2,oy+B+68);
  x.fillText("ChessLab",W/2,oy+B+100);
  cv.toBlob(async b=>{
    try{
      const file=new File([b],"chesslab.png",{type:"image/png"});
      if(navigator.canShare&&navigator.canShare({files:[file]})){await navigator.share({files:[file]});return;}
    }catch(e){}
    const a=document.createElement("a");a.href=URL.createObjectURL(b);a.download="chesslab.png";a.click();
  });
}

function rvList(items,favMode){
  R.items=items;const box=$("rvList");box.innerHTML="";
  if(!items.length){box.innerHTML='<div class="small" style="margin:10px 4px">Nothing here.</div>';return;}
  items.forEach((it,i)=>{
    const d=document.createElement("div");d.className="card";
    const t=document.createElement("div");
    t.textContent=favMode?it.label:(it.white+" vs "+it.black+"  "+it.result);
    const s=document.createElement("div");s.className="small";
    s.textContent=favMode?"":(it.date+" · "+it.tc);
    const row=document.createElement("div");row.className="row";
    const b1=document.createElement("button");b1.className="pri";b1.textContent="Analyze";
    b1.onclick=()=>rvStart(it.pgn);
    const bd=document.createElement("button");bd.textContent="Deep";bd.onclick=()=>rvStart(it.pgn,true);
    const b2=document.createElement("button");b2.textContent=favMode?"Delete":"★ Save";
    b2.onclick=async()=>{
      if(favMode){const r=await api("/api/review/favdel",{idx:i});rvList(r.favs,true);}
      else{await api("/api/review/favadd",{pgn:it.pgn,label:it.white+" vs "+it.black+" "+it.date});b2.textContent="Saved";}
    };
    row.appendChild(b1);row.appendChild(bd);row.appendChild(b2);
    d.appendChild(t);d.appendChild(s);d.appendChild(row);box.appendChild(d);
  });
}
async function rvFetch(){
  const u=$("rvUser").value.trim();if(!u)return;
  rvMsg("Fetching games...");
  let r;try{r=await api("/api/review/user",{user:u});}catch(e){r={error:String(e)};}
  if(r.error){rvMsg("Error: "+r.error);return;}
  rvMsg(r.games.length+" recent games. Tap Analyze on one.");rvList(r.games,false);
}
async function rvFavs(){
  let r;try{r=await api("/api/review/favs",{});}catch(e){r={error:String(e)};}
  if(r.error){rvMsg("Error: "+r.error);return;}
  rvMsg(r.favs.length+" favorites.");rvList(r.favs,true);
}

$("rvGo").onclick=()=>{const t=$("rvText").value;if(t.trim())rvStart(t);else rvMsg("Paste a PGN or FEN first.");};
$("rvDeep").onclick=()=>{const t=$("rvText").value;if(t.trim())rvStart(t,true);else rvMsg("Paste a PGN or FEN first.");};
$("rvFetch").onclick=rvFetch;$("rvFavs").onclick=rvFavs;
$("rvF").onclick=()=>goPly(0);$("rvP").onclick=()=>goPly(R.p-1);
$("rvN").onclick=()=>goPly(R.p+1);$("rvL").onclick=()=>goPly(1e9);
$("rvBest").onclick=rvBest;$("rvPun").onclick=rvPun;
$("rvFlip").onclick=()=>{R.flip=!R.flip;goPly(R.p);};
$("rvShare").onclick=rvShare;
$("rvSave").onclick=async()=>{if(!R.g)return;await api("/api/review/favadd",{pgn:R.g.pgn,label:R.g.white+" vs "+R.g.black+" "+R.g.date});$("rvSave").textContent="Saved";setTimeout(()=>$("rvSave").textContent="★ Save",1500);};
$("rvNew").onclick=rvOpen;

// ---- Guess the move (from an analyzed game) ----
const G={list:[],i:0,same:0,good:0,tot:0,side:"white",busy:false,done:false};
const GUESS_MIN=9;
function gmStart(){
  const g=R.g;if(!g)return;
  G.side=S.me;
  G.list=g.moves.filter(m=>m.color===G.side&&m.n>GUESS_MIN&&["best","great","brilliant","good"].includes(m.tag));
  if(!G.list.length){$("rvCard").insertAdjacentHTML("beforeend","<div class='small'>Not enough moves for this side.</div>");return;}
  G.i=0;G.same=0;G.good=0;G.tot=0;
  show("rvMain",false);show("gmBox",true);gmShow();
}
async function gmShow(){
  rvClear();
  const m=G.list[G.i];
  S.mode="gmbusy";G.done=false;
  S.fen=m.fen_before;S.me=G.side;S.arrows=[];S.danger=[];S.mateSq=[];S.sel=null;S.targets=[];S.badge=null;
  const prev=R.g.moves[m.n-2];S.last=prev?[prev.uci.slice(0,2),prev.uci.slice(2,4)]:null;
  const who=G.side==="white"?R.g.white:R.g.black;
  $("gmCard").className="card info";
  $("gmCard").innerHTML='<div class="msg">Move '+m.num+': what did '+esc(who)+' play?</div><div class="small">'+(G.i+1)+"/"+G.list.length+" &middot; same as the player: "+G.same+" &middot; also good: "+G.good+" &middot; tried: "+G.tot+"</div>";
  show("gmNext",false);show("gmSkip",true);show("gmRow2",false);
  let r;try{r=await api("/api/review/legal",{fen:m.fen_before});}catch(e){r={error:String(e)};}
  if(r.error){$("gmCard").insertAdjacentHTML("beforeend","<div>Error: "+esc(r.error)+"</div>");return;}
  S.legal=r.legal;S.mode="gmg";render();
}
function gmTap(name){
  if(G.done||G.busy)return;
  const sq=parseFEN(S.fen);
  if(S.sel&&S.legal[S.sel]&&S.legal[S.sel].includes(name)){gmMove(S.sel,name);return;}
  if(isMine(S.me,sq[name])){S.sel=name;S.targets=S.legal[name]||[];}else{S.sel=null;S.targets=[];}
  render();
}
async function gmMove(from,to){
  const m=G.list[G.i],piece=parseFEN(S.fen)[from];
  let uci=from+to;
  if(piece&&piece.toLowerCase()==="p"&&(to[1]==="8"||to[1]==="1"))uci+="q";
  S.sel=null;S.targets=[];G.busy=true;S.mode="gmbusy";
  let cls="info",msg="",extra="";
  G.tot++;
  if(uci===m.uci){G.same++;cls="ok";msg="\u{1F3AF} Same move as the player! "+m.san;}
  else{
    let r;try{r=await api("/api/review/check",{fen:m.fen_before,uci:uci,wb:m.wb});}catch(e){r={error:String(e)};}
    if(r.error){G.busy=false;S.mode="gmg";$("gmCard").insertAdjacentHTML("beforeend","<div>Error: "+esc(r.error)+"</div>");render();return;}
    if(r.loss<=5){G.good++;cls="ok";msg=r.san+" is a different move but just as good (-"+r.loss+"%). The player chose "+m.san+".";}
    else if(r.loss<20){cls="info";msg=r.san+" loses "+r.loss+"% win chance. The player chose "+m.san+".";}
    else{cls="bad";msg=r.san+" loses "+r.loss+"% win chance \u{1F62C} The player chose "+m.san+".";}
    S.arrows=[{a:{from:from,to:to,mine:false,n:"You"},op:0.95}];
  }
  S.arrows.push({a:{from:m.uci.slice(0,2),to:m.uci.slice(2,4),mine:true,n:"\u2605"},op:0.95});
  if(m.best_uci&&m.best_uci!==m.uci){extra="<div class='small'>Engine's top choice here: "+esc(m.best_san)+"</div>";}
  $("gmCard").className="card "+cls;
  $("gmCard").innerHTML='<div class="msg">'+esc(msg)+"</div>"+gmWhy(m)+extra+'<div class="small">'+(G.i+1)+"/"+G.list.length+" &middot; same: "+G.same+" &middot; also good: "+G.good+" &middot; tried: "+G.tot+"</div><div class='small'>\u2605 green arrow = the move played in the game (good moves only are used).</div>";
  G.done=true;G.busy=false;S.mode="gmdone";render();
  show("gmNext",true);show("gmSkip",false);show("gmRow2",true);
}
function gmWhy(m){
  if(!m.why||!m.why.length)return "";
  return "<div style='margin:6px 0'><b>Why "+esc(m.san)+" works:</b><ul style='margin:4px 0 0 18px;padding:0'>"+m.why.map(w=>"<li>"+esc(w)+"</li>").join("")+"</ul></div>";
}
function gmSkip(){
  const m=G.list[G.i];
  S.arrows=[{a:{from:m.uci.slice(0,2),to:m.uci.slice(2,4),mine:true,n:"\u2605"},op:0.95}];
  S.mode="gmdone";G.done=true;
  $("gmCard").className="card info";
  $("gmCard").innerHTML='<div class="msg">The player played '+esc(m.san)+"</div>"+gmWhy(m)+(m.best_uci&&m.best_uci!==m.uci?"<div class='small'>Engine's top choice: "+esc(m.best_san)+"</div>":"");
  render();show("gmNext",true);show("gmSkip",false);show("gmRow2",true);
}
function gmIdea(){
  const m=G.list[G.i];if(!m)return;
  const line=[{uci:m.uci,san:m.san,n:1,mine:true}].concat((m.after_pv||[]).map(s=>Object.assign({},s,{n:s.n+1})));
  rvReveal(line,m.fen_before);
  $("gmCard").insertAdjacentHTML("beforeend","<div class='small' style='margin-top:6px'>The idea: "+line.map(s=>esc(s.san)).join(" ")+"</div>");
}
function gmPlay(){
  const m=G.list[G.i];if(!m)return;
  show("gmBox",false);show("rvw",false);S.mode="idle";
  trStartFrom(m.fen_after,G.side);
}
function gmNext(){
  G.i++;
  if(G.i>=G.list.length){
    $("gmCard").className="card ok";
    $("gmCard").innerHTML='<div class="msg">Game finished</div><div class="small">Same as the player: '+G.same+" &middot; also good: "+G.good+" &middot; tried: "+G.tot+" of "+G.list.length+"</div>";
    show("gmNext",false);show("gmSkip",false);S.mode="review";return;
  }
  gmShow();
}
function gmQuit(){
  show("gmBox",false);show("rvMain",true);S.mode="review";G.done=true;
  S.me=G.side;goPly(R.p);
}
$("gmIdea").onclick=gmIdea;$("gmPlay").onclick=gmPlay;$("rvGuess").onclick=gmStart;$("gmSkip").onclick=gmSkip;$("gmNext").onclick=gmNext;$("gmQuit").onclick=gmQuit;
