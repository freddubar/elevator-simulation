# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root, or
- **`GLOSSARY-MAP.md`** at the repo root if it exists: it points at one `GLOSSARY.md` per context. Read each one relevant to the topic.
- **`docs/assumptions.md`**: every rule of the simulation (A–D and F tables), with who settled it and why. Check it before changing behaviour. This repo keeps no ADRs: a choice weighed against alternatives is a rule like any other, and its Why cell says what was turned down.
- **`docs/display-rules.md`**: how the animation pages and the README's charts look (E rules and F9). They change nothing in the simulation.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms actually get resolved; when it would write an ADR here, add or update the rule in `docs/assumptions.md` (or `docs/display-rules.md`) instead.

## File structure

This repo is single-context, with no `docs/adr/`:

```
/
├── GLOSSARY.md
├── docs/assumptions.md
├── docs/display-rules.md
└── elevator/
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

Every line you add to `GLOSSARY.md` or change in it is approved wording, like a README line: the interviewers read the glossary. Quote each one whole to the owner, in the same round as the effort's other wording, before it is committed. On #63 three new terms and two changed definitions reached him only at review.

## Rules that cite a changed rule

When a change makes a rule say something new, `git grep` the docs for that rule's id (`G4`, `E13`) and recheck every line that cites it: on #81 the change at floor 1 left the "carried" rule (D4, "…to change at the sky lobby (G4)") and the Follow-box rule (E10, "…their call at the sky lobby, E13") saying the old thing, and only the reviewers found them.

## Rules whose computation changes

When a change alters what a rule computes (a new term in added time, a new cost), the lines that describe the computation in their own words cite no rule id, so the grep above misses them. `git grep -n -i` the computation's defining words (for added time: "weight ×", "added time", "delay to") across `README.md`, `docs/`, `GLOSSARY.md` and `site/slides/`, and put every line found into the effort's wording round. On #110 rule C12 changed added time; C5's "With weight 1 every result is exactly what it was before the weight existed", the glossary's Added time and `docs/design.md`'s scheduler seam kept the old formula until review.

## Flag rule conflicts

If your output contradicts a settled rule (the ADRs of other repos), surface it explicitly rather than silently overriding:

> _Contradicts assumption B1 (fixed assignment), but worth reopening because…_
