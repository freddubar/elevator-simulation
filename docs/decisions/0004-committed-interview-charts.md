# Keep reproducible interview charts with the repository

Issue #35 removed the old SVG chart drawer to keep the rules engine lean and expected presentation charts to be drawn from the experiment tables. For the interview, keep the charting code in `elevator_display/` and commit its reproducible SVG outputs in `docs/figures/`: they make the already-computed fairness and load trade-offs visible in the public README without adding dependencies or putting display code back in the engine.

Fred chose this on 2026-12-07, knowing it reverses #35 ("Yes—intentionally add the reproducible SVGs in docs/figures and link them from README"); built in #44.
