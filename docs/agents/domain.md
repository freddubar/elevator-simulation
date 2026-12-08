# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root, or
- **`GLOSSARY-MAP.md`** at the repo root if it exists: it points at one `GLOSSARY.md` per context. Read each one relevant to the topic.
- **`docs/assumptions.md`**: every rule of the simulation (A–D and F tables), with who settled it and why. Check it before changing behaviour.
- **`docs/display-rules.md`**: how the animation pages and the README's charts look (E rules and F9). They change nothing in the simulation.
- **`docs/decisions/`**: this repo's ADRs (decision notes): read those that touch the area you're about to work in.

If any of these files don't exist, **proceed silently**. Don't flag their absence; don't suggest creating them upfront. The `/domain-modeling` skill (reached via `/grill-with-docs` and `/improve-codebase-architecture`) creates them lazily when terms or decisions actually get resolved.

## File structure

This repo is single-context. Its decision notes live in `docs/decisions/` (where other repos use `docs/adr/`):

```
/
├── GLOSSARY.md
├── docs/assumptions.md
├── docs/display-rules.md
├── docs/decisions/
│   ├── 0001-fixed-assignment-and-recall.md
│   └── 0002-stop-costs-one-time-step.md
└── elevator/
```

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR conflicts

If your output contradicts an existing ADR, surface it explicitly rather than silently overriding:

> _Contradicts decision 0001 (fixed assignment), but worth reopening because…_
