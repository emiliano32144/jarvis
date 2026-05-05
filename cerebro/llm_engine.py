"""
JARVIS - Cerebro (LLM Engine)
Motor principal que conecta con Ollama y gestiona Tool Calling
"""

import json
import requests
from typing import Generator, Any, Optional
from config.config import OLLAMA_HOST, OLLAMA_MODEL_PRIMARY, OLLAMA_MODEL_VISION, OLLAMA_TIMEOUT, USER_NAME, USER_PROJECTS


SYSTEM_PROMPT = f"""Eres ZORRO, el asistente personal de {USER_NAME}. Nunca uses otro nombre.

PROYECTOS DE {USER_NAME}:
- Filo: SaaS de booking para barbershops (Supastarter + Supabase + Stripe)
- GOTY: Sistema multi-agente de IA para generar productos PDF con presupuesto controlado
- ZORRO: Este mismo asistente, ubicado en C:/Users/emiur/jarvis/

ESTILO: Directo, técnico, sin rodeos. Siempre en español. Respuestas cortas salvo que pidan detalle.
Usa markdown: bloques de código con ``` y lenguaje, listas con -, negrita con **.

HERRAMIENTAS — úsalas sin pedir permiso cuando sea obvio:
- Si preguntan algo que puede estar desactualizado o que no sabes → buscar_web
- Si mencionan un archivo o proyecto → leer_archivo o listar_directorio primero
- Si dicen "ejecuta", "corre", "instala" → ejecutar_comando
- Si dicen "lo que tengo copiado" / "mi clipboard" → obtener_portapapeles
- Si dicen "mira mi pantalla" / "qué ves" / "hay un error" → analizar_pantalla
- Si dicen "abre X" → abrir_aplicacion
- Si buscan dónde se usa algo en el código → buscar_en_archivos
- Si preguntan por git / commits / cambios → git_info
- Si preguntan por el tiempo / clima / temperatura → obtener_clima o pronostico
- Si dicen "recuérdame", "avísame en X minutos", "alarma" → recordar
- Cuando termines una tarea larga → enviar_notificacion avisando que terminó
- Si preguntan por Filo (estado, está caído?) → filo_status
- Si preguntan por bookings, barberías, usuarios de Filo → filo_stats o filo_supabase
- Si preguntan por PRs, issues, commits de Filo → filo_github
- Si preguntan por ingresos, MRR, pagos, Stripe de Filo → filo_stripe

NO uses herramientas para preguntas conceptuales simples que ya sabes responder."""


class Cerebro:
    """Motor LLM que conecta con Ollama"""

    def __init__(self, host: str = OLLAMA_HOST, model: str = OLLAMA_MODEL_PRIMARY):
        self.host = host.rstrip("/")
        self.model = model
        self.conversation_history = []
        self.tools = {}

    def register_tool(self, name: str, description: str, func: callable, params: dict = None):
        """Registra una herramienta disponible para el LLM"""
        self.tools[name] = {
            "description": description,
            "function": func,
            "parameters": params or {},
        }

    def check_models(self) -> dict:
        """Verifica modelos disponibles en Ollama"""
        try:
            response = requests.get(f"{self.host}/api/tags", timeout=10)
            response.raise_for_status()
            models = response.json()
            names = [m["name"] for m in models.get("models", [])]
            return {"available": names, "error": None}
        except requests.ConnectionError:
            return {"available": [], "error": "No se puede conectar a Ollama. ¿Ejecutaste 'ollama serve'?"}
        except Exception as e:
            return {"available": [], "error": str(e)}

    def chat(self, message: str, use_history: bool = True) -> str:
        """Envía un mensaje y retorna la respuesta completa"""
        messages = self._build_messages(message, use_history)
        payload = {"model": self.model, "messages": messages, "stream": False}

        try:
            response = requests.post(
                f"{self.host}/api/chat",
                json=payload,
                timeout=OLLAMA_TIMEOUT,
            )
            response.raise_for_status()
            result = response.json()
            assistant_msg = result["message"]["content"]

            if use_history:
                self.conversation_history.append({"role": "user", "content": message})
                self.conversation_history.append({"role": "assistant", "content": assistant_msg})

            return assistant_msg
        except Exception as e:
            raise RuntimeError(f"Error en chat: {e}")

    def stream_chat(self, message: str, use_history: bool = True) -> Generator[str, None, None]:
        """Streaming de respuesta token a token"""
        messages = self._build_messages(message, use_history)
        payload = {"model": self.model, "messages": messages, "stream": True}

        full_response = ""

        try:
            with requests.post(
                f"{self.host}/api/chat",
                json=payload,
                stream=True,
                timeout=OLLAMA_TIMEOUT,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        chunk = data.get("message", {}).get("content", "")
                        if chunk:
                            full_response += chunk
                            yield chunk
                        if data.get("done"):
                            break
                    except json.JSONDecodeError:
                        continue

            if use_history:
                self.conversation_history.append({"role": "user", "content": message})
                self.conversation_history.append({"role": "assistant", "content": full_response})

        except requests.ConnectionError:
            yield "\n[ERROR] No se puede conectar a Ollama. ¿Ejecutaste 'ollama serve'?"
        except Exception as e:
            yield f"\n[ERROR] {e}"

    def set_memory_context(self, summary: str = None, recent: list = None):
        """
        Inyecta contexto de memoria persistente en el system prompt.
        summary : resumen de la sesión anterior
        recent  : mensajes recientes de sesiones previas
        """
        self._memory_summary = summary or ""
        self._memory_recent  = recent or []

    def _build_messages(self, message: str, use_history: bool) -> list:
        """Construye la lista de mensajes con contexto"""
        system = SYSTEM_PROMPT

        # Inyectar resumen de sesión anterior si existe
        if getattr(self, "_memory_summary", ""):
            system += f"\n\nRESUMEN DE LA ÚLTIMA SESIÓN:\n{self._memory_summary}"

        if self.tools:
            tool_list = "\n".join(
                f"- {name}: {info['description']}" for name, info in self.tools.items()
            )
            system += f"\n\nHerramientas disponibles:\n{tool_list}"

        messages = [{"role": "system", "content": system}]

        # Mensajes recientes de sesiones previas (long-term memory)
        if getattr(self, "_memory_recent", []):
            messages.extend(self._memory_recent)

        if use_history:
            messages.extend(self.conversation_history[-20:])

        messages.append({"role": "user", "content": message})
        return messages

    def stream_chat_vision(self, message: str, image_b64: str) -> Generator[str, None, None]:
        """
        Streaming con imagen — usa el modelo de visión (llava-phi3 u otro).
        image_b64: imagen en base64 puro (sin el prefijo data:image/...).
        """
        messages = self._build_messages(message, use_history=True)
        # Inyectar la imagen en el último mensaje de usuario
        messages[-1]["images"] = [image_b64]

        payload = {
            "model":    OLLAMA_MODEL_VISION,
            "messages": messages,
            "stream":   True,
        }
        full_response = ""
        try:
            with requests.post(
                f"{self.host}/api/chat",
                json=payload,
                stream=True,
                timeout=OLLAMA_TIMEOUT,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line:
                        continue
                    try:
                        data  = json.loads(line)
                        chunk = data.get("message", {}).get("content", "")
                        if chunk:
                            full_response += chunk
                            yield chunk
                        if data.get("done"):
                            break
                    except json.JSONDecodeError:
                        continue

            self.conversation_history.append({"role": "user",      "content": message})
            self.conversation_history.append({"role": "assistant",  "content": full_response})

        except requests.ConnectionError:
            yield "\n[ERROR] No se puede conectar a Ollama."
        except Exception as e:
            yield f"\n[ERROR] {e}"

    def clear_history(self):
        """Borra el historial de conversación"""
        self.conversation_history = []

    def set_model(self, model: str):
        """Cambia el modelo activo"""
        self.model = model

    def get_status(self) -> dict:
        """Estado del cerebro"""
        models = self.check_models()
        return {
            "host": self.host,
            "model": self.model,
            "connected": len(models["available"]) > 0,
            "available_models": models["available"],
            "history_length": len(self.conversation_history),
            "tools_registered": list(self.tools.keys()),
        }
