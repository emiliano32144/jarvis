"""
Registro de herramientas para ZORRO.
Cada Tool expone su schema en formato Ollama function-calling.
"""

from dataclasses import dataclass
from typing import Callable

@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    func: Callable

    def to_ollama(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name":        self.name,
                "description": self.description,
                "parameters":  self.parameters,
            },
        }

    def run(self, **kwargs) -> str:
        try:
            result = self.func(**kwargs)
            return str(result) if result is not None else "OK"
        except Exception as e:
            return f"Error ejecutando {self.name}: {e}"


_registry: dict[str, Tool] = {}

def register(tool: Tool):
    _registry[tool.name] = tool

def get_all() -> list[Tool]:
    return list(_registry.values())

def get(name: str) -> "Tool | None":
    return _registry.get(name)
