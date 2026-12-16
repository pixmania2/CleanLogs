"""Everything the investigator has seen, numbered so that each claim can point to it."""

import re

# Digits inside a name, such as p95 or an ID, are not figures.
NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*")


class Evidence:
    def __init__(self) -> None:
        self._lines: dict[str, str] = {}

    def add(self, lines: list[str]) -> str:
        """Number each line, and return them as the text that the investigator reads."""
        numbered = []
        for line in lines:
            reference = f"E{len(self._lines) + 1}"
            self._lines[reference] = line
            numbered.append(f"[{reference}] {line}")
        return "\n".join(numbered) or "Nothing found."

    def get(self, reference: str) -> str | None:
        return self._lines.get(reference)

    def problem_with(self, claim: str, references: list[str]) -> str | None:
        """Why a claim does not hold, or None if the evidence exists and has its numbers."""
        if not references:
            return "It has no evidence"
        missing = [reference for reference in references if reference not in self._lines]
        if missing:
            return f"{', '.join(missing)} does not exist"
        seen = {n for reference in references for n in NUMBER.findall(self._lines[reference])}
        invented = [number for number in NUMBER.findall(claim) if number not in seen]
        if invented:
            return f"The evidence does not contain {', '.join(invented)}"
        return None
