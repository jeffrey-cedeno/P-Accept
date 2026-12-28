# P-Accept for catalysis and chemical engineering (experimental companion)

This fork retains the original P-Accept v4.2 for supported conference workflows and adds a separate, uncalibrated journal-review workflow. It reuses P-Accept's PDF extraction, strict text blinding and optional masked page montages, then asks two independently run reviewers to compare the same anonymous cohort with a domain-specific rubric. The companion does not call a model itself, access the network, fit a calibrator or produce acceptance odds. It is a reproducible reviewer benchmark, not a substitute for peer review. No real manuscripts or reference PDFs are bundled.

## Install (PowerShell)

```powershell
git clone https://github.com/jeffrey-cedeno/P-Accept.git
cd P-Accept
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\p-accept-catalysis.exe --help
```

For macOS/Linux: use `python3 -m venv .venv`, `source .venv/bin/activate` and `python -m pip install -e .`. The companion is also available as `python -m p_accept.catalysis`.

## Reference selection

Create a private directory **outside the repository** and store legal local copies of the draft and ten unique published same-journal, same-article-type references with similar scientific scope. The accepted-papers catalog distributed upstream does not cover catalysis journals. Use publisher records or DOI metadata to verify the references, prefer comparable recent work and manually check topic relevance; the program checks manifest structure, recent years, distinct DOI and file content but does not independently verify publisher metadata or topic match. For reviews match review design (systematic vs narrative, for example) as closely as possible.

Create `refs.json` there as a JSON list of ten objects like this illustrative entry (replace with real, verified metadata):

```json
[
  {
    "file": "reference-01.pdf",
    "doi": "10.12345/example-replace-with-real-doi",
    "venue": "Target Journal",
    "year": 2026,
    "article_type": "experimental",
    "verified_published": true
  }
]
```

`file` is relative to the manifest (absolute paths also accepted). All reference publication years must be within the three calendar years preceding the requested submission year. The same journal and article type are required. Do not set verified_published until you have verified each article; the illustrative DOI is not a real reference.

## Prepare a blind arena

Example PowerShell commands from the repository root; substitute your private paths and actual target journal:

```powershell
.\.venv\Scripts\p-accept-catalysis.exe prepare --candidate "C:\Research\private\draft.pdf" --references "C:\Research\private\refs.json" --kind experimental --venue "Target Journal" --year 2027 --workdir "C:\Research\private\review-01"
```

Use `--kind review` for a literature review, or add `--vision` for masked page montages. The run directory must not exist. `arena/` contains anonymously ordered texts and cohort metadata; `sealed/` contains the identity map. Keep both private; do not give the sealed mapping to reviewers. Manually inspect the arena for remaining author/journal/DOI cues or extraction loss; upstream anonymization was developed for computer science and is not guaranteed for other journal layouts.

## Review and report

Use two distinct evaluator sessions with the [review rubric and JSON contract](.agents/skills/p-accept-catalysis/references/rubric.md). Give each only arena/ and the rubric, no candidate identity, original files or previous reviews. Choose model/provider according to confidentiality and licensing restrictions. A cloud model receives manuscript content even if it is anonymized. If use of the cloud is not authorized, use a permitted local evaluator or do not proceed.

Save both responses locally as JSON files. Then:

```powershell
.\.venv\Scripts\p-accept-catalysis.exe report --workdir "C:\Research\private\review-01" --reviews "C:\Research\private\reviewer-a.json" "C:\Research\private\reviewer-b.json"
```

Outputs: private `review.md` and `review.json`. The report validates complete permutations, reviewer IDs, cohort hashes and exact evidence excerpts; it reveals the draft's ranks after both reviews, retains disagreements and classifies suggested actions as writing, reanalysis, new evidence or narrowing a claim. It cannot verify scientific truth, reviewer independence or that a recommendation is correct. No probabilities, percentages or acceptance predictions are reported.

## Codex and Claude Code / Orca

Project-scoped skill: [p-accept-catalysis/SKILL.md](.agents/skills/p-accept-catalysis/SKILL.md). Use Codex from the fork's working directory (project agents skills) or copy the full skill directory into your runner's configured skills directory. For Claude Code, copy the full skill directory into `.claude/skills/p-accept-catalysis` in the workspace or your own Claude skills location as appropriate. Ensure the companion CLI is installed and on PATH, or use its full executable path. Orca launches the configured agents; no Orca-specific installation is performed automatically.

Example: "Use p-accept-catalysis to prepare a comparative review of this experimental manuscript. Review against ten verified same-journal publications, use independent sessions and don't estimate acceptance likelihood."

## Tests

```bash
python -m unittest discover -s tests -p test_catalysis_companion.py
```

The tests use generated synthetic PDFs, not real research. This is an initial domain adaptation; there is no independent benchmark of model accuracy for catalysis journals yet. Do not optimize solely for the ranking or automate edits without human approval. Keep all research data and outputs outside Git.
