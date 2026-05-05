"""Registro de todas las herramientas de ZORRO."""

from .base import Tool, register, get_all, get
from .web_search   import buscar_web
from .filesystem   import leer_archivo, escribir_archivo, listar_directorio
from .terminal     import ejecutar_comando
from .sistema      import obtener_portapapeles, fecha_hora, listar_procesos
from .pantalla     import analizar_pantalla, abrir_aplicacion, enviar_notificacion
from .codigo       import buscar_en_archivos, git_info
from .clima        import obtener_clima, pronostico
from .recordatorio import recordar, cancelar_recordatorio, listar_recordatorios
from .filo         import filo_status, filo_github, filo_supabase, filo_stats, filo_stripe

# ── Registrar todas las herramientas ──────────────────────────────────────────

register(Tool(
    name="buscar_web",
    description="Busca información actualizada en internet usando DuckDuckGo. Úsala cuando necesites datos recientes, noticias, documentación o cualquier cosa que no sepas con certeza.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Consulta de búsqueda en español o inglés"},
            "max_resultados": {"type": "integer", "description": "Número de resultados (default 5)", "default": 5},
        },
        "required": ["query"],
    },
    func=buscar_web,
))

register(Tool(
    name="leer_archivo",
    description="Lee el contenido de un archivo del sistema. Úsala para ver código, configuraciones, logs o cualquier archivo de texto.",
    parameters={
        "type": "object",
        "properties": {
            "ruta": {"type": "string", "description": "Ruta absoluta del archivo, ej: C:/Users/emiur/GOTY/main.py"},
        },
        "required": ["ruta"],
    },
    func=leer_archivo,
))

register(Tool(
    name="escribir_archivo",
    description="Crea o sobreescribe un archivo con el contenido indicado.",
    parameters={
        "type": "object",
        "properties": {
            "ruta":      {"type": "string", "description": "Ruta absoluta del archivo"},
            "contenido": {"type": "string", "description": "Contenido a escribir"},
        },
        "required": ["ruta", "contenido"],
    },
    func=escribir_archivo,
))

register(Tool(
    name="listar_directorio",
    description="Lista los archivos y carpetas de un directorio.",
    parameters={
        "type": "object",
        "properties": {
            "ruta":   {"type": "string",  "description": "Ruta del directorio", "default": "C:/Users/emiur"},
            "patron": {"type": "string",  "description": "Patrón glob, ej: *.py", "default": "*"},
        },
        "required": [],
    },
    func=listar_directorio,
))

register(Tool(
    name="ejecutar_comando",
    description="Ejecuta un comando de terminal (PowerShell/CMD) y devuelve la salida. Útil para git status, npm install, ver procesos, etc.",
    parameters={
        "type": "object",
        "properties": {
            "comando": {"type": "string", "description": "Comando a ejecutar"},
            "timeout": {"type": "integer", "description": "Tiempo máximo en segundos (default 20)", "default": 20},
        },
        "required": ["comando"],
    },
    func=ejecutar_comando,
))

register(Tool(
    name="obtener_portapapeles",
    description="Lee el texto que hay actualmente en el portapapeles del sistema. Úsala cuando el usuario diga 'lo que tengo copiado' o 'en mi clipboard'.",
    parameters={"type": "object", "properties": {}, "required": []},
    func=obtener_portapapeles,
))

register(Tool(
    name="fecha_hora",
    description="Devuelve la fecha y hora actual del sistema.",
    parameters={"type": "object", "properties": {}, "required": []},
    func=fecha_hora,
))

register(Tool(
    name="analizar_pantalla",
    description="Toma un screenshot del monitor y lo analiza con visión artificial. Úsala cuando el usuario diga 'mira mi pantalla', 'qué ves', 'hay un error en pantalla', etc.",
    parameters={
        "type": "object",
        "properties": {
            "pregunta": {"type": "string", "description": "Qué quieres saber de la pantalla", "default": "Describe detalladamente lo que ves en pantalla."},
        },
        "required": [],
    },
    func=analizar_pantalla,
))

register(Tool(
    name="abrir_aplicacion",
    description="Abre una aplicación de Windows. Nombres válidos: chrome, edge, vscode, code, notepad, terminal, powershell, explorer, spotify, discord, calc, word, excel.",
    parameters={
        "type": "object",
        "properties": {
            "nombre":     {"type": "string", "description": "Nombre de la app a abrir"},
            "ruta_extra": {"type": "string", "description": "Argumento adicional, ej: ruta de carpeta para code", "default": ""},
        },
        "required": ["nombre"],
    },
    func=abrir_aplicacion,
))

register(Tool(
    name="enviar_notificacion",
    description="Envía una notificación toast de Windows. Útil para recordatorios o alertas cuando ZORRO termina una tarea larga.",
    parameters={
        "type": "object",
        "properties": {
            "titulo":  {"type": "string", "description": "Título de la notificación"},
            "mensaje": {"type": "string", "description": "Cuerpo del mensaje"},
        },
        "required": ["titulo", "mensaje"],
    },
    func=enviar_notificacion,
))

register(Tool(
    name="buscar_en_archivos",
    description="Busca texto dentro de archivos de un directorio (como grep). Útil para encontrar dónde se usa una función, variable o string en el código.",
    parameters={
        "type": "object",
        "properties": {
            "directorio": {"type": "string", "description": "Directorio donde buscar, ej: C:/Users/emiur/GOTY"},
            "texto":      {"type": "string", "description": "Texto a buscar"},
            "extension":  {"type": "string", "description": "Extensión de archivos, ej: py, ts, js (vacío = todos)", "default": ""},
        },
        "required": ["directorio", "texto"],
    },
    func=buscar_en_archivos,
))

register(Tool(
    name="git_info",
    description="Muestra el estado de git de un proyecto: branch actual, últimos commits y archivos modificados.",
    parameters={
        "type": "object",
        "properties": {
            "directorio": {"type": "string", "description": "Ruta del repositorio git", "default": "C:/Users/emiur"},
        },
        "required": [],
    },
    func=git_info,
))

register(Tool(
    name="obtener_clima",
    description="Obtiene el clima actual de una ciudad usando wttr.in. Úsala cuando pregunten por el tiempo, temperatura, o si va a llover.",
    parameters={
        "type": "object",
        "properties": {
            "ciudad": {"type": "string", "description": "Nombre de la ciudad, ej: Rosario, Buenos Aires, Madrid", "default": "Rosario"},
        },
        "required": [],
    },
    func=obtener_clima,
))

register(Tool(
    name="pronostico",
    description="Obtiene el pronóstico del clima extendido de una ciudad.",
    parameters={
        "type": "object",
        "properties": {
            "ciudad": {"type": "string", "description": "Nombre de la ciudad", "default": "Rosario"},
        },
        "required": [],
    },
    func=pronostico,
))

register(Tool(
    name="recordar",
    description="Programa un recordatorio que disparará una notificación toast de Windows después de N minutos. Úsala cuando el usuario diga 'recuérdame', 'avísame en X minutos', 'alarma en X minutos'.",
    parameters={
        "type": "object",
        "properties": {
            "mensaje":  {"type": "string", "description": "Texto del recordatorio"},
            "minutos":  {"type": "number",  "description": "Minutos hasta disparar la notificación", "default": 5},
            "nombre":   {"type": "string",  "description": "ID opcional para poder cancelarlo después", "default": ""},
        },
        "required": ["mensaje"],
    },
    func=recordar,
))

register(Tool(
    name="cancelar_recordatorio",
    description="Cancela un recordatorio pendiente por su nombre/ID.",
    parameters={
        "type": "object",
        "properties": {
            "nombre": {"type": "string", "description": "Nombre del recordatorio a cancelar"},
        },
        "required": ["nombre"],
    },
    func=cancelar_recordatorio,
))

register(Tool(
    name="listar_recordatorios",
    description="Lista todos los recordatorios pendientes activos.",
    parameters={"type": "object", "properties": {}, "required": []},
    func=listar_recordatorios,
))

# ── Filo ──────────────────────────────────────────────────────────────────────

register(Tool(
    name="filo_status",
    description="Verifica si Filo (el SaaS de booking para barberías) está online y mide el tiempo de respuesta.",
    parameters={"type": "object", "properties": {}, "required": []},
    func=filo_status,
))

register(Tool(
    name="filo_github",
    description="Consulta el repositorio de GitHub de Filo: PRs abiertos, issues, commits recientes o resumen general.",
    parameters={
        "type": "object",
        "properties": {
            "seccion": {
                "type": "string",
                "description": "Qué consultar: 'resumen' | 'prs' | 'issues' | 'commits'",
                "default": "resumen",
            },
        },
        "required": [],
    },
    func=filo_github,
))

register(Tool(
    name="filo_stats",
    description="Resumen rápido de Filo desde Supabase: bookings de hoy, esta semana y barberías activas.",
    parameters={"type": "object", "properties": {}, "required": []},
    func=filo_stats,
))

register(Tool(
    name="filo_supabase",
    description="Consulta cualquier tabla de la base de datos de Filo en Supabase.",
    parameters={
        "type": "object",
        "properties": {
            "tabla":  {"type": "string", "description": "Nombre de la tabla, ej: bookings, profiles, barbershops"},
            "filtro": {"type": "string", "description": "Filtro PostgREST opcional, ej: status=eq.confirmed", "default": ""},
            "limite": {"type": "integer", "description": "Máximo de filas a retornar", "default": 10},
        },
        "required": ["tabla"],
    },
    func=filo_supabase,
))

register(Tool(
    name="filo_stripe",
    description="Consulta Stripe de Filo: balance, MRR, suscripciones activas, pagos recientes o fallidos.",
    parameters={
        "type": "object",
        "properties": {
            "seccion": {
                "type": "string",
                "description": "Qué consultar: 'resumen' | 'pagos' | 'suscripciones' | 'fallidos'",
                "default": "resumen",
            },
        },
        "required": [],
    },
    func=filo_stripe,
))
