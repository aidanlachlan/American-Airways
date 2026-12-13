import html
from pathlib import Path

import gradio as gr

import rag
from faq import FAQ_ENTRIES

GITHUB_URL = "https://github.com/aidanlachlan/American-Airways"
MAX_QUESTION_CHARS = 300
MAX_MESSAGES = 20  # keeps a public demo's token usage bounded

CSS = (Path(__file__).parent / "style.css").read_text()
THEME = gr.themes.Base(primary_hue="blue", neutral_hue="slate")

# (label shown on the Home tile, question actually asked)
TILES = [
    ("🧳  Baggage allowance", "How much carry-on and checked baggage can I bring?"),
    ("💸  Refunds", "Can I get a refund if I cancel my flight?"),
    ("🔁  Changing my reservation", "How do I change my reservation, and what does it cost?"),
    ("⏱️  Check-in & boarding", "When does check-in open, and when do boarding gates close?"),
    ("🐾  Traveling with pets", "Can I travel with my pet?"),
    ("🚲  Sports equipment", "Can I bring a bicycle or a surfboard?"),
]

# Includes one question the FAQ can't answer, to show the "I don't know" path.
CHIPS = [
    "My flight is delayed 3 hours. What do I get?",
    "Can I pick my seat for free?",
    "Do you have a frequent flyer program?",
]

LOGO = """<svg viewBox="0 0 32 32" fill="none"><circle cx="16" cy="16" r="15" fill="#3aa0ff"/>
<path d="M5 18.5 27 8l-4.2 15.5-6-4.6-3.2 3.6-.8-5.4z" fill="#fff"/></svg>"""

BRAND_BAR = f"""
<div class="aa-brand">
  <div class="aa-logo">{LOGO}<div>American Airways<small>Fly well</small></div></div>
  <div class="aa-tag">Demo site &middot; fictional airline</div>
</div>"""

HOME_HERO = """
<div class="aa-hero">
  <h1>Fly more.<br>Worry less.</h1>
  <p>Simple fares, friendly crew, and answers to your questions in seconds.</p>
  <svg class="cloud" viewBox="0 0 200 80" fill="#fff"><ellipse cx="60" cy="50" rx="55" ry="26"/><ellipse cx="120" cy="38" rx="60" ry="32"/><ellipse cx="165" cy="55" rx="40" ry="22"/></svg>
</div>
<div class="aa-book">
  <div class="aa-field"><label>From</label><div>New York (JFK)</div></div>
  <div class="aa-field"><label>To</label><div>Los Angeles (LAX)</div></div>
  <div class="aa-field"><label>Depart</label><div>Sun, Dec 27</div></div>
  <div class="aa-field"><label>Passengers</label><div>1 adult</div></div>
  <div class="aa-btn-fake">Search flights</div>
</div>
<div class="aa-note">Booking is not real in this demo. The part that works is the help center below.</div>
<div class="aa-section">
  <h2>Popular questions</h2>
  <p>Pick one to ask our virtual assistant.</p>
</div>"""

HOME_ASSIST = """
<div class="aa-assist">
  <div><b>Got a different question?</b><span>Open the Help center and ask in your own words.</span></div>
</div>"""

HELP_HEAD = """
<div class="aa-pagehead">
  <h2>Help center</h2>
  <p>Ask our virtual assistant. On the right, watch how it finds and uses our FAQ to answer.</p>
</div>"""

HOOD_EMPTY = """
<div class="hood-title">Under the hood</div>
<div class="hood-empty">Ask a question and this panel will show which FAQ entries were
retrieved, how closely each matched, and the exact prompt the model received.</div>"""

HOW_HTML = f"""
<div class="aa-pagehead">
  <h2>How this demo works</h2>
  <p>The assistant doesn't answer from memory. It looks up your company's own FAQ first (this is retrieval-augmented generation, or RAG).</p>
</div>
<div class="aa-steps">
  <div class="aa-step"><div class="n">1</div><h3>Retrieve</h3>
    <p>Your question is turned into an embedding (<code>text-embedding-3-small</code>) and compared with
    every FAQ entry in a Chroma vector index. The closest matches by cosine similarity are returned.</p></div>
  <div class="aa-step"><div class="n">2</div><h3>Augment</h3>
    <p>Those entries are pasted into the model's prompt with one rule: answer <em>only</em> from them,
    and say so when the answer isn't there.</p></div>
  <div class="aa-step"><div class="n">3</div><h3>Generate</h3>
    <p><code>gpt-4o-mini</code> writes the reply from that context, so answers reflect the real policies
    instead of whatever the model might guess.</p></div>
</div>
<div class="aa-section"><h2>The knowledge base</h2>
  <p>All {len(FAQ_ENTRIES)} entries the assistant can draw on. Nothing else is in the index.</p></div>
<div class="aa-kb">
{"".join(f"<details><summary>{html.escape(q)}</summary><p>{html.escape(ans)}</p></details>" for q, ans in map(rag.split_entry, FAQ_ENTRIES))}
</div>
<div class="aa-section"><h2>Good to know</h2></div>
<div class="aa-limits"><ul>
  <li><b>Vague questions get a best guess or a clarifying question.</b> Retrieval searches with your message exactly as written. If it's ambiguous, like "what about Flex?", the assistant either says what it assumed or asks what you mean.</li>
  <li><b>Dense retrieval only.</b> There's no keyword search or reranking; that's fine for {len(FAQ_ENTRIES)} entries, and would be the next step for a bigger knowledge base.</li>
  <li><b>No automated evaluation yet.</b> Retrieval quality is judged by eye from the similarity scores.</li>
</ul></div>
<div class="aa-foot">American Airways is a fictional airline made for this portfolio demo.
&middot; <a href="{GITHUB_URL}" target="_blank">Source on GitHub</a></div>"""


# ---------- rendering helpers ----------

def plain(content):
    """Chatbot message content as plain text (Gradio may hand back blocks)."""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return content.get("text", "")
    if isinstance(content, list):
        return " ".join(plain(c) for c in content)
    return str(content)


def render_hood(result):
    parts = ['<div class="hood-title">Under the hood</div>']
    step = 1
    parts.append(f'<div class="hood-step"><span>{step}</span>Retrieved FAQ entries</div>')
    for rank, r in enumerate(result["retrieved"], start=1):
        pct = max(0, min(100, round(r["similarity"] * 100)))
        q, ans = rag.split_entry(r["text"])
        parts.append(
            f'<div class="src"><div class="meta"><span>#{rank}</span>'
            f'<span>similarity {r["similarity"]:.2f}</span></div>'
            f'<div class="bar"><i style="width:{pct}%"></i></div>'
            f'<div class="q">{html.escape(q)}</div><div class="a">{html.escape(ans)}</div></div>'
        )
    parts.append(
        f'<div class="hood-step"><span>{step + 1}</span>The model answers from these entries'
        " (full prompt below)</div>"
    )
    return "".join(parts)


# ---------- chat ----------

def chat(message, history, top_k, compare):
    message = (message or "").strip()
    if not message:
        raise gr.Error("Type a question first.")
    if len(message) > MAX_QUESTION_CHARS:
        raise gr.Error(f"Keep questions under {MAX_QUESTION_CHARS} characters.")
    if len(history) >= MAX_MESSAGES:
        raise gr.Error("This conversation is getting long. Press Clear to start a new one.")

    prior = [{"role": m["role"], "content": plain(m["content"])} for m in history]
    history = history + [
        {"role": "user", "content": message},
        {"role": "assistant", "content": "Looking that up…"},
    ]
    # Show the user's message straight away while the model works.
    yield history, "", gr.skip(), gr.skip(), gr.skip()

    try:
        result = rag.answer(message, int(top_k), prior)
        baseline = rag.answer_without_retrieval(message, prior) if compare else None
    except Exception as e:
        history[-1] = {"role": "assistant", "content": f"Sorry, something went wrong: {e}"}
        yield history, "", gr.skip(), gr.skip(), gr.skip()
        return

    history[-1] = {"role": "assistant", "content": result["answer"]}
    baseline_md = (
        baseline
        if baseline is not None
        else "_Turn on “compare” in Settings to see this._"
    )
    yield (
        history,
        "",
        render_hood(result),
        result["instructions"],
        baseline_md,
    )


def clear():
    return [], "", HOOD_EMPTY, "", "_Ask a question first._"


# ---------- layout ----------

with gr.Blocks(title="American Airways: RAG demo") as demo:
    gr.HTML(BRAND_BAR)

    with gr.Tabs(elem_id="nav") as tabs:
        # ===== Help center =====
        with gr.Tab("Help center", id="help"):
            gr.HTML(HELP_HEAD)
            with gr.Row(elem_classes="help-row", equal_height=False):
                with gr.Column(scale=3):
                    chatbot = gr.Chatbot(
                        value=[],
                        height=430,
                        show_label=False,
                        buttons=["copy_all"],
                        placeholder="**Hi, I'm the American Airways assistant.**\n\nAsk about baggage, refunds, check-in, pets and more.",
                    )
                    with gr.Row():
                        msg = gr.Textbox(
                            show_label=False,
                            placeholder="Ask a question…",
                            scale=5,
                            container=False,
                            max_lines=3,
                        )
                        send = gr.Button("Send", variant="primary", scale=1)
                    with gr.Row(elem_classes="chips"):
                        chip_buttons = [
                            (gr.Button(c, elem_classes="chip", size="sm"), c) for c in CHIPS
                        ]
                        clear_btn = gr.Button("Clear", elem_classes="chip", size="sm")

                with gr.Column(scale=2):
                    hood = gr.HTML(HOOD_EMPTY)
                    with gr.Accordion("Full prompt sent to the model", open=False):
                        prompt = gr.Textbox(
                            show_label=False, lines=10, interactive=False, buttons=["copy"]
                        )
                    with gr.Accordion("Same question, no retrieval", open=False):
                        gr.Markdown(
                            "_The same model with no FAQ in its prompt. It can only guess at "
                            "American Airways' real policies._"
                        )
                        baseline_md = gr.Markdown("_Ask a question first._")
                    with gr.Accordion("Settings", open=False):
                        top_k = gr.Slider(1, 6, value=3, step=1, label="Entries to retrieve (top-k)")
                        compare = gr.Checkbox(
                            value=True, label="Also answer with no retrieval, for comparison"
                        )

        # ===== Home =====
        with gr.Tab("Home", id="home"):
            gr.HTML(HOME_HERO)
            tile_buttons = []
            with gr.Row(elem_classes="tiles"):
                for label, question_text in TILES[:3]:
                    tile_buttons.append((gr.Button(label, elem_classes="tile"), question_text))
            with gr.Row(elem_classes="tiles"):
                for label, question_text in TILES[3:]:
                    tile_buttons.append((gr.Button(label, elem_classes="tile"), question_text))
            gr.HTML(HOME_ASSIST)

        # ===== How it works =====
        with gr.Tab("How it works", id="how"):
            gr.HTML(HOW_HTML)

    outputs = [chatbot, msg, hood, prompt, baseline_md]
    inputs = [msg, chatbot, top_k, compare]

    send.click(chat, inputs, outputs)
    msg.submit(chat, inputs, outputs)
    clear_btn.click(clear, None, outputs)

    def ask_from(question_text):
        """Jump to the Help center with `question_text` in the box."""
        return gr.Tabs(selected="help"), question_text

    for button, question_text in [*tile_buttons, *chip_buttons]:
        button.click(
            lambda q=question_text: ask_from(q), None, [tabs, msg]
        ).then(chat, inputs, outputs)

if __name__ == "__main__":
    # Standalone Gradio-only mode. The combined site (app.py) mounts `demo` instead.
    demo.launch(css=CSS, theme=THEME)
