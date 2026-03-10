from __future__ import annotations
import json
from typing import Any

import anthropic

from harness.skill import Skill


class ClaudeAgentSkill(Skill):
    """
    Base class for skills powered by the Anthropic Python SDK.

    Reads ANTHROPIC_API_KEY from the environment (standard SDK behaviour).
    Subclasses may override `model` and `max_tokens` as class attributes.

    Usage inside execute():
        output = self.call_claude(prompt, system=..., output_schema={...})
    """

    model: str = "claude-opus-4-6"
    max_tokens: int = 1024

    def call_claude(
        self,
        prompt: str,
        *,
        system: str | None = None,
        output_schema: dict | None = None,
    ) -> Any:
        """
        Send a prompt to Claude via the Anthropic SDK.

        Args:
            prompt:        The user message.
            system:        Optional system instructions.
            output_schema: Optional JSON Schema — embedded in the system prompt;
                           response is parsed and returned as a dict.

        Returns:
            dict if output_schema provided, str otherwise.
        """
        system_parts: list[str] = []
        if system:
            system_parts.append(system)
        if output_schema:
            system_parts.append(
                "Respond ONLY with a valid JSON object matching this schema "
                "(no markdown fences, no explanation):\n"
                + json.dumps(output_schema, indent=2)
            )

        kwargs: dict = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system_parts:
            kwargs["system"] = "\n\n".join(system_parts)

        client = anthropic.Anthropic()
        response = client.messages.create(**kwargs)
        text = next(b.text for b in response.content if b.type == "text").strip()

        if output_schema:
            text = (
                text.removeprefix("```json")
                .removeprefix("```")
                .removesuffix("```")
                .strip()
            )
            return json.loads(text)
        return text
