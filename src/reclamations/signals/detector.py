"""Signaux faibles : pic de réclamations d'un même thème dans une commune.

Pour chaque jour J, on compte les réclamations des jours J-1 et J (fenêtre de 2 jours), puis on
compare à la moyenne des fenêtres de 2 jours des 28 jours précédents. Un signal est levé si la
fenêtre compte au moins MIN_COUNT réclamations et dépasse nettement l'habitude (score de type
Poisson). Le thème retenu est la dernière décision connue : humaine, sinon automatique. Un brouillon
rejeté ne retire pas la réclamation : le problème signalé reste réel.
"""

import math
from collections import Counter, defaultdict
from datetime import date, timedelta

from reclamations.db import connect

MIN_COUNT = 4
MIN_SCORE = 3.0
HISTORY_DAYS = 28

LATEST_THEME = """
    SELECT c.id, c.commune, c.created_at::date AS day, k.theme
    FROM complaints c
    JOIN LATERAL (
        SELECT theme FROM classifications WHERE complaint_id = c.id
        ORDER BY (source = 'human') DESC, created_at DESC LIMIT 1
    ) k ON TRUE
    WHERE c.commune IS NOT NULL
"""


def detect(daily: Counter[date]) -> list[tuple[date, int, float, float]]:
    """(jour, nombre sur 2 jours, habitude, score) pour chaque jour en alerte."""
    if not daily:
        return []
    alerts = []
    first, last = min(daily), max(daily)
    day = first + timedelta(days=1)
    while day <= last + timedelta(days=1):
        count = daily[day] + daily[day - timedelta(days=1)]
        past = sum(daily[day - timedelta(days=k)] for k in range(2, HISTORY_DAYS + 2))
        baseline = 2 * past / HISTORY_DAYS
        score = (count - baseline) / math.sqrt(baseline + 0.5)
        if count >= MIN_COUNT and score >= MIN_SCORE:
            alerts.append((day, count, round(baseline, 3), round(score, 2)))
        day += timedelta(days=1)
    return alerts


def recompute(commune: str | None = None, theme: str | None = None) -> int:
    """Recalcule les signaux (tous, ou ceux d'une commune et d'un thème)."""
    with connect() as conn:
        rows = conn.execute(LATEST_THEME).fetchall()
        series: dict[tuple[str, str], Counter] = defaultdict(Counter)
        for row in rows:
            series[row["commune"], row["theme"]][row["day"]] += 1
        keys = [k for k in series if commune is None or k == (commune, theme)]
        if commune is None:
            conn.execute("DELETE FROM signals")
        else:
            conn.execute("DELETE FROM signals WHERE commune = %s AND theme = %s", (commune, theme))
        total = 0
        for key in keys:
            alerts = detect(series[key])
            conn.cursor().executemany(
                "INSERT INTO signals (commune, theme, day, count, baseline, score) "
                "VALUES (%s, %s, %s, %s, %s, %s)", [(*key, *alert) for alert in alerts])
            total += len(alerts)
    return total


def recompute_all() -> int:
    return recompute()


def active_signal(commune: str, theme: str, day: date) -> dict | None:
    """Signal en cours (jour même ou veille) pour cette commune et ce thème."""
    with connect() as conn:
        return conn.execute(
            """SELECT commune, theme, day, count, baseline, score FROM signals
               WHERE commune = %s AND theme = %s AND day BETWEEN %s AND %s
               ORDER BY day DESC LIMIT 1""",
            (commune, theme, day - timedelta(days=1), day + timedelta(days=1))).fetchone()
