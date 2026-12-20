src = open("app.py", encoding="utf-8").read()

def rep(a, b, count=1):
    global src
    assert src.count(a) == count, ("PATCH FAILED, not found/unique:", a[:70])
    src = src.replace(a, b)

rep("from taunts import roast, praise\n", "from taunts import roast, praise\nimport vision\n")
rep('def answer(key, uci, level="strong"):', 'def answer(key, uci, level="strong", retry=False):')
rep('    record(key, ok)\n    reply = choose_reply(infos, me, level) if ok and infos else None',
    '    if not retry:\n        record(key, ok)\n    reply = choose_reply(infos, me, level) if ok and infos and not retry else None')
rep('out = answer(data["key"], data["uci"], data.get("level", "strong"))',
    'out = answer(data["key"], data["uci"], data.get("level", "strong"), data.get("retry", False))')
rep('            elif self.path == "/api/reveal":',
    '            elif self.path == "/api/prise":\n                out = vision.prise(DATA)\n            elif self.path == "/api/reveal":')
rep('''        else:
            self.reply(PAGE, "text/html")''', '''        elif self.path.startswith("/vision.js"):
            self.reply(open(os.path.join(BASE, "vision.js"), encoding="utf-8").read(), "application/javascript")
        else:
            self.reply(PAGE, "text/html")''')

rep(".hidden{display:none}\n</style>", """.hidden{display:none}
.sq.pick{box-shadow:inset 0 0 0 100px rgba(255,235,59,.6)}
.sq.goodsq{box-shadow:inset 0 0 0 100px rgba(63,178,127,.65)}
.sq.wrongsq{box-shadow:inset 0 0 0 100px rgba(229,83,75,.7)}
.sq.misssq{outline:4px solid #ffb020;outline-offset:-4px}
.mbtn{display:block;width:100%;text-align:left;margin-top:10px;padding:16px 14px;font-size:17px}
.mbtn small{display:block;font-weight:400;color:var(--mut);font-size:13px;margin-top:3px}
.soon{color:var(--mut);font-size:14px;margin:14px 4px;line-height:1.7}
button.sm{flex:0 0 auto;padding:8px 14px;font-size:14px}
#vq{font-size:15px;margin-top:8px;color:var(--mut)}
@keyframes drawl{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes fadein{from{opacity:0}to{opacity:1}}
.an line{stroke-dasharray:1;stroke-dashoffset:1;animation:drawl .45s ease-out forwards}
.an polygon,.an circle,.an text{opacity:0;animation:fadein .25s ease-out .35s forwards}
</style>""")

a = src.index('<div class="wrap">')
b = src.index('<script>\n// ---pure---')
new_body = '''<div class="wrap">
  <div id="hdr" class="top hidden"><button id="bHome" class="sm">&#9664; Menu</button><span id="st"></span></div>
  <div id="home">
    <div class="msg" style="font-size:22px;margin:14px 4px 4px">ChessLab</div>
    <div class="small" style="margin:0 4px">Pick a training mode</div>
    <button class="mbtn" id="mRescue">&#9876; Blunder Rescue<small>Your own mistakes, spaced repetition</small></button>
    <button class="mbtn" id="mPrise">&#128065; Vision: En prise<small>Spot every hanging piece on your own game positions</small></button>
    <button class="mbtn" id="mCoords">&#9638; Vision: Squares<small>30 seconds, find the named square fast</small></button>
    <div class="soon">Coming soon: Mates &amp; Tactics, Openings &amp; Traps, Convert-the-Win sets, Woodpecker sets, My Profile.</div>
  </div>
  <div id="stage" class="hidden">
    <div id="ptop"><div class="top"><span>Session <b id="sc">0/0</b> &middot; Converted <b id="cv">0</b></span></div>
    <div class="top"><span>Opponent (tap to change): <b id="lv" class="lv">Strong</b></span></div></div>
    <div id="status">Loading...</div>
    <div id="bw"><div id="board"></div><svg id="arrows" viewBox="0 0 8 8" preserveAspectRatio="none"></svg></div>
    <div id="train">
      <div id="ctl" class="row"><button id="bHint">Hint</button><button id="bSkip">Skip</button></div>
      <div id="ctl2" class="row hidden"><button id="bShow">Show best move</button><button id="bStop">Stop here</button></div>
      <div id="result" class="card hidden"></div>
      <div id="rev" class="hidden">
        <div class="card info"><div id="cap"></div><div id="note"></div></div>
        <div class="row"><button id="rPrev">&#9664;</button><button id="rPlay" class="pri">&#9654; Play</button><button id="rNext">&#9654;&#9654;</button><button id="rSpeed">Normal</button></div>
      </div>
      <div id="opts" class="hidden"></div>
      <div id="after" class="hidden">
        <div class="row"><button id="bRetry" class="pri">&#8635; Try again</button></div>
        <div class="row"><button id="bBest">Best line</button><button id="bOpt">Options</button><button id="bPun">Punishment</button></div>
        <div class="row"><button id="bNext">Next &#10140;</button></div>
      </div>
    </div>
    <div id="viz" class="hidden">
      <div class="card info"><div class="msg" id="vhead"></div><div id="vq"></div></div>
      <div class="row"><button id="bV1">Done</button><button id="bV2">Skip</button></div>
      <div id="vres" class="card hidden"></div>
    </div>
  </div>
</div>
'''
src = src[:a] + new_body + src[b:]

rep("function arrowSvg(me,a,op){", "function arrowSvg(me,a,op,anim){")
rep("""  return '<g opacity="'+op+'"><line x1=""", """  return '<g class="'+(anim?"an":"")+'" opacity="'+op+'"><line pathLength="1" x1=""")
rep("conv:0,contN:0};", "conv:0,contN:0,rtimer:null,retry:false,streak:0,picked:[],good:[],miss:[],wrongSq:[],hideLbl:false};")
rep("    if(i%8===0){const l=", "    if(!S.hideLbl&&i%8===0){const l=")
rep("    if(i>=56){const l=", "    if(!S.hideLbl&&i>=56){const l=")
rep("    if(S.danger.includes(name))d.classList.add(\"danger\");",
    "    if(S.danger.includes(name))d.classList.add(\"danger\");\n"
    "    if(S.picked.includes(name))d.classList.add(\"pick\");\n"
    "    if(S.good.includes(name))d.classList.add(\"goodsq\");\n"
    "    if(S.wrongSq.includes(name))d.classList.add(\"wrongsq\");\n"
    "    if(S.miss.includes(name))d.classList.add(\"misssq\");")
rep('function tap(name){\n  if(S.mode!=="solve"&&S.mode!=="cont")return;',
    'function tap(name){\n  if(S.mode==="prise")return priseTap(name);\n  if(S.mode==="coords")return coordTap(name);\n  if(S.mode!=="solve"&&S.mode!=="cont")return;')
rep('await api("/api/answer",{key:S.puz.key,uci:uci,level:LEVELS[lv]})', 'await api("/api/answer",{key:S.puz.key,uci:uci,level:LEVELS[lv],retry:S.retry})')
