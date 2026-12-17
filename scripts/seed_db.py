"""Charge le jeu synthétique en base, masqué et vectorisé.

Usage : uv run python scripts/seed_db.py
Remplace les réclamations synthétiques (statut « historique ») et les règlements ; les dossiers
soumis ensuite sont conservés. Recalcule enfin les signaux faibles.
"""

import json

from reclamations.config import DATA_DIR
from reclamations.db import connect
from reclamations.embeddings import embed_passages, embed_queries, to_pgvector
from reclamations.preprocessing.language import detect_language
from reclamations.preprocessing.pii import mask_pii
from reclamations.regulations import load_articles
from reclamations.schemas import SyntheticComplaint
from reclamations.signals.detector import recompute_all


def main() -> None:
    items = [
        SyntheticComplaint.model_validate_json(line)
        for split in ("train", "val", "test")
        for line in (DATA_DIR / "generated" / f"{split}.jsonl").read_text("utf-8").splitlines()
    ]
    languages = [detect_language(i.text) for i in items]
    texts = [mask_pii(i.text, lang).text for i, lang in zip(items, languages, strict=True)]
    # Contrôle bloquant : aucune valeur personnelle connue ne doit atteindre la base.
    leaks = [i.id for i, t in zip(items, texts, strict=True) if any(p.value in t for p in i.pii)]
    if leaks:
        raise SystemExit(f"Masquage incomplet, chargement annulé : {leaks}")

    vectors = embed_queries(texts)
    with connect() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM complaints WHERE split IS NOT NULL")
        cur.executemany(
            """INSERT INTO complaints (id, channel, language, text_masked, commune, quartier, geom,
                                       created_at, split, is_gold, embedding, status)
               VALUES (%s, %s, %s, %s, %s, %s, ST_MakePoint(%s, %s)::geography, %s, %s, %s, %s,
                       'historique')""",
            [(i.id, i.channel, lang.value, text, i.commune, i.quartier, i.lon, i.lat,
              i.created_at, i.split.value, i.is_gold, to_pgvector(vector))
             for i, lang, text, vector in zip(items, languages, texts, vectors, strict=True)],
        )
        cur.executemany(
            """INSERT INTO classifications
                   (complaint_id, theme, urgency, service, sentiment, confidence, source)
               VALUES (%s, %s, %s, %s, %s, %s, 'reference')""",
            [(i.id, i.labels.theme.value, i.labels.urgency.value, i.labels.service.value,
              i.labels.sentiment.value, json.dumps({})) for i in items],
        )
        articles = load_articles()
        vectors = embed_passages([f"{a.title}. {a.content}" for a in articles])
        cur.execute("DELETE FROM regulations")
        cur.executemany(
            "INSERT INTO regulations (article, doc, title, content, embedding) "
            "VALUES (%s, %s, %s, %s, %s)",
            [(a.article, a.doc, a.title, a.content, to_pgvector(v))
             for a, v in zip(articles, vectors, strict=True)])
    signals = recompute_all()
    print(f"{len(items)} réclamations masquées et {len(articles)} articles chargés, "
          f"{signals} signaux faibles.")


if __name__ == "__main__":
    main()
