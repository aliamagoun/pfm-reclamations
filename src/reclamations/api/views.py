"""Lectures pour l'API : détail d'un dossier, carte, signaux, indicateurs, audit.

Toute chaîne de texte libre renvoyée repasse par le masquage : défense en profondeur, au cas où
un agent aurait saisi une donnée personnelle dans une réponse modifiée.
"""

import json

from reclamations import audit, time_saved
from reclamations.agents.superviseur import RULES
from reclamations.config import PROJECT_ROOT
from reclamations.db import connect
from reclamations.graph import service
from reclamations.preprocessing.language import detect_language
from reclamations.preprocessing.pii import mask_pii

REPORTS = PROJECT_ROOT / "evaluation" / "reports"
# Dernière décision connue pour chaque dossier : humaine, sinon automatique.
LATEST = """LEFT JOIN LATERAL (
    SELECT theme, urgency, service, sentiment, source, confidence FROM classifications
    WHERE complaint_id = c.id ORDER BY (source = 'human') DESC, created_at DESC LIMIT 1
) k ON TRUE"""


def safe(text: str | None) -> str | None:
    return mask_pii(text, detect_language(text)).text if text else text


def complaint_detail(complaint_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            f"""SELECT c.id, c.status, c.created_at, c.channel, c.language, c.commune, c.quartier,
                       ST_Y(c.geom::geometry) AS lat, ST_X(c.geom::geometry) AS lon,
                       c.text_masked, c.injection_score, c.split IS NOT NULL AS synthetic,
                       k.theme, k.urgency, k.service, k.sentiment, k.source
                FROM complaints c {LATEST} WHERE c.id = %s""", (complaint_id,)).fetchone()
        if row is None:
            return None
        review = conn.execute(
            """SELECT action, final_body, reason, duration_s, created_at FROM reviews
               WHERE complaint_id = %s ORDER BY created_at DESC LIMIT 1""",
            (complaint_id,)).fetchone()
    detail = {**row, "text_masked": safe(row["text_masked"]), "labels": {
        f: row.pop(f) for f in ("theme", "urgency", "service", "sentiment")},
        "labels_source": row.pop("source"), "review": None}
    if review:
        detail["review"] = {**review, "final_body": safe(review["final_body"]),
                            "reason": safe(review["reason"])}
    if detail["synthetic"]:
        return detail  # historique : pas de parcours dans le graphe
    try:
        state = service.case_state(complaint_id)
    except service.ReviewError:
        return detail
    draft = state.get("draft")
    detail.update({
        "waiting_for": state.get("waiting_for", []),
        "triage": state.get("triage"),
        "investigation": state.get("investigation"),
        "injection": state.get("injection"),
        "draft": draft and {**draft, "body": safe(draft["body"]),
                            "version": state.get("draft_version")},
        "quality_issues": state.get("quality_issues", []),
        "flags": [{"code": f, "label": RULES[f]} for f in state.get("flags", [])],
        "route": state.get("route_reasons", []),
    })
    return detail


def map_points(commune: str | None, theme: str | None, status: str | None,
               since: str | None, until: str | None) -> list[dict]:
    clauses, params = ["c.geom IS NOT NULL"], []
    for column, value in (("c.commune", commune), ("k.theme", theme), ("c.status", status)):
        if value:
            clauses.append(f"{column} = %s")
            params.append(value)
    if since:
        clauses.append("c.created_at >= %s")
        params.append(since)
    if until:
        clauses.append("c.created_at < %s")
        params.append(until)
    with connect() as conn:
        return conn.execute(
            f"""SELECT c.id, ST_Y(c.geom::geometry) AS lat, ST_X(c.geom::geometry) AS lon,
                       c.commune, c.quartier, c.status, c.created_at, c.language,
                       k.theme, k.urgency,
                       EXISTS (SELECT 1 FROM complaint_links l WHERE l.complaint_id = c.id)
                         AS is_duplicate
                FROM complaints c {LATEST}
                WHERE {" AND ".join(clauses)} ORDER BY c.created_at""", params).fetchall()


def signals() -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """SELECT s.commune, s.theme, s.day, s.count, s.baseline, s.score,
                      avg(ST_Y(c.geom::geometry)) AS lat, avg(ST_X(c.geom::geometry)) AS lon
               FROM signals s JOIN complaints c
                 ON c.commune = s.commune AND c.created_at::date BETWEEN s.day - 1 AND s.day
               GROUP BY s.id ORDER BY s.day DESC""").fetchall()


def _report(name: str) -> dict | None:
    path = REPORTS / name
    return json.loads(path.read_text("utf-8")) if path.exists() else None


def kpi() -> dict:
    with connect() as conn:
        def counts(sql: str) -> dict:
            return {r["key"]: r["n"] for r in conn.execute(sql)}

        reviews = conn.execute(
            """SELECT count(*) AS total,
                      count(*) FILTER (WHERE action = 'accept') AS accepted,
                      count(*) FILTER (WHERE action = 'edit') AS edited,
                      count(*) FILTER (WHERE action = 'reject') AS rejected,
                      avg(duration_s) AS mean_duration_s,
                      percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_s)
                        AS median_duration_s
               FROM reviews""").fetchone()
        result = {
            "by_status": counts("SELECT status AS key, count(*) AS n FROM complaints GROUP BY 1"),
            "by_language": counts(
                "SELECT language AS key, count(*) AS n FROM complaints GROUP BY 1"),
            "by_theme": counts(f"SELECT k.theme AS key, count(*) AS n FROM complaints c {LATEST} "
                               "GROUP BY 1"),
            "by_commune": counts("SELECT commune AS key, count(*) AS n FROM complaints GROUP BY 1"),
            "reviews": reviews,
            "corrections_by_field": counts(
                "SELECT field AS key, count(*) AS n FROM corrections GROUP BY 1"),
            "pending": conn.execute(
                "SELECT count(*) AS n FROM complaints WHERE status = 'a_valider'").fetchone()["n"],
        }
    if reviews["total"]:
        result["draft_acceptance_rate"] = round(reviews["accepted"] / reviews["total"], 3)
    # Temps gagné : toujours une estimation (référence manuelle supposée tant qu'elle
    # n'est pas mesurée dans data/temps_manuel.csv).
    median_s = reviews["median_duration_s"]
    result["time_saved"] = time_saved.estimate(float(median_s) if median_s is not None else None)
    gold = _report("classification_gold.json")
    if gold:
        result["classification_gold"] = {
            "n": gold["n"], "review": gold["review"],
            "f1": {s: {f: m["f1"] for f, m in fields.items()}
                   for s, fields in gold["metrics"].items()},
            # Hybride, par champ et par langue (effectifs faibles : à lire avec prudence).
            "f1_by_language": {f: m["by_language"]
                               for f, m in gold["metrics"]["hybrid"].items()}}
    if investigation := _report("investigation.json"):
        result["investigation"] = {k: v for k, v in investigation.items() if k != "signals"}
    return result


def audit_entries(complaint_id: str | None, limit: int) -> dict:
    with connect() as conn:
        rows = conn.execute(
            """SELECT seq, ts, complaint_id, actor, action, rule_codes, payload, hash
               FROM audit_log WHERE %s::text IS NULL OR complaint_id = %s
               ORDER BY seq DESC LIMIT %s""", (complaint_id, complaint_id, limit)).fetchall()
        ok, count, last_hash, problems = audit.verify(conn)
    for row in rows:
        if isinstance(row["payload"], dict) and row["payload"].get("reason"):
            row["payload"]["reason"] = safe(row["payload"]["reason"])
    return {"entries": rows, "chain": {"intact": ok, "count": count, "last_hash": last_hash,
                                       "problems": problems}}
