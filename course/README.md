# The course

<!-- facts:module_count -->12<!-- /facts --> modules, <!-- facts:reading_count -->109<!-- /facts --> readings, one node graph. The lesson content lives in
`syllabus.yml`; everything else about it is derived.

## Why it is data and not a page

A course written as HTML drifts away from the graph it teaches. Written as YAML and
compiled, it cannot:

- every reading is a node id, resolved against `dist/index.json` at build time, so a
  renamed note fails the build instead of producing a dead chip
- the year window and node types drive the map, so a module and its map state cannot
  disagree
- a module's comparison table is rendered from node fields, so it cannot contradict
  the data it sits next to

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
```

That is the reading-guide schema. A taught module adds the parts that make it a
unit rather than a list:

```yaml
    objectives:                     # 2-4, each testable
      - "Explain what a 1:1 replica removes from an encounter."
    terms:                          # 4-6, the words a student must use precisely
      - term: "Surrogate casting"
        gloss: "An actor hired to inhabit a specific real person, not a role."
    sessions:                       # 2+, each a 90-minute class
      - id: "03-rehearsal-s1"
        title: "Session 1: The rule and the room"
        minutes: 90
        readings: [nathan-for-you, character-nathan, premise-derailment]
        lecture: |                  # 400 words minimum, prose not bullets
          The series runs on a fixed set of parts...
        discussion:                 # 3 prompts that can be argued
          - "At what point does the owner stop negotiating and start complying?"
    assignment:
      title: "Written work: what the room buys"
      length_words: 1000
      prompt: |
        Choose one segment and one rehearsal sequence...
      criteria:                     # 3+, checkable by a reader
        - "Names the mechanism rather than a mood."
```

`meta.authored_count` counts modules with sessions, and the overview page prints it,
so the site never claims to be a finished course while half of it is a reading list.
The test suite enforces the bar for any module that claims to be taught: two
objectives, 400 words per lecture, at least one seminar prompt, written work with
three criteria.

## Filter semantics, and the bug that taught us this

`years` narrows the **context** around a module; it never hides the module's own
readings. That distinction is not cosmetic. The first implementation applied the
window to everything, so Module V (2026 to 2026) lit two of its four readings:
Seyfried's node starts in 2022, so a 2026 window excluded the actor the module is
about.

The map now exempts `readings` from the year window and keeps them lit even when they
began decades earlier, because a module about 2026 can legitimately be reading a
mechanism that starts in 2008. The check is simple: the number of lit nodes in the map
must equal the number of readings in the module.

## Adding a module

1. Pick node ids that already exist in `vault/`. If the reading does not exist, write
   the note first; the course is downstream of the evidence. `pipeline/backlog.yml` is
   where missing nodes are queued.
2. Add the module to `syllabus.yml` and run `python scripts/build_course.py`.
3. Run `python -m unittest discover -s tests`.

The build prints counts, not opinions:

<!-- facts:build_line -->```
Compiled 12 modules, 109 readings (88 distinct) -> dist/course.json
```<!-- /facts -->

## What is deliberately absent

No accounts, no grading, no completion tracking, no attempt to be an LMS. The course
is a sequence of readings with an argument attached, compiled from the same notes the
map renders. Anything more would add a backend to a static site for no pedagogical
gain.
