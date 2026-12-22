"""Run with: python3 -m unittest discover tests"""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "ship-guard.py"
MARK = "FILL" + "ER"


class ShipGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "site"
        self.dir.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        self.add("index.html", "<h1>Real page</h1>")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.dir), *args], check=True, capture_output=True, text=True).stdout.strip()

    def add(self, name, text="x", commit=True):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        if commit:
            self.git("add", "-A", "-f")
            self.git("commit", "-qm", "test")

    def blocked(self, command, cwd=None):
        event = {"cwd": str(cwd or self.dir), "tool_input": {"command": command}}
        out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True, check=True).stdout
        return bool(out) and json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_clean_push_is_allowed(self):
        self.assertFalse(self.blocked("git push origin main"))

    def test_other_commands_are_ignored(self):
        self.add("page.html", MARK)
        self.assertFalse(self.blocked("npm run build"))
        self.assertFalse(self.blocked("git status"))

    def test_filler_is_stopped(self):
        self.add("page.html", "<!-- %s --> 500+ clients" % MARK)
        for command in ("git push", "git -C . push", "kamal deploy", "wrangler pages deploy dist", "vercel --prod"):
            self.assertTrue(self.blocked(command), command)

    def test_leftover_files_are_stopped(self):
        for name in ("_lab/hero.html", "hero-old.png", "card_variant2.css", ".env"):
            with self.subTest(name):
                self.add(name)
                self.assertTrue(self.blocked("git push"))
                self.git("rm", "-q", name)
                self.git("commit", "-qm", "remove")

    def test_normal_names_are_allowed(self):
        self.add(".env.example")
        self.add("demo/index.html")
        self.add("notes.md", MARK)
        self.assertFalse(self.blocked("git push"))

    def test_uncommitted_files_count_when_added_in_the_same_command(self):
        self.add("page.html", MARK, commit=False)
        self.assertFalse(self.blocked("git push"))
        self.assertTrue(self.blocked("git add . && git commit -m x && git push"))

    def test_follows_cd(self):
        self.add("page.html", MARK)
        self.assertTrue(self.blocked("cd site && git push", cwd=self.dir.parent))

    def test_approved_commit_passes_once_changed_it_stops_again(self):
        self.add("page.html", MARK)
        (self.dir / ".git" / "ship-ok").write_text(self.git("rev-parse", "HEAD"))
        self.assertFalse(self.blocked("git push"))
        self.add("two.html", MARK)
        self.assertTrue(self.blocked("git push"))


if __name__ == "__main__":
    unittest.main()
