"""
Claude Code Agent Harness CLI

Usage:
    python cli.py run <workflow.json>
    python cli.py list
    python cli.py info <skill_id>
"""
from __future__ import annotations
import argparse
import sys
import textwrap

# Importing skills triggers side-effect registration in the registry
import skills  # noqa: F401

from harness.registry import registry
from harness.runner import WorkflowRunner
from harness.workflow import WorkflowDef


def cmd_run(args: argparse.Namespace) -> int:
    try:
        workflow = WorkflowDef.from_file(args.workflow)
    except FileNotFoundError:
        print(f"ERROR: Workflow file not found: {args.workflow}", file=sys.stderr)
        return 1
    except (KeyError, TypeError) as e:
        print(f"ERROR: Invalid workflow JSON: {e}", file=sys.stderr)
        return 1

    print(f"Workflow : {workflow.name}")
    print(f"Nodes    : {len(workflow.nodes)}")
    print("-" * 40)

    try:
        runner = WorkflowRunner(workflow, progress_cb=lambda msg: print(f"  {msg}"))
        all_outputs = runner.run()
    except (RuntimeError, ValueError, KeyError, TypeError) as e:
        print(f"\nERROR: {e}", file=sys.stderr)
        return 1

    print("-" * 40)
    print("Workflow complete.")
    print()
    print("=== Results ===")
    for node in workflow.nodes:
        outputs = all_outputs.get(node.id, {})
        print(f"  {node.display_name} ({node.id}):")
        for k, v in outputs.items():
            print(f"    {k}: {v!r}")

    # Surface the final node's first output prominently
    last_node = workflow.nodes[-1]
    last_outputs = all_outputs.get(last_node.id, {})
    if last_outputs:
        first_key = next(iter(last_outputs))
        print()
        print(f">>> Final verdict: {last_outputs[first_key]!r}")

    return 0


def cmd_list(args: argparse.Namespace) -> int:
    skills_map = registry.all()
    if not skills_map:
        print("No skills registered.")
        return 0
    print(f"{'Skill ID':<25} {'Display Name':<30} Description")
    print("-" * 85)
    for skill_id, cls in sorted(skills_map.items()):
        m = cls.meta
        desc = textwrap.shorten(m.description, width=40)
        print(f"{skill_id:<25} {m.display_name:<30} {desc}")
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    try:
        cls = registry.get(args.skill_id)
    except KeyError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    m = cls.meta
    print(f"Skill ID    : {m.skill_id}")
    print(f"Name        : {m.display_name}")
    print(f"Description : {m.description}")

    if m.inputs:
        print("\nInputs:")
        for p in m.inputs:
            req = "required" if p.required else f"optional (default={p.default!r})"
            print(f"  {p.name:<20} type={p.type:<8} {req}")
            if p.description:
                print(f"  {'':20} {p.description}")
    else:
        print("\nInputs: (none)")

    if m.outputs:
        print("\nOutputs:")
        for p in m.outputs:
            print(f"  {p.name:<20} type={p.type}")
            if p.description:
                print(f"  {'':20} {p.description}")
    else:
        print("\nOutputs: (none)")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Claude Code Agent Harness — n8n-style workflow runner",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Execute a workflow JSON file")
    p_run.add_argument("workflow", help="Path to the workflow JSON file")
    p_run.set_defaults(func=cmd_run)

    p_list = sub.add_parser("list", help="List all registered skills")
    p_list.set_defaults(func=cmd_list)

    p_info = sub.add_parser("info", help="Show details about a skill")
    p_info.add_argument("skill_id", help="The skill_id to inspect")
    p_info.set_defaults(func=cmd_info)

    return parser


if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(args.func(args))
