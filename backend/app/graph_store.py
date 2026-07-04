"""Per-user (tenant) graph CRUD on SQLite. The LLM operation node applies ops through here."""
import re
import uuid

from .db import get_conn


def _slug(label: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
    return s or uuid.uuid4().hex[:8]


def get_graph(user_id: int) -> dict:
    with get_conn() as conn:
        nodes = [dict(r) for r in conn.execute(
            "SELECT id, label, description FROM nodes WHERE user_id = ?", (user_id,)
        )]
        edges = [dict(r) for r in conn.execute(
            "SELECT id, source, target, label FROM edges WHERE user_id = ?", (user_id,)
        )]
    return {"nodes": nodes, "edges": edges}


def add_node(user_id: int, label: str, description: str = "") -> str:
    node_id = _slug(label)
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO nodes (id, user_id, label, description) VALUES (?, ?, ?, ?)",
            (node_id, user_id, label, description),
        )
    return node_id


def update_node(user_id: int, node_id: str, label: str | None, description: str | None):
    with get_conn() as conn:
        if label is not None:
            conn.execute("UPDATE nodes SET label = ? WHERE id = ? AND user_id = ?", (label, node_id, user_id))
        if description is not None:
            conn.execute("UPDATE nodes SET description = ? WHERE id = ? AND user_id = ?", (description, node_id, user_id))


def delete_node(user_id: int, node_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM nodes WHERE id = ? AND user_id = ?", (node_id, user_id))
        conn.execute("DELETE FROM edges WHERE user_id = ? AND (source = ? OR target = ?)", (user_id, node_id, node_id))


def add_edge(user_id: int, source: str, target: str, label: str = "") -> str:
    edge_id = f"{source}--{target}"
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO edges (id, user_id, source, target, label) VALUES (?, ?, ?, ?, ?)",
            (edge_id, user_id, source, target, label),
        )
    return edge_id


def delete_edge(user_id: int, edge_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM edges WHERE id = ? AND user_id = ?", (edge_id, user_id))


def graph_as_text(graph: dict) -> str:
    """Human/LLM-readable snapshot of the graph."""
    if not graph["nodes"]:
        return "(the graph is empty)"
    lines = ["Nodes:"]
    for n in graph["nodes"]:
        desc = f" — {n['description']}" if n["description"] else ""
        lines.append(f"  - id={n['id']} label=\"{n['label']}\"{desc}")
    lines.append("Edges:")
    if not graph["edges"]:
        lines.append("  (none)")
    for e in graph["edges"]:
        lbl = f" [{e['label']}]" if e["label"] else ""
        lines.append(f"  - id={e['id']}: {e['source']} -> {e['target']}{lbl}")
    return "\n".join(lines)
