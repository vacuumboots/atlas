# Writing an episode note

The map has one node per thing worth knowing. Until now an episode of a series was not a
thing: the scope rule said episodes are the unit of a rewatch, not of a graph, and only a
structurally load-bearing episode (Smokers Allowed) earned a node.

The Rehearsal breaks that rule on purpose. Each episode is its own experiment, with its own
subject, its own apparatus and its own cost, and the argument of the whole course depends
on the difference between them. One node called "The Rehearsal" cannot hold six
experiments, so the episodes become nodes and the series node becomes the overview that
links them.

## One node per episode

```
vault/03-works/rehearsal-s01e01-orange-juice-no-pulp.md
vault/03-works/rehearsal-s01e02-scion.md
vault/03-works/rehearsal-s01e03-gold-digger.md
vault/03-works/rehearsal-s01e04-the-fielder-method.md
vault/03-works/rehearsal-s01e05-apocalypto.md
vault/03-works/rehearsal-s01e06-pretend-daddy.md
```

Frontmatter, using the fields the compiler already understands:

```yaml
---
title: "Orange Juice, No Pulp"
type: work
medium: rehearsal-episode
network_or_studio: "HBO"
era: streaming-synthesis
year_start: 2022
year_end: 2022
episode: s01e01
series: the-rehearsal
summary: "One sentence: what this episode sets out to do and what it actually does."
tags: [episode, season-one, consent, rehearsal, <subject-name>]
edges:
  part_of: [the-rehearsal]
  uses_mechanism: [the-fielder-method, surrogate-casting]
sources: [...]
---
```

Ids are long and ugly on purpose. `rehearsal-s01e01-...` sorts by series and episode in a
file listing, survives a rename of the title, and cannot collide with a person or a film.

Edges to use: `part_of` to the series, `uses_mechanism` to whatever the episode attacks,
`prefigures` when an episode invents something a later production depends on,
`featured_artifact` when a replica or prop is the episode's centre. The series node gets
the reciprocal `contains` or keeps its own `featured_artifact` list.

## The nine sections, with word targets

The point of a fixed skeleton is that two episode notes can be compared. If section four
is thin in one note and enormous in another, that is a fact about the episodes, not about
how tired I was. Total target is 900 to 1,200 words.

1. **What the episode asks you to accept** (100 to 150 words)
   The premise as offered to the viewer before anything goes wrong. Not a synopsis. What
   the episode claims it is about in its first five minutes.

2. **The person, and the thing they are avoiding** (150 to 200 words)
   Who the subject is, how they were recruited, and the problem in their own words with a
   quote. The lie, the fear, the conversation. This is the only section where the subject
   gets to be the main character, and it should be written as if they are.

3. **What got built** (150 to 200 words)
   The apparatus: replicas, casts, charts, schedules. Be specific and count things. This
   is the section that earns the artifact nodes, so every object named here should link to
   one (`[[alligator-lounge-replica]]`, `[[chest-laptop-harness]]`).

4. **The rehearsals, and what changed between them** (200 to 250 words)
   The runs, in order, and the adjustment after each. This is the heart of the note and
   the part a recap skips. What was learned in run three that changed run four?

5. **The real thing** (150 to 200 words)
   What happened when the rehearsal ended and the actual conversation took place, or
   failed to. Keep it factual and quote the outcome, including the anticlimax.

6. **The turn** (120 to 180 words)
   The moment the episode changes what it is about: the camera moving to the crew, the
   subject becoming the operator, the apparatus outliving its purpose. Every strong
   episode has one and it is usually unremarked.

7. **What it cost, and who paid** (100 to 150 words)
   Money, privacy, embarrassment, obligation. Name the person who carries it. If the
   answer is "nobody, this time", say that, because a null result is evidence.

8. **Where it sits in the argument** (100 to 150 words)
   The forward and backward links: which mechanism this episode advances, what it
   prefigures, what it repeats. This is the paragraph that makes the node part of a course
   rather than a review.

9. **Contested points and sources** (a list, no padding)
   Two to six sources, each opened before it is cited. Any claim where the sources
   disagree gets labelled here, with the disagreement described rather than resolved by
   preference.

## Four rules

- **Every claim carries a citation inline**, in the house form
  `([Vulture](https://...))`. A note that cannot be checked is not a note.
- **Contested claims stay contested.** If a recap asserts something the episode does not
  show, write "the recap reads it as" and move on. The graph's value is that it does not
  launder a claim into a fact.
- **No em dashes and no recap voice.** The note is written for a reader who has seen the
  episode and wants the argument, not for someone choosing what to watch.
- **Nothing from a trailer or a memory.** Facts come from the episode's own press coverage
  and the episode. If a detail cannot be sourced, it does not go in.

## Source recipe per episode

Four sources, in this order, because each answers a different question:

1. A scene-by-scene recap (Vulture runs one per episode) for what happens and in what
   order, plus quotes.
2. A craft or production piece (IndieWire, the production designers, the casting) for what
   was built and how.
3. One essay or review with an argument (Cinema Scope, the New Yorker) for the reading
   that is not mine.
4. A reference page (Wikipedia, HBO) for dates, episode numbers and credits.

Then check them: `python scripts/check_sources.py --only vault/03-works/<file>.md`.

## Tonight, in order

Season one first, one episode per pass, about 45 minutes each once the pattern is set.
Episode one goes first because it establishes the form and the vocabulary the other five
reuse.

| Pass | File | Note |
| --- | --- | --- |
| 1 | s01e01 Orange Juice, No Pulp | The template. Two rehearsals running at once: Kor's confession and Fielder's acquisition of Kor's trust. |
| 2 | s01e02 Scion | Angela and the eighteen-year parenthood simulation. The first subject who is not solving a single conversation. |
| 3 | s01e03 Gold Digger | The grandson, and the first episode where a subject's performance starts to worry the production. |
| 4 | s01e04 The Fielder Method | The actors train on the method itself. This is the mechanism node wearing an episode's clothes. |
| 5 | s01e05 Apocalypto | The largest build, and the one where the participants' reality stops being manageable. |
| 6 | s01e06 Pretend Daddy | The cost, arriving. Written last because it only makes sense against the other five. |

Each pass: gather sources (10 min), write the nine sections (25 min), run the gate (5 min),
commit (5 min).

## The gate, exactly

```
python scripts/build_graph.py --strict
python scripts/build_course.py
python scripts/coverage.py
python scripts/check_sources.py --only vault/03-works/<file>.md
python scripts/docs_facts.py --write
python -m unittest discover -s tests
python scripts/bundle.py
```

Then claim and release the target so the pipeline knows:

```
python scripts/pipeline.py claim <id> --agent <name>
python scripts/pipeline.py release <id> --status done --note "<words>/<sources>"
```

## Course wiring

Episode notes are `important` tier, not `core`: the course cannot require a student to
have seen all six before the argument lands, but each one is reachable from a reading in
Module III. Add the episode to the module's `readings` list and to a session's reading
list, and the tiered reach check keeps it honest.

The series node keeps the overview and the thesis. The episodes carry the evidence. If a
sentence in [[the-rehearsal]] needs an example, it should link to the episode rather than
retell it.
