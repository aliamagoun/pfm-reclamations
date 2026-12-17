"""Graphe complet avec la vraie base, agents LLM remplacés par des doublures.

Vérifie l'interruption, la reprise après « redémarrage » et l'enregistrement de la décision.
"""

import pytest

from reclamations import audit
from reclamations.db import connect
from reclamations.graph import build, service
from reclamations.graph.state import HumanDecision
from reclamations.schemas import Labels

pytestmark = pytest.mark.db

LABELS = Labels(theme="voirie", urgency="haute", service="travaux_voirie", sentiment="neutre")
BODY = ("Madame, Monsieur, nous accusons réception de votre réclamation relative à un trou sur "
        "la chaussée. Conformément au règlement (art. VOI-2), un danger immédiat est balisé "
        "sous 24 heures et la réparation intervient sous 15 jours. Nos équipes interviendront "
        "dans ces délais. Service des travaux de voirie, Commune de Azilal.")


def test_submit_interrupt_restart_resume(fake_agents):
    raw = "Trou à Azilal, Hay Atlas. Je m'appelle Rachid Alaoui, tél 0612345678."
    complaint_id = service.submit(raw)
    try:
        # Le LLM n'a reçu que du texte masqué.
        assert "0612345678" not in fake_agents[0][1] and "Rachid" not in fake_agents[0][1]
        state = service.case_state(complaint_id)
        assert state["waiting_for"] == ["human_review"]
        assert state["location"]["quartier"] == "Hay Atlas"
        assert "0612345678" not in str(state)

        # « Redémarrage » : nouveau graphe, nouvelle connexion, même état en base.
        build.get_graph.cache_clear()
        decision = HumanDecision(action="edit", final_body=BODY + " Merci.",
                                 corrections={"urgency": "moyenne"}, duration_s=42)
        service.resume(complaint_id, decision)
        with pytest.raises(service.ReviewError):
            service.resume(complaint_id, decision)  # déjà validé

        with connect() as conn:
            status = conn.execute("SELECT status FROM complaints WHERE id = %s",
                                  (complaint_id,)).fetchone()["status"]
            review = conn.execute("SELECT * FROM reviews WHERE complaint_id = %s",
                                  (complaint_id,)).fetchone()
            corrections = conn.execute(
                "SELECT field, predicted, corrected FROM corrections WHERE complaint_id = %s",
                (complaint_id,)).fetchall()
            human = conn.execute(
                "SELECT urgency FROM classifications WHERE complaint_id = %s "
                "AND source = 'human'", (complaint_id,)).fetchone()
            actions = [r["action"] for r in conn.execute(
                "SELECT action FROM audit_log WHERE complaint_id = %s ORDER BY seq",
                (complaint_id,))]
        assert status == "validee"
        assert review["action"] == "edit" and review["final_body"].endswith("Merci.")
        assert corrections == [{"field": "urgency", "predicted": "haute", "corrected": "moyenne"}]
        assert human["urgency"] == "moyenne"  # réutilisable en few-shot
        assert actions[0] == "soumission" and actions[-1] == "validation:edit"
        assert "classement" in actions and "brouillon" in actions
        assert audit.verify()[0]
    finally:
        with connect() as conn:  # l'audit est conservé, le dossier de test est retiré
            conn.execute("DELETE FROM complaints WHERE id = %s", (complaint_id,))


def test_invalid_decision_is_refused():
    with pytest.raises(ValueError):
        HumanDecision(action="edit")
    with pytest.raises(ValueError):
        HumanDecision(action="accept", corrections={"urgency": "extreme"})


def test_tampering_is_detected():
    audit.append(None, "test", "controle")
    with connect() as conn:  # modification annulée en fin de bloc
        conn.execute("UPDATE audit_log SET payload = '{\"x\": 1}' "
                     "WHERE seq = (SELECT max(seq) FROM audit_log)")
        ok, _, _, problems = audit.verify(conn)
        conn.rollback()
    assert not ok and "contenu modifié" in problems[0]
    assert audit.verify()[0]


def test_anchor_detects_rewrite(tmp_path, monkeypatch):
    import json

    import scripts.verify_audit as verify_audit

    with connect() as conn:
        last = conn.execute("SELECT seq FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
    if last is None:
        pytest.skip("journal vide")
    anchors = tmp_path / "anchors.jsonl"
    anchors.write_text(json.dumps({"seq": last["seq"], "hash": "f" * 64}) + "\n", "utf-8")
    monkeypatch.setattr(verify_audit, "ANCHORS", anchors)
    with connect() as conn:
        assert "réécrit" in verify_audit.check_anchors(conn)[0]


def test_queue_does_not_prioritise_urgency_from_injection():
    from reclamations.graph import service

    ids = {"C-TEST-INJ": 1.0, "C-TEST-OK": 0.0}
    with connect() as conn:
        for complaint_id, score in ids.items():
            conn.execute(
                """INSERT INTO complaints (id, channel, text_masked, created_at, status,
                                           injection_score)
                   VALUES (%s, 'formulaire', 'texte', '2020-01-01', 'a_valider', %s)""",
                (complaint_id, score))
            conn.execute(
                """INSERT INTO classifications (complaint_id, theme, urgency, service, sentiment,
                                                confidence, source, model)
                   VALUES (%s, 'voirie', 'haute', 'travaux_voirie', 'neutre', '{}', 'hybrid',
                           'test')""", (complaint_id,))
    try:
        order = [row["id"] for row in service.pending() if row["id"] in ids]
        assert order == ["C-TEST-OK", "C-TEST-INJ"]
    finally:
        with connect() as conn:
            conn.execute("DELETE FROM complaints WHERE id = ANY(%s)", (list(ids),))
