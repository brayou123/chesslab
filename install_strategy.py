#!/usr/bin/env python3
"""Safely adds Strategic Lab to an existing ChessLab app.py.

Run from the ChessLab project directory after copying strategy.py and strategy.js here.
It refuses to write app.py if expected integration anchors are missing or duplicated.
"""
from __future__ import annotations

import datetime
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, "app.py")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"Safe patch stopped: anchor '{label}' matched {count} times (expected exactly 1).")
    return source.replace(old, new, 1)


def main() -> int:
    for filename in ("app.py", "strategy.py", "strategy.js"):
        if not os.path.isfile(os.path.join(ROOT, filename)):
            print(f"Missing {filename}. Copy all three files into: {ROOT}")
            return 2

    with open(APP, "r", encoding="utf-8") as handle:
        original = handle.read()
    updated = original

    try:
        updated = replace_once(
            updated,
            "import repertoire\n",
            "import repertoire\nimport strategy\n",
            "strategy import",
        )
        updated = replace_once(
            updated,
            '        elif self.path.startswith("/vision.js"):\n'
            '            self.reply(open(os.path.join(BASE, "vision.js"), encoding="utf-8").read(), "application/javascript")\n'
            '        else:\n',
            '        elif self.path.startswith("/vision.js"):\n'
            '            self.reply(open(os.path.join(BASE, "vision.js"), encoding="utf-8").read(), "application/javascript")\n'
            '        elif self.path.startswith("/strategy.js"):\n'
            '            self.reply(open(os.path.join(BASE, "strategy.js"), encoding="utf-8").read(), "application/javascript")\n'
            '        else:\n',
            "strategy javascript route",
        )
        updated = replace_once(
            updated,
            '            elif self.path == "/api/prise":\n'
            '                out = vision.prise(DATA)\n'
            '            elif self.path == "/api/reveal":\n',
            '            elif self.path == "/api/prise":\n'
            '                out = vision.prise(DATA)\n'
            '            elif self.path == "/api/strategy/next":\n'
            '                out = strategy.next_task(DATA, data.get("theme", "all"))\n'
            '            elif self.path == "/api/strategy/hint":\n'
            '                out = strategy.hint(DATA, data["task_id"])\n'
            '            elif self.path == "/api/strategy/answer":\n'
            '                out = strategy.answer(DATA, data["task_id"], data.get("choice", ""))\n'
            '            elif self.path == "/api/reveal":\n',
            "strategy API routes",
        )
        updated = replace_once(
            updated,
            '    <button class="mbtn" id="sPlay">&#9823; Play the Coach<small>A real game against an adaptive opponent, estimates your level</small></button>\n'
            '    <div class="small" style="margin:18px 4px 0">Coming soon</div>\n',
            '    <button class="mbtn" id="sPlay">&#9823; Play the Coach<small>A real game against an adaptive opponent, estimates your level</small></button>\n'
            '    <button class="mbtn" id="sStrategy">&#9813; Strategic Lab<small>Outposts, weak squares, rook files, and piece improvement</small></button>\n'
            '    <div class="small" style="margin:18px 4px 0">More study labs</div>\n',
            "Study menu button",
        )
        updated = replace_once(
            updated,
            '    <div id="viz" class="hidden">\n'
            '      <div class="card info"><div class="msg" id="vhead"></div><div id="vq"></div></div>\n'
            '      <div class="row"><button id="bV1">Done</button><button id="bV2">Skip</button></div>\n'
            '      <div id="vres" class="card hidden"></div>\n'
            '    </div>\n',
            '    <div id="viz" class="hidden">\n'
            '      <div class="card info"><div class="msg" id="vhead"></div><div id="vq"></div></div>\n'
            '      <div class="row"><button id="bV1">Done</button><button id="bV2">Skip</button></div>\n'
            '      <div id="vres" class="card hidden"></div>\n'
            '    </div>\n'
            '    <div id="strat" class="hidden">\n'
            '      <div class="card info">\n'
            '        <div class="msg">Strategic Lab</div>\n'
            '        <div class="small" style="line-height:1.5">Real positions from your analysed games. Every answer is followed by a practical explanation and a plan.</div>\n'
            '        <select id="sTheme" style="width:100%;margin-top:10px">\n'
            '          <option value="all">All exercises</option>\n'
            '          <option value="outpost">Knight outposts</option>\n'
            '          <option value="weak_square">Weak squares</option>\n'
            '          <option value="rook_file">Open files</option>\n'
            '          <option value="piece_activity">Piece improvement</option>\n'
            '        </select>\n'
            '        <div id="sStats" class="small" style="margin-top:8px"></div>\n'
            '      </div>\n'
            '      <div class="card info">\n'
            '        <div id="sPrompt" class="msg">Loading a position...</div>\n'
            '        <div id="sSubtitle" class="small"></div>\n'
            '        <div id="sSelected" class="small" style="margin-top:8px">No choice yet</div>\n'
            '      </div>\n'
            '      <div class="row"><button id="sHint">Hint</button><button id="sCheck" class="pri" disabled>Check choice</button><button id="sNext">Next exercise</button></div>\n'
            '      <div id="sHintBox" class="card info hidden"><div class="msg">Guiding hint</div><div id="sHintText"></div></div>\n'
            '      <div id="sFeedback" class="card hidden"></div>\n'
            '    </div>\n',
            "Strategic Lab view",
        )
        updated = replace_once(
            updated,
            '  if(S.mode==="prise")return priseTap(name);\n',
            '  if(S.mode==="strategy")return strategyTap(name);\n'
            '  if(S.mode==="prise")return priseTap(name);\n',
            "board tap dispatcher",
        )
        updated = replace_once(
            updated,
            '  stopPlay();if(typeof vstop==="function")vstop();if(typeof rvStop==="function")rvStop();if(typeof cpStop==="function")cpStop();if(typeof rpStop==="function")rpStop();show("opw",false);show("rvw",false);show("coachw",false);show("trw",false);show("studyHome",false);\n',
            '  stopPlay();if(typeof vstop==="function")vstop();if(typeof rvStop==="function")rvStop();if(typeof cpStop==="function")cpStop();if(typeof rpStop==="function")rpStop();show("opw",false);show("rvw",false);show("coachw",false);show("trw",false);show("studyHome",false);show("strat",false);\n',
            "home hides Strategic Lab",
        )
        updated = replace_once(
            updated,
            'show("rvw",false);show("bw",true);show("status",true);if(typeof rvStop==="function")rvStop();\n',
            'show("rvw",false);show("strat",false);show("bw",true);show("status",true);if(typeof rvStop==="function")rvStop();\n',
            "mode switch hides Strategic Lab",
        )
        updated = replace_once(
            updated,
            '  else if(m==="openings"){show("train",false);show("viz",false);show("ptop",false);rpOpen();}\n'
            '  else if(m==="prise")startPrise();\n',
            '  else if(m==="openings"){show("train",false);show("viz",false);show("ptop",false);rpOpen();}\n'
            '  else if(m==="strategy"){show("train",false);show("viz",false);show("ptop",false);show("strat",true);strategyStart();}\n'
            '  else if(m==="prise")startPrise();\n',
            "strategy mode entry",
        )
        updated = replace_once(
            updated,
            'function openStudy(){\n'
            '  stopPlay();show("home",false);show("stage",false);show("hdr",true);show("studyHome",true);\n'
            '}\n',
            'function openStudy(){\n'
            '  stopPlay();show("home",false);show("stage",false);show("hdr",true);show("studyHome",true);show("strat",false);\n'
            '}\n',
            "Study home hides Strategic Lab",
        )
        updated = replace_once(
            updated,
            '$("sOpen").onclick=()=>openMode("openings");\n',
            '$("sOpen").onclick=()=>openMode("openings");\n'
            '$("sStrategy").onclick=()=>openMode("strategy");\n',
            "Study menu event",
        )
        updated = replace_once(
            updated,
            '<script src="/vision.js"></script>\n',
            '<script src="/vision.js"></script>\n'
            '<script src="/strategy.js"></script>\n',
            "strategy script include",
        )
    except RuntimeError as exc:
        print(str(exc))
        print("No changes were written to app.py. Your existing ChessLab remains untouched.")
        return 3

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = APP + ".before_strategy_" + stamp
    shutil.copy2(APP, backup)
    temp = APP + ".strategy_tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        handle.write(updated)
    os.replace(temp, APP)
    print("Strategic Lab installed.")
    print("Backup:", backup)
    print("Added: strategy.py, strategy.js routes and three API endpoints.")
    print("Existing Vision, Coach, Review, Openings, and Rescue code was not replaced.")
    print("Restart ChessLab, open Study, then choose Strategic Lab.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
