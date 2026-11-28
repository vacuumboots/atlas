# Brief for a stronger model

You are being consulted on a project that has shipped, works, and feels thin. I do not want
praise and I do not want a rewrite. I want you to work out what the project is actually for,
and say what is missing.

## What exists

A single git repo (Atlas) with three layers over one data source.

1. A Markdown vault of 40 notes with typed edges in YAML frontmatter. Node types: person,
   work, persona, mechanism, artifact. Predicates are a fixed vocabulary (appeared_in,
   portrayed_by, reenacts, uses_mechanism, prefigures, featured_artifact, part_of, produced,
   bridges, created_persona). Build script resolves every id, rejects unknown predicates,
   rejects a source listed but not cited in the body, computes a content hash.

2. A compiled map at atlas.returnspace.net. Positions computed at build time (eras are
   regions), no runtime simulation. Click a node, get the note body and its sources, follow
   an edge.

3. A course compiled from YAML: 12 modules, FILM-404 / SOC-312, "Meta-Performance and the
   Recursive Fraud", 61 readings, 2 authored sessions of 90 minutes with lecture prose,
   seminar prompts, a glossary and a written assignment. Every reading must resolve to a
   node, so a lesson cannot outlive its evidence.

4. A coverage checklist of 58 items (core / important / lineage) with per-item requirements
   for sources, word count, being taught, and being in a session. Currently 13 covered, 25
   thin, 20 missing. A gate fails CI if a core item is not taught or is unreachable.

## The subject and the argument

Nathan Fielder: Nathan for You, The Rehearsal, The Curse, Finding Frances, How To with John
Wilson, and the Elizabeth Holmes documentary You Can See Everything, plus the lineage
(F for Fake, Symbiopsychotaxiplasm, An American Family, Synecdoche New York) and the
adjacent fraud drama (The Dropout, Inventing Anna, WeCrashed).

The thesis the notes keep circling: Fielder's productions are machines for converting
control into intimacy. A replica is built so a person can be honest inside it; a surrogate
is cast so a conversation can be run twice; consent is obtained for one thing and used for
another, without anybody lying. The course asks what that does to the idea of a documentary
subject, and to the audience that enjoys it.

## What is wrong, in my words

Every note is built from published recaps, reviews and reference pages. Nothing comes from
the work itself except what a recap describes. So the notes are confident, well-structured,
sourced, comparable, and thin: they describe episodes accurately and argue about them in
secondhand terms. Two of the six episode notes exist, four are missing. The three most
recent were written by parallel worker models against a fixed nine-section template and they
read like it: correct shapes, no texture, no scene-level evidence beyond what a reviewer
noticed.

## What I am asking you for

Answer in prose, in this order, and be blunt.

1. What is this project actually for? Name the one thing it should be, and the thing it is
   currently drifting into being.
2. What should the course argue that it currently does not? Give the argument in three
   sentences, and name the two modules that would have to change to carry it.
3. Where is the thinness structural rather than stylistic? Distinguish between (a) missing
   primary material, (b) a template that rewards coverage over insight, (c) a checklist that
   counts words instead of ideas, and (d) a subject too small to carry a twelve-module course
   without padding.
4. If you could add ten nodes to maximise understanding per node, what are they, and why
   those ten rather than the obvious forty?
5. How should a note be written so that it is evidence rather than commentary, given that the
   writer cannot watch the episodes and can only read what is published? Be concrete about
   what a note should contain, and what it should refuse to contain.
6. What is the single change to the build, the schema or the checklist that would do most to
   stop the drift, and what would it cost to retrofit?

Constraints on your answer: no flattery, no restating my framing back to me, no list of ten
improvements where one is needed. If the honest answer is that the course should be smaller,
say so and say what to cut.
