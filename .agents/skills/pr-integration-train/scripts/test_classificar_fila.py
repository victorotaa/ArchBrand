"""Testes offline do inventário e do manifesto de integração."""
import runpy
import unittest
from pathlib import Path

module = runpy.run_path(str(Path(__file__).with_name("classificar-fila.py")))
engine = module["classify"]
policy = module["POLICY"]


def classify(rows, manifest=None):
    if isinstance(rows, list):
        rows = {"data":{"repository":{"nameWithOwner":policy["repository"],
            "pullRequests":{"nodes":rows,"totalCount":len(rows)}}}}
    return engine(rows,manifest)


def pr(n, paths=None, **extra):
    paths = paths or [f"src/{n}"]
    return dict(number=n, title="teste", state="OPEN", isCrossRepository=False, isDraft=False,
                mergeable="MERGEABLE", headRefName=f"head{n}", headRefOid=f"{n:040x}",
                baseRefName="main", baseRefOid="a"*40,
                files=dict(totalCount=len(paths), nodes=[dict(path=p) for p in paths])) | extra


def plan(rows):
    return dict(repository=policy["repository"], main="a"*40, total=len(rows), snapshot=classify(rows)["snapshot"],
                prs=[dict(number=r["number"], authorized=True, evidence="teste local", head=r["headRefOid"]) for r in rows])


class Tests(unittest.TestCase):
    def test_dry_run(self):
        rows = [pr(1)]
        self.assertEqual(classify(rows)["status"], "INVENTORY_ONLY")
        self.assertEqual(classify(rows, plan(rows))["status"], "REVIEW_REQUIRED")

    def test_unknown_conflict_and_draft(self):
        for extra in [dict(mergeable="UNKNOWN"), dict(mergeable="CONFLICTING"), dict(isDraft=True)]:
            rows = [pr(1, **extra)]
            self.assertEqual(classify(rows, plan(rows))["status"], "BLOCKED")

    def test_changed_or_unauthorized(self):
        rows = [pr(1)]
        for change in [dict(authorized="true"), dict(authorized=False), dict(head="b"*40)]:
            p = plan(rows)
            p["prs"][0].update(change)
            self.assertTrue(classify(rows, p)["errors"])

    def test_parent(self):
        rows = [pr(1), pr(2, baseRefName="head1", baseRefOid=pr(1)["headRefOid"])]
        p = plan(rows)
        self.assertFalse(classify(rows, p)["errors"])
        p["prs"].reverse()
        self.assertTrue(classify(rows, p)["errors"])
        self.assertIn(2, classify(rows[1:])["blocked"])
        rows[0]["isDraft"] = True
        self.assertIn(2, classify(rows)["blocked"])

    def test_ledger(self):
        self.assertTrue(classify([pr(774, ["shared"]), pr(776, ["shared"])], plan([pr(774, ["shared"]), pr(776, ["shared"])]))["errors"])
        if not policy["exclusive"]:
            return
        path = policy["exclusive"][0]
        rows = [pr(774, [path]), pr(776, [path])]
        self.assertTrue(classify(rows, plan(rows) | {"resolutions": {path: "união"}})["errors"])

    def test_edges(self):
        rows = [pr(n, ["a", "b"]) for n in (1, 2)]
        p = plan(rows)
        self.assertEqual(classify(rows)["most_coupled"], [(1, 1), (2, 1)])
        self.assertEqual(len(classify(rows, p)["errors"]), 2)
        p["resolutions"] = {"a": "revisar teste", "b": "recalcular"}
        self.assertFalse(classify(rows, p)["errors"])

    def test_pages(self):
        rows = [pr(1)]
        rows[0]["files"]["pageInfo"] = {"hasNextPage": True}
        self.assertIn(1, classify(rows)["blocked"])
        with self.assertRaises(ValueError):
            classify({"data":{"repository":{"pullRequests":{"nodes":rows,"totalCount":2}}}})
        with self.assertRaises(ValueError):
            classify(rows*2)

    def test_freeze(self):
        rows = [pr(1), pr(2)]
        p = plan(rows)
        self.assertEqual(classify(rows)["snapshot"], classify(rows[::-1])["snapshot"])
        rows[1]["headRefOid"] = "d"*40
        self.assertTrue(classify(rows, p)["errors"])

    def test_size_and_dependencies(self):
        for rows in [[], [pr(i) for i in range(1,14)]]:
            self.assertTrue(classify(rows, plan(rows))["errors"])
        rows = [pr(1)]
        p = plan(rows)
        p["prs"][0]["requires"] = [2]
        self.assertTrue(classify(rows, p)["errors"])


    def test_list_cannot_prove_total(self):
        rows = [pr(1)]
        self.assertTrue(engine(rows, plan(rows))["errors"])

    def test_origin(self):
        for source in [None, True]:
            self.assertIn(1, classify([pr(1, isCrossRepository=source)])["blocked"])

    def test_authority(self):
        rows = [pr(1)]
        p = plan(rows)
        self.assertTrue(classify(rows, p | {"repository": "wrong"})["errors"])
        p["prs"][0]["evidence"] = " "
        self.assertTrue(classify(rows, p)["errors"])

    def test_partial_neighbor(self):
        rows = [pr(1),pr(2,changedFiles=5)]
        p = plan(rows)
        p["prs"].pop()
        self.assertTrue(classify(rows, p)["errors"])

    def test_strict_dependency(self):
        rows = [pr(1),pr(2)]
        p = plan(rows)
        p["prs"][1]["requires"] = [True]
        with self.assertRaises(ValueError):
            classify(rows, p)


if __name__ == "__main__":
    unittest.main()
