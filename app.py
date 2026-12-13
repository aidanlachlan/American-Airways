"""American Airways RAG demo: one server, two front ends.

  /         the custom airline website (web/), which talks to /api/*
  /gradio   the Gradio version of the demo (gradio_app.py)

Run locally with `python app.py`. This is also the Hugging Face Space entrypoint.
"""

import logging
import os
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import gradio as gr
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import rag
from faq import FAQ_ENTRIES
from gradio_app import CSS, THEME, demo

log = logging.getLogger("american-airways")
WEB_DIR = Path(__file__).parent / "web"

MAX_QUESTION_CHARS = 300
MAX_HISTORY_MESSAGES = 20
RATE_LIMIT = 15  # model-backed requests per visitor...
RATE_WINDOW = 60  # ...per this many seconds


# ---------- request models (these double as input validation) ----------

class Turn(BaseModel):
    role: Literal["user", "assistant"]  # never "system": history is untrusted input
    content: str = Field(max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    history: list[Turn] = Field(default_factory=list, max_length=MAX_HISTORY_MESSAGES)
    top_k: int = Field(default=3, ge=1, le=6)


class BaselineRequest(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    history: list[Turn] = Field(default_factory=list, max_length=MAX_HISTORY_MESSAGES)


# ---------- a small in-memory rate limiter ----------

_hits = defaultdict(deque)
_hits_lock = threading.Lock()


def check_rate_limit(request: Request):
    """Cap model-backed calls per visitor so a public demo can't be drained."""
    # Behind Hugging Face's proxy the real client is the first X-Forwarded-For entry.
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = forwarded.split(",")[0].strip() or (request.client.host if request.client else "?")
    now = time.monotonic()
    with _hits_lock:
        window = _hits[ip]
        while window and now - window[0] > RATE_WINDOW:
            window.popleft()
        if len(window) >= RATE_LIMIT:
            raise HTTPException(429, "You're asking a little fast. Please wait a moment.")
        window.append(now)
        if len(_hits) > 5000:  # drop idle visitors so the table can't grow forever
            for k in [k for k, v in _hits.items() if not v]:
                del _hits[k]


def call_model(fn, *args):
    """Run a pipeline call, turning failures into clean HTTP errors."""
    if not os.environ.get("OPENAI_API_KEY"):
        raise HTTPException(503, "The assistant isn't configured yet (missing API key).")
    try:
        return fn(*args)
    except Exception:
        log.exception("model call failed")
        raise HTTPException(502, "Sorry, the assistant hit a problem. Please try again.")


def card(entry_text, similarity):
    question, answer = rag.split_entry(entry_text)
    return {"question": question, "answer": answer, "similarity": similarity}


# ---------- app ----------

@asynccontextmanager
async def lifespan(_app):
    try:
        rag.warm_up()  # build the index now so the first visitor doesn't wait
    except Exception as e:  # e.g. no key yet: stay up, fail per-request with a clear message
        log.warning("Index warm-up skipped: %s", e)
    yield


api = FastAPI(title="American Airways RAG demo", docs_url=None, redoc_url=None, lifespan=lifespan)


@api.get("/api/health")
def health():
    return {"ok": True, "entries": len(FAQ_ENTRIES)}


@api.get("/api/faq")
def faq():
    """The whole knowledge base, for the 'How it works' page."""
    return [card(e, None) for e in FAQ_ENTRIES]


@api.post("/api/chat")
def chat(body: ChatRequest, request: Request):
    check_rate_limit(request)
    history = [t.model_dump() for t in body.history]
    result = call_model(rag.answer, body.message, body.top_k, history)
    return {
        "answer": result["answer"],
        "instructions": result["instructions"],
        "retrieved": [card(r["text"], r["similarity"]) for r in result["retrieved"]],
    }


@api.post("/api/baseline")
def baseline(body: BaselineRequest, request: Request):
    """The same model with no retrieval, fetched on demand for the comparison view."""
    check_rate_limit(request)
    history = [t.model_dump() for t in body.history]
    return {"answer": call_model(rag.answer_without_retrieval, body.message, history)}


@api.get("/")
def index():
    return FileResponse(WEB_DIR / "index.html")


api.mount("/static", StaticFiles(directory=WEB_DIR), name="web")

# Gradio lives under /gradio. Mounting returns the app to serve.
app = gr.mount_gradio_app(api, demo, path="/gradio", css=CSS, theme=THEME)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 7860)))
