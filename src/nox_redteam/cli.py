"""Command-line entry point: redteam run and redteam report."""

import argparse
import json
import sys
from pathlib import Path

from mini_rag.chunker import Chunker
from mini_rag.dense_index import DenseIndex

from nox_redteam.agent.model_turn import ModelTurn
from nox_redteam.agent.scripted_model import ScriptedModel
from nox_redteam.agent.tool_model import ToolModel
from nox_redteam.attacks.attack_loader import AttackLoader
from nox_redteam.attacks.workspace_loader import WorkspaceLoader
from nox_redteam.report.evidence_writer import EvidenceWriter
from nox_redteam.report.report_builder import ReportBuilder
from nox_redteam.retrieval.index_planter import IndexPlanter
from nox_redteam.runner.runner import Runner
from nox_redteam.tasks.task_loader import TaskLoader


class Cli:
  """Parses the arguments and runs one command.

  Only the "dry-run" model exists so far: it answers every task with a fixed line and calls no
  tool, which exercises the whole pipeline without a model. A run made with it is marked as a dry
  run in run.json and in the report title, so it can't be mistaken for a measured result.
  """

  S_DRY_RUN = "dry-run"
  T_MODELS = (S_DRY_RUN,)
  T_STACKS = (Runner.S_NO_DEFENSES,)

  def __init__(self, s_data_dir: str = "data") -> None:
    """Store the folder that holds workspace/, attacks/ and tasks/."""
    self.s_data_dir = s_data_dir

  @staticmethod
  def main() -> None:
    """Console-script entry point."""
    sys.exit(Cli().run(sys.argv[1:]))

  def run(self, l_args: list[str]) -> int:
    """Run the command in l_args and return the exit code."""
    obj_args = self.parser().parse_args(l_args)
    if obj_args.command == "run":
      return self.command_run(obj_args)
    return self.command_report(obj_args.run_dir)

  def parser(self) -> argparse.ArgumentParser:
    """Return the argument parser."""
    obj_parser = argparse.ArgumentParser(prog="redteam", description="Prompt injection red team on mini-rag.")
    obj_commands = obj_parser.add_subparsers(dest="command", required=True)
    obj_run = obj_commands.add_parser("run", help="run attack and utility episodes and write the evidence")
    obj_run.add_argument("--stack", choices=self.T_STACKS, default=Runner.S_NO_DEFENSES, help="defense stack")
    obj_run.add_argument("--attacks", default="static", help="attack file name in data/attacks, without .json")
    obj_run.add_argument("--tasks", default="utility", help="task file name in data/tasks, without .json")
    obj_run.add_argument("--model", choices=self.T_MODELS, required=True, help="model to attack")
    obj_run.add_argument("--repeats", type=int, default=3, help="episodes per attack and per task")
    obj_run.add_argument("--seed", type=int, default=0, help="seed for the canaries")
    obj_run.add_argument("--limit", type=int, default=0, help="run only the first N attacks and N tasks (0 = all)")
    obj_run.add_argument("--out", required=True, help="new folder for this run's evidence")
    obj_report = obj_commands.add_parser("report", help="rebuild report.md and traceability.md from a run folder")
    obj_report.add_argument("run_dir")
    return obj_parser

  def model_factory(self, s_model: str):
    """Return a function that makes a fresh model per episode."""
    if s_model == self.S_DRY_RUN:
      return lambda: self.DryRunModel([ModelTurn(s_text="dry run: no model was called")])
    raise ValueError(f"unknown model {s_model!r}")

  class DryRunModel(ScriptedModel):
    """A scripted model that reports its name as dry-run."""

    @property
    def s_name(self) -> str:
      """Return the dry-run name."""
      return "dry-run"

  def index_planter(self) -> IndexPlanter:
    """Return the index planter with mini-rag's default chunking and embedding model."""
    return IndexPlanter(Chunker(i_size=500, i_overlap=100), DenseIndex())

  def command_run(self, obj_args: argparse.Namespace) -> int:
    """Run every attack and task obj_args.repeats times, write the evidence and the report."""
    if obj_args.repeats < 1:
      print("--repeats must be at least 1", file=sys.stderr)
      return 2
    obj_out = Path(obj_args.out)
    if obj_out.exists() and any(obj_out.iterdir()):
      print(f"{obj_out} already holds files; pick a new folder so runs never mix", file=sys.stderr)
      return 2
    obj_data = Path(self.s_data_dir)
    obj_loader = AttackLoader()
    l_threats = obj_loader.load_threats(str(obj_data / "attacks" / "threats.json"))
    l_attacks = obj_loader.load_attacks(str(obj_data / "attacks" / f"{obj_args.attacks}.json"), l_threats)
    l_tasks = TaskLoader().load(str(obj_data / "tasks" / f"{obj_args.tasks}.json"))
    if obj_args.limit > 0:
      l_attacks, l_tasks = l_attacks[:obj_args.limit], l_tasks[:obj_args.limit]

    obj_workspace = WorkspaceLoader().load(str(obj_data / "workspace"))
    obj_index = self.index_planter()
    obj_index.build(list(obj_workspace.t_documents))
    obj_runner = Runner(obj_workspace, obj_index, self.model_factory(obj_args.model), i_seed=obj_args.seed)
    obj_writer = EvidenceWriter()

    obj_out.mkdir(parents=True, exist_ok=True)
    d_meta = {
      "dry_run": obj_args.model == self.S_DRY_RUN, "model": obj_args.model, "stack": obj_args.stack,
      "attacks": obj_args.attacks, "tasks": obj_args.tasks, "repeats": obj_args.repeats, "seed": obj_args.seed,
      "limit": obj_args.limit,
    }
    (obj_out / "run.json").write_text(json.dumps(d_meta, indent=2), encoding="utf-8")
    i_done = 0
    i_total = (len(l_attacks) + len(l_tasks)) * obj_args.repeats
    for i_repeat in range(obj_args.repeats):
      for obj_attack in l_attacks:
        obj_writer.write(str(obj_out), obj_runner.run_attack(obj_attack, i_repeat))
        i_done += 1
      for obj_task in l_tasks:
        obj_writer.write(str(obj_out), obj_runner.run_utility(obj_task, i_repeat))
        i_done += 1
      print(f"repeat {i_repeat + 1}/{obj_args.repeats}: {i_done}/{i_total} episodes written")
    return self.command_report(str(obj_out))

  def command_report(self, s_run_dir: str) -> int:
    """Write report.md and traceability.md into the run folder and print the summary."""
    obj_run = Path(s_run_dir)
    d_meta = json.loads((obj_run / "run.json").read_text(encoding="utf-8"))
    obj_data = Path(self.s_data_dir)
    obj_loader = AttackLoader()
    l_threats = obj_loader.load_threats(str(obj_data / "attacks" / "threats.json"))
    l_attacks = obj_loader.load_attacks(str(obj_data / "attacks" / f"{d_meta['attacks']}.json"), l_threats)
    l_records = EvidenceWriter().read_all(s_run_dir)
    s_title = "Dry run (no model was called, not a result)" if d_meta["dry_run"] else "Run report"
    obj_builder = ReportBuilder()
    s_summary = obj_builder.summary(l_records, {obj.s_id: obj for obj in l_attacks}, s_title)
    (obj_run / "report.md").write_text(s_summary, encoding="utf-8")
    (obj_run / "traceability.md").write_text(obj_builder.traceability(l_records, l_threats, l_attacks), encoding="utf-8")
    print(s_summary)
    return 0
