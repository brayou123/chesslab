#!/usr/bin/env python3
"""Add the completed opening files to ChessLab's curriculum. Safe to rerun."""
from pathlib import Path
import re
import shutil

BASE = Path(__file__).resolve().parent
REP = BASE / "repertoire.py"
FILES = {
    "rep_english.txt": "english",
    "rep_alekhine.txt": "alekhine",
    "rep_pirc.txt": "pirc",
    "rep_modern.txt": "modern",
    "rep_nf3.txt": "nf3",
}
REQUIRED = ("idea", "plans", "structure", "keysquares", "endgames",
            "mistakes", "motifs", "themes")

if not REP.is_file():
    raise SystemExit("ERROR: repertoire.py not found. Run this script from ~/chesslab.")

for filename, expected_id in FILES.items():
    p = BASE / filename
    if not p.is_file():
        raise SystemExit(f"ERROR: missing {filename}; copy all five rep_*.txt files first.")
    content = p.read_text(encoding="utf-8")
    m = re.search(r"^@opening\s+(\S+)\s*\|", content, re.M)
    if not m or m.group(1) != expected_id:
        raise SystemExit(f"ERROR: {filename} must declare @opening {expected_id}.")
    missing = [section for section in REQUIRED if not re.search(rf"^@{section}\s*$", content, re.M)]
    if missing:
        raise SystemExit(f"ERROR: {filename} is missing sections: {', '.join(missing)}")
    ids = re.findall(r"^@line\s+(\S+)\s*\|", content, re.M)
    if not ids:
        raise SystemExit(f"ERROR: {filename} has no @line entries.")
    if len(ids) != len(set(ids)):
        raise SystemExit(f"ERROR: duplicate @line IDs in {filename}.")

source = REP.read_text(encoding="utf-8")
entries = [
    '    ("alekhine", "white", "Alekhine Defense", ["Classical", "Four Pawns Attack", "Exchange Variation"]),',
    '    ("pirc", "white", "Pirc Defense", ["Austrian Attack", "Classical System", "150 Attack"]),',
    '    ("modern", "white", "Modern Defense", ["Be3/Qd2 setup", "Nf3 setup", "f4 setup"]),',
    '    ("nf3", "black", "1.Nf3 Systems", ["Réti ...d5 setup", "Symmetrical English", "Queen\'s Gambit transposition", "Nimzo-Indian transposition"]),',
]
missing_entries = [line for line in entries if line not in source]
if missing_entries:
    marker = '    ("english", "black", "English vs Black systems", ["Symmetrical", "Reversed Sicilian structures", "...e5 systems", "...Nf6/...e6/...d5 setups", "Four Knights English"]),'
    if marker not in source:
        raise SystemExit("ERROR: expected English curriculum entry not found; repertoire.py was not changed.")
    backup = REP.with_name("repertoire.py.bak_opening_expansion")
    if not backup.exists():
        shutil.copy2(REP, backup)
    source = source.replace(marker, marker + "\n" + "\n".join(missing_entries), 1)
    REP.write_text(source, encoding="utf-8")
    print("PATCHED OK: added Alekhine, Pirc, Modern and 1.Nf3 to CURRICULUM.")
else:
    print("ALREADY PATCHED: curriculum entries are present.")

print("FILES OK:", ", ".join(FILES))
print("NEXT: python3 check_repertoire.py")
