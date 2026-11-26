import os
import json
import requests
import numpy as np

from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)

VECTOR_FOLDER = BASE_DIR / "vectorstore"
VECTOR_FOLDER.mkdir(exist_ok=True)

EMBEDDINGS_PATH = VECTOR_FOLDER / "embeddings.npy"
CHUNKS_PATH = VECTOR_FOLDER / "chunks.json"

MODEL = "gemini-embedding-001"


def create_embedding(text, task_type):

    key = os.getenv("GEMINI_API_KEY", "").strip()

    if not key:
        raise ValueError("GEMINI_API_KEY is missing from .env")

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/"
        f"models/{MODEL}:embedContent"
    )

    payload = {
        "model": f"models/{MODEL}",
        "content": {
            "parts": [{"text": text}]
        },
        "taskType": task_type,
        "outputDimensionality": 768
    }

    response = requests.post(
        url,
        params={"key": key},
        json=payload,
        timeout=60
    )

    response.raise_for_status()

    data = response.json()

    return data["embedding"]["values"]


def create_chunks(text, chunk_size=1000, overlap=200):

    out = []
    start = 0

    while start < len(text):

        chunk = text[start:start + chunk_size]

        if chunk.strip():
            out.append(chunk.strip())

        start += chunk_size - overlap

    return out


def build_vector_store(text, filename):

    chunks = create_chunks(text)

    if not chunks:
        return 0

    new_vectors = np.asarray(
        [
            create_embedding(c, "RETRIEVAL_DOCUMENT")
            for c in chunks
        ],
        dtype="float32"
    )

    new_chunks = [
        {"text": c, "source": filename}
        for c in chunks
    ]

    if EMBEDDINGS_PATH.exists() and CHUNKS_PATH.exists():

        old_vectors = np.load(EMBEDDINGS_PATH)

        old_chunks = json.loads(
            CHUNKS_PATH.read_text(encoding="utf-8")
        )

        keep = [
            i for i, item in enumerate(old_chunks)
            if item.get("source") != filename
        ]

        if keep:
            old_vectors = old_vectors[keep]
            old_chunks = [old_chunks[i] for i in keep]
        else:
            old_vectors = np.empty(
                (0, new_vectors.shape[1]),
                dtype="float32"
            )

        if old_vectors.size and old_vectors.shape[1] != new_vectors.shape[1]:
            raise ValueError(
                "Vector dimensions do not match. "
                "Clear vectorstore and upload PDFs again."
            )

        all_vectors = np.vstack([old_vectors, new_vectors])
        all_chunks = old_chunks + new_chunks

    else:
        all_vectors = new_vectors
        all_chunks = new_chunks

    np.save(EMBEDDINGS_PATH, all_vectors)

    with open(CHUNKS_PATH, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)

    return len(chunks)


def search_context(question, top_k=5):

    if not EMBEDDINGS_PATH.exists() or not CHUNKS_PATH.exists():
        return []

    vectors = np.load(EMBEDDINGS_PATH)

    chunks = json.loads(
        CHUNKS_PATH.read_text(encoding="utf-8")
    )

    if not len(chunks):
        return []

    q = np.asarray(
        create_embedding(question, "RETRIEVAL_QUERY"),
        dtype="float32"
    )

    norms = np.linalg.norm(vectors, axis=1) * np.linalg.norm(q)

    similarities = np.dot(vectors, q) / (norms + 1e-10)

    indices = np.argsort(similarities)[::-1][:min(top_k, len(chunks))]

    return [
        chunks[int(i)]
        for i in indices
    ]