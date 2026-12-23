"""Run with: python3 -m unittest discover tests"""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "ship-guard.py"
MARK = "FILL" + "ER"
NOTE = "<!-- %s -->" % MARK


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
        self.add("page.html", NOTE)
        self.assertFalse(self.blocked("npm run build"))
        self.assertFalse(self.blocked("git status"))

    def test_filler_is_stopped(self):
        self.add("page.html", "<!-- %s --> 500+ clients" % MARK)
        for command in ("git push", "git -C . push", "kamal deploy", "wrangler pages deploy dist", "vercel --prod"):
            self.assertTrue(self.blocked(command), command)

    def test_filler_component_is_stopped(self):
        self.add("page.tsx", "<%s id='phone' />" % MARK.capitalize())
        self.assertTrue(self.blocked("git push"))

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
        self.add("scripts/db_backup.sh")
        self.add("emi.py", "%s = {'the', 'a'}\nw in %s" % (MARK, MARK))
        self.assertFalse(self.blocked("git push"))

    def test_uncommitted_files_count_when_added_in_the_same_command(self):
        self.add("page.html", NOTE, commit=False)
        self.assertFalse(self.blocked("git push"))
        self.assertTrue(self.blocked("git add . && git commit -m x && git push"))

    def test_follows_cd(self):
        self.add("page.html", NOTE)
        self.assertTrue(self.blocked("cd site && git push", cwd=self.dir.parent))

    def test_approved_commit_passes_once_changed_it_stops_again(self):
        self.add("page.html", NOTE)
        (self.dir / ".git" / "ship-ok").write_text(self.git("rev-parse", "HEAD"))
        self.assertFalse(self.blocked("git push"))
        self.add("two.html", NOTE)
        self.assertTrue(self.blocked("git push"))

    def test_every_way_to_push_is_seen(self):
        self.add(".env")
        (self.dir / "sub").mkdir()
        for command in ("git --no-pager push", "git -c user.name=x push", "git push --force origin main",
                        "cd sub && git push", 'git -C "%s" push' % self.dir, 'sh -c "git push"', "git add x\ngit push",
                        "git push && echo --dry-run", "git subtree push --prefix=sub origin gh", "npm run deploy",
                        "gh repo create x --public --source . --push", "npx vercel deploy --prod", "firebase deploy",
                        "GIT_SSH=x git push", "(git push)", "true;git push"):
            with self.subTest(command): self.assertTrue(self.blocked(command))

    def test_only_talking_about_a_push_is_allowed(self):
        self.add(".env")
        for command in ("git push --dry-run", "git stash push", 'git commit -m "explain git push"',
                        'echo "run git push later"', 'grep -r "git push" .', "npm run build", "cat vercel.json",
                        'git commit -m "it\'s ready; git push next"', "ls deploy"):
            with self.subTest(command): self.assertFalse(self.blocked(command))

    def test_folder_with_a_space(self):
        self.add(".env")
        other = self.dir.parent / "my site"
        self.dir.rename(other)
        self.assertTrue(self.blocked('git -C "my site" push', cwd=other.parent))
        self.assertTrue(self.blocked('cd "my site" && git push', cwd=other.parent))

    def test_secret_deleted_but_still_in_unpushed_history(self):
        self.add(".env")
        self.git("rm", "-q", ".env")
        self.git("commit", "-qm", "remove")
        self.assertTrue(self.blocked("git push"))

    def test_key_inside_code_is_stopped(self):
        self.add("app.py", "key = 'AKI" + "A" + "ABCDEFGH12345678'")
        self.assertTrue(self.blocked("git push"))

    def test_backup_beside_the_real_file_is_stopped(self):
        self.add("hero.png")
        self.add("hero-backup.png")
        self.assertTrue(self.blocked("git push"))

    def test_shipignore(self):
        self.add(".env.production", "VITE_API_BASE_URL=https://api.example.com")
        self.assertTrue(self.blocked("git push"))
        self.add(".shipignore", "# public settings only\n.env.production\n")
        self.assertFalse(self.blocked("git push"))


if __name__ == "__main__":
    unittest.main()
