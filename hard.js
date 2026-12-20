// ChessLab: Hard Training - timed games vs the coach (Rapid 10 / Blitz 3 / Bullet 1), Normal and Learning (book speed)
const HD_TC={rapid:{name:"Rapid",min:10,tgt:4},blitz:{name:"Blitz",min:3,tgt:2},bullet:{name:"Bullet",min:1,tgt:1}};
const HD={tc:null,mode:null,gen:0,tick:null,over:true,busy:false,id:null,ml:"w",colorSel:"random",opId:null,op:null,nodes:null,node:null,
  clk:{w:0,b:0},turn:"w",last:0,mineStart:0,sans:[],moves:[],bookMs:[],left:null,oppOut:null,endBook:false,bank:null,rid:null,poll:null,msg:""};
let hdNow=()=>Date.now();

function hdBody(h){$("hdBody").innerHTML=h;}
function hdPollStop(){if(HD.poll){clearInterval(HD.poll);HD.poll=null;}}
function hdStop(){if(HD.tick){clearInterval(HD.tick);HD.tick=null;}hdPollStop();HD.gen++;HD.over=true;HD.busy=false;}
function hdFmt(ms){
  if(ms<=0)return"0:00.0";
  if(ms<10000)return"0:0"+(ms/1000).toFixed(1);
  const s=Math.floor(ms/1000);return Math.floor(s/60)+":"+String(s%60).padStart(2,"0");
}
function hdSec(ms){return(ms/1000).toFixed(1)+"s";}
function hdLab(n,san){return Math.ceil(n/2)+(n%2?".":"...")+san;}

// ------------------------------------------------------------ menu
function hdOpen(){
  hdStop();
  S.mode="hard_idle";S.arrows=[];S.danger=[];S.mateSq=[];S.last=null;S.sel=null;S.targets=[];
  show("bw",false);show("status",false);show("hdw",true);
  hdMenuView();
}
function hdMenuView(){
  hdStop();S.mode="hard_idle";show("bw",false);show("status",false);show("hdw",true);
  let h='<div class="msg" style="font-size:22px;margin:14px 4px 4px">Hard Training</div><div class="small" style="margin:0 4px 8px">Train your speed: timed games against the coach.</div>';
  Object.keys(HD_TC).forEach(k=>{
    const t=HD_TC[k];
    h+='<button class="mbtn" onclick="hdPick(\''+k+'\')">'+(k==="rapid"?"&#9201; ":k==="blitz"?"&#9889; ":"&#128165; ")+t.name+" &middot; "+t.min+" min<small>"+t.min+" minute"+(t.min>1?"s":"")+" each, no increment</small></button>";
  });
  hdBody(h);
}
function hdPick(tc){
  HD.tc=tc;const t=HD_TC[tc];
  let h='<div class="row"><button class="sm" onclick="hdMenuView()">&#9664; Back</button></div>';
  h+='<div class="msg" style="margin:10px 4px">'+t.name+" &middot; "+t.min+" min</div>";
  h+='<button class="mbtn" onclick="hdSetup(\'normal\')">&#9823; Play<small>A timed game: you move your pieces, the coach moves his</small></button>';
  h+='<button class="mbtn" onclick="hdSetup(\'learn\')">&#127891; Learn speed<small>Pick an opening: book moves must be fast to bank time. You see your speed per move and what you lost</small></button>';
  hdBody(h);
}
function hdSetup(mode){
  HD.mode=mode;const t=HD_TC[HD.tc];
  if(mode==="normal"){
    let h='<div class="row"><button class="sm" onclick="hdPick(\''+HD.tc+'\')">&#9664; Back</button></div>';
    h+='<div class="msg" style="margin:10px 4px">'+t.name+" &middot; "+t.min+' min &middot; Play</div>';
    h+='<div class="row"><button class="pri" onclick="hdStart(\'white\')">White</button><button class="pri" onclick="hdStart(\'black\')">Black</button><button onclick="hdStart(\'random\')">Random</button></div>';
    hdBody(h);return;
  }
  hdLearnList();
}
async function hdLearnList(){
  hdBody('<div class="small">Loading...</div>');
  let r;try{r=await api("/api/rep/list",{});}catch(e){r={error:String(e)};}
  if(r.error){hdBody('<div class="card bad">'+esc(r.error)+"</div>");return;}
  const t=HD_TC[HD.tc];
  let h='<div class="row"><button class="sm" onclick="hdPick(\''+HD.tc+'\')">&#9664; Back</button></div>';
  h+='<div class="msg" style="margin:10px 4px">'+t.name+" &middot; Learn speed</div>";
  h+='<div class="small" style="margin:0 4px 8px">Pick the opening to play. Target: each book move in '+t.tgt+" s or less.</div>";
  ["white","black"].forEach(col=>{
    const list=r.openings.filter(o=>o.color===col&&o.ready);
    if(!list.length)return;
    h+='<div class="small" style="margin:12px 4px 2px">'+(col==="white"?"You play White":"You play Black")+"</div>";
    list.forEach(o=>{h+='<button class="mbtn" onclick="hdStart(\''+col+"','"+o.id+'\')">'+esc(o.name)+"<small>"+o.stats.lines+" lines</small></button>";});
  });
  hdBody(h);
}

// ------------------------------------------------------------ start
async function hdStart(color,opid){
  hdStop();const gen=HD.gen;
  HD.colorSel=color;HD.opId=opid||null;HD.mode=opid?"learn":"normal";
  HD.sans=[];HD.moves=[];HD.bookMs=[];HD.left=null;HD.oppOut=null;HD.endBook=false;HD.bank=null;HD.msg="";HD.op=null;HD.nodes=null;HD.node=null;
  hdBody('<div class="small">Starting...</div>');
  if(opid){
    let r;try{r=await api("/api/rep/open",{id:opid});}catch(e){r={error:String(e)};}
    if(gen!==HD.gen)return;
    if(r.error){hdBody('<div class="card bad">'+esc(r.error)+"</div>");return;}
    HD.op=r;HD.nodes=r.nodes;HD.node=0;color=r.color;
  }
  let st;try{st=await api("/api/coach/new",{color:color,delta:0});}catch(e){st={error:String(e)};}
  if(gen!==HD.gen)return;
  if(st.error){hdBody('<div class="card bad">'+esc(st.error)+"</div>");return;}
  HD.over=false;HD.busy=false;HD.id=st.id;HD.ml=st.me==="white"?"w":"b";
  const ms=HD_TC[HD.tc].min*60000;HD.clk={w:ms,b:ms};
  if(st.reply){HD.sans.push(st.reply.san);hdBookOpp(st.reply.uci);}
  show("bw",true);show("status",true);
  hdApply(st);S.mode="hard";
  HD.turn=HD.ml;HD.last=hdNow();HD.mineStart=HD.last;
  hdPlayView();
  HD.tick=setInterval(hdTick,100);
  setStatus("You are "+(st.me==="white"?"White":"Black")+" vs Coach ("+st.opp+"), "+HD_TC[HD.tc].name+" "+HD_TC[HD.tc].min+" min. "+(HD.mode==="learn"?"Play your book moves fast.":"Your move."));
}
function hdApply(st){
  S.fen=st.fen;S.me=st.me;S.legal=st.legal||{};
  S.last=st.last?[st.last.slice(0,2),st.last.slice(2,4)]:null;
  S.danger=st.chk?[st.chk]:[];S.mateSq=(st.mate&&st.chk)?[st.chk]:[];
  S.arrows=[];S.sel=null;S.targets=[];S.badge=null;
  render();
}
function hdPlayView(){
  let h='<div class="card info"><div style="display:flex;justify-content:space-between;gap:8px">'+
    '<div id="hdCoBox" style="flex:1;padding:6px;border-radius:8px;text-align:center">Coach<br><b id="hdCo" style="font-size:22px">0:00</b></div>'+
    '<div id="hdMeBox" style="flex:1;padding:6px;border-radius:8px;text-align:center">You<br><b id="hdMe" style="font-size:22px">0:00</b></div></div>'+
    '<div id="hdBook" class="small" style="margin-top:8px;text-align:center"></div></div>'+
    '<div class="row"><button onclick="hdResign()">Resign</button><button onclick="hdQuit()">Quit</button></div>';
  hdBody(h);hdClockUI();hdBookUI();
}

// ------------------------------------------------------------ clocks
function hdClockUI(){
  const me=HD.ml,op=me==="w"?"b":"w";
  const set=(id,box,side)=>{
    const e=$(id),b=$(box);if(!e||!b)return;
    e.textContent=hdFmt(HD.clk[side]);
    e.style.color=HD.clk[side]<10000?"#ff6b6b":"";
    b.style.background=(!HD.over&&HD.turn===side)?"#2a3a55":"transparent";
  };
  set("hdMe","hdMeBox",me);set("hdCo","hdCoBox",op);
}
function hdTick(){
  if(HD.over)return;
  const n=hdNow();HD.clk[HD.turn]-=n-HD.last;HD.last=n;
  hdClockUI();
  if(HD.clk[HD.turn]<=0){HD.clk[HD.turn]=0;hdFlag(HD.turn);}
}
function hdSwitch(){
  const n=hdNow();HD.clk[HD.turn]-=n-HD.last;HD.last=n;
  HD.turn=HD.turn==="w"?"b":"w";
}

// ------------------------------------------------------------ book tracking (Learn mode)
function hdBank(){return HD.clk[HD.ml]-HD.clk[HD.ml==="w"?"b":"w"];}
function hdBookUI(){
  const e=$("hdBook");if(!e)return;
  if(HD.mode!=="learn"){e.textContent="";return;}
  e.innerHTML=HD.node!==null?"&#128214; In book &middot; "+esc(HD.op.name)+" &middot; target "+HD_TC[HD.tc].tgt+" s per book move":"Out of book: play on your own";
}
function hdBookMine(uci,san,ms){
  if(HD.mode!=="learn"||HD.node===null)return false;
  const kids=HD.nodes[HD.node].h.map(i=>HD.nodes[i]);
  const hit=kids.find(k=>k.u===uci);
  if(hit){
    HD.node=hit.i;HD.bookMs.push(ms);
    const tgt=HD_TC[HD.tc].tgt*1000;
    HD.msg=ms<=tgt?"Book move in "+hdSec(ms)+" ✓ ":"Book move in "+hdSec(ms)+": too slow (target "+HD_TC[HD.tc].tgt+" s). ";
    return true;
  }
  HD.left={n:HD.sans.length+1,san:san,expect:kids.map(k=>k.s)};
  HD.bank=hdBank();HD.node=null;
  HD.msg="You left the book with "+san+(HD.left.expect.length?" (book: "+HD.left.expect.join(" / ")+"). ":". ");
  return false;
}
function hdBookOpp(uci){
  if(HD.mode!=="learn"||HD.node===null)return;
  const hit=HD.nodes[HD.node].h.map(i=>HD.nodes[i]).find(k=>k.u===uci);
  if(hit){
    HD.node=hit.i;
    if(!HD.nodes[HD.node].h.length){HD.node=null;HD.endBook=true;HD.bank=hdBank();HD.msg+="End of the line: you played all your book moves. ";}
    return;
  }
  HD.oppOut={n:HD.sans.length,san:HD.sans[HD.sans.length-1]};
  HD.bank=hdBank();HD.node=null;HD.msg+="The coach left your book. ";
}

// ------------------------------------------------------------ moves
function hdTap(name){
  if(HD.busy||HD.over)return;
  const sq=parseFEN(S.fen);
  if(S.sel&&S.legal[S.sel]&&S.legal[S.sel].includes(name)){hdMove(S.sel,name);return;}
  if(isMine(S.me,sq[name])){S.sel=name;S.targets=S.legal[name]||[];}else{S.sel=null;S.targets=[];}
  render();
}
async function hdMove(from,to){
  const gen=HD.gen;
  const piece=parseFEN(S.fen)[from];
  let uci=from+to;
  if(piece&&piece.toLowerCase()==="p"&&(to[1]==="8"||to[1]==="1"))uci+="q";
  S.sel=null;S.targets=[];HD.busy=true;S.mode="hardbusy";
  const spent=hdNow()-HD.mineStart;
  hdSwitch();
  setStatus("Coach is thinking...");
  let st;try{st=await api("/api/coach/move",{id:HD.id,uci:uci});}catch(e){st={error:String(e)};}
  if(gen!==HD.gen||HD.over)return;
  if(st.error){
    hdSwitch();HD.mineStart=hdNow()-spent;HD.busy=false;S.mode="hard";
    setStatus("Error: "+st.error);render();return;
  }
  HD.msg="";
  const inBook=hdBookMine(uci,st.your_san,spent);
  HD.sans.push(st.your_san);
  HD.moves.push({n:HD.sans.length,san:st.your_san,ms:spent,book:inBook});
  S.fen=st.after_fen;S.last=[from,to];S.danger=[];S.mateSq=[];render();
  if(st.reply){HD.sans.push(st.reply.san);hdBookOpp(st.reply.uci);}
  hdBookUI();
  setTimeout(()=>{
    if(gen!==HD.gen||HD.over)return;
    hdApply(st);
    if(st.over){hdFinish(st);return;}
    HD.busy=false;S.mode="hard";
    hdSwitch();HD.mineStart=hdNow();
    setStatus(HD.msg+(st.reply?"Coach played "+st.reply.san+". ":"")+"Your move."+(st.chk?" You are in check!":""));
  },st.reply?300:0);
}
async function hdResign(){
  if(HD.over||!HD.id||HD.busy)return;
  const gen=HD.gen;
  let st;try{st=await api("/api/coach/resign",{id:HD.id});}catch(e){st={error:String(e)};}
  if(gen!==HD.gen||HD.over)return;
  if(st.error){setStatus("Error: "+st.error);return;}
  hdApply(st);hdFinish(st);
}
function hdQuit(){hdMenuView();}
function hdAgain(){hdStart(HD.colorSel,HD.opId);}

// ------------------------------------------------------------ end
function hdFlag(side){
  if(HD.over)return;
  const lost=side===HD.ml;
  const res=lost?(HD.ml==="w"?"0-1":"1-0"):(HD.ml==="w"?"1-0":"0-1");
  HD.over=true;if(HD.tick){clearInterval(HD.tick);HD.tick=null;}
  hdClockUI();
  hdShowEnd({result:res,reason:"time",score:lost?0:1});
}
function hdFinish(st){
  HD.over=true;if(HD.tick){clearInterval(HD.tick);HD.tick=null;}
  hdClockUI();
  const f=st.final||{result:"*",reason:"",score:0.5};
  hdShowEnd({result:f.result,reason:f.reason,score:f.score,pgn:f.pgn});
}
function hdPgn(result){
  const me="SearchingForAnUnusedName",co="Coach";
  let t='[Event "ChessLab Hard Training"]\n[White "'+(HD.ml==="w"?me:co)+'"]\n[Black "'+(HD.ml==="w"?co:me)+'"]\n[Result "'+result+'"]\n\n';
  HD.sans.forEach((s,i)=>{t+=(i%2?"":(i/2+1)+". ")+s+" ";});
  return t+result+"\n";
}
function hdShowEnd(f){
  S.mode="hard_end";S.sel=null;S.targets=[];render();
  const tc=HD_TC[HD.tc];
  const title=f.score===1?"You won \u{1F3C6}":f.score===0?"You lost":"Draw \u{1F91D}";
  const res=f.result==="1/2-1/2"?"½-½":f.result;
  let h='<div class="card '+(f.score===1?"ok":f.score===0?"bad":"info")+'"><div class="bigres">'+res+'</div><div class="msg" style="text-align:center">'+title+'</div>'+
    '<div class="small" style="text-align:center">'+esc(f.reason||"")+"</div></div>";
  const mv=HD.moves;
  if(mv.length){
    const tot=mv.reduce((a,m)=>a+m.ms,0);
    h+='<div class="card"><b>Your time</b><div style="margin-top:6px">Used '+hdFmt(tc.min*60000-HD.clk[HD.ml])+" of "+tc.min+":00 &middot; "+mv.length+" moves &middot; average <b>"+hdSec(tot/mv.length)+"</b> per move</div>";
    const slow=mv.slice().sort((a,b)=>b.ms-a.ms).slice(0,3);
    h+='<div class="small" style="margin-top:6px">Slowest: '+slow.map(m=>esc(hdLab(m.n,m.san))+" "+hdSec(m.ms)+(m.book?" (book)":"")).join(" &middot; ")+"</div></div>";
  }
  if(HD.mode==="learn"){
    const bm=HD.bookMs,tgt=tc.tgt*1000;
    let c="<b>Opening speed &middot; "+esc(HD.op.name)+"</b><div style='margin-top:6px'>";
    if(bm.length){
      const ok=bm.filter(x=>x<=tgt).length,avg=bm.reduce((a,b)=>a+b,0)/bm.length;
      const over=bm.reduce((a,x)=>a+Math.max(0,x-tgt),0);
      c+="Book moves: <b>"+bm.length+"</b> &middot; average <b>"+hdSec(avg)+"</b> &middot; within "+tc.tgt+" s: <b>"+ok+"/"+bm.length+"</b>";
      if(over>0)c+="<br>Time lost above the target: <b>"+hdSec(over)+"</b>";
    }else c+="You did not play any book move.";
    c+="</div>";
    if(HD.left)c+='<div class="small" style="margin-top:6px">You left the book at '+esc(hdLab(HD.left.n,HD.left.san))+(HD.left.expect.length?". Book move: "+esc(HD.left.expect.join(" / ")):"")+".</div>";
    else if(HD.oppOut)c+='<div class="small" style="margin-top:6px">The coach left your book at '+esc(hdLab(HD.oppOut.n,HD.oppOut.san))+" (not your mistake).</div>";
    else if(HD.endBook)c+='<div class="small" style="margin-top:6px">You played the whole line.</div>';
    if(HD.bank!==null)c+='<div style="margin-top:6px">Clock when the book ended: <b>'+(HD.bank>=0?"+":"-")+hdSec(Math.abs(HD.bank))+"</b> "+(HD.bank>=0?"ahead of":"behind")+" the coach.</div>";
    h+='<div class="card">'+c+"</div>";
  }
  h+='<div class="row"><button id="hdRv" disabled onclick="hdOpenReview()">Open review</button><button class="pri" onclick="hdAgain()">Play again</button></div>'+
     '<div class="row"><button onclick="hdMenuView()">Menu</button></div>';
  hdBody(h);
  setStatus(res+(f.reason?" · "+f.reason:""));
  hdAnalyze(f.pgn||hdPgn(f.result));
}
async function hdAnalyze(pgn){
  const gen=HD.gen;
  let r;try{r=await api("/api/review/start",{text:pgn});}catch(e){r={error:String(e)};}
  if(r.error||gen!==HD.gen)return;
  HD.rid=r.id;
  HD.poll=setInterval(async()=>{
    let s;try{s=await api("/api/review/status",{id:HD.rid});}catch(e){return;}
    if(gen!==HD.gen){hdPollStop();return;}
    if(s.status==="error"||s.error){hdPollStop();return;}
    if(s.status==="done"){hdPollStop();const b=$("hdRv");if(b)b.disabled=false;}
  },1500);
}
async function hdOpenReview(){
  if(!HD.rid)return;
  hdPollStop();show("hdw",false);show("rvw",true);show("rvIn",false);show("rvMain",true);
  R.id=HD.rid;await rvLoad();
}
