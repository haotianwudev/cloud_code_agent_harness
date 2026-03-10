# Cloud Code Agent Harness

An n8n-style workflow orchestration system for agent skills. Skills are modular Python blocks registered in a shared registry. Workflows are JSON files that wire skills together. Claude Code manages the harness — adding skills, creating workflows, and running them.

---

## Project Structure

```
cloud_code_agent_harness/
├── cli.py                      # CLI entry point
├── requirements.txt            # anthropic
├── harness/
│   ├── skill.py                # Skill ABC, PortSchema, SkillMeta
│   ├── claude_skill.py         # ClaudeAgentSkill — Anthropic SDK backend
│   ├── ollama_skill.py         # OllamaSkill — local Ollama backend
│   ├── registry.py             # SkillRegistry singleton
│   ├── workflow.py             # WorkflowDef / NodeDef / EdgeDef + JSON loader
│   └── runner.py               # WorkflowRunner: topo sort, template resolver, executor
├── scripts/
│   ├── coin_flip.py            # Standalone: sleep 5s, return random 0 or 1 as JSON
│   └── evaluate.py             # Standalone: argv int → pass/fail JSON
├── skills/
│   ├── __init__.py             # Imports all skills (triggers registration)
│   ├── random_result.py        # Skill: runs scripts/coin_flip.py as subprocess
│   └── evaluator.py            # OllamaSkill: qwen2.5:9b evaluates 0/1 → pass/fail
└── workflows/
    └── test_workflow.json      # Test workflow
```

---

## Setup

```bash
pip install -r requirements.txt
```

For **Ollama skills** (local models):
```bash
# Install Ollama: https://ollama.com
ollama pull qwen2.5:9b
ollama serve
```

For **Claude SDK skills** (cloud):
```bash
export ANTHROPIC_API_KEY=your-key
```

---

## Skill Backends

Three base classes — pick the right one per skill:

| Base class | Backend | When to use |
|---|---|---|
| `Skill` | Pure Python | Subprocess calls, deterministic logic, scripts |
| `ClaudeAgentSkill` | Anthropic SDK (`claude-opus-4-6`) | Cloud Claude, complex reasoning |
| `OllamaSkill` | Local Ollama API | Local models, privacy, offline |

Skills from different backends can be mixed freely in one workflow.

---

## CLI Usage

```bash
# List all registered skills
python cli.py list

# Inspect a skill's inputs/outputs
python cli.py info random_result
python cli.py info evaluator

# Run a workflow
python cli.py run workflows/test_workflow.json
```

---

## Test Workflow

`workflows/test_workflow.json` chains two skills:

| Step | Skill | Backend | What it does |
|------|-------|---------|--------------|
| 1 | `random_result` | Python subprocess | Waits 5s, calls `scripts/coin_flip.py`, returns 0 or 1 |
| 2 | `evaluator` | Ollama `qwen2.5:9b` | Agent reads result, returns `"pass"` or `"fail"` |

```
$ python cli.py run workflows/test_workflow.json

Workflow : Random Result -> Evaluator
Nodes    : 2
----------------------------------------
  [node_random] Starting 'Coin Flip' (skill: random_result)
  [node_random] Executing...
  [node_random] Done in 5.03s. Outputs: {'result': 1}
  [node_eval] Starting 'Evaluate Result' (skill: evaluator)
  [node_eval] Executing...
  [node_eval] Done in 1.24s. Outputs: {'verdict': 'pass'}
----------------------------------------
Workflow complete.

=== Results ===
  Coin Flip (node_random):
    result: 1
  Evaluate Result (node_eval):
    verdict: 'pass'

>>> Final verdict: 'pass'
```

---

## Managing the Harness with Claude Code

Claude Code can add skills, create workflows, and run them. Example prompts:

### Adding a new skill

> "Add a new skill `sentiment_analyzer` that uses ClaudeAgentSkill to classify text as positive, negative, or neutral. Register it in skills/__init__.py."

> "Add an OllamaSkill using llama3.2 that summarizes a given paragraph. Use the existing evaluator.py as a reference."

### Creating a workflow

> "Create a workflow JSON that chains `random_result` → `sentiment_analyzer` and saves it to workflows/sentiment_workflow.json."

### Running a workflow

```bash
python cli.py run workflows/test_workflow.json
```

### Inspecting registered skills

```bash
python cli.py list
python cli.py info evaluator
```

---

## Writing Skills

### Pure Python skill (calls a script)

```python
# skills/my_script_skill.py
import json, subprocess, sys
from pathlib import Path
from harness.registry import registry
from harness.skill import Skill, SkillMeta, PortSchema

_SCRIPT = Path(__file__).parent.parent / "scripts" / "my_script.py"

@registry.register
class MyScriptSkill(Skill):
    meta = SkillMeta(
        skill_id="my_script",
        display_name="My Script",
        description="Runs scripts/my_script.py and returns its JSON output.",
        inputs=[PortSchema(name="x", type="int", required=True)],
        outputs=[PortSchema(name="y", type="int")],
    )

    def execute(self, inputs: dict) -> dict:
        proc = subprocess.run(
            [sys.executable, str(_SCRIPT), str(inputs["x"])],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip())
        return json.loads(proc.stdout.strip())
```

### Claude SDK skill

```python
# skills/my_claude_skill.py
from harness.registry import registry
from harness.skill import SkillMeta, PortSchema
from harness.claude_skill import ClaudeAgentSkill

@registry.register
class MyClaudeSkill(ClaudeAgentSkill):
    model = "claude-opus-4-6"   # override per skill

    meta = SkillMeta(
        skill_id="my_claude_skill",
        display_name="My Claude Skill",
        description="Asks Claude to answer a question.",
        inputs=[PortSchema(name="question", type="str", required=True)],
        outputs=[PortSchema(name="answer", type="str")],
    )

    def execute(self, inputs: dict) -> dict:
        answer = self.call_claude(
            inputs["question"],
            system="Answer concisely in one sentence.",
        )
        return {"answer": answer}
```

### Ollama skill

```python
# skills/my_ollama_skill.py
from harness.registry import registry
from harness.skill import SkillMeta, PortSchema
from harness.ollama_skill import OllamaSkill

_SCHEMA = {
    "type": "object",
    "properties": {"label": {"type": "string", "enum": ["positive", "negative", "neutral"]}},
    "required": ["label"],
    "additionalProperties": False,
}

@registry.register
class MySentimentSkill(OllamaSkill):
    model = "qwen2.5:9b"   # override per skill

    meta = SkillMeta(
        skill_id="my_sentiment",
        display_name="Sentiment (Ollama)",
        description="Classifies text sentiment using a local Ollama model.",
        inputs=[PortSchema(name="text", type="str", required=True)],
        outputs=[PortSchema(name="label", type="str")],
    )

    def execute(self, inputs: dict) -> dict:
        output = self.call_ollama(
            f"Classify the sentiment: {inputs['text']}",
            system="You are a sentiment classifier.",
            output_schema=_SCHEMA,
        )
        return {"label": output["label"]}
```

Then add one line to `skills/__init__.py`:
```python
from skills import my_ollama_skill  # noqa: F401
```

---

## Workflow JSON Format

```json
{
  "workflow_id": "my_workflow",
  "name": "My Workflow",
  "description": "...",
  "nodes": [
    {
      "id": "step1",
      "skill_id": "random_result",
      "display_name": "Coin Flip",
      "parameters": {}
    },
    {
      "id": "step2",
      "skill_id": "evaluator",
      "display_name": "Evaluate",
      "parameters": {
        "value": "{{step1.result}}"
      }
    }
  ],
  "edges": [
    {"from_node": "step1", "to_node": "step2"}
  ]
}
```

`{{node_id.output_key}}` templates are resolved at runtime — types are preserved (int stays int, not stringified).
