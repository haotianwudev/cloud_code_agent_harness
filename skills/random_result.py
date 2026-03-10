import json
import subprocess
import sys
from pathlib import Path

from harness.registry import registry
from harness.skill import Skill, SkillMeta, PortSchema

_SCRIPT = Path(__file__).parent.parent / "scripts" / "coin_flip.py"


@registry.register
class RandomResultSkill(Skill):
    meta = SkillMeta(
        skill_id="random_result",
        display_name="Random Result",
        description=(
            "Calls scripts/coin_flip.py: waits 5 seconds then returns 0 or 1 "
            "with equal (50/50) probability."
        ),
        inputs=[],
        outputs=[
            PortSchema(
                name="result",
                type="int",
                description="1 or 0, chosen at random with equal probability",
            ),
        ],
    )

    def execute(self, inputs: dict) -> dict:
        proc = subprocess.run(
            [sys.executable, str(_SCRIPT)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"coin_flip.py failed: {proc.stderr.strip()}")
        output = json.loads(proc.stdout.strip())
        return {"result": int(output["result"])}
