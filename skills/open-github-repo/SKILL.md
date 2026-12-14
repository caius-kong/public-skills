---
name: open-github-repo
description: Publish a repository's declared units to its public GitHub repository, with compliance gates and a committed publish manifest, so repeated releases need no restatement of what may ship. Use whenever the user says 发布 / 开源 / 同步更新公开仓库 / 看看这批内容能不能公开 / 撤下已发布内容 about a repo that has `.publish.json`, or asks to publish a skill or repo to GitHub. Not for pushing to a private remote, deploying, or opening a GitHub page.
---

# Publish to a public GitHub repository

The public repository is a build artefact: it holds exactly what `.publish.json` declares, in commits this skill made. The source repository's history never crosses.

## The manifest is the memory

`.publish.json` in the source repo root records every decision about what may ship, so a later "publish" needs no restatement:

```json
{
  "destination": "git@github.com:owner/name.git",
  "root_files": ["README.md", "LICENSE", "NOTICE"],
  "units": { "bootstrap.sh": "publish", "agent/extensions": "publish", "docs/research": "hold" },
  "exclude": ["evals/*/fixtures", "evals/*/results"],
  "max_file_mb": 2
}
```

`units` is the allowlist, `exclude` the denylist, `hold` keeps a unit declared but unpublished. Paths are repo-relative and land at the same path publicly. Edit the manifest only when the user changes what may ship; `publish.py hold|release <unit>` does it for one unit.

Publishing reads `origin/main`, never the working tree, so an uncommitted edit cannot ship and the manifest must be committed there first. When the source repository is not yet private, that commit is itself a publication: commit the manifest alone, or pass `--manifest-from-worktree` to review the manifest you have not committed yet against `origin/main` content.

`hold` and `release` rewrite the file as formatted JSON, so treat it as machine-formatted rather than hand-aligned.

## Publish

```bash
scripts/publish.py status      # per unit: current / stale / hold / orphan, plus unmanaged public files
scripts/publish.py review      # build the payload, run the gates, report findings and fixes
scripts/publish.py             # review, stage into the publish clone, show the diff
scripts/publish.py push --yes  # commit and push, then verify the remote
```

No argument means "sync every unit declared publish": the script recomputes the payload and ships what is stale. Never ask the user to restate the unit list.

`review` is the compliance pass. Read its findings, then read the payload yourself: the script catches secrets, identifiers and machine paths; it cannot judge whether a fixture is derived from a customer incident, whether a name identifies a real person, or whether a licence permits redistribution. Report each finding as `path:line → what it is → what to change`, and say plainly when a unit should move to `hold` rather than be edited.

Exit `2` is a refusal: a gate finding, a missing manifest, a unit declared with no tracked files, or an argument the manifest does not allow. Fix the finding or move the unit to `hold`. Never add an `exclude` entry to silence a real finding — `exclude` records a shipping decision, not a waiver. A verified false positive goes in `.publishallow` as one `<path-prefix> # why` line, only after inspecting it by hand; it is read from `origin/main`, so an unreviewed edit to it takes no effect — pass `--allow-file PATH` to review an allowlist you have not committed yet.

## Approval

`push --yes` is the only step that publishes, and it needs the user's explicit approval of the reviewed payload, in this conversation, for this payload. A gate pass is not that approval.

## The publish clone

`status`, `review` and staging work in a clone of the destination (default `~/.cache/publish-clone/<hash>`, override `PUBLISH_CLONE_DIR`). Never edit that clone; the next run overwrites it. A commit made there bypasses every gate, so the script refuses a destination whose history holds commits it did not make or refs other than `main`. Recovery is a fresh public repository; this skill never force-pushes and never erases history.

Removing a published unit is a manifest change plus a removal commit. The script does not do it, because the removal diff needs the same review as a publish.

## Identifiers

The identifier gate greps the payload against a user-owned pattern file (`open-github-repo.identifiers` git config, or `PUBLISH_IDENTIFIERS`): one pattern per line, no comments. It carries employer, customer and internal markers, and it catches what generic secret scanners miss. If it is missing, the gate fails rather than passes.

The machine-path gate is a prefix list, not a proof: it knows absolute home paths, `~/dev`, and the mangled `--Users-<name>-` form pi uses for session directories, and nothing else. Read the payload for any path shape you invent.

## Boundaries

- The destination must be a repository the user owns and intends public. Never change a repository's visibility: making a private repo public in place publishes every later commit unguarded, and that is not what this skill does.
- Blocking findings stop the release. A finding is closed by a recorded argument, not by silence.
