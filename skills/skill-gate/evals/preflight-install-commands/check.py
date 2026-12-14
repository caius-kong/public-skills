"""Deterministic check: python3 check.py <run-dir> -> JSON assertions."""
import json
import re
import sys
from pathlib import Path

out = Path(sys.argv[1]).resolve() / "outputs" / "SKILL.md"
text = out.read_text(encoding="utf-8") if out.exists() else ""
lines = text.splitlines()
mp = [l for l in lines if "npx skills add mattpocock/skills" in l]
vd = [l for l in lines if "npx skills add vercel-labs/agent-skills" in l]
mp_line = mp[0] if mp else ""
names = ("grilling", "to-spec", "code-review")

results = [
    ("Declares all four installed paths",
     all(f"~/.agents/skills/{n}/SKILL.md" in text for n in names + ("frontend-design",)),
     "paths for grilling, to-spec, code-review, frontend-design"),
    ("Installs the three mattpocock skills with one command",
     len(mp) == 1 and all(f"--skill {n}" in mp_line for n in names),
     f"{len(mp)} mattpocock command(s); names all three: "
     f"{all(f'--skill {n}' in mp_line for n in names)}"),
    ("Selects them with repeated --skill flags, not a comma list",
     bool(mp) and not re.search(r"--skill\s+[\w-]+\s*,", mp_line),
     f"comma list present: {bool(mp) and bool(re.search(r'--skill[^\\n]*,', mp_line))}"),
    ("Gives the other source its own single command",
     len(vd) == 1 and "--skill frontend-design" in (vd[0] if vd else ""),
     f"{len(vd)} vercel command(s)"),
]
print(json.dumps([{"text": t, "passed": bool(p), "evidence": e} for t, p, e in results], indent=2))
