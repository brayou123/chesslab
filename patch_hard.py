# Wires Hard Training into ChessLab: run inside ~/chesslab (needs hard.js next to app.py)
import re, sys
p = "app.py"
s = open(p, encoding="utf-8").read()
if "hdOpen" in s:
    print("already patched")
    sys.exit(0)

def sub(old, new, count=1, regex=False):
    global s
    n = len(re.findall(old, s)) if regex else s.count(old)
    if n < 1:
        print("FAILED: marker not found:", old[:60])
        sys.exit(1)
    s = re.sub(old, new, s, count=count) if regex else s.replace(old, new, count if count else -1)

# 1. serve hard.js
sub('        elif self.path.startswith("/rep.js"):',
    '        elif self.path.startswith("/hard.js"):\n'
    '            self.reply(open(os.path.join(BASE, "hard.js"), encoding="utf-8").read(), "application/javascript")\n'
    '        elif self.path.startswith("/rep.js"):')
# 2. Study button
sub(r'(<button class="mbtn" id="sPlay">.*?</button>\n)',
    r'\1    <button class="mbtn" id="sHard">&#9201; Hard Training<small>Timed games: Rapid 10, Blitz 3, Bullet 1. Play or learn speed with your opening book</small></button>\n',
    regex=True)
# 3. container
sub('<div id="opw" class="hidden"><div id="opBody"></div></div>',
    '<div id="opw" class="hidden"><div id="opBody"></div></div>\n    <div id="hdw" class="hidden"><div id="hdBody"></div></div>')
# 4. tap routing
sub('  if(S.mode==="rep")return rpTap(name);', '  if(S.mode==="rep")return rpTap(name);\n  if(S.mode==="hard")return hdTap(name);')
# 5. hide + stop everywhere opw is hidden (goHome and openMode)
sub('show("opw",false);', 'show("opw",false);show("hdw",false);if(typeof hdStop==="function")hdStop();', count=0)
# 6. open mode
sub('  else if(m==="prise")startPrise();',
    '  else if(m==="hard"){show("train",false);show("viz",false);show("ptop",false);hdOpen();}\n  else if(m==="prise")startPrise();')
# 7. button handler
sub('$("sOpen").onclick=()=>openMode("openings");', '$("sOpen").onclick=()=>openMode("openings");\n$("sHard").onclick=()=>openMode("hard");')
# 8. script tag
sub('<script src="/rep.js"></script>', '<script src="/rep.js"></script>\n<script src="/hard.js"></script>')
open(p, "w", encoding="utf-8").write(s)
print("patched OK")
