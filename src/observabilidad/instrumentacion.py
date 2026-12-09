import time
from threading import RLock
from langchain_core.callbacks import BaseCallbackHandler


class Medidor(BaseCallbackHandler):
    """Mide cada llamada, incluyendo RAG anidado. Nunca retiene prompts ni resultados."""
    def __init__(self):
        self.inicios = {}
        self.modelos = {}
        self.llm_calls = []
        self.tool_calls = []
        self.lock = RLock()

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        with self.lock:
            self.inicios[run_id] = time.perf_counter()
            parametros = kwargs.get('invocation_params') or {}
            self.modelos[run_id] = parametros.get('model_name') or parametros.get('model')

    def _fin_llm(self, run_id, response=None, error=None):
        with self.lock:
            inicio = self.inicios.pop(run_id, None)
            if inicio is None:
                return
            usage, modelo = {}, self.modelos.pop(run_id, None)
            if response:
                meta = response.llm_output or {}
                modelo = meta.get("model_name") or modelo
                usage = meta.get("token_usage") or {}
                if response.generations and response.generations[0]:
                    msg = response.generations[0][0].message
                    usage = getattr(msg, "usage_metadata", None) or usage
                    modelo = (getattr(msg, "response_metadata", {}) or {}).get("model_name", modelo)
            self.llm_calls.append({
                "duracion_ms": round((time.perf_counter() - inicio) * 1000, 2),
                "modelo": modelo, "error": type(error).__name__ if error else None,
                "input_tokens": usage.get("input_tokens", usage.get("prompt_tokens")),
                "output_tokens": usage.get("output_tokens", usage.get("completion_tokens")),
                "total_tokens": usage.get("total_tokens"),
            })

    def on_llm_end(self, response, *, run_id, **kwargs):
        self._fin_llm(run_id, response=response)

    def on_llm_error(self, error, *, run_id, **kwargs):
        self._fin_llm(run_id, error=error)

    def on_tool_start(self, serialized, input_str, *, run_id, **kwargs):
        with self.lock:
            self.inicios[run_id] = (time.perf_counter(), serialized.get("name", "unknown"))

    def _fin_tool(self, run_id, error=None):
        with self.lock:
            inicio = self.inicios.pop(run_id, None)
            if inicio:
                self.tool_calls.append({"tool": inicio[1], "duracion_ms": round((time.perf_counter()-inicio[0])*1000, 2),
                                        "error": type(error).__name__ if error else None})

    def on_tool_end(self, output, *, run_id, **kwargs):
        self._fin_tool(run_id)

    def on_tool_error(self, error, *, run_id, **kwargs):
        self._fin_tool(run_id, error)

    def resumen(self):
        tiempos = {}
        for call in self.tool_calls:
            tiempos[call["tool"]] = round(tiempos.get(call["tool"], 0) + call["duracion_ms"], 2)
        resultado = {"llm_calls": self.llm_calls, "tool_calls": self.tool_calls, "tool_timings": tiempos,
                     "tiempo_llm_ms": sum(c["duracion_ms"] for c in self.llm_calls),
                     "tiempo_tools_ms": sum(tiempos.values()), "llm_call_count": len(self.llm_calls)}
        for key in ("input_tokens", "output_tokens", "total_tokens"):
            valores = [c[key] for c in self.llm_calls]
            resultado[key] = sum(valores) if valores and all(v is not None for v in valores) else None
            resultado[key + "_observados"] = sum(v for v in valores if v is not None)
        resultado["prompt_tokens"] = resultado["input_tokens"]
        resultado["completion_tokens"] = resultado["output_tokens"]
        return resultado
