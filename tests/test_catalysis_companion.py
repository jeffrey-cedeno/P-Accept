"""Synthetic tests: never use real manuscripts or network calls."""
import json
import tempfile
import unittest
from pathlib import Path

import pymupdf
from p_accept import catalysis


class CatalysisWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest = self.root / "refs.json"
        self.work = self.root / "run"
        self.candidate = self.root / "candidate.pdf"
        self.make_pdf(self.candidate, 0)
        self.records = []
        for i in range(1, 11):
            p = self.root / f"ref{i}.pdf"
            self.make_pdf(p, i)
            self.records.append({"file": p.name, "doi": f"10.12345/synthetic{i}",
                "venue": "Synthetic Journal", "year": 2025, "article_type": "experimental",
                "verified_published": True})
        catalysis.write_json(self.manifest, self.records)

    def make_pdf(self, path, i):
        doc = pymupdf.open()
        for j in range(4):
            page = doc.new_page()
            text = (f"Abstract\nSynthetic test catalyst {i} measured in a fixed bed.\n"
                    "Introduction\nThis fictitious text is only a software fixture.\n"
                    "Methods\nThe catalyst was tested at a controlled temperature.\n"
                    "Results\nNo real experimental data are present.\n") if j == 0 else (
                    f"Results section {j}\nThe catalyst was tested at a controlled temperature.\n"
                    f"This fictitious test fixture uses identifier {i}.\n" * 10)
            page.insert_text((60, 65), text, fontsize=10)
        doc.save(path)
        doc.close()

    def prepare(self):
        return catalysis.main(["prepare", "--candidate", str(self.candidate), "--references",
            str(self.manifest), "--kind", "experimental", "--venue", "Synthetic Journal",
            "--year", "2026", "--workdir", str(self.work)])

    def test_duplicate_reference_rejected(self):
        self.records[1]["file"] = self.records[0]["file"]
        catalysis.write_json(self.manifest, self.records)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            catalysis.validate_references(self.candidate, self.manifest, "Synthetic Journal", "experimental", 2026)

    def test_wrong_article_type_rejected(self):
        self.records[1]["article_type"] = "review"
        catalysis.write_json(self.manifest, self.records)
        with self.assertRaisesRegex(ValueError, "article type"):
            catalysis.validate_references(self.candidate, self.manifest, "Synthetic Journal", "experimental", 2026)

    def test_git_checkout_rejected(self):
        (self.root / ".git").mkdir()
        with self.assertRaisesRegex(ValueError, "Git checkout"):
            catalysis.check_private_location(self.work)

    def test_end_to_end(self):
        self.assertEqual(self.prepare(), 0)
        arena = self.work / "arena"
        meta = catalysis.read_json(arena / "cohort.json")
        sealed = catalysis.read_json(self.work / "sealed" / "sealed_manifest.json")
        ids = meta["paper_ids"]
        self.assertEqual(len(ids), 11)
        self.assertNotIn("candidate_anon_id", meta)
        candidate = sealed["candidate_anon_id"]
        evidence = "This fictitious text is only a software fixture."
        reviews = []
        for k in range(2):
            review = {"cohort_id": meta["cohort_id"], "reviewer": f"synthetic-reviewer-{k}",
                "rankings": {dim: ids if k == 0 else ids[::-1] for dim in catalysis.DIMENSIONS},
                "observations": {pid: [] for pid in ids}}
            review["observations"][candidate] = [{"severity": "major", "dimension": "methodology",
                "action_type": "writing", "evidence": evidence,
                "issue": "Fixture observation only.", "action": "Fixture action only."}]
            p = self.root / f"review{k}.json"
            catalysis.write_json(p, review)
            reviews.append(p)
        args = ["report", "--workdir", str(self.work), "--reviews", *map(str, reviews)]
        self.assertEqual(catalysis.main(args), 0)
        data = catalysis.read_json(self.work / "review.json")
        self.assertFalse(data["calibrated"])
        self.assertEqual(len(data["findings"]), 2)
        self.assertIn("UNCALIBRATED", (self.work / "review.md").read_text())
        review["observations"][candidate][0]["evidence"] = "A fabricated quote that occurs nowhere in this manuscript."
        catalysis.write_json(reviews[1], review)
        self.assertEqual(catalysis.main(args), 2)


if __name__ == "__main__":
    unittest.main()
