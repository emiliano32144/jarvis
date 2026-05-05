"""
ZORRO - Agente con Tool Calling
Loop: pregunta → detecta tool calls → ejecuta → repite → streama respuesta final.
"""

import json
import requests
from typing import Generator, Callable

from config.config import OLLAMA_TIMEOUT
import herramientas as tools


MAX_RONDAS = 6   # máximo de rondas de tool calling antes de forzar respuesta


class Agente:
    """Envuelve a Cerebro añadiendo un loop de herramientas."""

    def __init__(self, cerebro):
        self._c = cerebro   # instancia de Cerebro

    # ── Loop principal ────────────────────────────────────────────────────────

    def stream(
        self,
        message: str,
        on_tool_call: Callable[[str, dict], None] = None,
        on_tool_result: Callable[[str, str], None] = None,
    ) -> Generator[str, None, None]:
        """
        Streama la respuesta con soporte de herramientas.
        on_tool_call(nombre, args)    — callback cuando ZORRO llama una herramienta
        on_tool_result(nombre, texto) — callback cuando la herramienta devuelve resultado
        """
        tool_defs   = [t.to_ollama() for t in tools.get_all()]
        messages    = self._c._build_messages(message, use_history=True)
        extra_msgs  = []   # tool calls + results acumulados

        for ronda in range(MAX_RONDAS):
            all_msgs = messages + extra_msgs

            # ── Llamada sin stream para detectar tool calls ───────────────────
            payload = {
                "model":    self._c.model,
                "messages": all_msgs,
                "tools":    tool_defs,
                "stream":   False,
            }
            try:
                resp = requests.post(
                    f"{self._c.host}/api/chat",
                    json=payload,
                    timeout=OLLAMA_TIMEOUT,
                )
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                yield f"\n[ERROR de conexión] {e}"
                return

            asst_msg   = data.get("message", {})
            tool_calls = asst_msg.get("tool_calls") or []

            # ── Sin tool calls → respuesta final en streaming ─────────────────
            if not tool_calls:
                content = asst_msg.get("content", "")
                if content:
                    # Respuesta ya completa, emitir y salir
                    yield content
                    self._c.conversation_history.append({"role": "user",      "content": message})
                    self._c.conversation_history.append({"role": "assistant",  "content": content})
                    return

                # Si no hay content ni tool_calls, intentar stream normal
                yield from self._stream_final(message, extra_msgs)
                return

            # ── Hay tool calls → ejecutar ─────────────────────────────────────
            extra_msgs.append({
                "role":       "assistant",
                "content":    asst_msg.get("content", ""),
                "tool_calls": tool_calls,
            })

            for tc in tool_calls:
                fn   = tc.get("function", {})
                name = fn.get("name", "")
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {}

                # Notificar UI
                if on_tool_call:
                    on_tool_call(name, args)

                # Ejecutar herramienta
                tool = tools.get(name)
                result = tool.run(**args) if tool else f"Herramienta '{name}' no encontrada."

                if on_tool_result:
                    on_tool_result(name, result)

                extra_msgs.append({
                    "role":    "tool",
                    "content": result,
                })

        # Límite de rondas — forzar respuesta final
        yield from self._stream_final(message, extra_msgs)

    # ── Respuesta final en streaming ──────────────────────────────────────────

    def _stream_final(self, original_msg: str, extra_msgs: list) -> Generator[str, None, None]:
        messages = self._c._build_messages(original_msg, use_history=True) + extra_msgs
        payload  = {
            "model":    self._c.model,
            "messages": messages,
            "stream":   True,
        }
        full = ""
        try:
            with requests.post(
                f"{self._c.host}/api/chat",
                json=payload,
                stream=True,
                timeout=OLLAMA_TIMEOUT,
            ) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if not line:
                        continue
                    try:
                        d     = json.loads(line)
                        chunk = d.get("message", {}).get("content", "")
                        if chunk:
                            full += chunk
                            yield chunk
                        if d.get("done"):
                            break
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            yield f"\n[ERROR] {e}"
            return

        self._c.conversation_history.append({"role": "user",      "content": original_msg})
        self._c.conversation_history.append({"role": "assistant",  "content": full})
