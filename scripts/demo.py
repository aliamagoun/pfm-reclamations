"""Démo en ligne de commande du traitement complet.

Chaque commande est un processus distinct : la reprise après validation montre que l'état du
graphe survit à l'arrêt du programme (checkpointer PostgreSQL).

    uv run python scripts/demo.py submit "texte" [--lat 32.33 --lon -6.35] [--date 2026-10-13T10:00]
    uv run python scripts/demo.py queue
    uv run python scripts/demo.py show C-...
    uv run python scripts/demo.py review C-... accept|edit|reject [--body "..."]
                                         [--fix urgency=haute]
    uv run python scripts/demo.py audit [C-...]
"""

import argparse
import sys
import warnings
from datetime import UTC, datetime

from reclamations import audit
from reclamations.agents.superviseur import RULES
from reclamations.db import connect
from reclamations.graph import service
from reclamations.graph.state import HumanDecision


def show(complaint_id: str) -> None:
    state = service.case_state(complaint_id)
    triage, investigation = state.get("triage"), state.get("investigation")
    print(f"\n=== Dossier {complaint_id} | en attente de : {state['waiting_for'] or 'rien'}")
    print(f"Texte masqué : {state['text_masked']}")
    print(f"Langue : {state['language']} | lieu : {state.get('location')}")
    if state["injection"]["suspected"]:
        print(f"!! Injection suspectée : {state['injection']['rules']}")
    if triage:
        print("Classement : " + ", ".join(
            f"{f}=À DÉTERMINER (suggestion {v})" if f in triage.get("to_confirm", [])
            else f"{f}={v} ({triage['confidence'][f]:.2f})"
            for f, v in triage["labels"].items()))
        if triage["disagreements"]:
            print(f"  désaccord LLM / classifieur sur : {', '.join(triage['disagreements'])}")
    if investigation:
        print("Articles : " + ", ".join(
            f"{a['article']} ({a['score']:.2f})" for a in investigation["articles"]))
        if dup := investigation["duplicate_of"]:
            print(f"Doublon probable de {dup['id']} (similarité {dup['similarity']:.2f}, "
                  f"{dup['distance_m']:.0f} m, {dup['delta_h']:.0f} h)")
        if sig := investigation["signal"]:
            print(f"Signal faible : {sig['count']} plaintes {sig['theme']} à {sig['commune']} "
                  f"en 2 jours (habituellement {sig['baseline']:.1f})")
        print(f"Historique 30 jours (même thème, même commune) : {investigation['history_30d']}")
    print("Points d'attention : " + (", ".join(
        f"{f} ({RULES[f]})" for f in state.get("flags", [])) or "aucun"))
    print("Parcours du Superviseur : " + " > ".join(state.get("route_reasons", [])))
    if draft := state.get("draft"):
        if state.get("quality_issues"):
            print(f"Défauts restants : {state['quality_issues']}")
        print(f"\n--- Brouillon v{state['draft_version']} (citations : {draft['citations']})\n"
              f"{draft['body']}\n---")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    warnings.filterwarnings("ignore")
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    submit = commands.add_parser("submit")
    submit.add_argument("text")
    submit.add_argument("--channel", default="formulaire")
    submit.add_argument("--lat", type=float)
    submit.add_argument("--lon", type=float)
    submit.add_argument("--date", type=datetime.fromisoformat, help="date simulée")
    commands.add_parser("queue")
    commands.add_parser("show").add_argument("id")
    review = commands.add_parser("review")
    review.add_argument("id")
    review.add_argument("action", choices=["accept", "edit", "reject"])
    review.add_argument("--body")
    review.add_argument("--reason")
    review.add_argument("--fix", action="append", default=[], help="champ=valeur")
    review.add_argument("--seconds", type=float)
    commands.add_parser("audit").add_argument("id", nargs="?")
    args = parser.parse_args()

    if args.command == "submit":
        date = args.date.replace(tzinfo=args.date.tzinfo or UTC) if args.date else None
        complaint_id = service.submit(args.text, args.channel, args.lat, args.lon, date)
        show(complaint_id)
    elif args.command == "queue":
        for row in service.pending():
            print(f"{row['id']}  {row['urgency'] or '?':8} {row['theme'] or '?':20} "
                  f"{row['commune'] or '?':16} {row['created_at']:%Y-%m-%d %H:%M}")
    elif args.command == "show":
        show(args.id)
    elif args.command == "review":
        decision = HumanDecision(
            action=args.action, final_body=args.body, reason=args.reason,
            corrections=dict(fix.split("=", 1) for fix in args.fix), duration_s=args.seconds)
        service.resume(args.id, decision)
        with connect() as conn:
            status = conn.execute("SELECT status FROM complaints WHERE id = %s",
                                  (args.id,)).fetchone()["status"]
        print(f"{args.id} : décision « {args.action} » enregistrée, statut {status}.")
    elif args.command == "audit":
        if args.id:
            with connect() as conn:
                for row in conn.execute(
                        "SELECT seq, ts, actor, action, rule_codes FROM audit_log "
                        "WHERE complaint_id = %s ORDER BY seq", (args.id,)):
                    print(f"#{row['seq']:<4} {row['ts']:%H:%M:%S} {row['actor']:18} "
                          f"{row['action']:24} {' '.join(row['rule_codes'])}")
        ok, count, last_hash, problems = audit.verify()
        print(f"Chaîne d'audit {'intacte' if ok else 'ALTÉRÉE'} : {count} entrées, "
              f"dernier hash {last_hash[:16]}…")
        for problem in problems:
            print("  " + problem)


if __name__ == "__main__":
    main()
