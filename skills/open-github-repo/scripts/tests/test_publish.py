"""Fixture repositories in temp dirs; local remotes only, no network, stdlib only."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "publish.py"
# The machine-path marker the gate looks for, assembled so this file stays clean.
HOME_PATH = "/Users" + "/alice/dev/project/notes.md"
SECRET = "FIXTURE-SECRET"


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.source_remote = self.root / "source-remote.git"
        self.repo = self.root / "source"
        self.public = self.root / "public.git"
        self.clone = self.root / "clone"
        self.bin = self.root / "bin"
        self.identifiers = self.root / "identifiers.txt"
        self.bin.mkdir()
        self.git("init", "-q", "--bare", "-b", "main", str(self.source_remote),
                 cwd=self.root)
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main", cwd=self.repo)
        self.git("config", "user.email", "tester@example.com", cwd=self.repo)
        self.git("config", "user.name", "Tester", cwd=self.repo)
        self.git("remote", "add", "origin", str(self.source_remote), cwd=self.repo)
        self.git("init", "-q", "--bare", "-b", "main", str(self.public), cwd=self.root)
        self.write_identifiers("acmecorp")
        self.stub_scanner("gitleaks")
        self.stub_scanner("betterleaks")

    # ------------------------------------------------------------ fixtures

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=str(cwd or self.repo),
                              capture_output=True, text=True, check=True)

    def write(self, relative, text):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def write_identifiers(self, *patterns):
        self.identifiers.write_text("\n".join(patterns) + "\n")

    def stub_scanner(self, name):
        """A scanner stand-in: exit 1 and print the path when the marker appears."""
        script = "\n".join((
            "#!" + sys.executable,
            "import pathlib, sys",
            "root = pathlib.Path(sys.argv[-1])",
            "hits = [p for p in sorted(root.rglob('*')) if p.is_file()",
            "        and %r in p.read_text(errors='replace')]" % SECRET,
            "for path in hits:",
            "    print(str(path) + ':1: ' + %r)" % SECRET,
            "sys.exit(1 if hits else 0)",
            "",
        ))
        path = self.bin / name
        path.write_text(script)
        path.chmod(0o755)

    def manifest(self, units, **overrides):
        data = {"destination": str(self.public), "root_files": [], "units": units,
                "exclude": [], "max_file_mb": 2, "max_total_mb": 10}
        data.update(overrides)
        self.write(".publish.json", json.dumps(data, indent=2) + "\n")

    def commit(self, message="snapshot"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        self.git("push", "-q", "origin", "main")

    def publish(self, *args, merge=False):
        env = dict(os.environ)
        env["PATH"] = str(self.bin) + os.pathsep + env.get("PATH", "")
        env.pop("PUBLISH_CLONE_DIR", None)
        env.pop("PUBLISH_IDENTIFIERS", None)
        command = [sys.executable, str(SCRIPT), *args,
                   "--clone", str(self.clone),
                   "--identifiers", str(self.identifiers)]
        return subprocess.run(command, cwd=str(self.repo), env=env, text=True,
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT if merge else subprocess.PIPE)

    def output(self, result):
        return result.stdout + (result.stderr or "")

    def hand_made_commit(self):
        """A commit on the destination this publisher did not make, as a real run found."""
        hand = self.root / "hand-made"
        self.git("clone", "-q", str(self.public), str(hand), cwd=self.root)
        self.git("config", "user.email", "hand@example.com", cwd=hand)
        self.git("config", "user.name", "Hand", cwd=hand)
        (hand / "stray.txt").write_text("not from this publisher\n")
        self.git("add", "-A", cwd=hand)
        self.git("commit", "-q", "-m", "hand made", cwd=hand)
        self.git("push", "-q", "origin", "HEAD:main", cwd=hand)

    def assertExit(self, result, code):
        self.assertEqual(result.returncode, code, self.output(result))

    # ------------------------------------------------------------ tests

    def test_status_reports_current_then_stale(self):
        self.write("agent/extensions/a.md", "extension\n")
        self.write("README.md", "readme\n")
        self.manifest({"agent/extensions": "publish"}, root_files=["README.md"])
        self.commit()

        self.assertExit(self.publish("push", "--yes"), 0)
        status = self.publish("status")
        self.assertExit(status, 0)
        self.assertRegex(status.stdout, r"(?m)^current\s+agent/extensions$")

        self.write("agent/extensions/a.md", "extension, edited\n")
        self.commit("edit")
        status = self.publish("status")
        self.assertExit(status, 0)
        self.assertRegex(status.stdout, r"(?m)^stale\s+agent/extensions$")

    def test_exclude_glob_and_hold_unit_ship_nothing(self):
        self.write("docs/guide.md", "guide\n")
        self.write("docs/deep/fixtures/data.txt", "fixture\n")
        self.write("notes/todo.md", "todo\n")
        self.manifest({"docs": "publish", "notes": "hold"},
                      exclude=["docs/*/fixtures"])
        self.commit()

        staged = self.publish("stage")
        self.assertExit(staged, 0)
        tracked = self.git("ls-files", cwd=self.clone).stdout.split()
        self.assertIn("docs/guide.md", tracked)
        self.assertNotIn("docs/deep/fixtures/data.txt", tracked)
        self.assertNotIn("notes/todo.md", tracked)

    def test_fake_secret_blocks_review(self):
        self.write("agent/notes.md", "token = %s\n" % SECRET)
        self.manifest({"agent": "publish"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("agent/notes.md", self.output(review))
        self.assertIn("6/8 secrets", self.output(review))

    def test_identifier_hit_blocks_review(self):
        self.write("agent/notes.md", "we use acmecorp here\n")
        self.manifest({"agent": "publish"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("7/8 identifiers", self.output(review))
        self.assertIn("agent/notes.md:1", self.output(review))

    def test_machine_path_blocks_review(self):
        self.write("agent/notes.md", "see %s\n" % HOME_PATH)
        self.manifest({"agent": "publish"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("8/8 machine paths", self.output(review))
        self.assertIn("agent/notes.md:1", self.output(review))

    def test_allowlist_clears_machine_path_but_not_identifier(self):
        self.write("agent/pathy.md", "see %s\n" % HOME_PATH)
        self.write("agent/ident.md", "we use acmecorp here\n")
        self.manifest({"agent": "publish"})
        self.write(".publishallow", "agent/pathy.md   # fixture, verified by hand\n")
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("allowlisted, not scanned: agent/pathy.md", self.output(review))
        self.assertNotIn("machine path", self.output(review))
        self.assertIn("agent/ident.md:1", self.output(review))

        self.write("agent/ident.md", "we use the vendor here\n")
        self.commit("drop the identifier")
        self.assertExit(self.publish("review"), 0)

    def test_push_writes_payload_trailer_and_verifies_remote(self):
        self.write("bootstrap.sh", "#!/bin/sh\necho hi\n")
        self.write("README.md", "readme\n")
        self.manifest({"bootstrap.sh": "publish"}, root_files=["README.md"])
        self.commit()

        pushed = self.publish("push", "--yes")
        self.assertExit(pushed, 0)

        tracked = self.git("ls-tree", "-r", "--name-only", "HEAD",
                           cwd=self.public).stdout.split()
        self.assertEqual(sorted(tracked), ["README.md", "bootstrap.sh"])
        message = self.git("log", "-1", "--format=%B", "HEAD", cwd=self.public).stdout
        self.assertIn("Units: bootstrap.sh", message)
        self.assertIn("Source: source-remote@", message)
        tree = self.git("rev-parse", "HEAD^{tree}", cwd=self.public).stdout.strip()
        self.assertIn("commit_tree=%s" % tree, message)
        head = self.git("rev-parse", "HEAD", cwd=self.public).stdout.strip()
        remote = self.git("ls-remote", str(self.public),
                          "refs/heads/main").stdout.split()[0]
        self.assertEqual(remote, head)

    def test_foreign_commit_on_destination_refuses(self):
        self.write("agent/a.md", "a\n")
        self.manifest({"agent": "publish"})
        self.commit()
        self.assertExit(self.publish("push", "--yes"), 0)
        self.hand_made_commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("commit_tree", self.output(review))
        self.assertIn("fresh public repository", self.output(review))

    def test_forged_commit_tree_trailer_refuses(self):
        self.write("agent/a.md", "a\n")
        self.manifest({"agent": "publish"})
        self.commit()
        self.assertExit(self.publish("push", "--yes"), 0)

        hand = self.root / "forged"
        self.git("clone", "-q", str(self.public), str(hand), cwd=self.root)
        self.git("config", "user.email", "forged@example.com", cwd=hand)
        self.git("config", "user.name", "Forged", cwd=hand)
        (hand / "stray.txt").write_text("not from this publisher\n")
        self.git("add", "-A", cwd=hand)
        self.git("commit", "-q", "-m",
                 "Release 2000-01-01\n\nUnits: agent\n"
                 "Source: example/repo@deadbeef commit_tree=" + "0" * 40,
                 cwd=hand)
        self.git("push", "-q", "origin", "HEAD:main", cwd=hand)

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("not their own", self.output(review))

    def test_foreign_destination_still_prints_payload_and_unit_states(self):
        self.write("agent/a.md", "a\n")
        self.manifest({"agent": "publish"})
        self.commit()
        self.assertExit(self.publish("push", "--yes"), 0)
        self.hand_made_commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("\u2713 1/8 payload", review.stdout)
        self.assertIn("agent/a.md", review.stdout)
        self.assertIn("\u2717 destination", self.output(review))
        self.assertIn("new empty one", self.output(review))

        status = self.publish("status")
        self.assertExit(status, 2)
        self.assertRegex(status.stdout, r"(?m)^current\s+agent$")
        self.assertIn("\u2717 destination", self.output(status))

    def test_refusal_after_the_gates_keeps_merged_stream_order(self):
        self.write("agent/a.md", "a\n")
        self.manifest({"agent": "publish"})
        self.commit()
        self.assertExit(self.publish("push", "--yes"), 0)
        self.hand_made_commit()

        review = self.publish("review", merge=True)
        self.assertExit(review, 2)
        self.assertLess(review.stdout.index("\u2713 1/8 payload"),
                        review.stdout.index("\u2717 destination"))

    def test_missing_manifest_in_origin_main_exits_2(self):
        self.write("agent/a.md", "a\n")
        self.commit()

        status = self.publish("status")
        self.assertExit(status, 2)
        self.assertIn("commit .publish.json and push the source repo first",
                      self.output(status))

    def test_hold_and_release_flip_the_worktree_manifest(self):
        self.write("docs/guide.md", "guide\n")
        self.manifest({"docs": "publish"})
        self.commit()

        held = self.publish("hold", "docs")
        self.assertExit(held, 0)
        manifest = json.loads((self.repo / ".publish.json").read_text())
        self.assertEqual(manifest["units"]["docs"], "hold")
        self.assertIn("git add .publish.json", held.stdout)
        self.assertIn('git commit -m "publish: hold docs"', held.stdout)
        self.assertIn(" M .publish.json", self.git("status", "--short").stdout)

        released = self.publish("release", "docs")
        self.assertExit(released, 0)
        manifest = json.loads((self.repo / ".publish.json").read_text())
        self.assertEqual(manifest["units"]["docs"], "publish")
        self.assertIn("git add .publish.json", released.stdout)

    def test_push_without_yes_refuses(self):
        self.write("agent/a.md", "a\n")
        self.manifest({"agent": "publish"})
        self.commit()

        pushed = self.publish("push")
        self.assertExit(pushed, 2)
        self.assertIn("--yes", self.output(pushed))
        self.assertEqual(self.git("rev-list", "--all", cwd=self.public).stdout, "")

    def test_symlink_refused(self):
        self.write("agent/a.md", "a\n")
        (self.repo / "agent/link.md").symlink_to("a.md")
        self.manifest({"agent": "publish"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("4/8 symlinks", self.output(review))
        self.assertIn("agent/link.md", self.output(review))
    def test_path_gate_honours_the_allowlist(self):
        self.write("agent/jobs/logs/.gitkeep", "")
        self.write("agent/notes.md", "notes\n")
        self.manifest({"agent": "publish"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("3/8 paths", self.output(review))
        self.assertIn("agent/jobs/logs/.gitkeep", self.output(review))
        self.assertIn(".publishallow", self.output(review))

        self.write(".publishallow", "agent/jobs/logs/.gitkeep   # 0-byte placeholder\n")
        self.commit("allow the placeholder")
        self.assertExit(self.publish("review"), 0)

    def test_allowlist_is_read_from_origin_main(self):
        self.write("agent/notes.md", "token = %s\n" % SECRET)
        self.manifest({"agent": "publish"})
        self.commit()

        self.write(".publishallow", "agent/notes.md   # uncommitted\n")
        uncommitted = self.publish("review")
        self.assertExit(uncommitted, 2)
        self.assertIn("6/8 secrets", self.output(uncommitted))

        explicit = self.root / "explicit-allow"
        explicit.write_text("agent/notes.md   # passed with --allow-file\n")
        self.assertExit(self.publish("review", "--allow-file", str(explicit)), 0)

        self.commit("commit the allowlist")
        self.assertExit(self.publish("review"), 0)

    def test_manifest_from_worktree_reviews_an_uncommitted_manifest(self):
        self.write("agent/a.md", "a\n")
        self.commit()

        self.manifest({"agent": "publish"})
        status = self.publish("status")
        self.assertExit(status, 2)
        self.assertIn("--manifest-from-worktree", self.output(status))

        review = self.publish("review", "--manifest-from-worktree")
        self.assertExit(review, 0)
        self.assertIn("manifest read from the worktree", review.stdout)
        self.assertIn("agent/a.md", review.stdout)

    def test_misspelled_unit_is_missing_and_review_refuses(self):
        self.write("agent/extensions/a.md", "a\n")
        self.manifest({"agent/extensions": "publish", "agent/extensons": "publish"})
        self.commit()

        status = self.publish("status")
        self.assertExit(status, 0)
        self.assertRegex(status.stdout, r"(?m)^missing\s+agent/extensons$")
        self.assertNotRegex(status.stdout, r"(?m)^current\s+agent/extensons$")

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("agent/extensons", self.output(review))

    def test_gate_failure_prints_after_the_passes_on_one_stream(self):
        self.write("agent/notes.md", "token = %s\n" % SECRET)
        self.manifest({"agent": "publish"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertNotIn("\u2717", review.stderr)
        self.assertLess(review.stdout.index("\u2713 1/8 payload"),
                        review.stdout.index("\u2717 6/8 secrets"))

    def test_status_reports_an_excluded_unit_not_current(self):
        self.write("agent/pi-web-access/last-seen-version.json", "{}\n")
        self.write("agent/notes.md", "notes\n")
        self.manifest({"agent/pi-web-access": "publish", "agent/notes.md": "publish"},
                      exclude=["agent/pi-web-access/*"])
        self.commit()

        status = self.publish("status")
        self.assertExit(status, 0)
        self.assertRegex(status.stdout, r"(?m)^excluded\s+agent/pi-web-access$")
        self.assertNotRegex(status.stdout, r"(?m)^current\s+agent/pi-web-access$")

    def test_review_lists_top_level_hold_units(self):
        self.write("agent/a.md", "a\n")
        self.write("docs/guide.md", "guide\n")
        self.write("docs/deep/notes.md", "notes\n")
        self.manifest({"agent": "publish", "docs": "hold"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 0)
        self.assertIn("hold: docs \u2014 2 file(s) not published", review.stdout)

    def test_nested_hold_unit_is_reported_once(self):
        self.write("agent/a.md", "a\n")
        self.write("agent/private/notes.md", "notes\n")
        self.write("docs/guide.md", "guide\n")
        self.manifest({"agent": "publish", "agent/private": "hold",
                       "docs": "hold"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 0)
        self.assertIn("withheld by a hold unit: agent/private/notes.md", review.stdout)
        self.assertNotIn("hold: agent/private", review.stdout)
        self.assertIn("hold: docs \u2014 1 file(s) not published", review.stdout)

    def test_mangled_session_directory_is_a_machine_path(self):
        # pi mangles a cwd into its session directory name; the local home path
        # survives as --Users-<name>-<project>--.
        mangled = "--Users" + "-alice-.pi--"
        self.write("agent/readme.md", "d=~/.pi/agent/sessions/%s\n" % mangled)
        self.write("agent/prose.md", "The users of this tool read the docs first.\n")
        self.manifest({"agent": "publish"})
        self.commit()

        review = self.publish("review")
        self.assertExit(review, 2)
        self.assertIn("8/8 machine paths", self.output(review))
        self.assertIn("agent/readme.md:1", self.output(review))
        self.assertNotIn("agent/prose.md", self.output(review))

    def test_hold_on_an_undeclared_unit_exits_2(self):
        self.write("docs/guide.md", "guide\n")
        self.manifest({"docs": "publish"})
        self.commit()

        held = self.publish("hold", "docs/nope")
        self.assertExit(held, 2)
        self.assertIn("no unit named docs/nope", self.output(held))

        self.assertExit(self.publish("release", "docs/nope"), 2)


if __name__ == "__main__":
    unittest.main()
