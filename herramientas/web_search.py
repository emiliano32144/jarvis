"""Búsqueda web via DuckDuckGo (sin API key)."""


def buscar_web(query: str, max_resultados: int = 5) -> str:
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_resultados))
        if not results:
            return "No se encontraron resultados para esa búsqueda."
        lines = []
        for r in results:
            lines.append(f"[{r['title']}]\n{r['body']}\n{r['href']}")
        return "\n\n".join(lines)
    except ImportError:
        return "duckduckgo-search no instalado."
    except Exception as e:
        return f"Error en búsqueda: {e}"
