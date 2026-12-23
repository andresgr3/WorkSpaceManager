#!/usr/bin/env python3
"""Colector de las cuatro metricas DORA de WorkSpaceManager.

Fuentes (sin registros manuales):
  * GitHub Deployments API: despliegues a 'production' creados por deploy.yml (task=promote).
  * Git (compare API): fecha del primer commit de cada cambio desplegado.
  * Pull requests etiquetadas 'hotfix' / 'rollback': correcciones urgentes (CFR).
  * GitHub Issues etiquetadas 'incident' (ticketing): alerta y restauracion (MTTR).

Uso: GH_TOKEN=... REPO=owner/name [WINDOW_DAYS=30] python3 dora.py
Escribe el resumen en $GITHUB_STEP_SUMMARY (o stdout) y las metricas en dora.json.
"""
import json
import os
import re
import statistics
import urllib.request
from datetime import datetime, timedelta, timezone

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
ALERT_RE = re.compile(r"###\s*Hora de la alerta[^\n]*\n+\s*(\S+)")
FAILED_STATES = {"failure", "error"}


# ---------------------------------------------------------------- utilidades puras

def parse_ts(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def minutes_between(start, end):
    return (end - start).total_seconds() / 60


def alert_time(issue):
    """Hora de la alerta declarada en la plantilla de incidencia; si falta, apertura del ticket."""
    match = ALERT_RE.search(issue.get("body") or "")
    if match:
        try:
            return parse_ts(match.group(1))
        except ValueError:
            pass
    return parse_ts(issue["created_at"])


def fmt_minutes(minutes):
    if minutes is None:
        return "sin datos"
    if minutes < 60:
        return f"{minutes:.0f} min"
    if minutes < 48 * 60:
        return f"{minutes / 60:.1f} h"
    return f"{minutes / 1440:.1f} dias"


def deployment_frequency(deploys, window_days):
    ok = [d for d in deploys if d["state"] == "success"]
    return {"successful": len(ok), "per_week": round(len(ok) / (window_days / 7), 2)}


def lead_time(deploys):
    """Mediana (y media) en minutos desde el primer commit del cambio hasta que opera en produccion."""
    values = [minutes_between(d["first_commit_at"], d["finished_at"])
              for d in deploys if d["state"] == "success" and d.get("first_commit_at")]
    values = [v for v in values if v >= 0]
    if not values:
        return {"median_min": None, "mean_min": None, "samples": 0}
    return {"median_min": round(statistics.median(values), 1),
            "mean_min": round(statistics.mean(values), 1), "samples": len(values)}


def change_failure_rate(deploys):
    """Fallidos = estado failure/error (incluye rollback automatico) o corregidos con un hotfix posterior."""
    finished = [d for d in deploys if d["state"] in FAILED_STATES | {"success"}]
    failed = [d for d in finished if d["state"] in FAILED_STATES or d.get("hotfixed")]
    pct = round(100 * len(failed) / len(finished), 1) if finished else 0.0
    return {"failed": len(failed), "total": len(finished), "pct": pct}


def mttr(incidents):
    """Tiempo desde la alerta hasta la restauracion (cierre del ticket), en minutos."""
    values = [minutes_between(alert_time(i), parse_ts(i["closed_at"])) for i in incidents if i.get("closed_at")]
    values = [v for v in values if v >= 0]
    if not values:
        return {"median_min": None, "mean_min": None, "resolved": 0,
                "open": sum(1 for i in incidents if not i.get("closed_at"))}
    return {"median_min": round(statistics.median(values), 1), "mean_min": round(statistics.mean(values), 1),
            "resolved": len(values), "open": sum(1 for i in incidents if not i.get("closed_at"))}


def mark_hotfixed(deploys):
    """Un despliegue con PR 'hotfix' o 'rollback' implica que el despliegue anterior fallo."""
    for prev, cur in zip(deploys, deploys[1:]):
        if cur.get("is_fix") and prev["state"] == "success":
            prev["hotfixed"] = True
    return deploys


def levels(freq, lt, cfr, rec):
    """Nivel de rendimiento segun los umbrales del informe State of DevOps (DORA)."""
    def by(value, limits, names=("Elite", "High", "Medium", "Low")):
        if value is None:
            return "sin datos"
        for limit, name in zip(limits, names):
            if value <= limit:
                return name
        return names[-1]
    df = "Elite" if freq["per_week"] >= 7 else "High" if freq["per_week"] >= 1 else \
        "Medium" if freq["per_week"] >= 0.25 else "Low"
    return {"deployment_frequency": df,
            "lead_time": by(lt["median_min"], (1440, 7 * 1440, 30 * 1440)),
            "change_failure_rate": by(cfr["pct"] if cfr["total"] else None, (5, 10, 15)),
            "mttr": by(rec["median_min"], (60, 1440, 7 * 1440))}


# ---------------------------------------------------------------- acceso a GitHub

def gh(path):
    token = os.environ["GH_TOKEN"]
    url, items = f"{API}/{path}", []
    while url:
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}",
                                                   "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req) as resp:
            data = json.load(resp)
            link = resp.headers.get("Link", "")
        if isinstance(data, dict):
            return data
        items += data
        nxt = re.search(r'<([^>]+)>;\s*rel="next"', link)
        url = nxt.group(1) if nxt else None
    return items


def collect(repo, since):
    raw = [d for d in gh(f"repos/{repo}/deployments?environment=production&per_page=100")
           if d.get("task") == "promote" and parse_ts(d["created_at"]) >= since]
    raw.sort(key=lambda d: d["created_at"])
    deploys, prev_ok_sha = [], None
    for d in raw:
        statuses = gh(f"repos/{repo}/deployments/{d['id']}/statuses?per_page=100")
        state = statuses[0]["state"] if statuses else "pending"
        finished = parse_ts(statuses[0]["created_at"]) if statuses else parse_ts(d["created_at"])
        if prev_ok_sha and prev_ok_sha != d["sha"]:
            commits = gh(f"repos/{repo}/compare/{prev_ok_sha}...{d['sha']}").get("commits", [])
        else:
            commits = [gh(f"repos/{repo}/commits/{d['sha']}")]
        dates = [parse_ts(c["commit"]["author"]["date"]) for c in commits]
        labels = {lb["name"] for pr in gh(f"repos/{repo}/commits/{d['sha']}/pulls") for lb in pr.get("labels", [])}
        deploys.append({"id": d["id"], "sha": d["sha"], "state": state, "created_at": d["created_at"],
                        "finished_at": finished, "first_commit_at": min(dates) if dates else None,
                        "is_fix": bool(labels & {"hotfix", "rollback"})})
        if state == "success":
            prev_ok_sha = d["sha"]
    incidents = [i for i in gh(f"repos/{repo}/issues?labels=incident&state=all&per_page=100")
                 if "pull_request" not in i and alert_time(i) >= since]
    return mark_hotfixed(deploys), incidents


def render(window, freq, lt, cfr, rec, lvl, deploys, incidents):
    rows = [
        ("Frecuencia de despliegue", f"{freq['successful']} correctos ({freq['per_week']}/semana)",
         lvl["deployment_frequency"]),
        ("Lead Time for Changes (mediana)", f"{fmt_minutes(lt['median_min'])} "
         f"(media {fmt_minutes(lt['mean_min'])}, {lt['samples']} despliegues)", lvl["lead_time"]),
        ("Change Failure Rate", f"{cfr['pct']}% ({cfr['failed']} de {cfr['total']})", lvl["change_failure_rate"]),
        ("MTTR (mediana)", f"{fmt_minutes(rec['median_min'])} ({rec['resolved']} resueltas, "
         f"{rec['open']} abiertas)", lvl["mttr"]),
    ]
    out = [f"## Metricas DORA (ultimos {window} dias)", "",
           "| Metrica | Valor | Nivel DORA |", "|---|---|---|"]
    out += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    out += ["", "### Despliegues a produccion", "", "| Fecha (UTC) | Commit | Estado | Lead time | Hotfix posterior |",
            "|---|---|---|---|---|"]
    for d in deploys:
        ok = d["state"] == "success" and d["first_commit_at"]
        lt_d = fmt_minutes(minutes_between(d["first_commit_at"], d["finished_at"])) if ok else "-"
        out.append(f"| {d['created_at']} | `{d['sha'][:7]}` | {d['state']} | {lt_d} | "
                   f"{'si' if d.get('hotfixed') else 'no'} |")
    out += ["", "### Incidencias (ticketing)", "", "| Ticket | Alerta | Restauracion | Duracion |", "|---|---|---|---|"]
    for i in incidents:
        end = i.get("closed_at")
        dur = fmt_minutes(minutes_between(alert_time(i), parse_ts(end))) if end else "abierta"
        out.append(f"| #{i['number']} {i['title']} | {alert_time(i).isoformat()} | {end or '-'} | {dur} |")
    return "\n".join(out) + "\n"


def main():
    window = int(os.environ.get("WINDOW_DAYS", "30"))
    since = datetime.now(timezone.utc) - timedelta(days=window)
    deploys, incidents = collect(os.environ["REPO"], since)
    freq, lt, cfr, rec = deployment_frequency(deploys, window), lead_time(deploys), \
        change_failure_rate(deploys), mttr(incidents)
    lvl = levels(freq, lt, cfr, rec)
    report = render(window, freq, lt, cfr, rec, lvl, deploys, incidents)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(report)
    else:
        print(report)
    with open("dora.md", "w", encoding="utf-8") as fh:
        fh.write(report)
    with open("dora.json", "w", encoding="utf-8") as fh:
        json.dump({"window_days": window, "since": since.isoformat(), "deployment_frequency": freq,
                   "lead_time": lt, "change_failure_rate": cfr, "mttr": rec, "levels": lvl}, fh, indent=2)


if __name__ == "__main__":
    main()
