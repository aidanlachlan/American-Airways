"""The RAG pipeline for the American Airways FAQ bot: retrieve -> augment -> generate.

Kept free of side effects at import time so both the CLI (bot.py) and the
Gradio demo (app.py) can use it.
"""

import os
import threading
from functools import lru_cache

# Chroma's usage telemetry is noise in a demo's logs; turn it off before import.
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

import chromadb
from openai import OpenAI

from faq import FAQ_ENTRIES

EMBED_MODEL = "text-embedding-3-small"
CHAT_MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = (
    "You are a customer support assistant for American Airways. "
    "Answer the customer's question using ONLY the FAQ entries below. "
    "If the entries do not contain the answer, say you don't have that "
    "information and suggest contacting the support team. "
    "If the question is vague or could mean more than one thing, either answer "
    "the most likely meaning and say what you assumed, or ask one short "
    "clarifying question. Be concise."
)

# Used for the "no retrieval" comparison: same persona, but no FAQ context.
BASELINE_PROMPT = "You are a customer support assistant for American Airways. Be concise."


@lru_cache(maxsize=1)
def _client():
    return OpenAI()


def embed(texts):
    """Embed a list of strings in one API call."""
    response = _client().embeddings.create(input=texts, model=EMBED_MODEL)
    return [item.embedding for item in response.data]


_collection_lock = threading.Lock()
_collection_cache = None


def _collection():
    """Build the vector index from FAQ_ENTRIES (once, thread-safe).

    The index lives in memory and is rebuilt on every start. With a handful of
    entries that costs one embeddings call, and it means the index can never go
    stale relative to faq.py. The lock matters under a web server: two
    simultaneous first requests must not both try to create the collection.
    """
    global _collection_cache
    with _collection_lock:
        if _collection_cache is None:
            chroma = chromadb.EphemeralClient()
            collection = chroma.create_collection(
                "american_airways_faq",
                metadata={"hnsw:space": "cosine"},  # distance = 1 - cosine similarity
            )
            collection.add(
                ids=[str(i) for i in range(len(FAQ_ENTRIES))],
                embeddings=embed(FAQ_ENTRIES),
                documents=FAQ_ENTRIES,
            )
            _collection_cache = collection
        return _collection_cache


def warm_up():
    """Build the index now so the first visitor doesn't pay for it."""
    _collection()


def split_entry(entry):
    """Split an FAQ entry into (question, answer), un-wrapping the file's hard line breaks."""
    first, *rest = entry.strip().splitlines()
    question = first.removeprefix("Q: ").strip()
    answer = " ".join(line.strip() for line in rest).removeprefix("A: ").strip()
    return question, answer


def search(question, top_k=3):
    """RETRIEVE: return the top_k most similar FAQ entries with their scores."""
    results = _collection().query(
        query_embeddings=embed([question]),
        n_results=top_k,
    )
    return [
        {"text": doc, "similarity": 1 - dist}
        for doc, dist in zip(results["documents"][0], results["distances"][0])
    ]


def build_instructions(retrieved):
    """AUGMENT: put the retrieved entries into the system prompt."""
    context = "\n\n-----\n\n".join(r["text"] for r in retrieved)
    return f"{SYSTEM_PROMPT}\n\nFAQ entries:\n{context}"


def generate(question, instructions, history=None):
    """GENERATE: ask the model, grounded by `instructions`.

    `history` is an optional list of {"role", "content"} messages (plain text)
    from earlier in the conversation.
    """
    response = _client().responses.create(
        model=CHAT_MODEL,
        instructions=instructions,
        input=[*(history or []), {"role": "user", "content": question}],
        max_output_tokens=400,
    )
    return response.output_text


def answer(question, top_k=3, history=None):
    """Full pipeline. Returns the answer plus everything that went into it."""
    retrieved = search(question, top_k)
    instructions = build_instructions(retrieved)
    return {
        "answer": generate(question, instructions, history),
        "retrieved": retrieved,
        "instructions": instructions,
    }


def answer_without_retrieval(question, history=None):
    """The same model with no FAQ context, to show what RAG adds."""
    return generate(question, BASELINE_PROMPT, history)
