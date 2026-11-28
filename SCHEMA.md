# Schema

The vault is the source of truth. `scripts/build_graph.py` compiles it into
`dist/index.json` for the explorer, `dist/notes/<id>.json` for each note body, and rejects any note that breaks the rules
below. If the build fails, the note is wrong, not the script.

## Files

- One note per entity, kebab-case filename. The filename is the node id and the
  URL fragment (`#node=emma-stone`). Renaming a file breaks every link to it, on
  purpose: the build tells you exactly where.
- Notes live in exactly one of the five numbered folders. The folder decides the
  node type.
- `_drafts/` is not compiled. Put half-finished notes there.

## Folders to types

| Folder | Type |
| :--- | :--- |
| `vault/01-people/` | `person` |
| `vault/02-personas/` | `persona` |
| `vault/03-works/` | `work` or `broadcast-segment` |
| `vault/04-mechanisms/` | `mechanism` |
| `vault/05-artifacts/` | `artifact` |

## Required frontmatter

```yaml
---
title: "Emma Stone"
type: person
era: a24-meta
year_start: 2023
summary: "One sentence, plain, no marketing."
tags: [actor, connector]
edges:
  appeared_in: [the-curse]
  bridges: [nathan-fielder, amanda-seyfried]
sources:
  - https://a24films.com/films/you-can-see-everything
---
```

`year_end` and `medium` / `network_or_studio` are optional and used by the
inspector. `year_start` drives the timeline slider.

`sources` is a list of bare URLs. Every claim should be checkable from one of
them. The build warns on notes with no sources; that warning list is the
research backlog, and `--strict` refuses to pass while any note is uncited.

## Eras

A controlled list. `era` is the narrative period a node enters the universe in,
not the range of years in its note.

| Era | Years | What it covers |
| :--- | :--- | :--- |
| `theranos` | 2003 to 2018 | The source story: Theranos, the persona, the collapse |
| `canadian-prequel` | 2007 to 2010 | 22 Minutes, Love and Cameras in America |
| `comedy-central` | 2013 to 2017 | Nathan for You, Finding Frances |
| `streaming-synthesis` | 2020 to 2025 | How To, The Rehearsal, The Dropout, The Curse |
| `a24-meta` | 2023 to 2026 | The Curse's A24 line and You Can See Everything |

## Predicates

Every edge is a YAML list of target ids under a predicate key. The arrow is the
direction the sentence reads.

| Predicate | Direction | Reads as |
| :--- | :--- | :--- |
| `created_persona` | person -> persona | Fielder created Character Nathan |
| `portrayed_by` | person or persona -> person | Holmes is portrayed by Seyfried |
| `reenacts` | person -> person or persona | Seyfried reenacts Holmes on camera |
| `appeared_in` | person or persona -> work | Stone appeared in The Curse |
| `directed_or_created` | person -> work | Fielder directed The Rehearsal |
| `produced` | person -> work | Fielder executive produced How To |
| `bridges` | person -> person | Stone introduced Fielder to Seyfried |
| `uses_mechanism` | work -> mechanism | The Rehearsal uses surrogate casting |
| `prefigures` | work or mechanism -> work or mechanism | Finding Frances prefigures You Can See Everything |
| `featured_artifact` | work or persona -> artifact | The Rehearsal features the chest laptop harness |
| `part_of` | work -> work | An episode belongs to its series |

`mentions` is not authorable. It is generated from `[[wikilinks]]` in the body so
prose links show up as dashed secondary edges, and the UI can toggle them off.

Two rules that keep the graph readable at scale:

1. Do not put a whole show in one note. If an entity changes ontological layer
   (Fielder the director, Character Nathan the on-screen foil, Asher Siegel the
   fictional mirror), it gets its own note.
2. If a fact needs a sentence in prose, use a wikilink. If it needs to be
   filterable, use a typed edge. The graph shows the second kind by default.

## Provenance

A note is a claim with evidence attached, and the build treats the two halves as one
object.

- At least two distinct `sources:` per note. One page cannot defend a note, and the
  compiler warns below two.
- Every factual sentence carries an inline citation link, written as a normal Markdown
  link with the publication as its text: `([Wikipedia](https://...))`.
- The check runs in both directions. A body link that is missing from the frontmatter
  is an error; a frontmatter source that is never cited in the body is a warning. Under
  `--strict` both fail.
- A claim you cannot source is rewritten as an observation about the work, or cut. The
  history of a cut-and-reinstated claim belongs in the note, not in a private memory.

Wikilinks (`[[id]]`) are the exception: they are internal, they become `mentions` edges,
and they need no citation because the linked note carries its own.

## Who earns a node

Producers, directors and performers: the people who set the creative terms or
appear on camera. An editor or a cinematographer does not get a node, however much
their work shapes the result, because this is a map of performance and authorship
rather than a credits database. The same test applies to companies and studios,
which stay as a `network_or_studio` field rather than nodes.

Episodes do not get their own type either. A finale that matters structurally,
like Finding Frances, is a `work` in `03-works/`. If episodes later earn a node,
they earn it as `work`, not as a new type.

## What the build enforces

- Frontmatter present, parses, and carries `title`, `type`, `summary`.
- `type` allowed, and matching the folder.
- `era` from the controlled list.
- Every edge target exists. Every `[[wikilink]]` resolves.
- Predicate names from the table above.
- No duplicate node ids.

Warnings (orphan nodes, duplicate edges) print but do not fail the build unless
you pass `--strict`.
