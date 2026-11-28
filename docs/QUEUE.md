# The queue: how a computer does this instead of me

Writing one episode note per pass is honest and slow. The work is not one task, it is a
pipeline, and pipelines are parallel. This is the shape.

## Why one-at-a-time is the wrong unit

An episode note has four stages, and they have different bottlenecks:

| Stage | What it needs | Cost | Shared? |
| --- | --- | --- | --- |
| Retrieve | open 4 to 6 pages, read them | network, wall clock | no, per episode |
| Extract | 15 to 25 claims, each bound to a URL | judgement | no, per episode |
| Write | 900 to 1,200 words against a fixed skeleton | tokens | no, per episode |
| Gate | build, coverage, sources, tests | seconds | yes, once for all |

Only the last stage is global. Stages one to three are independent per episode, so six
episodes cost one episode's wall clock if six workers run at once, plus one gate.

## The rule that makes parallelism safe

Workers are **write-only**. Each one produces exactly one file and nothing else: no
builds, no git, no edits to shared files. The parent runs the gate once, at the end, on
the whole set. This is the same constraint the three research agents worked under earlier,
and it is why nothing collides in the working tree.

## The unit of work is a claim, not a paragraph

The failure mode of a generated note is prose that sounds right with a citation tacked on
top. The fix is to invert the order: build a claim ledger first, then write from it.

```
claim: "Kor lied to his trivia team about a master's degree for more than twelve years"
source: https://www.vulture.com/article/the-rehearsal-series-premiere-recap-orange-juice-no-pulp.html
confidence: direct quote
section: 2
```

Every ledger row names its section, so the note assembles itself and no sentence exists
without a source. A claim that cannot be bound to a page does not enter the ledger, and a
section with no ledger rows is a section with nothing to say, which is information.

## The gate is the quality control

Because the writers cannot run builds, the parent gate is the only thing standing between a
drafted note and the live site. It checks, in order:

1. `build_graph.py --strict` : every wikilink resolves, every source is cited in the body,
   every edge target exists, no duplicate edges.
2. `build_course.py` : every reading resolves to a node.
3. `coverage.py` : the checklist moves, and by how much.
4. `check_sources.py --only <file>` : every URL answers.
5. `unittest` : the invariants, including the tiered reach rule.

A note that fails one of those is repaired or cut, not shipped.

## The economics

At 32 nodes the map was the bottleneck. At 2,000 nodes the source fetcher was. For a
course, the bottleneck is prose, and prose parallelises because the argument is settled in
advance by the skeleton. What does not parallelise is the editorial call: which claim is
contested, and what the section is actually arguing. That stays with one reader, which is
the job, and the rest is throughput.

## Running it

```
dispatch: 3 workers, one episode each, write-only
  worker 1: rehearsal-s01e02-scion
  worker 2: rehearsal-s01e03-gold-digger
  worker 3: rehearsal-s01e04-the-fielder-method
then, in the parent:
  build_graph --strict, build_course, coverage, check_sources --only, docs_facts --write,
  unittest, bundle, commit, push
```

Six episodes is two dispatches of three, or one of six if the machine has room. The limit
is not the machine; it is how many notes one reader can check in an evening.
