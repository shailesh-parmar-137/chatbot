import json
import math
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import chromadb
from chromadb.config import Settings

PROJECT = "winkies"


def root():
    return (
        Path(
            os.environ.get(
                "RAG_STORAGE", Path(__file__).resolve().parents[1] / "storage"
            )
        )
        / PROJECT
    )


def document(product):
    return " ".join(product[key] for key in ("name", "pack", "description")).strip()


def validate(snapshot, identity):
    docs, vecs = snapshot["products"], snapshot["vectors"]
    if (
        snapshot["project"] != PROJECT
        or snapshot["embedding"] != identity
        or not docs
        or len(docs) != len(vecs)
        or len({p["slug"] for p in docs}) != len(docs)
    ):
        raise ValueError("Missing or incompatible snapshot")
    for v in vecs:
        if len(v) != len(vecs[0]) or not 0 < math.hypot(*v) < math.inf:
            raise ValueError("Invalid vectors")


def publish(products, vectors, identity, directory=None):
    directory = directory or root()
    data = {
        "project": PROJECT,
        "embedding": identity,
        "synced_at": datetime.now(UTC).isoformat(),
        "products": products,
        "vectors": vectors,
    }
    validate(data, identity)
    index = Index(data)
    try:
        if index.collection.count() != len(products):
            raise ValueError("Index incomplete")
    finally:
        index.close()
    version = uuid4().hex
    folder = directory / version
    folder.mkdir(parents=True)
    (folder / "snapshot.json").write_text(
        json.dumps(data, allow_nan=False), encoding="utf-8"
    )
    pointer = folder / "pointer"
    pointer.write_text(version)
    pointer.replace(directory / "current")


def load(identity, directory=None):
    directory = directory or root()
    version = (directory / "current").read_text()
    if len(version) != 32 or not version.isalnum():
        raise ValueError("Invalid version")
    data = json.loads(
        (directory / version / "snapshot.json").read_text(encoding="utf-8")
    )
    validate(data, identity)
    return data


class Index:
    """Materialize the small immutable snapshot in RAM. No writes in chat."""

    def __init__(self, data):
        self.synced_at = data["synced_at"]
        self.products = {p["slug"]: p for p in data["products"]}
        self.client = chromadb.EphemeralClient(
            settings=Settings(anonymized_telemetry=False)
        )
        self.collection = self.client.create_collection(
            "catalog-" + uuid4().hex,
            embedding_function=None,
            metadata={"hnsw:space": "cosine"},
        )
        self.collection.add(ids=list(self.products), embeddings=data["vectors"])

    def rank(self, vector):
        matches = self.collection.query(
            query_embeddings=[vector],
            n_results=len(self.products),
            include=["distances"],
        )
        return [
            (self.products[key], 1 - distance)
            for key, distance in zip(matches["ids"][0], matches["distances"][0])
        ]

    def close(self):
        self.client.delete_collection(self.collection.name)
