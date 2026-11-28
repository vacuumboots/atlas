# Running three targets in parallel

A runbook for the dispatcher (a Hermes session). Three agents at once is the
throughput that still fits a human review; four starts to outrun it.

## Why three, and what breaks at four

Each agent does one target: a note to deepen, a note to create, or a lesson to write.
The gate can prove structure and sourcing after the fact, but not judgement, so every
note still gets read. Three is what one reading pass can absorb without skimming.

The real limit is not concurrency, it is file collisions. Two agents in the same file
lose work silently, and a build in two processes at once writes the same
`dist/graph.json` from both.

## The rules that make it safe

1. **One target, one file.** A child writes only its own note, or `course/syllabus.yml`
   for a lesson. It never edits another note, not even to wire the reciprocal edge.
2. **No builds, no git in children.** No `build_graph.py`, no `pipeline.py validate`, no
   `git add/commit/push`. The dispatcher runs the gate once, after all three report.
   Two concurrent builds corrupt `dist/graph.json`; three concurrent commits race.
3. **At most one lesson per batch.** Lessons all edit `course/syllabus.yml`.
4. **Children may claim and release.** `pipeline.py claim` / `release` only touch
   `pipeline/state.json`, which is safe to write concurrently in practice.

## Step 1: pick the batch

```
.venv/bin/python scripts/pipeline.py batch 3 --claim --agent hermes-batch
```

This prints a JSON array of up to three open targets, sorted by value (deepen, then
gap, then decomposition, crew-bridge, lineage, lesson) and filtered so no two chosen
targets share a write set. It claims them in the same step.

Read the JSON before dispatching. If a target looks wrong (a `why` you disagree with, a
module already half-written), release it and re-run:

```
.venv/bin/python scripts/pipeline.py release <id> --status open
```

## Step 2: dispatch

One `delegate_task` call with one task per target, so they run concurrently. Each task
needs the whole brief in its context: children do not see this conversation.

Per-task context, adapted to the target:

```
Repo: /Users/administrator/Git/fielder. Python: .venv/bin/python (PyYAML, Markdown).

Read first: pipeline/AGENT_BRIEF.md (the section matching this target's kind),
SCHEMA.md, the target's entry in pipeline/core.yml (the `requires` block is the
bar), and the current note if one exists.

Claim: .venv/bin/python scripts/pipeline.py claim <id> --agent subagent-<slug> --force

WHAT TO ADD, not pad: <two or three sentences naming the specific evidence this
note needs and the specific gap in it>.

HARD RULES
- Never cite a URL you have not fetched and read. web_search, then web_extract.
  Two independent sources minimum, one primary.
- Every factual sentence carries an inline citation ([Source](https://...)).
- NO BUILDS and NO GIT. Do not run build_graph.py, pipeline.py validate, or any
  git command; other agents share this tree. The dispatcher gates afterwards.
- Verify citations only with:
  .venv/bin/python scripts/check_sources.py --only <path to your note>
- Write exactly one file: <path>. Do not edit any other note, and do not add
  reciprocal edges; the dispatcher wires those.
- No em dashes.

Report: word count, source count, every URL with the status you observed, what you
cut for lack of a source, and anything you are unsure about.

Then: .venv/bin/python scripts/pipeline.py release <id> --status done --note '<words>/<sources>'
```

## Step 3: gate, once, when all three report

```
.venv/bin/python scripts/build_graph.py --strict
.venv/bin/python scripts/build_course.py
.venv/bin/python scripts/check_sources.py
.venv/bin/python -m unittest discover -s tests
.venv/bin/python scripts/coverage.py
```

or simply `scripts/pipeline.py validate` plus `scripts/coverage.py`.

## Step 4: read the work, do not just trust the gate

For each returned note:

- Read it end to end. The gate cannot see a dull or confused paragraph.
- Spot-check two claims against the pages cited for them.
- Check the note is inside the scope rule: producers, directors, performers, writers;
  no editors, DPs or studio nodes.
- Wire the reciprocal edges the children were told not to touch: a new work goes into
  `nathan-fielder`'s `appeared_in`, and a new artifact into the work that features it.
  Then rebuild.

If a note fails on truth rather than form, delete it, release the target as failed with
the reason, and put the target back in the queue. A failed target is a good outcome; a
confident wrong note is not.

## Step 5: commit

```
.venv/bin/python scripts/build_course.py && .venv/bin/python scripts/bundle.py
git add -A && git commit -m "<kind>: <id1>, <id2>, <id3>"
git push origin main
gh run list --limit 1        # confirm the deploy run went green
```

Then confirm live bytes match the build for the files that changed.

## Recovery

- **A child stalled or died.** `delegate_task(action='list')` for status,
  `action='stop'` to end it, then read its transcript in
  `~/.hermes/cache/delegation/live/<delegation_id>/task-N.log` to see how far it got.
  Anything it wrote is still on disk and uncommitted: keep it, finish it, or delete it.
- **Two children touched one file.** `git status` will show one modification and no
  conflict, because nothing was committed. Decide which version to keep by reading the
  file, not by timestamps.
- **The gate fails on something a child did not cause.** Older warnings are allowed to
  stay; say so in the commit message rather than suppressing them.
- **A target keeps failing.** Leave it `failed` with a reason. Repeated failure is
  information about the checklist, not about the model.

## What parallel does not fix

- The queue. Three agents burn three targets per batch; a 27-target queue is nine
  batches. Grow the queue from `pipeline/core.yml` when it empties.
- Quality. Three fast notes are still three notes. The review pass in step 4 is the
  actual bottleneck, which is why the batch size is three.
