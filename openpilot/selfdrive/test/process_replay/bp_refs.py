"""BluePilot: which repo's process-replay branch, at which commit, holds the references test_processes.py compares against.

Every car compares against this repo's own references (tests.yaml publishes them on each merge into the integration
branch). The tree decides which repo that is, not the repo CI runs in: full BluePilot (BPVERSION at the repo root) reads
the references BluePilotDev/bluepilot publishes, bp-sunnypilot reads ford-op/bp-sunnypilot's. That holds for a
developer's local run and for CI in a fork too. BP_REF_REPO (owner/repo) overrides it.

A sync PR compares the cars that aren't BluePilot's (test_processes.py's BP_REF_CARS) against its source's references
for the exact commit it merges: that checks that the merge, or a conflict resolution, kept stock behavior.
"""
import os
import subprocess

from openpilot.common.basedir import BASEDIR


def bp_ref_repo(environ=os.environ, root=BASEDIR) -> str:
  if repo := environ.get("BP_REF_REPO"):
    return repo
  return "BluePilotDev/bluepilot" if os.path.isfile(os.path.join(root, "BPVERSION")) else "ford-op/bp-sunnypilot"


def merged_parent(sha: str) -> str | None:
  """The second parent of a sync job's merge commit: the commit it merges. CI's checkout is shallow, so fetch it first."""
  git = ["git", "-C", BASEDIR]
  subprocess.run([*git, "fetch", "-q", "--no-tags", "--no-recurse-submodules", "--depth=2", "origin", sha], check=True)
  return subprocess.run([*git, "rev-parse", "-q", "--verify", f"{sha}^2"], capture_output=True, text=True).stdout.strip() or None


def ref_sources(environ=os.environ, root=BASEDIR, second_parent=merged_parent):
  """(repo, commit) for BP_REF_CARS and for the other cars; commit None = the repo's live ref_commit.

  CI passes the PR's head as GITHUB_HEAD_REF (set by Actions), BP_PR_HEAD_SHA and BP_PR_HEAD_REPO (tests.yaml)."""
  own = (bp_ref_repo(environ, root), None)
  head_ref, head = environ.get("GITHUB_HEAD_REF", ""), environ.get("BP_PR_HEAD_SHA", "")
  # only this repo's own branches are sync PRs: a fork's PR can't pick what it is compared against
  if not head or environ.get("BP_PR_HEAD_REPO") != environ.get("GITHUB_REPOSITORY"):
    return own, own
  # ford-op/bp-sunnypilot: upstream-sync.yml's PR from the sunnypilot master mirror, or its resolve merge
  if head_ref == "sunnypilot-clean":
    return own, ("sunnypilot/ci-artifacts", head)
  # the resolve branch keeps its name when it is rebuilt on a newer upstream: its second parent is what it merges
  if head_ref.startswith("sync/resolve-") and (up := second_parent(head)):
    return own, ("sunnypilot/ci-artifacts", up)
  # BluePilotDev/bluepilot: a PR from the bp-sunnypilot mirror, or bpx_sync.py's merge of it (one parent when the
  # mirror is already merged and only the opendbc pin moves: then there is no stock merge to check)
  if head_ref == "bp-sunnypilot":
    return own, ("ford-op/bp-sunnypilot", head)
  if head_ref.startswith("bpx-sync/") and (t := second_parent(head)):
    return own, ("ford-op/bp-sunnypilot", t)
  return own, own
