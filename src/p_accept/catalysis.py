"""Uncalibrated, blind peer-review workflow for chemical engineering manuscripts."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DIMENSIONS = ("novelty", "methodology", "evidence", "analysis", "clarity", "claim_support")
KINDS = ("experimental", "review")
SEVERITIES = ("minor", "major", "critical")
ACTIONS = ("writing", "reanalysis", "new_evidence", "narrow_claim")
DOI = re.compile(r"^10\.\d{4,9}/\S+$", re.I)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def normalized(text):
    return " ".join(str(text).split())


def check_private_location(path):
    path = Path(path).expanduser().resolve()
    if any((p / ".git").exists() for p in (path, *path.parents)):
        raise ValueError("Use a private work directory outside any Git checkout.")
    return path


def validate_references(candidate, manifest_path, venue, kind, year):
    manifest_path = Path(manifest_path).resolve()
    records = read_json(manifest_path)
    if not isinstance(records, list) or len(records) != 10:
        raise ValueError("Provide exactly ten manually verified same-field published references.")
    candidate = Path(candidate).resolve()
    if not candidate.is_file() or candidate.suffix.lower() != ".pdf":
        raise ValueError("Candidate must be a PDF.")
    hashes = {sha(candidate)}
    dois = set()
    paths = []
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("Each reference must be an object.")
        if item.get("verified_published") is not True:
            raise ValueError("Verify each publication against its publisher or DOI first.")
        if item.get("article_type") != kind or normalized(item.get("venue", "")).casefold() != normalized(venue).casefold():
            raise ValueError("All references must match article type and venue.")
        pub_year = item.get("year")
        if type(pub_year) is not int or not year - 3 <= pub_year < year:
            raise ValueError("Reference publication year must be within the previous three calendar years.")
        doi = str(item.get("doi", "")).strip().lower()
        if not DOI.fullmatch(doi) or doi in dois:
            raise ValueError("Missing, invalid or duplicate DOI.")
        file = item.get("file")
        if not isinstance(file, str) or not file.strip():
            raise ValueError("Missing reference filename.")
        path = (manifest_path.parent / file).resolve()
        if not path.is_file() or path.suffix.lower() != ".pdf":
            raise ValueError(f"Reference PDF missing: {path.name}")
        digest = sha(path)
        if digest in hashes:
            raise ValueError("Duplicate reference PDF or candidate included.")
        hashes.add(digest)
        dois.add(doi)
        paths.append((path, item))
    return paths


def prepare(args):
    from p_accept.blind import blind_pdf_file, create_sealed_pool, render_blind_page_montages
    candidate = Path(args.candidate).resolve()
    refs = validate_references(candidate, args.references, args.venue, args.kind, args.year)
    work = check_private_location(args.workdir)
    if work.exists():
        raise ValueError("Work directory already exists; choose a new directory.")
    work.mkdir(mode=0o700, parents=True)
    try:
        raw_candidate = blind_pdf_file(candidate, paper_id="candidate", label="candidate")
        raw_refs = [blind_pdf_file(path, paper_id=f"ref_{i:02d}", venue=item["venue"],
                    year=item["year"], label="accepted") for i, (path, item) in enumerate(refs, 1)]
        pool = create_sealed_pool(raw_candidate, raw_refs, max_body_chars=70000, strict=True,
                                  include_title=False, preserve_technical_appendix=True)
        if not all(p.audit_passed for p in pool.papers):
            raise ValueError("Upstream blinding audit failed. Do not share this run.")
        arena, _ = pool.save(work / "arena", work / "sealed")
        if args.vision:
            for p in pool.papers:
                source = pool.key_map[p.anon_id]["source_path"]
                render_blind_page_montages(source, arena / "images" / p.anon_id)
        ids = sorted(p.anon_id for p in pool.papers)
        digests = {pid: sha(arena / f"{pid}.md") for pid in ids}
        cohort_id = hashlib.sha256(json.dumps(digests, sort_keys=True).encode()).hexdigest()
        write_json(arena / "cohort.json", {"cohort_id": cohort_id, "paper_ids": ids,
                   "article_type": args.kind, "dimensions": DIMENSIONS, "text_sha256": digests,
                   "masked_images": bool(args.vision)})
        print(f"Blind arena: {arena}\nKeep the sealed directory private. Manually inspect for identity leakage before sharing.")
        print("No model called, no network request, no probability of acceptance estimated.")
        return 0
    except Exception:
        print("Preparation failed; keep work directory private and do not use partial files.", file=sys.stderr)
        raise


def validate_review(review, meta, arena):
    if not isinstance(review, dict) or review.get("cohort_id") != meta["cohort_id"]:
        raise ValueError("Review is for a different cohort.")
    reviewer = review.get("reviewer")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("Reviewer identifier required.")
    ids = set(meta["paper_ids"])
    rankings = review.get("rankings")
    if not isinstance(rankings, dict) or set(rankings) != set(DIMENSIONS):
        raise ValueError("Provide all six dimension rankings.")
    for dim, order in rankings.items():
        if not isinstance(order, list) or len(order) != len(ids) or set(order) != ids:
            raise ValueError(f"{dim}: ranking must be a permutation of every anonymous ID.")
    observations = review.get("observations")
    if not isinstance(observations, dict) or set(observations) != ids:
        raise ValueError("Include an observation list (possibly empty) for every paper.")
    for pid, entries in observations.items():
        if not isinstance(entries, list):
            raise ValueError(f"{pid}: observations must be a list.")
        paper = normalized((arena / f"{pid}.md").read_text(encoding="utf-8"))
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("severity") not in SEVERITIES or entry.get("action_type") not in ACTIONS:
                raise ValueError(f"{pid}: invalid severity or action_type.")
            if entry.get("dimension") not in DIMENSIONS:
                raise ValueError(f"{pid}: invalid dimension.")
            for key in ("evidence", "issue", "action"):
                if not isinstance(entry.get(key), str) or not entry[key].strip():
                    raise ValueError(f"{pid}: missing {key}.")
            evidence = normalized(entry["evidence"])
            if len(evidence) < 20 or evidence not in paper:
                raise ValueError(f"{pid}: evidence must be an exact excerpt of at least 20 characters from its blind text.")
    return reviewer.strip()


def report(args):
    work = check_private_location(args.workdir)
    arena = work / "arena"
    meta = read_json(arena / "cohort.json")
    for pid, digest in meta["text_sha256"].items():
        if sha(arena / f"{pid}.md") != digest:
            raise ValueError("Arena changed after preparation; start a new run.")
    reviews = [read_json(path) for path in args.reviews]
    if len(reviews) < 2:
        raise ValueError("At least two independently produced reviews are required.")
    names = [validate_review(r, meta, arena) for r in reviews]
    if len(set(n.casefold() for n in names)) != len(names):
        raise ValueError("Reviewer identifiers must be distinct.")
    manifest = read_json(work / "sealed" / "sealed_manifest.json")
    candidate = manifest["candidate_anon_id"]
    if candidate not in meta["paper_ids"]:
        raise ValueError("Invalid sealed mapping.")
    n = len(meta["paper_ids"])
    lines = ["# Catalysis comparative review", "", "**UNCALIBRATED — not an acceptance prediction.**",
             "", f"Article type: {meta['article_type']}; cohort: {n} papers; reviewers: {len(reviews)}.",
             "Ranking 1 is strongest within this particular cohort. Reviewer independence is user-attested, not verified.",
             "", "| Dimension | " + " | ".join(nm.replace("|", " ") for nm in names) + " | Rank spread |",
             "|---|" + "---:|" * (len(names) + 1)]
    summary = {}
    for dim in DIMENSIONS:
        positions = [r["rankings"][dim].index(candidate) + 1 for r in reviews]
        spread = max(positions) - min(positions)
        summary[dim] = {"ranks": dict(zip(names, positions)), "spread": spread}
        lines.append("| " + dim + " | " + " | ".join(f"{p}/{n}" for p in positions) + f" | {spread} |")
    lines += ["", "## Evidence-linked observations", "",
              "Keep disagreements visible. Do not equate absent reporting with absent experiments.",
              "Verify claims and suggested changes against original data; no automatic manuscript edits."]
    findings = []
    for name, review in zip(names, reviews):
        lines += ["", f"### {name}"]
        entries = review["observations"][candidate]
        findings.extend({"reviewer": name, **item} for item in entries)
        for item in entries:
            lines += ["", f"- **{item['severity']} / {item['dimension']} / {item['action_type']}** — {item['issue']}",
                      f"  - Evidence: {normalized(item['evidence'])}", f"  - Action: {item['action']}"]
        if not entries:
            lines.append("- No evidence-linked observations supplied.")
    lines += ["", "## Limitations", "", "Published peers are not a rejected-paper sample; rank cannot be converted to acceptance probability.",
              "The excerpt validator checks presence, not scientific truth. Masked visuals can miss details; inspect original figures privately.",
              "Do not optimize only for rank; hold the peer cohort fixed when comparing revisions and use an independent final check."]
    (work / "review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    write_json(work / "review.json", {"calibrated": False, "cohort_id": meta["cohort_id"],
               "rankings": summary, "findings": findings})
    print(f"Private reports: {work / 'review.md'} and {work / 'review.json'}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="Create a local blind arena")
    p.add_argument("--candidate", required=True)
    p.add_argument("--references", required=True, help="JSON manifest of ten verified published PDFs")
    p.add_argument("--kind", choices=KINDS, required=True)
    p.add_argument("--venue", required=True)
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--workdir", required=True)
    p.add_argument("--vision", action="store_true", help="Include upstream blind-masked page montages")
    p.set_defaults(handler=prepare)
    r = sub.add_parser("report", help="Unseal and report independent rankings")
    r.add_argument("--workdir", required=True)
    r.add_argument("--reviews", nargs="+", required=True)
    r.set_defaults(handler=report)
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
