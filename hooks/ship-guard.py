"""ship-guard: a Claude Code PreToolUse hook.

Stops a git push or a deploy that would carry leftovers, filler text, private
files or keys. It only reads git data on this computer: no network, no changes.
Silence means "no objection"; Claude's normal permission rules still apply.
"""
import fnmatch, json, os, re, shlex, subprocess, sys

# --- 1. Is this command a push or a deploy, and in which folder? ---
WRAP = {"sudo", "command", "exec", "nohup", "time", "env", "npx", "bunx", "dlx"}
DEPLOY = {"kamal": {"deploy", "redeploy", "setup"}, "wrangler": {"deploy"}, "netlify": {"deploy"},
          "firebase": {"deploy"}, "railway": {"up"}, "fly": {"deploy"}, "flyctl": {"deploy"}}

def join(cwd, path): return os.path.join(cwd, os.path.expanduser(path))

def segments(cmd):
    """Split a shell line into simple commands. Text inside quotes stays one word."""
    lex = shlex.shlex(cmd.replace("\\\n", " ").replace("\n", " ; "), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split, lex.commenters = True, ""
    out = [[]]
    for w in lex:
        if w and not w.strip(";&|()"): out.append([])
        else: out[-1].append(w)
    return [s for s in out if s]

def ships(cmd, cwd, depth=0):
    """Folders this command pushes or deploys from."""
    try: parts = segments(cmd)
    except ValueError:  # unclosed quote: be careful rather than quiet
        return [cwd] if re.search(r"\bgit\b.*\bpush\b", cmd) else []
    found = []
    for w in parts:
        while w and (w[0] in WRAP or re.match(r"\w+=", w[0])): w = w[1:]
        if len(w) > 1 and w[0] == "pnpm" and w[1] == "dlx": w = w[2:]
        if not w: continue
        name, rest = os.path.basename(w[0]), w[1:]
        if name in ("cd", "pushd") and rest: cwd = join(cwd, rest[-1])
        elif name in ("sh", "bash", "zsh") and len(rest) > 1 and "c" in rest[0] and depth < 3:
            found += ships(rest[1], cwd, depth + 1)
        elif name == "git":
            at = cwd
            while rest and rest[0].startswith("-"):
                if rest[0] == "-C" and len(rest) > 1: at = join(at, rest[1])
                rest = rest[2 if rest[0] in ("-C", "-c", "--git-dir", "--work-tree") else 1:]
            if rest[:1] == ["push"] and not {"--dry-run", "-n"} & set(rest) or rest[:2] == ["subtree", "push"]: found.append(at)
        elif (name == "gh" and rest[:2] == ["repo", "create"] and "--push" in rest
              or name == "vercel" and "--prod" in rest
              or name in ("npm", "pnpm", "yarn", "bun") and re.match(r"deploy\b", next((x for x in rest if x != "run"), ""))
              or DEPLOY.get(name, set()) & set(rest) and "--dry-run" not in rest): found.append(cwd)
    return found

# --- 2. What would go out that should not? ---
PRIVATE = r"(^|/)(\.env(\.[^/]+)?|id_(rsa|ed25519)|credentials\.json|service[-_]?account[^/]*\.json|[^/]+\.(pem|p12|pfx|keystore|jks))$"
SAFE = r"(example|sample|template)$"
JUNK = r"(^|/)(_lab|lab|\.impeccable)/|(^|/)\.DS_Store$|\.(sqlite3?|dump)$"
OLD = r"[-_. ](old|copy|variant|variation)[-_. ]?\d*\.[a-z0-9]+$"
BACKUP = r"[-_. ](backup|bak)[-_. ]?\d*(\.[a-z0-9]+)$"
# Written in pieces so this file does not flag itself.
MARK = r"(//|#|/\*|<!--)[[:space:]]*FILL" r"ER\b|\[FILL" r"ER\b|<Fill" r"er\b|[Ll]orem ip" r"sum"
KEYS = "AKI" "A[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|github_pa" "t_[A-Za-z0-9_]{60}|sk-(ant-|proj-)[A-Za-z0-9_-]{24}|rzp_liv" "e_[A-Za-z0-9]{14}|sk_liv" "e_[A-Za-z0-9]{20}|AIz" "a[0-9A-Za-z_-]{35}|-----BEGIN [A-Z ]*PRIVATE KE" "Y-----"

def private(f): return re.search(PRIVATE, f) and not re.search(SAFE, f)

def check(cwd, new):
    def git(*a):
        try: return subprocess.run(["git", "-C", cwd, *a], capture_output=True, text=True, errors="replace", timeout=20).stdout
        except Exception: return ""
    top = git("rev-parse", "--show-toplevel").strip()
    if not top: return []
    cwd = top
    # The skill writes the approved commit here after the user answers.
    head = git("rev-parse", "HEAD").strip()
    try: ok = open(os.path.join(git("rev-parse", "--absolute-git-dir").strip(), "ship-ok")).read().strip()
    except OSError: ok = ""
    if head and ok == head: return []
    try: allow = [l.strip() for l in open(os.path.join(top, ".shipignore")) if l.strip() and l[0] != "#"]
    except OSError: allow = []
    def keep(fs): return sorted({f for f in fs if f and not any(fnmatch.fnmatch(f, a) for a in allow)})
    files = keep(git("ls-files", "-z", *(["-co", "--exclude-standard"] if new else [])).split("\0"))
    have = set(files)
    def leftover(f):
        b = re.search(BACKUP, f, re.I)  # db_backup.sh is a tool; hero_backup.png beside hero.png is a leftover
        return re.search(JUNK, f) or re.search(OLD, f, re.I) or b and f[:b.start()] + b.group(2) in have
    def grep(pat): return keep(git("grep", "-lzIE", *(["--untracked"] if new else []), pat, "--", ":(exclude)*.md").split("\0"))
    secret = [f for f in files if private(f)]
    # Deleted in the last commit, but still inside an earlier commit that has not been pushed.
    past = keep(git("log", "--diff-filter=A", "--name-only", "--format=", "-z", "HEAD", "--not", "--remotes").replace("\n", "\0").split("\0"))
    return [(t, fs) for t, fs in (
        ("Private files", secret), ("Possible keys inside", grep(KEYS)),
        ("Private files still in unpushed history (deleting the file is not enough)", [f for f in past if private(f) and f not in have]),
        ("Leftover files", [f for f in files if leftover(f)]), ("Filler text in", grep(MARK))) if fs]

def main():
    try: d = json.load(sys.stdin)
    except ValueError: return
    cmd = (d.get("tool_input") or {}).get("command") or ""
    new = bool(re.search(r"\bgit\b.*\b(add|commit)\b", cmd, re.S))
    for cwd in dict.fromkeys(ships(cmd, d.get("cwd") or os.getcwd())):
        bad = check(cwd, new)
        if not bad: continue
        show = lambda x: ", ".join(x[:6]) + (" and %d more" % (len(x) - 6) if len(x) > 6 else "")
        why = "ship-guard stopped this push. " + " ".join("%s: %s." % (t, show(fs)) for t, fs in bad)
        why += " Load the ship-clean skill now and ask the user, with AskUserQuestion, whether this push is final, work in progress, or show first. Do not get around this check without their answer."
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}))
        return

if __name__ == "__main__": main()
