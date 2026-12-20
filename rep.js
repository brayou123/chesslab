// ChessLab: Openings (loaded after coach.js)
const RP={list:null,op:null,nodes:[],lines:{},prog:{lines:{},nodes:{}},now:0,lid:null,idx:0,auto:null,dr:null,tok:0,queue:[],cmp:[]};
const RP_KIND={main:"Main line",side:"Side line",trap:"Trap",deviation:"Deviation",transposition:"Transposition"};
const RP_ORDER=["main","side","trap","deviation","transposition"];
const RP_PIECE={p:"pawn",n:"knight",b:"bishop",r:"rook",q:"queen",k:"king"};

function rpKill(keepAuto){RP.tok++;RP.dr=null;if(!keepAuto&&RP.auto){clearInterval(RP.auto);RP.auto=null;}}
function rpStop(){rpKill(false);}
function rpBody(h){$("opBody").innerHTML=h;}
function rpBoard(on){show("bw",on);show("status",on);}
function rpReset(){S.mode="rep_idle";S.arrows=[];S.danger=[];S.mateSq=[];S.last=null;S.sel=null;S.targets=[];S.hintSq=null;S.good=[];S.wrongSq=[];S.miss=[];S.picked=[];}
function rpBackStudy(){rpStop();show("opw",false);openStudy();}

async function rpOpen(){
  rpStop();rpReset();rpBoard(false);show("opw",true);RP.op=null;
  rpBody('<div class="small">Loading...</div>');
  let r;try{r=await api("/api/rep/list",{});}catch(e){r={error:String(e)};}
  if(r.error){rpBody('<div class="card bad">'+esc(r.error)+"</div>");return;}
  RP.list=r;rpListView();
}

function rpListView(){
  rpStop();rpReset();rpBoard(false);
  let h='<div class="row"><button class="sm" onclick="rpBackStudy()">&#9664; Study</button></div><div class="msg" style="font-size:22px;margin:10px 4px 2px">Openings</div><div class="small" style="margin:0 4px">Learn, practise and memorise your repertoire</div>';
  (RP.list.errors||[]).forEach(e=>{h+='<div class="card bad small">File problem: '+esc(e)+"</div>";});
  ["white","black"].forEach(col=>{
    h+='<div class="small" style="margin:16px 4px 0">'+(col==="white"?"As White":"As Black")+"</div>";
    RP.list.openings.filter(o=>o.color===col).forEach(o=>{
      if(o.ready){
        const s=o.stats;
        h+='<button class="mbtn" onclick="rpOpenOp(\''+o.id+'\')">'+(col==="white"?"&#9812; ":"&#9818; ")+esc(o.name)+"<small>"+s.lines+" lines &middot; "+s.new+" new &middot; "+s.due+" due &middot; "+s.learned+" learned"+(o.broken?" &middot; "+o.broken+" skipped (illegal)":"")+"</small></button>";
      }else{
        h+='<button class="mbtn dim" disabled>'+esc(o.name)+"<small>Coming: "+esc((o.subs||[]).join(", "))+"</small></button>";
      }
    });
  });
  rpBody(h);
}

async function rpOpenOp(id){
  rpStop();rpReset();rpBoard(false);rpBody('<div class="small">Loading...</div>');
  let r;try{r=await api("/api/rep/open",{id:id});}catch(e){r={error:String(e)};}
  if(r.error){rpBody('<div class="card bad">'+esc(r.error)+"</div>");return;}
  RP.op=r;RP.nodes=r.nodes;RP.prog=r.progress;RP.now=r.now;
  RP.nodes[0].d=0;for(let i=1;i<RP.nodes.length;i++)RP.nodes[i].d=RP.nodes[RP.nodes[i].p].d+1;
  RP.lines={};r.lines.forEach(l=>{RP.lines[l.id]=l;});
  rpHomeView();
}

function rpLab(i){const n=RP.nodes[i];if(!n.s)return"Start";const d=n.d;return d%2?((d+1)/2)+"."+n.s:(d/2)+"..."+n.s;}
function rpStat(lid){
  const p=RP.prog.lines[lid];
  if(!p||p.box===null||p.box===undefined)return["New","new"];
  if(p.due<=RP.now)return["Due","due"];
  if(p.box>=4)return["Mastered","ok"];
  return["Learning","lrn"];
}
function rpDueLines(){return RP.op.lines.filter(l=>rpStat(l.id)[1]==="due");}
function rpWeakNodes(){const out=[];RP.nodes.forEach((n,i)=>{const p=RP.prog.nodes[i];if(i>0&&n.m&&p&&p.weak)out.push(i);});return out;}
function rpLineOf(nid){return RP.op.lines.find(l=>l.path.includes(nid));}
function rpSnip(t,n){t=t||"";return t.length>n?t.slice(0,n-1)+"…":t;}

function rpLineCard(l){
  const st=rpStat(l.id);
  return '<div class="card"><div><b>'+esc(l.name)+'</b></div><div style="margin-top:5px"><span class="tg k-'+l.kind+'">'+RP_KIND[l.kind]+"</span>"+l.tags.map(t=>'<span class="tg">'+esc(t)+"</span>").join("")+'<span class="tg s-'+st[1]+'">'+st[0]+"</span></div>"+
    '<div class="small" style="margin:6px 0">'+esc(l.summary)+"</div>"+
    '<div class="row"><button class="sm" onclick="rpLearn(\''+l.id+'\',0)">Learn</button><button class="sm" onclick="rpGo(\''+l.id+'\',0,false)">Practice</button><button class="sm pri" onclick="rpGo(\''+l.id+'\',0,true)">Test</button></div></div>';
}

function rpHomeView(){
  rpStop();rpReset();rpBoard(false);show("opw",true);
  const o=RP.op,st=o.stats,due=rpDueLines().length,weak=rpWeakNodes().length;
  const idea=(o.text.idea||"").split("\n").filter(x=>x.trim());
  let h='<div class="row"><button class="sm" onclick="rpListView()">&#9664; Openings</button></div>';
  h+='<div class="card info"><div class="msg">'+esc(o.name)+" ("+o.color+")</div>"+(idea[0]?'<div class="small" style="line-height:1.55">'+esc(idea[0])+"</div>":"")+
     '<div style="margin-top:8px" class="small">'+st.lines+" lines &middot; "+st.new+" new &middot; "+st.due+" due &middot; "+st.learned+" learned &middot; "+weak+" weak moves</div></div>";
  h+='<div class="row"><button class="pri" onclick="rpReviewDue()"'+(due?"":" disabled")+">Review due ("+due+')</button><button onclick="rpWeak()"'+(weak?"":" disabled")+">Weak spots ("+weak+")</button></div>";
  h+='<div class="row"><button onclick="rpFree()">Practice all lines (opponent varies)</button></div>';
  h+='<div class="row"><button onclick="rpGuide()">Strategy guide</button><button onclick="rpCompare()">Compare lines</button><button onclick="rpThemes()">Puzzles</button></div>';
  if(o.broken.length){h+='<div class="card bad small"><b>'+o.broken.length+" line(s) skipped because a move is illegal:</b><br>"+o.broken.map(b=>esc(b.name)+": "+esc(b.error)).join("<br>")+"</div>";}
  RP_ORDER.forEach(k=>{
    const ls=o.lines.filter(l=>l.kind===k);if(!ls.length)return;
    h+='<div class="small" style="margin:16px 4px 0">'+RP_KIND[k]+"s</div>"+ls.map(rpLineCard).join("");
  });
  const keys=[];RP.nodes.forEach((n,i)=>{if(n.k.includes("key")){const l=rpLineOf(i);if(l)keys.push([i,l]);}});
  if(keys.length){
    h+='<details class="card"><summary><b>Key positions ('+keys.length+')</b> <span class="small">train from the position, not only from move 1</span></summary>'+
      keys.map(([i,l])=>'<div style="margin-top:10px"><b>'+esc(rpLab(i))+'</b> <span class="small">'+esc(l.name)+"</span><div class=\"small\">"+esc(rpSnip(RP.nodes[i].c,110))+'</div><div class="row"><button class="sm" onclick="rpGo(\''+l.id+"',"+l.path.indexOf(i)+',false)">Practice from here</button></div></div>').join("")+"</details>";
  }
  rpBody(h);
}

// ---------------------------------------------------------------- learn
function rpSetPos(nid){
  const n=RP.nodes[nid];S.fen=n.f;S.last=n.u?[n.u.slice(0,2),n.u.slice(2,4)]:null;
  S.sel=null;S.targets=[];S.hintSq=null;S.wrongSq=[];S.good=[];S.arrows=[];S.danger=[];S.mateSq=[];S.miss=[];
}
function rpFollow(nid){
  const l=rpLineOf(nid);if(!l)return;
  rpLearn(l.id,l.path.indexOf(nid)+1);
}
function rpLearn(lid,idx,keepAuto){
  rpKill(keepAuto);RP.lid=lid;
  const l=RP.lines[lid];RP.idx=Math.max(0,Math.min(l.path.length,idx));
  S.mode="rep";S.me=RP.op.color;
  const nid=RP.idx?l.path[RP.idx-1]:0,n=RP.nodes[nid];
  rpSetPos(nid);rpBoard(true);render();
  let card;
  if(!RP.idx){
    card='<div class="small">'+esc(RP_KIND[l.kind])+'</div><div class="msg">'+esc(l.name)+'</div><div>'+esc(l.summary)+"</div>"+(l.when?'<div class="small" style="margin-top:6px">'+esc(l.when)+"</div>":"")+'<div class="small" style="margin-top:6px">Press &#9654; to step through the line and read why each move is played.</div>';
    setStatus("Learn: "+l.name);
  }else{
    const who=n.m?"You":"Opponent";
    card='<div class="small">'+esc(l.name)+" &middot; move "+RP.idx+" of "+l.path.length+'</div><div class="msg">'+esc(rpLab(nid))+' <span class="small">'+who+"</span>"+(n.k.includes("key")?" &#9733;":"")+(n.k.includes("trap")?" &#9888;":"")+"</div><div>"+esc(n.c||"(no note on this move)")+"</div>";
    setStatus(rpLab(nid)+" · "+who);
  }
  let alt="";
  if(RP.idx){
    const sib=RP.nodes[n.p].h.filter(c=>c!==nid);
    if(sib.length){
      alt+='<div class="card"><b>'+(n.m?"You could also play here":"Black could also play here")+'</b>'+sib.map(c=>'<div style="margin-top:8px"><button class="sm" onclick="rpFollow('+c+')">'+esc(rpLab(c))+'</button> <span class="small">'+esc(rpSnip(RP.nodes[c].c,120))+"</span></div>").join("")+"</div>";
    }
  }
  const nxt=l.path[RP.idx];
  const more=RP.nodes[nid].h.filter(c=>c!==nxt);
  if(more.length&&nxt!==undefined){
    const mine=RP.nodes[more[0]].m;
    alt+='<div class="card"><b>'+(mine?"Other moves for you in this position":"Black may also reply")+'</b>'+more.map(c=>'<div style="margin-top:8px"><button class="sm" onclick="rpFollow('+c+')">'+esc(rpLab(c))+'</button> <span class="small">'+esc(rpSnip(RP.nodes[c].c,120))+"</span></div>").join("")+"</div>";
  }
  const end=RP.idx===l.path.length;
  let h='<div class="card info">'+card+(end?'<div class="small" style="margin-top:8px"><b>End of line.</b> Test yourself now.</div>':"")+"</div>";
  h+='<div class="row"><button onclick="rpLearn(\''+lid+"',0)\">&#9198;</button><button onclick=\"rpLearn('"+lid+"',"+(RP.idx-1)+')">&#9664;</button><button class="pri" onclick="rpLearn(\''+lid+"',"+(RP.idx+1)+')">&#9654;</button><button onclick="rpLearn(\''+lid+"',"+l.path.length+')">&#9197;</button></div>';
  h+='<div class="row"><button onclick="rpAuto()">'+(RP.auto?"Stop auto":"Auto-play")+'</button><button onclick="rpFlip()">Flip</button><button onclick="rpGo(\''+lid+"',"+RP.idx+',false)">Practice from here</button></div>';
  h+='<div class="row"><button class="pri" onclick="rpPlayOn()">Play on from here vs engine</button></div>';
  h+='<div class="row"><button class="pri" onclick="rpGo(\''+lid+"',0,true)\">Test this line</button><button onclick=\"rpHomeView()\">Back</button></div>"+alt;
  rpBody(h);
}
function rpAuto(){
  const l=RP.lines[RP.lid];
  if(RP.auto){clearInterval(RP.auto);RP.auto=null;rpLearn(RP.lid,RP.idx);return;}
  if(RP.idx>=l.path.length)rpLearn(RP.lid,0);
  RP.auto=setInterval(()=>{
    if(RP.idx>=l.path.length){clearInterval(RP.auto);RP.auto=null;rpLearn(RP.lid,RP.idx);return;}
    rpLearn(RP.lid,RP.idx+1,true);
  },2800);
  rpLearn(RP.lid,RP.idx,true);
}
function rpFlip(){S.me=S.me==="white"?"black":"white";render();}

// ---------------------------------------------------------------- drills (practice / memory test)
function rpGo(lid,start,test,extra){RP.queue=[];rpDrill(Object.assign({lid:lid,start:start,test:test},extra||{}));}
function rpFree(){RP.queue=[];rpDrill({lid:"",start:0,test:false,free:true});}
function rpReviewDue(){
  RP.queue=rpDueLines().map(l=>({lid:l.id,start:0,test:true}));
  rpNext();
}
function rpWeak(){
  RP.queue=[];
  rpWeakNodes().slice(0,12).forEach(i=>{const l=rpLineOf(i);if(l)RP.queue.push({lid:l.id,start:l.path.indexOf(i),test:false,stopAt:i});});
  rpNext();
}
function rpNext(){const sp=RP.queue.shift();if(sp)rpDrill(sp);else rpHomeView();}

function rpDrill(sp){
  rpKill();
  const l=sp.lid?RP.lines[sp.lid]:null;
  const d={sp:sp,lid:sp.lid||"",test:!!sp.test,free:!!sp.free,path:l?l.path:[],i:sp.start||0,cur:0,errs:[],oks:[],wr:0,hl:0,over:false,tok:RP.tok,wait:false,stopAt:sp.stopAt||null,done:false,full:!sp.free&&!(sp.start>0)&&!sp.stopAt,msg:"",mcls:"info"};
  d.cur=d.free?0:(d.i?d.path[d.i-1]:0);
  RP.dr=d;S.mode="rep";S.me=RP.op.color;
  rpSetPos(d.cur);rpBoard(true);render();
  d.msg=d.test?"<b>Memory test</b><br>No hints. Play your side of the line from memory.":"<b>Practice</b><br>Play your moves; the opponent answers"+(d.free?" with different lines each time.":" along this line.");
  rpDrillUI();rpStep();
}
function rpPos(d){return d.free?"depth "+RP.nodes[d.cur].d:"move "+Math.min(d.i+1,d.path.length)+" of "+d.path.length;}
function rpDrillUI(){
  const d=RP.dr;if(!d)return;
  const l=d.lid?RP.lines[d.lid]:null;
  let h='<div class="card '+d.mcls+'"><div class="small">'+esc(l?l.name:RP.op.name+": all lines")+" &middot; "+rpPos(d)+(d.test?" &middot; errors "+d.errs.length:"")+"</div><div style=\"margin-top:6px\">"+d.msg+"</div></div>";
  if(!d.test)h+='<div class="row"><button onclick="rpHint(1)">Hint</button><button onclick="rpHint(2)">Show move</button></div>';
  h+='<div class="row"><button onclick="rpQuit()">Quit</button></div>';
  rpBody(h);
}
function rpMsg(html,cls){const d=RP.dr;if(!d)return;d.msg=html;d.mcls=cls||"info";rpDrillUI();}
function rpQuit(){rpKill();RP.queue=[];rpHomeView();}

function rpApply(nid){
  const d=RP.dr;d.cur=nid;if(!d.free)d.i++;
  if(d.stopAt&&nid===d.stopAt)d.done=true;
  rpSetPos(nid);render();
}
async function rpStep(){
  const d=RP.dr;if(!d||d.over||d.tok!==RP.tok)return;
  const ch=RP.nodes[d.cur].h;
  if(d.done)return rpFinish();
  if(d.free){if(!ch.length)return rpFinish();}
  else if(d.i>=d.path.length)return rpFinish();
  const first=d.free?ch[0]:d.path[d.i];
  if(!RP.nodes[first].m){
    const pick=d.free?ch[Math.floor(Math.random()*ch.length)]:first;
    setStatus("Opponent is playing...");
    setTimeout(()=>{if(RP.dr!==d||d.tok!==RP.tok)return;rpApply(pick);rpDrillUI();setTimeout(rpStep,300);},600);
    return;
  }
  S.sel=null;S.targets=[];d.wr=0;d.hl=0;
  let r;try{r=await api("/api/review/legal",{fen:RP.nodes[d.cur].f});}catch(e){r={legal:{}};}
  if(RP.dr!==d||d.tok!==RP.tok)return;
  S.legal=r.legal||{};d.wait=true;
  setStatus("Your move");rpDrillUI();
}
function rpExpected(d){return d.free?RP.nodes[d.cur].h[0]:d.path[d.i];}
function rpTap(name){
  const d=RP.dr;if(!d||!d.wait||d.over)return;
  const sq=parseFEN(S.fen);
  if(S.sel&&S.legal[S.sel]&&S.legal[S.sel].includes(name)){rpMove(S.sel,name);return;}
  if(isMine(S.me,sq[name])){S.sel=name;S.targets=S.legal[name]||[];}else{S.sel=null;S.targets=[];}
  render();
}
function rpMove(from,to){
  const d=RP.dr;if(!d)return;
  const pc=parseFEN(S.fen)[from];let uci=from+to;
  if(pc&&pc.toLowerCase()==="p"&&(to[1]==="8"||to[1]==="1"))uci+="q";
  d.wait=false;S.sel=null;S.targets=[];
  const ch=RP.nodes[d.cur].h,exp=rpExpected(d);
  const hit=ch.find(c=>RP.nodes[c].u===uci);
  if(hit!==undefined&&(d.free||hit===exp)){
    if(d.wr===0&&d.hl===0)d.oks.push(hit);
    rpApply(hit);S.good=[to];render();
    const n=RP.nodes[hit];
    if(d.test)rpMsg("&#10003; "+esc(rpLab(hit)),"ok");
    else rpMsg("&#10003; <b>"+esc(rpLab(hit))+"</b><br>"+esc(n.c||""),"ok");
    setTimeout(rpStep,d.test?450:900);
    return;
  }
  if(hit!==undefined){
    const l=rpLineOf(hit);
    d.wait=true;render();
    rpMsg("<b>"+esc(rpLab(hit))+"</b> is also in your repertoire"+(l?" (line: "+esc(l.name)+")":"")+", but this drill follows another line. Play the move of this line.","info");
    return;
  }
  d.wr++;if(!d.errs.includes(exp))d.errs.push(exp);
  S.wrongSq=[to];render();
  const en=RP.nodes[exp];
  if(d.test||d.wr>=3){
    rpReveal(exp,d.test?"&#10007; Forgotten: ":"The repertoire move is ");
    return;
  }
  d.wait=true;
  rpMsg("Not the repertoire move. Think about what this position needs"+(d.wr>=2?" — try Hint.":"."),"bad");
  setTimeout(()=>{if(RP.dr===d){S.wrongSq=[];render();}},700);
}
function rpArrow(nid){const u=RP.nodes[nid].u;S.arrows=[{a:{from:u.slice(0,2),to:u.slice(2,4),mine:true,n:1},op:1}];}
function rpReveal(nid,prefix){
  const d=RP.dr;const n=RP.nodes[nid];
  rpArrow(nid);render();
  rpMsg(prefix+"<b>"+esc(rpLab(nid))+"</b><br>"+esc(n.c||""),"bad");
  setTimeout(()=>{if(RP.dr!==d||d.tok!==RP.tok)return;rpApply(nid);rpStep();},d.test?2200:2600);
}
function rpHint(level){
  const d=RP.dr;if(!d||!d.wait||d.test)return;
  const exp=rpExpected(d),n=RP.nodes[exp];
  d.hl=Math.max(d.hl,level);
  if(!d.errs.includes(exp))d.errs.push(exp);
  const from=n.u.slice(0,2),pc=parseFEN(S.fen)[from];
  if(level===1){
    S.hintSq=from;render();
    rpMsg("Hint: move the <b>"+(RP_PIECE[(pc||"p").toLowerCase()])+"</b> on "+from+".","info");
  }else{
    S.hintSq=from;rpArrow(exp);render();
    rpMsg("The move is <b>"+esc(rpLab(exp))+"</b>. Play it on the board.<br>"+esc(n.c||""),"info");
  }
}

async function rpFinish(){
  const d=RP.dr;if(!d||d.over)return;
  d.over=true;d.wait=false;S.arrows=[];S.hintSq=null;render();
  let rec=null;
  try{rec=await api("/api/rep/record",{op:RP.op.id,line:d.lid,errs:d.errs,oks:d.oks,mode:d.test?"test":"practice",full:d.full});}catch(e){rec=null;}
  const l=d.lid?RP.lines[d.lid]:null;
  const lastN=l?RP.nodes[l.path[l.path.length-1]]:null;
  let h="",cls="ok";
  if(!d.errs.length){
    h='<div class="msg">'+(d.test?"Remembered it all &#127942;":"Clean run &#10003;")+"</div>";
    if(d.test&&rec&&rec.line){const days=Math.round((rec.line.due-rec.now)/86400);h+='<div class="small">Next review in '+(days<1?"under a day":days+" day"+(days>1?"s":""))+".</div>";}
    if(lastN&&lastN.c&&!d.stopAt)h+='<div style="margin-top:8px"><b>Where this line leads:</b> '+esc(lastN.c)+"</div>";
  }else{
    cls="bad";
    h='<div class="msg">'+d.errs.length+" move"+(d.errs.length>1?"s":"")+" to review</div>"+d.errs.map(i=>'<div style="margin-top:8px"><b>'+esc(rpLab(i))+"</b><div class=\"small\">"+esc(RP.nodes[i].c||"")+"</div></div>").join("");
    if(d.test)h+='<div class="small" style="margin-top:8px">This line goes back to the start of the review cycle.</div>';
  }
  let btn='<div class="row"><button class="pri" onclick="rpDrill(RP.dr.sp)">Again</button>';
  if(d.errs.length&&!d.free){
    RP.spots=d.errs.map(i=>({lid:(rpLineOf(i)||{}).id||d.lid,start:Math.max(0,(rpLineOf(i)||{path:[]}).path.indexOf(i)),test:false,stopAt:i}));
    btn+='<button onclick="RP.queue=RP.spots.slice();rpNext()">Drill the forgotten spots</button>';
  }
  btn+="</div>";
  if(RP.queue.length)btn+='<div class="row"><button class="pri" onclick="rpNext()">Next &#10140; ('+RP.queue.length+' left)</button></div>';
  btn+='<div class="row"><button onclick="rpOpenOp(\''+RP.op.id+'\')">Back to '+esc(RP.op.name)+"</button></div>";
  setStatus(d.errs.length?"Review the marked moves":"Done");
  rpBody('<div class="card '+cls+'">'+h+"</div>"+btn);
}

// ---------------------------------------------------------------- compare / guide / themes
function rpCompare(){
  rpStop();rpBoard(false);
  const o=RP.op,sel=RP.cmp.filter(id=>RP.lines[id]);RP.cmp=sel;
  let h='<div class="row"><button class="sm" onclick="rpHomeView()">&#9664; Back</button></div><div class="msg" style="margin:10px 4px">Compare lines</div><div class="small" style="margin:0 4px 8px">Tap up to 3 lines.</div><div>';
  h+=o.lines.map(l=>'<button class="sm'+(sel.includes(l.id)?" sel":"")+'" style="margin:3px" onclick="rpCmpToggle(\''+l.id+'\')">'+esc(l.name)+"</button>").join("")+"</div>";
  if(sel.length>=2){
    const ls=sel.map(id=>RP.lines[id]);
    const rows=[["Type",l=>RP_KIND[l.kind]],["Style",l=>l.tags.join(", ")||"-"],["Depth",l=>Math.ceil(l.plies/2)+" moves"],["Idea",l=>l.summary],["Choose it when",l=>l.when||"-"],["Status",l=>rpStat(l.id)[0]]];
    h+='<div class="card" style="overflow-x:auto"><table class="cmp"><tr><th></th>'+ls.map(l=>"<th>"+esc(l.name)+"</th>").join("")+"</tr>"+rows.map(r=>"<tr><td><b>"+r[0]+"</b></td>"+ls.map(l=>"<td>"+esc(r[1](l))+"</td>").join("")+"</tr>").join("")+"</table></div>";
  }
  rpBody(h);
}
function rpCmpToggle(id){
  const i=RP.cmp.indexOf(id);
  if(i>=0)RP.cmp.splice(i,1);else{RP.cmp.push(id);if(RP.cmp.length>3)RP.cmp.shift();}
  rpCompare();
}
function rpGuide(){
  rpStop();rpBoard(false);
  const o=RP.op;
  const sec=(t,arr)=>arr&&arr.length?'<div class="card"><div class="msg">'+t+"</div><ul style=\"margin:6px 0 0 18px;padding:0\">"+arr.map(x=>"<li style=\"margin-bottom:6px\">"+esc(x)+"</li>").join("")+"</ul></div>":"";
  let h='<div class="row"><button class="sm" onclick="rpHomeView()">&#9664; Back</button></div><div class="msg" style="margin:10px 4px">'+esc(o.name)+": strategy guide</div>";
  h+='<div class="card info">'+(o.text.idea||"").split("\n").filter(x=>x.trim()).map(x=>'<p style="margin:0 0 8px">'+esc(x)+"</p>").join("")+"</div>";
  h+=sec("Plans",o.lists.plans)+sec("Pawn structures",o.lists.structure)+sec("Key squares",o.lists.keysquares)+sec("Typical endgames",o.lists.endgames)+sec("Common mistakes",o.lists.mistakes)+sec("Tactical motifs",o.lists.motifs);
  rpBody(h);
}
function rpThemes(){
  rpStop();rpBoard(false);
  const o=RP.op;
  let h='<div class="row"><button class="sm" onclick="rpHomeView()">&#9664; Back</button></div><div class="msg" style="margin:10px 4px">Puzzles for this opening</div><div class="small" style="margin:0 4px">Lichess puzzle sets that train the same patterns. Opens lichess.org in your browser.</div>';
  h+=o.themes.map(t=>'<div class="card"><a href="https://lichess.org/training/'+encodeURIComponent(t.key)+'" target="_blank" rel="noopener"><b>'+esc(t.label)+"</b></a><div class=\"small\">"+esc(t.why)+"</div></div>").join("");
  rpBody(h);
}

// play the game on from the position shown in Learn: the coach judges every move, names the opening, explains mistakes
function rpPlayOn(){
  const l=RP.lines[RP.lid];if(!l)return;
  const nid=RP.idx?l.path[RP.idx-1]:0;
  const fen=RP.nodes[nid].f,col=RP.op.color;
  rpStop();show("opw",false);
  trStartFrom(fen,col);
}
