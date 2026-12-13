# American Airways FAQ: a RAG demo

A customer-support bot that answers from a private FAQ instead of from what the model happens to remember. Built with [Gradio](https://www.gradio.app/), OpenAI embeddings, [Chroma](https://www.trychroma.com/) and `gpt-4o-mini`.

One server, two front ends over the same pipeline:

- **`/` is a custom airline website** (plain HTML, CSS and JS, no build step). Its hero pairs a drawn jet in the airline's own livery with a departure board of popular questions that opens the chat, with a boarding-pass booking form, a Fares comparison table, a Help directory and a floating **Ask Amelia** chat widget. Retrieved sources appear as baggage tags. Under every answer, **How I answered** expands to show the retrieved FAQ entries with similarity scores, the exact prompt, and an on-demand **Compare without retrieval** that shows the same model guessing.
- **`/gradio` is the Gradio version**, with Help center, Home and How it works tabs and an "Under the hood" panel.

## Screenshots

![The home page: a hero with a jet in the airline's livery and a departure board of popular questions](docs/home.png)

| Help center | Chat with Amelia |
| --- | --- |
| <img src="docs/help-center.png" alt="The help center, with a search box and questions grouped by topic" width="620"> | <img src="docs/chat.png" alt="The Amelia chat panel with suggested questions" width="300"> |

![How answers work: retrieve, augment, generate](docs/how-it-works.png)

## How it works

The pipeline is in [`rag.py`](rag.py) and has three steps:

```
question ─► embed ─► Chroma top-k search ─► FAQ entries   (RETRIEVE)
                                                │
              system prompt + entries ◄─────────┘          (AUGMENT)
                        │
                        ▼
                   gpt-4o-mini ─► answer grounded in the entries   (GENERATE)
```

- The FAQ lives in [`faq.py`](faq.py), one entry per topic so each entry is a self-contained chunk.
- At startup the entries are embedded and loaded into an in-memory Chroma collection using cosine distance. With 16 entries this is one API call, and it means the index can never drift out of sync with `faq.py`.
- Retrieval searches with the message exactly as the user wrote it. If a question is vague (*"what about Flex?"*), the system prompt tells the model to either state its best guess or ask one short clarifying question.
- The system prompt tells the model to answer **only** from the retrieved entries and to say so when the answer isn't there. Try *"Do you have a frequent flyer program?"* to see that behaviour.

## Project structure

| File | Purpose |
| --- | --- |
| `app.py` | FastAPI server and Space entrypoint: JSON API, rate limiting, serves the website at `/` and mounts Gradio at `/gradio` |
| `web/` | The custom airline website (`index.html`, `styles.css`, `app.js`) and its self-hosted font (`fonts/`, Archivo under the SIL OFL) |
| `gradio_app.py` | The Gradio version of the demo (also runnable alone: `python gradio_app.py`) |
| `style.css` | Styling for the Gradio version |
| `rag.py` | Embedding, retrieval, prompt building and generation |
| `faq.py` | The FAQ content (the "private data") |
| `bot.py` | A minimal command-line version of the same pipeline |

## Run it locally

Requires Python 3.10+ and an [OpenAI API key](https://platform.openai.com/).

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export OPENAI_API_KEY="your-key-here"
python app.py          # website at http://127.0.0.1:7860, Gradio at /gradio
python bot.py          # or the CLI version
```

## Deployment (Hugging Face Spaces)

The Space is a small **Docker** Space that holds only [`space/Dockerfile`](space/Dockerfile) and [`space/README.md`](space/README.md). The Dockerfile clones this repo at build time, so the code lives here on GitHub and the Space just runs it.

1. Create a new Space with the **Docker** SDK (blank template), public.
2. Upload the two files from `space/` to the Space's root, with the README as `README.md`.
3. Add `OPENAI_API_KEY` under **Settings → Variables and secrets** as a *secret*, so it stays server-side.
4. Put the key in its own OpenAI project with a monthly spend limit, so a public demo can't run up a surprise bill.

To ship a change, push to `main` here and use **Factory rebuild** on the Space. The Dockerfile re-clones whenever `main` moves.

Cost guards: questions are capped at 300 characters, answers at 400 tokens and conversations at 20 messages, and the API allows 15 model-backed requests per visitor per minute. Request bodies are validated (history can only contain `user` and `assistant` turns). Each message makes one model call (plus one embeddings call); the no-retrieval comparison is a second model call, and only runs when someone clicks it.

The rate limiter is in memory, so it resets on restart and isn't shared between instances. That's fine for a single-container demo; the OpenAI spend limit is the real backstop.

## Limitations and ideas

- **Retrieval ignores the conversation.** Only the latest message is searched, so a vague follow-up retrieves on its own words. The model sees the chat history and can clarify, but it can't be handed better entries. Conversations are also capped at 20 messages.
- **Stateless server.** The browser sends the chat history with each request, so there are no sessions or stored conversations.
- **Dense retrieval only.** No keyword/hybrid search or reranking. Fine for 16 entries, but those would be the next step on a larger knowledge base.
- **No evaluation set yet.** Retrieval quality is judged by eye from the similarity scores. A set of question → expected-entry pairs would let you measure hit rate at k.
- **Whole entries as chunks.** This works because every entry is short. Longer documents would need a chunking strategy.
