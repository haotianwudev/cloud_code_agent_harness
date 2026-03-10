from harness.registry import registry
from harness.skill import SkillMeta, PortSchema
from harness.ollama_skill import OllamaSkill

_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {
            "type": "string",
            "enum": ["pass", "fail"],
            "description": "'pass' if the value is 1, 'fail' if 0",
        },
    },
    "required": ["verdict"],
    "additionalProperties": False,
}

_SYSTEM = (
    "You are a strict test evaluator. "
    "A value of 1 always means PASS and a value of 0 always means FAIL. "
    "Always respond with valid JSON matching the requested schema."
)


@registry.register
class EvaluatorSkill(OllamaSkill):
    model = "qwen3.5:latest"

    meta = SkillMeta(
        skill_id="evaluator",
        display_name="Evaluator (Ollama qwen2.5:9b)",
        description=(
            "Calls a local Ollama qwen2.5:9b agent to evaluate an integer result "
            "(0 or 1) and return a 'pass' or 'fail' verdict."
        ),
        inputs=[
            PortSchema(
                name="value",
                type="int",
                description="0 for fail, 1 for pass",
                required=True,
            )
        ],
        outputs=[
            PortSchema(
                name="verdict",
                type="str",
                description="'pass' or 'fail'",
            ),
        ],
    )

    def execute(self, inputs: dict) -> dict:
        value = int(inputs["value"])
        output = self.call_ollama(
            f"The test produced the value {value}. Evaluate it and return a verdict.",
            system=_SYSTEM,
            output_schema=_OUTPUT_SCHEMA,
        )
        return {"verdict": output["verdict"]}
