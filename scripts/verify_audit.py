"""Vérifie la chaîne d'audit et ses ancres.

    uv run python scripts/verify_audit.py           # vérifie (code de sortie 1 si altérée)
    uv run python scripts/verify_audit.py --anchor  # vérifie puis enregistre une ancre

Une ancre (numéro et hash de la dernière entrée) est enregistrée HORS de la base, dans
data/audit_anchors.jsonl, à commiter ou à copier ailleurs. Elle permet de détecter ce que la
chaîne seule ne voit pas : une troncature, ou une réécriture complète du journal.
"""

import argparse
import json
import sys
from datetime import UTC, datetime

from reclamations import audit
from reclamations.config import DATA_DIR
from reclamations.db import connect

ANCHORS = DATA_DIR / "audit_anchors.jsonl"


def check_anchors(conn) -> list[str]:
    if not ANCHORS.exists():
        return []
    problems = []
    for line in ANCHORS.read_text("utf-8").splitlines():
        anchor = json.loads(line)
        row = conn.execute("SELECT hash FROM audit_log WHERE seq = %s",
                           (anchor["seq"],)).fetchone()
        if row is None:
            problems.append(f"ancre seq {anchor['seq']} : entrée absente (journal tronqué ?)")
        elif row["hash"] != anchor["hash"]:
            problems.append(f"ancre seq {anchor['seq']} : hash différent (journal réécrit ?)")
    return problems


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--anchor", action="store_true", help="enregistrer une ancre")
    args = parser.parse_args()
    with connect() as conn:
        ok, count, last_hash, problems = audit.verify(conn)
        problems += check_anchors(conn)
    print(f"{count} entrées, dernier hash {last_hash}")
    if problems:
        print("JOURNAL ALTÉRÉ :")
        for problem in problems:
            print("  - " + problem)
        return 1
    print("Chaîne et ancres intactes.")
    if args.anchor and count:
        with ANCHORS.open("a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps({"seq": count, "hash": last_hash,
                                   "at": datetime.now(UTC).isoformat()}) + "\n")
        print(f"Ancre enregistrée dans {ANCHORS.name} (seq {count}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
