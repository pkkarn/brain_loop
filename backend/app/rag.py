"""ChromaDB ingestion + retrieval. One collection per user (tenant).

Ingestion strategy: graphs are small, so after any mutation we do a full re-sync
of the user's collection (delete + re-add). Each node and edge becomes one document.
"""
import os

import chromadb

CHROMA_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "chroma_data")

_client = chromadb.PersistentClient(path=CHROMA_PATH)


def _collection(user_id: int):
    return _client.get_or_create_collection(name=f"user_{user_id}")


def sync_graph(user_id: int, graph: dict):
    """Full re-ingest of the user's graph into their chroma collection."""
    try:
        _client.delete_collection(name=f"user_{user_id}")
    except chromadb.errors.NotFoundError:
        pass
    col = _collection(user_id)

    labels = {n["id"]: n["label"] for n in graph["nodes"]}
    ids, docs, metas = [], [], []

    for n in graph["nodes"]:
        neighbors = [
            f"connects to '{labels.get(e['target'], e['target'])}'" +
            (f" ({e['label']})" if e["label"] else "")
            for e in graph["edges"] if e["source"] == n["id"]
        ] + [
            f"is connected from '{labels.get(e['source'], e['source'])}'" +
            (f" ({e['label']})" if e["label"] else "")
            for e in graph["edges"] if e["target"] == n["id"]
        ]
        text = f"Node '{n['label']}'."
        if n["description"]:
            text += f" Description: {n['description']}."
        if neighbors:
            text += " It " + "; ".join(neighbors) + "."
        ids.append(f"node:{n['id']}")
        docs.append(text)
        metas.append({"type": "node", "node_id": n["id"]})

    for e in graph["edges"]:
        rel = e["label"] or "is connected to"
        docs.append(f"Edge: '{labels.get(e['source'], e['source'])}' {rel} '{labels.get(e['target'], e['target'])}'.")
        ids.append(f"edge:{e['id']}")
        metas.append({"type": "edge", "edge_id": e["id"]})

    if ids:
        col.add(ids=ids, documents=docs, metadatas=metas)


def retrieve(user_id: int, query: str, k: int = 6) -> list[str]:
    col = _collection(user_id)
    if col.count() == 0:
        return []
    res = col.query(query_texts=[query], n_results=min(k, col.count()))
    return res["documents"][0]
