# Self-upgrade

Written against mattpocock/skills `v1.3.2`, checkout `1429e4d` (2026-12-04), 30 commits ahead of the tag. Run this when the clone moved or a release shipped.

1. Read the clone's current state: `git -C ~/.pi/agent/git/github.com/mattpocock/skills describe --tags`, `git log -1 --format='%h %ad %s' --date=short`, and the `version` in `package.json`.
2. Read `~/.pi/agent/git/github.com/mattpocock/skills/skills/engineering/ask-matt/SKILL.md` (the author's canonical router, which he requires to list every user-reachable skill) and every `CHANGELOG.md` entry newer than the version above.
3. Diff the flow `SKILL.md` encodes against it. Report only differences that change a command name, an order, a gate, or a required input.
4. Apply each difference to `SKILL.md`, or state why the divergence is deliberate. A renamed command is never left stale.
5. Re-resolve every skill named in `## Preflight` against its declared path; fix or drop any that no longer resolve.
6. Depend only on skills promoted out of `~/.pi/agent/git/github.com/mattpocock/skills/skills/in-progress/`, which is beta and can disappear without notice.
7. Update the version line above, then report what changed upstream, what you applied, and what you left diverging and why.
