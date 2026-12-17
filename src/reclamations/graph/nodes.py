"""Nœuds du graphe. Chaque décision d'agent est inscrite au journal d'audit.

Les écritures en base ont lieu dans les nœuds d'agents et dans finalize, jamais dans
human_review : à la reprise, LangGraph réexécute ce nœud depuis le début.
"""

import json

import numpy as np
from langgraph.types import interrupt

from reclamations import audit
from reclamations.agents import superviseur
from reclamations.agents.enqueteur import InvestigationResult, investigate
from reclamations.agents.redacteur import write_draft
from reclamations.agents.trieur import triage
from reclamations.db import connect
from reclamations.graph.state import ComplaintState, HumanDecision
from reclamations.preprocessing.gazetteer import geocode
from reclamations.preprocessing.injection import detect_injection
from reclamations.preprocessing.language import detect_language
from reclamations.schemas import Labels, Language


def _complaint(complaint_id: str) -> dict:
    with connect() as conn:
        return conn.execute(
            """SELECT commune, quartier, ST_Y(geom::geometry) AS lat, ST_X(geom::geometry) AS lon,
                      embedding::text AS embedding FROM complaints WHERE id = %s""",
            (complaint_id,)).fetchone()


def preprocess(state: ComplaintState) -> dict:
    complaint_id, text = state["complaint_id"], state["text_masked"]
    language = detect_language(text)
    injection = detect_injection(text)
    row = _complaint(complaint_id)
    if row["lat"] is not None:  # coordonnées fournies par le formulaire
        location = {"commune": row["commune"], "quartier": row["quartier"],
                    "lat": row["lat"], "lon": row["lon"]}
    else:
        found = geocode(text)
        location = found.__dict__ if found else None
    with connect() as conn:
        conn.execute(
            """UPDATE complaints SET language = %s, injection_score = %s,
                      commune = COALESCE(commune, %s), quartier = COALESCE(quartier, %s),
                      geom = COALESCE(geom, ST_MakePoint(%s, %s)::geography)
               WHERE id = %s""",
            (language.value, injection.score, (location or {}).get("commune"),
             (location or {}).get("quartier"), (location or {}).get("lon"),
             (location or {}).get("lat"), complaint_id))
        audit.append(complaint_id, "pretraitement", "analyse", {
            "language": language.value, "location": location,
            "injection": injection.model_dump()}, conn=conn)
    return {"language": language.value, "location": location,
            "injection": injection.model_dump(), "revision_count": 0}


def superviseur_node(state: ComplaintState) -> dict:
    next_node, codes, updates = superviseur.decide(state)
    with connect() as conn:
        if next_node == "human_review":
            conn.execute("UPDATE complaints SET status = 'a_valider' WHERE id = %s",
                         (state["complaint_id"],))
        audit.append(state["complaint_id"], "superviseur", f"route:{next_node}",
                     {"quality_issues": updates.get("quality_issues", [])}, codes, conn=conn)
    return {**updates, "next": next_node, "route_reasons": codes}


def trieur_node(state: ComplaintState) -> dict:
    vector = np.array(json.loads(_complaint(state["complaint_id"])["embedding"]))
    suspected = state["injection"]["suspected"]
    result = triage(state["text_masked"], Language(state["language"]), vector,
                    injection_suspected=suspected)
    labels = result.labels.model_dump(mode="json")
    with connect() as conn:
        conn.execute(
            """INSERT INTO classifications (complaint_id, theme, urgency, service, sentiment,
                                            confidence, source, model)
               VALUES (%s, %s, %s, %s, %s, %s, 'hybrid', %s)""",
            (state["complaint_id"], *labels.values(), json.dumps(result.confidence),
             result.model))
        audit.append(state["complaint_id"], "trieur", "classement", {
            "labels": labels, "confidence": result.confidence,
            "disagreements": result.disagreements, "few_shot": result.example_ids,
            "model": result.model, "overridden": result.overridden,
            "to_confirm": result.to_confirm},
            ["SEC-INJ"] if result.overridden else [], conn=conn)
    return {"triage": result.model_dump(mode="json")}


def enqueteur_node(state: ComplaintState) -> dict:
    complaint_id = state["complaint_id"]
    result = investigate(complaint_id, state["triage"]["labels"]["theme"])
    with connect() as conn:
        if duplicate := result.duplicate_of:
            conn.execute(
                """INSERT INTO complaint_links VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (complaint_id, duplicate_of) DO NOTHING""",
                (complaint_id, duplicate.id, duplicate.similarity, duplicate.distance_m,
                 duplicate.delta_h))
        audit.append(complaint_id, "enqueteur", "enquete", {
            "articles": [(a.article, round(a.score, 3)) for a in result.articles],
            "duplicate_of": duplicate.id if duplicate else None,
            "similar": [s.id for s in result.similar], "history_30d": result.history_30d,
            "signal": result.signal}, conn=conn)
    return {"investigation": result.model_dump(mode="json")}


def redacteur_node(state: ComplaintState) -> dict:
    complaint_id = state["complaint_id"]
    issues = state.get("quality_issues") or []
    draft = write_draft(
        complaint_id, state["text_masked"], Language(state["language"]),
        Labels(**state["triage"]["labels"]),
        InvestigationResult(**state["investigation"]),
        (state.get("location") or {}).get("commune"), issues)
    version = state.get("draft_version", 0) + 1
    with connect() as conn:
        conn.execute(
            """INSERT INTO drafts (complaint_id, version, language, body, citations, model)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (complaint_id, version) DO UPDATE
                 SET body = EXCLUDED.body, citations = EXCLUDED.citations""",
            (complaint_id, version, state["language"], draft.body,
             json.dumps(draft.citations), "redacteur"))
        audit.append(complaint_id, "redacteur", "brouillon", {
            "version": version, "citations": draft.citations, "words": len(draft.body.split()),
            "fixing": issues}, conn=conn)
    return {"draft": draft.model_dump(), "draft_version": version, "draft_checked": False,
            "revision_count": state.get("revision_count", 0) + bool(issues)}


def human_review(state: ComplaintState) -> dict:
    """Suspend le graphe jusqu'à la décision humaine. Aucun effet de bord ici."""
    decision = interrupt({"complaint_id": state["complaint_id"], "flags": state.get("flags", [])})
    return {"review": HumanDecision.model_validate(decision).model_dump()}


def finalize(state: ComplaintState) -> dict:
    """Enregistre la décision humaine en une seule transaction."""
    complaint_id = state["complaint_id"]
    review = HumanDecision.model_validate(state["review"])
    predicted = state["triage"]["labels"]
    final_labels = {**predicted, **review.corrections}
    body = review.final_body if review.action == "edit" else (state.get("draft") or {}).get("body")
    with connect() as conn:
        draft_row = conn.execute(
            "SELECT id FROM drafts WHERE complaint_id = %s ORDER BY version DESC LIMIT 1",
            (complaint_id,)).fetchone()
        conn.execute(
            """INSERT INTO reviews (complaint_id, draft_id, action, final_body, reason, duration_s)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (complaint_id, draft_row["id"] if draft_row else None, review.action,
             body if review.action != "reject" else None, review.reason, review.duration_s))
        changed = {f: v for f, v in review.corrections.items() if predicted[f] != v}
        conn.cursor().executemany(
            "INSERT INTO corrections (complaint_id, field, predicted, corrected) "
            "VALUES (%s, %s, %s, %s)",
            [(complaint_id, f, predicted[f], v) for f, v in changed.items()])
        # Classement validé par l'humain : il devient un exemple few-shot pour la suite.
        conn.execute(
            """INSERT INTO classifications (complaint_id, theme, urgency, service, sentiment,
                                            confidence, source, model)
               VALUES (%s, %s, %s, %s, %s, '{}', 'human', %s)""",
            (complaint_id, final_labels["theme"], final_labels["urgency"],
             final_labels["service"], final_labels["sentiment"], review.reviewer))
        status = "rejetee" if review.action == "reject" else "validee"
        conn.execute("UPDATE complaints SET status = %s WHERE id = %s", (status, complaint_id))
        audit.append(complaint_id, f"humain:{review.reviewer}", f"validation:{review.action}", {
            "corrections": changed, "duration_s": review.duration_s,
            "reason": review.reason, "body_edited": review.action == "edit"}, conn=conn)
    return {}
