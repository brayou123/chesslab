// ChessLab Strategic Lab. Shares the existing board and tap handler.
const STR={task:null,theme:"all",choice:null,answered:false,loading:false};

const STR_THEME_LABELS={
  all:"All exercises",
  outpost:"Knight outposts",
  weak_square:"Weak squares",
  rook_file:"Open files",
  piece_activity:"Piece improvement"
};

function strText(id,value){const el=$(id);if(el)el.textContent=value||"";}
function strShow(id,on){const el=$(id);if(el)el.classList.toggle("hidden",!on);}
function strStats(st){
  if(!st){strText("sStats","");return;}
  const t=STR.theme==="all"?st.total:(st.themes?.[STR.theme]?.total||0);
  const m=STR.theme==="all"?st.mastered:(st.themes?.[STR.theme]?.mastered||0);
  strText("sStats",`Exercise bank: ${t} positions-based drills · Mastered: ${m}/${t}`);
}
function strResetBoard(){
  S.sel=null;S.targets=[];S.last=null;S.badge=null;S.hintSq=null;S.danger=[];S.arrows=[];
  S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];S.hideLbl=false;
}
function strategyStop(){STR.loading=false;STR.task=null;STR.choice=null;STR.answered=false;}

async function strategyStart(){
  strategyStop();
  STR.theme=$("sTheme")?$("sTheme").value:"all";
  strShow("strat",true);strShow("train",false);strShow("viz",false);strShow("ptop",false);
  strShow("sHintBox",false);strShow("sFeedback",false);
  await strategyNext();
}

async function strategyNext(){
  if(STR.loading)return;
  STR.loading=true;STR.choice=null;STR.answered=false;
  strShow("sFeedback",false);strShow("sHintBox",false);
  strText("sPrompt","Finding a position...");
  strText("sSubtitle","");strText("sSelected","No choice yet");
  strShow("sCheck",true);$("sCheck").disabled=true;
  let p;
  try{p=await api("/api/strategy/next",{theme:STR.theme});}
  catch(e){p={error:String(e)};}
  STR.loading=false;
  if(p.error){strText("sPrompt","Error: "+p.error);setStatus("Strategic Lab could not load a position.");return;}
  strStats(p.stats);
  if(p.done){
    STR.task=null;S.mode="idle";S.fen="8/8/8/8/8/8/8/8 w - - 0 1";S.legal={};strResetBoard();render();
    strText("sPrompt",p.message||"No exercises are available in this theme yet.");
    strText("sSubtitle","Change the theme to continue practising another strategic concept.");
    strShow("sCheck",false);strShow("sHint",false);strShow("sNext",false);
    setStatus("Strategic Lab set complete.");return;
  }
  STR.task=p;
  S.mode="strategy";S.fen=p.fen;S.me=p.me;S.legal=p.legal||{};strResetBoard();
  S.targets=p.targets||[];
  render();
  strText("sPrompt",p.prompt);
  strText("sSubtitle",p.subtitle||"");
  strText("sSelected","No choice yet");
  strShow("sHint",true);strShow("sNext",true);strShow("sCheck",true);
  $("sCheck").disabled=true;
  setStatus((p.me==="white"?"White":"Black")+" to move · Tap the board to answer.");
}

function strategyTap(name){
  const p=STR.task;
  if(!p||STR.answered||STR.loading)return;
  if(p.kind==="outpost"||p.kind==="piece_activity"){
    const from=p.piece_square;
    const destinations=(p.candidates||[]).map(c=>c.to);
    if(!STR.choice){
      if(name===from){S.sel=from;S.targets=destinations;setStatus("Now tap one of the highlighted destination squares.");}
      else if(S.sel===from&&destinations.includes(name)){
        STR.choice=from+name;S.last=[from,name];S.sel=null;S.targets=[name];
        strText("sSelected","Selected move: "+from+"–"+name);$("sCheck").disabled=false;
        setStatus("Move selected. Press Check choice to see the explanation.");
      }else if(destinations.includes(name)){
        STR.choice=from+name;S.last=[from,name];S.sel=null;S.targets=[name];
        strText("sSelected","Selected move: "+from+"–"+name);$("sCheck").disabled=false;
        setStatus("Move selected. Press Check choice.");
      }else{
        S.sel=null;S.targets=destinations;setStatus("Select the "+p.piece.toLowerCase()+" on "+from+", then choose a highlighted square.");
      }
    }
  }else{
    const candidates=(p.candidates||[]).map(c=>c.square);
    if(candidates.includes(name)){
      STR.choice=p.kind==="file"?name[0]:name;
      S.sel=name;S.picked=[name];S.targets=candidates;
      strText("sSelected",p.kind==="file"?"Selected file: "+name[0].toUpperCase():"Selected square: "+name);
      $("sCheck").disabled=false;
      setStatus("Choice selected. Press Check choice to see the practical explanation.");
    }
  }
  render();
}

function strLine(parent,text,cls){
  const d=document.createElement("div");d.className=cls||"";d.textContent=text;parent.appendChild(d);
}

async function strategyCheck(){
  const p=STR.task;
  if(!p||!STR.choice||STR.answered)return;
  $("sCheck").disabled=true;strText("sSelected","Checking your choice...");
  let r;
  try{r=await api("/api/strategy/answer",{task_id:p.id,choice:STR.choice});}
  catch(e){r={error:String(e)};}
  if(r.error){strText("sSelected",r.error);$("sCheck").disabled=false;return;}
  STR.answered=true;
  const card=$("sFeedback");card.innerHTML="";card.className="card "+(r.correct?"ok":"bad");
  strLine(card,r.correct?"Good positional judgment.":"Not the strongest choice this time.","msg");
  strLine(card,"Your choice: "+r.selected+(r.correct?" · Accepted":""),"small");
  if(!r.correct)strLine(card,"Best choice: "+r.answer,"small");
  strLine(card,"Why: "+r.chosen_reason,"");
  strLine(card,r.explanation,"");
  strLine(card,"Practical plan: "+r.plan,"");
  strLine(card,"Principle: "+r.principle,"small");
  strShow("sFeedback",true);strShow("sHintBox",false);
  strStats(r.stats);
  strShow("sCheck",false);
  strText("sSelected",r.correct?"Mastered this exercise.":"Study the explanation, then continue.");
  S.good=[];S.miss=[];S.wrongSq=[];
  if(p.kind==="outpost"||p.kind==="piece_activity"){
    const correctTo=r.answer_to;
    S.targets=correctTo?[correctTo]:[];
    S.last=correctTo?[p.piece_square,correctTo]:null;
    S.sel=null;
  }else if(p.kind==="square"){
    S.good=[r.answer];S.targets=[r.answer];
  }else{
    const correctFile=String(r.answer||"").charAt(0)+"4";
    S.good=[correctFile];S.targets=[correctFile];
  }
  render();
  strShow("sNext",true);$("sNext").textContent="Next exercise →";
  setStatus("Explanation displayed. Read the plan before moving on.");
}

async function strategyHint(){
  const p=STR.task;if(!p||STR.answered)return;
  let r;
  try{r=await api("/api/strategy/hint",{task_id:p.id});}
  catch(e){r={error:String(e)};}
  strText("sHintText",r.hint||r.error||"No hint available.");
  strShow("sHintBox",true);
}

if($("sTheme"))$("sTheme").onchange=()=>{STR.theme=$("sTheme").value;strategyNext();};
if($("sCheck"))$("sCheck").onclick=strategyCheck;
if($("sHint"))$("sHint").onclick=strategyHint;
if($("sNext"))$("sNext").onclick=strategyNext;
