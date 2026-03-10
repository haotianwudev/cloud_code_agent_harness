from __future__ import annotations
import json
import urllib.request
from typing import Any

from harness.skill import Skill


class OllamaSkill(Skill):
    """
    Base class for skills powered by a local Ollama model.

    Calls the Ollama /api/chat endpoint (no extra dependencies — uses stdlib urllib).
    Subclasses may override `model` and `base_url` as class attributes.

    Usage inside execute():
        output = self.call_ollama(prompt, system=..., output_schema={...})

    Prerequisites:
        - Ollama running locally: https://ollama.com
        - Model pulled: ollama pull <model>
    """

    model: str = "qwen2.5:7b"
    base_url: str = "http://localhost:11434"

    def call_ollama(
        self,
        prompt: str,
        *,
        system: str | None = None,
        output_schema: dict | None = None,
    ) -> Any:
        """
        Send a prompt to a local Ollama model.

        Args:
            prompt:        The user message.
            system:        Optional system instructions.
            output_schema: Optional JSON Schema — embedded in the system prompt;
                           response is parsed and returned as a dict.

        Returns:
            dict if output_schema provided, str otherwise.
        """
        messages: list[dict] = []

        system_parts: list[str] = []
        if system:
            system_parts.append(system)
        if output_schema:
            system_parts.append(
                "Respond ONLY with a valid JSON object matching this schema "
                "(no markdown fences, no explanation):\n"
                + json.dumps(output_schema, indent=2)
            )

        if system_parts:
            messages.append({"role": "system", "content": "\n\n".join(system_parts)})
        messages.append({"role": "user", "content": prompt})

        payload = json.dumps({
            "model": self.model,
            "messages": messages,
            "stream": False,
        }).encode()

        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
        )

        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read())
        except OSError as e:
            raise RuntimeError(
                f"Cannot reach Ollama at {self.base_url}. "
                "Start it with: ollama serve"
            ) from e

        text = data["message"]["content"].strip()

        if output_schema:
            text = (
                text.removeprefix("```json")
                .removeprefix("```")
                .removesuffix("```")
                .strip()
            )
            return json.loads(text)
        return text
