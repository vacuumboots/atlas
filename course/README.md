# The course

Seven modules, twenty-five readings, one assessment. The lesson content lives in
`syllabus.yml`; everything else about it is derived.

## Why it is data and not a page

A course written as HTML drifts away from the graph it teaches. Written as YAML and
compiled, it cannot:

- every reading is a node id, resolved against `dist/graph.json` at build time, so a
  renamed note fails the build instead of producing a dead chip
- every exam answer is asserted against the graph: an edged answer must name an edge
  that exists, a typed answer must name a node whose type matches
- the year window and node types drive the map, so a module and its map state cannot
  disagree

The result is an assessment that is graded against the same dataset the map is drawn
from. If the evidence changes, the question stops compiling.

## Shape

```yaml
code: "FILM-404 / SOC-312"
title: "Meta-Performance and the Recursive Fraud"
abstract: >
  Rendered as the overview page.
modules:
  - id: "03-rehearsal"            # becomes #course=03-rehearsal
    title: "Module III: Building the Room"
    years: [2013, 2025]           # sets the map's year window
    types: [work, mechanism, artifact, person]   # sets the type filter
    readings: [nathan-for-you, finding-frances, the-rehearsal, chest-laptop-harness]
    compare: [nathan-for-you, finding-frances, the-rehearsal]   # optional table
    essay: |
      Markdown. Two or three hundred words that earn the reading list.
exam:
  title: "Final assessment: identify the layer of reality"
  questions:
    - id: q3
      prompt: "Who plays Billy Evans in the reenactments?"
      options: [christopher-abbott, nathan-fielder, lance-oppenheim, benny-safdie]
      answer: christopher-abbott
      assert_edge: {source: christopher-abbott, predicate: reenacts, target: billy-evans}
      rationale: >
        Shown after answering.
```

An answer can be asserted with `assert_edge` (the edge must exist) or `assert_type`
(the node must have that type). A question with neither still compiles but warns,
because an unasserted answer is a hand-typed claim wearing a data structure.

## Filter semantics, and the bug that taught us this

`years` narrows the **context** around a module; it never hides the module's own
readings. That distinction is not cosmetic. The first implementation applied the
window to everything, so Module V (2026 to 2026) lit two of its four readings:
Seyfried's node starts in 2022, so a 2026 window excluded the actor the module is
about.

The map now exempts `readings` from the year window and keeps them lit even when they
began decades earlier, because a module about 2026 can legitimately be reading a
mechanism that starts in 2008. If you want to check a module's filter behaviour, the
rule is simple: the number of lit nodes in the map must equal the number of readings
in the module.

## Adding a module

1. Pick node ids that already exist in `vault/`. If the reading does not exist, write
   the note first; the course is downstream of the evidence.
2. Add the module to `syllabus.yml` and run `python scripts/build_course.py`.
3. Run `python -m unittest discover -s tests`. The suite re-checks that every reading
   and option resolves and that exactly one option per question is correct.

The build prints counts, not opinions:

```
Compiled 7 modules, 25 readings (23 distinct), 7 questions
(7 asserted against the graph) -> dist/course.json
```

## What is deliberately absent

No accounts, no server-side grading, no completion tracking beyond
`localStorage`. The quiz is a reading aid; the answer key ships with the page. A
course this size does not need an LMS, and pretending otherwise would add a backend
to a static site for no pedagogical gain.
