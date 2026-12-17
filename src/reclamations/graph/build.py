"""Construction du graphe LangGraph avec checkpointer PostgreSQL."""

from functools import lru_cache

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from reclamations.config import get_settings
from reclamations.graph import nodes
from reclamations.graph.state import ComplaintState


def build_graph(checkpointer):
    graph = StateGraph(ComplaintState)
    graph.add_node("preprocess", nodes.preprocess)
    graph.add_node("superviseur", nodes.superviseur_node)
    graph.add_node("trieur", nodes.trieur_node)
    graph.add_node("enqueteur", nodes.enqueteur_node)
    graph.add_node("redacteur", nodes.redacteur_node)
    graph.add_node("human_review", nodes.human_review)
    graph.add_node("finalize", nodes.finalize)
    graph.add_edge(START, "preprocess")
    graph.add_edge("preprocess", "superviseur")
    graph.add_conditional_edges(
        "superviseur", lambda state: state["next"],
        ["trieur", "enqueteur", "redacteur", "human_review"])
    for agent in ("trieur", "enqueteur", "redacteur"):
        graph.add_edge(agent, "superviseur")
    graph.add_edge("human_review", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=checkpointer)


@lru_cache
def get_graph():
    """Graphe partagé par le processus ; l'état survit aux redémarrages (PostgreSQL)."""
    pool = ConnectionPool(
        get_settings().database_dsn, max_size=4, open=True,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row})
    checkpointer = PostgresSaver(pool)
    checkpointer.setup()
    return build_graph(checkpointer)
