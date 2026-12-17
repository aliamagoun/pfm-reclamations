"""Journal d'audit chaîné : chaque entrée contient le hash de la précédente.

Toute modification ou suppression d'une entrée casse la chaîne et est détectée par verify().
Limite : quelqu'un qui réécrit toute la chaîne n'est pas détecté. D'où verify(), qui renvoie
le dernier hash : il faut le conserver hors de la base (rapport, dépôt git) pour comparer.
"""

import hashlib
import json
from datetime import UTC, datetime

from reclamations.db import connect

GENESIS = "0" * 64
_LOCK_KEY = 90_08  # verrou consultatif : un seul écrivain à la fois (chaîne linéaire)


def _digest(entry: dict) -> str:
    canonical = json.dumps(
        {k: entry[k] for k in ("seq", "ts", "complaint_id", "actor", "action", "rule_codes",
                               "payload", "prev_hash")},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def append(complaint_id: str | None, actor: str, action: str,
           payload: dict | None = None, rule_codes: list[str] | None = None, conn=None) -> str:
    """Ajoute une entrée et renvoie son hash. Ne jamais y mettre de texte non masqué."""
    if conn is None:
        with connect() as own:
            return append(complaint_id, actor, action, payload, rule_codes, own)
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_KEY,))
    last = conn.execute("SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
    entry = {
        "seq": (last["seq"] + 1) if last else 1,
        "ts": datetime.now(UTC).isoformat(timespec="microseconds"),
        "complaint_id": complaint_id, "actor": actor, "action": action,
        "rule_codes": rule_codes or [],
        # Aller-retour JSON : le hash porte exactement ce que la base restituera.
        "payload": json.loads(json.dumps(payload or {}, default=str)),
        "prev_hash": last["hash"] if last else GENESIS,
    }
    entry["hash"] = _digest(entry)
    conn.execute(
        """INSERT INTO audit_log (seq, ts, complaint_id, actor, action, rule_codes, payload,
                                  prev_hash, hash)
           VALUES (%(seq)s, %(ts)s, %(complaint_id)s, %(actor)s, %(action)s, %(rules)s,
                   %(payload_json)s, %(prev_hash)s, %(hash)s)""",
        {**entry, "rules": json.dumps(entry["rule_codes"]),
         "payload_json": json.dumps(entry["payload"], ensure_ascii=False)})
    return entry["hash"]


def verify(conn=None) -> tuple[bool, int, str, list[str]]:
    """(chaîne intacte, nombre d'entrées, dernier hash, problèmes trouvés)."""
    if conn is None:
        with connect() as own:
            return verify(own)
    problems = []
    previous = GENESIS
    rows = conn.execute("SELECT * FROM audit_log ORDER BY seq").fetchall()
    for expected_seq, row in enumerate(rows, start=1):
        entry = {**row, "ts": row["ts"].astimezone(UTC).isoformat(timespec="microseconds")}
        if row["seq"] != expected_seq:
            problems.append(f"seq {row['seq']} : entrée manquante avant celle-ci")
        if row["prev_hash"] != previous:
            problems.append(f"seq {row['seq']} : chaînage rompu")
        if _digest(entry) != row["hash"]:
            problems.append(f"seq {row['seq']} : contenu modifié")
        previous = row["hash"]
    return not problems, len(rows), previous, problems
