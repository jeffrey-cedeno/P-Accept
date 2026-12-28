---
name: p-accept-catalysis
description: Diagnose catalysis, materials and chemical engineering manuscripts using blind comparative peer review against published same-journal articles. Use for experimental papers or literature reviews, manuscript auditing, evidence-linked revision plans and independent reviewer comparison without predicting acceptance.
---

# P-Accept Catalysis

Use this companion workflow in the fork of P-Accept. Do not use the upstream calibrated `evaluate` command for journal acceptance estimates: its calibration comes from computer science, not chemical engineering.

1. Ask for the candidate PDF, intended journal, submission year, article type (experimental/review), and ten legally accessible published reference PDFs matching field, venue and article type. Prefer comparable reaction, materials, methods and study scope, with publication years in the previous three calendar years. Verify DOI and publication source; do not search using confidential draft text. Record refs in the local JSON format documented in the fork's CATALYSIS.md guide. Do not fabricate peers or acceptance rates.
2. Use a private work directory outside all Git checkouts. Confirm the selected evaluator/provider and permission to process an unpublished draft or licensed full text before sharing it with any model. Anonymization does not make confidential text public.
3. Run `p-accept-catalysis prepare --candidate DRAFT.pdf --references refs.json --kind experimental --venue "Journal Name" --year 2027 --workdir /private/new-run`. Use `review` for reviews and optionally `--vision` for blind-masked page montages. Inspect the arena privately for residual identities and extraction loss before any reviewer sees it; withhold the sealed directory and original PDFs.
4. Have two independent model sessions review the same arena using [the rubric and JSON contract](references/rubric.md). Only provide the arena and rubric, not the sealed map, candidate identity or another review. Use separate sessions (e.g. Codex and Claude via the user's configured runner); do not falsely claim isolation or model independence. Stop if independent evaluation cannot be arranged. Save the two JSON objects privately.
5. Run `p-accept-catalysis report --workdir /private/new-run --reviews reviewer-a.json reviewer-b.json`. Present the rank matrix and evidence-linked issues, separated by severity and action type; explicitly report disagreement and limitations. The output is local Markdown and JSON, not an acceptance probability.
6. Ask the author to approve each change; do not alter data, references, figures or experimental facts. For revisions retain the same reference set, reblind with a new run, evaluate independently and compare the actual changes in scientific evidence and reporting, not just the ranking.

Never commit or upload manuscript PDFs, blind text, reference PDFs, sealed maps or review results to GitHub. If a tool asks for additional access, obtain explicit authorization first. Do not invent a model score or use the upstream P(Accept) output for this domain.
