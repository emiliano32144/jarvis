"""Herramientas específicas de Filo — SaaS de booking para barberías."""

import requests
from config.config import (
    FILO_URL, FILO_GITHUB_REPO,
    FILO_SUPABASE_URL, FILO_SUPABASE_KEY,
    FILO_STRIPE_KEY,
)


# ── Status ────────────────────────────────────────────────────────────────────

def filo_status() -> str:
    """Verifica si Filo está online y mide el tiempo de respuesta."""
    url = FILO_URL or "https://filo.app"
    try:
        r = requests.get(url, timeout=10)
        ms = round(r.elapsed.total_seconds() * 1000)
        status = "✅ ONLINE" if r.status_code < 400 else f"⚠️ HTTP {r.status_code}"
        return f"Filo ({url}): {status} — {ms}ms"
    except requests.Timeout:
        return f"❌ Filo no responde (timeout) — {url}"
    except Exception as e:
        return f"❌ Error al conectar con Filo: {e}"


# ── GitHub ────────────────────────────────────────────────────────────────────

def filo_github(seccion: str = "resumen") -> str:
    """
    Consulta el repo de GitHub de Filo.
    seccion: 'resumen' | 'prs' | 'issues' | 'commits'
    """
    repo = FILO_GITHUB_REPO
    if not repo:
        return "Configura FILO_GITHUB_REPO en el .env (ej: emiur/filo)"

    headers = {"Accept": "application/vnd.github+json"}
    base = f"https://api.github.com/repos/{repo}"

    try:
        if seccion == "prs":
            r = requests.get(f"{base}/pulls?state=open&per_page=5", headers=headers, timeout=10)
            prs = r.json()
            if not prs:
                return "No hay PRs abiertos en Filo."
            return "\n".join(f"#{p['number']} {p['title']} — {p['user']['login']}" for p in prs)

        elif seccion == "issues":
            r = requests.get(f"{base}/issues?state=open&per_page=5", headers=headers, timeout=10)
            issues = [i for i in r.json() if "pull_request" not in i]
            if not issues:
                return "No hay issues abiertos en Filo."
            return "\n".join(f"#{i['number']} {i['title']}" for i in issues)

        elif seccion == "commits":
            r = requests.get(f"{base}/commits?per_page=5", headers=headers, timeout=10)
            commits = r.json()
            return "\n".join(
                f"{c['sha'][:7]} {c['commit']['message'].splitlines()[0][:80]}"
                for c in commits
            )

        else:  # resumen
            r = requests.get(base, headers=headers, timeout=10)
            d = r.json()
            rb = requests.get(f"{base}/branches", headers=headers, timeout=10)
            branches = len(rb.json())
            rp = requests.get(f"{base}/pulls?state=open", headers=headers, timeout=10)
            ri = requests.get(f"{base}/issues?state=open", headers=headers, timeout=10)
            open_issues = [i for i in ri.json() if "pull_request" not in i]
            return (
                f"**{d.get('full_name')}** — {d.get('description','')}\n"
                f"⭐ {d.get('stargazers_count',0)}  "
                f"🍴 {d.get('forks_count',0)}  "
                f"🌿 {branches} ramas\n"
                f"PRs abiertos: {len(rp.json())}  |  Issues: {len(open_issues)}\n"
                f"Último push: {d.get('pushed_at','?')[:10]}"
            )

    except Exception as e:
        return f"Error consultando GitHub de Filo: {e}"


# ── Supabase ──────────────────────────────────────────────────────────────────

def filo_supabase(tabla: str, filtro: str = "", limite: int = 10) -> str:
    """
    Consulta una tabla de Supabase de Filo.
    tabla: nombre de la tabla (ej: bookings, profiles, barbershops)
    filtro: filtro PostgREST opcional (ej: status=eq.confirmed)
    """
    if not FILO_SUPABASE_URL or not FILO_SUPABASE_KEY:
        return "Configura FILO_SUPABASE_URL y FILO_SUPABASE_KEY en el .env"

    url = f"{FILO_SUPABASE_URL}/rest/v1/{tabla}"
    params = {"limit": limite, "order": "created_at.desc"}
    if filtro:
        for part in filtro.split("&"):
            if "=" in part:
                k, v = part.split("=", 1)
                params[k] = v

    headers = {
        "apikey": FILO_SUPABASE_KEY,
        "Authorization": f"Bearer {FILO_SUPABASE_KEY}",
        "Content-Type": "application/json",
    }
    try:
        r = requests.get(url, headers=headers, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
        if not data:
            return f"No hay datos en {tabla}."
        lines = [f"**{tabla}** ({len(data)} registros):"]
        for row in data[:5]:
            lines.append("  " + "  |  ".join(f"{k}: {v}" for k, v in list(row.items())[:4]))
        if len(data) > 5:
            lines.append(f"  ... y {len(data)-5} más")
        return "\n".join(lines)
    except Exception as e:
        return f"Error consultando Supabase: {e}"


def filo_stats() -> str:
    """Resumen rápido de Filo: bookings de hoy, esta semana y total de barberías activas."""
    if not FILO_SUPABASE_URL or not FILO_SUPABASE_KEY:
        return "Configura FILO_SUPABASE_URL y FILO_SUPABASE_KEY en el .env"

    headers = {
        "apikey": FILO_SUPABASE_KEY,
        "Authorization": f"Bearer {FILO_SUPABASE_KEY}",
        "Prefer": "count=exact",
    }
    base = f"{FILO_SUPABASE_URL}/rest/v1"
    results = {}

    queries = {
        "bookings_hoy":   ("bookings", "created_at=gte.today"),
        "bookings_semana":("bookings", "created_at=gte.now()-interval '7 days'"),
        "barb_activas":   ("barbershops", "active=eq.true"),
        "users_total":    ("profiles", ""),
    }
    for label, (tabla, filtro) in queries.items():
        try:
            params = {}
            if filtro:
                k, v = filtro.split("=", 1)
                params[k] = v
            r = requests.head(
                f"{base}/{tabla}", headers={**headers, "Range-Unit": "items", "Range": "0-0"},
                params=params, timeout=8,
            )
            count = r.headers.get("Content-Range", "?/?").split("/")[-1]
            results[label] = count
        except Exception:
            results[label] = "?"

    return (
        f"**Filo — resumen**\n"
        f"📅 Bookings hoy: {results['bookings_hoy']}\n"
        f"📆 Bookings esta semana: {results['bookings_semana']}\n"
        f"💈 Barberías activas: {results['barb_activas']}\n"
        f"👥 Usuarios totales: {results['users_total']}"
    )


# ── Stripe ────────────────────────────────────────────────────────────────────

def filo_stripe(seccion: str = "resumen") -> str:
    """
    Consulta Stripe de Filo.
    seccion: 'resumen' | 'pagos' | 'suscripciones' | 'fallidos'
    """
    if not FILO_STRIPE_KEY:
        return "Configura FILO_STRIPE_KEY en el .env (sk_live_...)"

    headers = {"Authorization": f"Bearer {FILO_STRIPE_KEY}"}
    base = "https://api.stripe.com/v1"

    try:
        if seccion == "pagos":
            r = requests.get(f"{base}/charges?limit=5", headers=headers, timeout=10)
            charges = r.json().get("data", [])
            if not charges:
                return "No hay pagos recientes."
            lines = []
            for c in charges:
                amt = c["amount"] / 100
                cur = c["currency"].upper()
                status = "✅" if c["status"] == "succeeded" else "❌"
                lines.append(f"{status} {amt:.2f} {cur} — {c.get('description','') or c['id'][:12]}")
            return "\n".join(lines)

        elif seccion == "fallidos":
            r = requests.get(f"{base}/charges?limit=10&status=failed", headers=headers, timeout=10)
            failed = r.json().get("data", [])
            if not failed:
                return "No hay pagos fallidos recientes. ✅"
            return f"⚠️ {len(failed)} pagos fallidos:\n" + "\n".join(
                f"  {c['amount']/100:.2f} {c['currency'].upper()} — {c.get('failure_message','?')}"
                for c in failed[:5]
            )

        elif seccion == "suscripciones":
            r = requests.get(f"{base}/subscriptions?limit=5&status=active", headers=headers, timeout=10)
            subs = r.json().get("data", [])
            return f"Suscripciones activas: {len(subs)}\n" + "\n".join(
                f"  {s['id'][:12]} — {s['plan']['amount']/100:.2f} {s['plan']['currency'].upper()}/mes"
                for s in subs[:5]
            )

        else:  # resumen
            # Balance + últimos ingresos
            rb = requests.get(f"{base}/balance", headers=headers, timeout=10)
            bal = rb.json()
            available = bal.get("available", [{}])[0]
            amt = available.get("amount", 0) / 100
            cur = available.get("currency", "usd").upper()

            # MRR aproximado (suscripciones activas)
            rs = requests.get(f"{base}/subscriptions?status=active&limit=100", headers=headers, timeout=10)
            subs = rs.json().get("data", [])
            mrr = sum(s.get("plan", {}).get("amount", 0) for s in subs) / 100

            return (
                f"**Filo — Stripe**\n"
                f"💰 Balance disponible: {amt:.2f} {cur}\n"
                f"📈 MRR aprox: {mrr:.2f} {cur}\n"
                f"🔄 Suscripciones activas: {len(subs)}"
            )

    except Exception as e:
        return f"Error consultando Stripe: {e}"
