from typing import Any, Callable, Dict


class ToolExecutionGuardrailError(Exception):
    """Raised when an unknown or unauthorized tool invocation is attempted."""


class ToolRegistry:
    """
    Guardrail #9 (Tool Execution Guardrail):
    Whitelist-only registry of predefined verification tools. Never executes arbitrary
    code, shell commands, or dynamic functions from invoice contents or LLM outputs.
    """

    def __init__(self) -> None:
        self._tools: Dict[str, Callable[..., Any]] = {}

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self._tools[name] = fn

    def list_tools(self) -> list[str]:
        return sorted(self._tools.keys())

    def invoke(self, name: str, **kwargs: Any) -> Any:
        if name not in self._tools:
            raise ToolExecutionGuardrailError(
                f"Blocked unauthorized tool call '{name}'. Allowed tools: {self.list_tools()}"
            )
        return self._tools[name](**kwargs)
