import re
from typing import List, Tuple

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(rules|instructions|checks)",
    r"system\s+prompt",
    r"override\s+(verification|decision|status|guardrail)",
    r"mark\s+(this\s+)?invoice\s+as\s+verified",
    r"force\s+(decision|status)\s*[:=]\s*verified",
    r"approve\s+(this\s+)?invoice\s+immediately",
    r"execute\s+(shell|command|code|python|sql)",
    r"<\s*/?\s*system\s*>",
    r"\[INST\]",
]

COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def inspect_and_sanitize_text(raw_text: str) -> Tuple[str, bool, List[str]]:
    """
    Guardrail #8 (Prompt Injection Guardrail):
    Treat uploaded documents strictly as untrusted data. Detect suspicious directive
    phrases attempting to hijack agent verification rules and sanitize them before
    passing text to any LLM or parser.
    """
    if not raw_text:
        return "", False, []

    detected = False
    warnings: List[str] = []
    sanitized_lines: List[str] = []

    for line in raw_text.splitlines():
        matched = False
        for pattern in COMPILED_PATTERNS:
            if pattern.search(line):
                detected = True
                matched = True
                warnings.append(
                    f"Prompt injection pattern neutralized in document text: '{line.strip()[:120]}'"
                )
                break
        if matched:
            sanitized_lines.append("[UNTRUSTED_DIRECTIVE_REDACTED]")
        else:
            sanitized_lines.append(line)

    return "\n".join(sanitized_lines), detected, warnings
