"""Verify every opening line with python-chess. Run: python3 check_repertoire.py"""
import repertoire

ops = repertoire.load(force=True)
bad = 0
for oid, op in ops.items():
    if oid.startswith("_err_"):
        print("FILE ERROR:", op["error"]); bad += 1; continue
    n = len(op["nodes"]) - 1
    print("== %s (%s): %d lines OK, %d positions" % (op["name"], op["color"], len(op["lines"]), n))
    for b in op["broken"]:
        print("  ILLEGAL  %s  [%s] -> %s" % (b["id"], b["name"], b["error"])); bad += 1
    for w in op["warnings"]:
        print("  WARN  " + w)
print("RESULT:", "ALL MOVES LEGAL" if not bad else "%d PROBLEM(S) ABOVE" % bad)
