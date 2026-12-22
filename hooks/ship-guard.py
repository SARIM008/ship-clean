"""ship-guard: a Claude Code PreToolUse hook.

Stops a git push or a deploy that would carry demo files, filler text or private
files. It only reads git data on this computer: no network, no changes.
Silence means "no objection"; Claude's normal permission rules still apply.
"""
import json, os, re, subprocess, sys
try: d = json.load(sys.stdin)
except ValueError: sys.exit(0)
cmd = (d.get("tool_input") or {}).get("command") or ""
# Split so this file does not flag itself.
MARK = r"\bFILL" r"ER\b|[Ll]orem ip" r"sum"
# git push and common deploy commands
SHIP = r"\bgit\s+(?:-C\s+(\S+)\s+)?push\b|\bkamal\s+(?:deploy|redeploy|setup)\b|\bwrangler\s+(?:pages\s+)?deploy\b|\bvercel\b(?=.*--prod)|\bnetlify\s+deploy\b"
m = re.search(SHIP, cmd)
if not m or "--dry-run" in cmd: sys.exit(0)
cwd = d.get("cwd") or os.getcwd()
cd = re.match(r"\s*cd\s+(\"[^\"]+\"|'[^']+'|\S+)\s*(?:&&|;)", cmd)
for p in (cd and cd.group(1), m.group(1)):
    if p: cwd = os.path.join(cwd, os.path.expanduser(p.strip("\"'")))
def git(*a):
    try: return subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True, timeout=20).stdout
    except Exception: return ""
top = git("rev-parse", "--show-toplevel").strip()
if not top: sys.exit(0)
cwd = top
# The skill writes the approved commit here after the user answers.
head = git("rev-parse", "HEAD").strip()
try: ok = open(os.path.join(git("rev-parse", "--absolute-git-dir").strip(), "ship-ok")).read().strip()
except OSError: ok = ""
if head and ok == head: sys.exit(0)
new = "git add" in cmd or "commit" in cmd
files = git("ls-files", "-z", *(["-co", "--exclude-standard"] if new else [])).split("\0")
odd = [f for f in files if f and (
    re.search(r"(^|/)(_lab|lab|\.impeccable)/|(^|/)\.DS_Store$", f)
    or re.search(r"[-_. ](old|copy|backup|bak|variant|variation)[-_. ]?\d*\.[a-z0-9]+$", f, re.I)
    or (re.search(r"(^|/)\.env(\.|$)", f) and not re.search(r"(example|sample|template)$", f)))]
fill = [f for f in git("grep", "-lzIE", *(["--untracked"] if new else []), MARK, "--", ":(exclude)*.md").split("\0") if f]
if not odd and not fill: sys.exit(0)
def show(x): return ", ".join(x[:6]) + (" and %d more" % (len(x) - 6) if len(x) > 6 else "")
why = "ship-guard stopped this push."
if odd: why += " Leftover or private files: %s." % show(odd)
if fill: why += " Filler text in: %s." % show(fill)
why += " Load the ship-clean skill now and ask the user, with AskUserQuestion, whether this push is final, work in progress, or show first. Do not get around this check without their answer."
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}))
