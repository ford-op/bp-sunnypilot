import tempfile
import unittest
from pathlib import Path

from openpilot.selfdrive.test.process_replay.bp_refs import bp_ref_repo, ref_sources


class TestBpRefRepo(unittest.TestCase):
  def setUp(self):
    tmp = tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    self.root = Path(tmp.name)

  def test_bp_sunnypilot_tree_reads_ford_op(self):
    self.assertEqual(bp_ref_repo({}, str(self.root)), "ford-op/bp-sunnypilot")

  def test_full_bluepilot_tree_reads_its_own_repo(self):
    (self.root / "BPVERSION").write_text("7.1\n")
    self.assertEqual(bp_ref_repo({}, str(self.root)), "BluePilotDev/bluepilot")

  def test_ci_repo_does_not_decide(self):
    # a fork's CI (or the mirror's tree) has no refs of its own: the tree picks the source
    self.assertEqual(bp_ref_repo({"GITHUB_REPOSITORY": "someone/bluepilot"}, str(self.root)), "ford-op/bp-sunnypilot")

  def test_override_wins(self):
    (self.root / "BPVERSION").write_text("7.1\n")
    self.assertEqual(bp_ref_repo({"BP_REF_REPO": "someone/bluepilot"}, str(self.root)), "someone/bluepilot")

  def test_empty_override_is_ignored(self):
    self.assertEqual(bp_ref_repo({"BP_REF_REPO": ""}, str(self.root)), "ford-op/bp-sunnypilot")


HEAD = "a" * 40


class TestRefSources(unittest.TestCase):
  """(repo, commit) for BluePilot's cars and for the other cars; commit None = that repo's live ref_commit."""
  def setUp(self):
    tmp = tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    self.root = Path(tmp.name)

  def sources(self, repo, head_ref, parents=None, head_repo=None):
    if repo == "BluePilotDev/bluepilot":
      (self.root / "BPVERSION").write_text("7.1\n")
    env = {"GITHUB_REPOSITORY": repo, "GITHUB_HEAD_REF": head_ref, "BP_PR_HEAD_SHA": HEAD, "BP_PR_HEAD_REPO": head_repo or repo}
    return ref_sources(env, str(self.root), (parents or {}).get)

  def test_local_run_uses_own_refs(self):
    own = ("ford-op/bp-sunnypilot", None)
    self.assertEqual(ref_sources({}, str(self.root), {}.get), (own, own))

  def test_normal_pr_ford_op(self):
    own = ("ford-op/bp-sunnypilot", None)
    self.assertEqual(self.sources("ford-op/bp-sunnypilot", "feat/x"), (own, own))

  def test_normal_pr_bluepilot(self):
    own = ("BluePilotDev/bluepilot", None)
    self.assertEqual(self.sources("BluePilotDev/bluepilot", "feat/x"), (own, own))

  def test_upstream_sync_pr_reads_sunnypilot_at_the_merged_commit(self):
    self.assertEqual(self.sources("ford-op/bp-sunnypilot", "sunnypilot-clean"),
                     (("ford-op/bp-sunnypilot", None), ("sunnypilot/ci-artifacts", HEAD)))

  def test_resolve_pr_reads_sunnypilot_at_the_merged_upstream_parent(self):
    # the job's resolve commit is a merge with parents (bp-sunnypilot, sunnypilot master[, previous resolve]); the
    # branch keeps its name when it is rebuilt on a newer upstream, so the name's short sha can be stale
    up = "6732fcc52a26ad6eda10f436595ca67c892c58cf"
    self.assertEqual(self.sources("ford-op/bp-sunnypilot", "sync/resolve-0badc0de", {HEAD: up}),
                     (("ford-op/bp-sunnypilot", None), ("sunnypilot/ci-artifacts", up)))

  def test_sync_branch_name_from_a_fork_is_a_normal_pr(self):
    own = ("ford-op/bp-sunnypilot", None)
    self.assertEqual(self.sources("ford-op/bp-sunnypilot", "sunnypilot-clean", head_repo="someone/bp-sunnypilot"), (own, own))

  def test_bpx_sync_pr_reads_ford_op_at_the_merged_mirror_parent(self):
    # bpx_sync.py's merge commit has parents (bp-dev or its job branch, the bp-sunnypilot mirror commit)
    t = "b" * 40
    self.assertEqual(self.sources("BluePilotDev/bluepilot", "bpx-sync/bp-dev", {HEAD: t}),
                     (("BluePilotDev/bluepilot", None), ("ford-op/bp-sunnypilot", t)))

  def test_mirror_branch_pr_reads_ford_op_at_its_head(self):
    self.assertEqual(self.sources("BluePilotDev/bluepilot", "bp-sunnypilot"),
                     (("BluePilotDev/bluepilot", None), ("ford-op/bp-sunnypilot", HEAD)))

  def test_bpx_sync_pr_that_only_moves_the_pin_is_a_normal_pr(self):
    # the mirror is already merged (one parent): nothing stock to check
    own = ("BluePilotDev/bluepilot", None)
    self.assertEqual(self.sources("BluePilotDev/bluepilot", "bpx-sync/bp-dev"), (own, own))


if __name__ == "__main__":
  unittest.main()
