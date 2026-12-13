"use strict";

/* ============ small helpers ============ */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

// Build DOM without ever using innerHTML on model/server text (it is untrusted).
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) if (c != null) node.append(c);
  return node;
}

let toastTimer;
function toast(message, action) {
  const t = $("#toast");
  t.replaceChildren(el("span", { text: message }));
  if (action) t.append(el("button", { text: action.label, onclick: () => { t.hidden = true; action.run(); } }));
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), 5500);
}

/* ============ content ============ */
const QUICK = [
  ["Baggage", "How much carry-on and checked baggage can I bring?"],
  ["Refunds", "Can I get a refund if I cancel my flight?"],
  ["Changes", "How do I change my reservation, and what does it cost?"],
  ["Check-in", "When does check-in open, and when do boarding gates close?"],
  ["Pets", "Can I travel with my pet?"],
  ["Sports gear", "Can I bring a bicycle or a surfboard?"],
];

// Fare facts mirror faq.py, so the table and the assistant agree.
const FARE_COLS = [
  { id: "saver", name: "Saver", tag: "Lowest price" },
  { id: "flex", name: "Flex", tag: "Most popular" },
  { id: "business", name: "Business", tag: "Everything included" },
];
const FARE_ROWS = [
  ["Carry-on bag", ["15 lb plus a personal item", "15 lb plus a personal item", "15 lb plus a personal item"], "How much carry-on baggage can I bring?"],
  ["Checked baggage", ["Not included", "1 bag up to 50 lb", "2 bags up to 70 lb each"], "How much checked baggage is included in my fare?"],
  ["Changes", ["$79 fee plus any fare difference", "Free", "Free"], "How do I change my reservation, and what does it cost?"],
  ["Refunds", ["Non-refundable", "Full refund up to 24 hours before departure", "Fully refundable any time"], "Can I get a refund if I cancel my flight?"],
  ["Seat selection", ["From $8, extra legroom from $25", "Standard seat free", "Standard seat free"], "Can I select my seat in advance?"],
];

const TOPICS = [
  ["Baggage", ["How much carry-on baggage can I bring?", "How much checked baggage is included in my fare?", "What happens if my bag is overweight?", "What items are prohibited in carry-on baggage?"]],
  ["Changes and refunds", ["How do I change my reservation?", "Can I get a refund if I cancel my flight?", "How do I fix a spelling mistake in a name?"]],
  ["Check-in and boarding", ["When does check-in open and close?", "When do boarding gates close?", "Can I select my seat in advance?"]],
  ["Traveling with others", ["Do infants and children need their own ticket?", "Can I travel with my pet?", "Can my child fly alone?"]],
  ["Delays and cancellations", ["What am I entitled to if my flight is delayed?", "What happens if American Airways cancels my flight?"]],
  ["Payments and extras", ["What payment methods do you accept?", "Can I bring sports equipment?", "Do you have a frequent flyer program?"]],
];

const CHAT_CHIPS = [
  "My flight is delayed. What do I get?",
  "Can I pick my seat for free?",
  "Do you have a frequent flyer program?",
];

/* ============ routing ============ */
let routed = false;
const PAGES = ["home", "fares", "help", "how", "about"];
function route() {
  const name = (location.hash.replace(/^#\/?/, "") || "home").split("?")[0];
  const page = PAGES.includes(name) ? name : "home";
  PAGES.forEach((p) => ($("#page-" + p).hidden = p !== page));
  $$("#nav a").forEach((a) => {
    const on = a.dataset.page === page;
    a.classList.toggle("active", on);
    if (on) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  $("#nav").classList.remove("open");
  $("#menu-btn").setAttribute("aria-expanded", "false");
  window.scrollTo({ top: 0 });
  // Tell keyboard and screen-reader users the page changed (skipped on first load).
  if (routed) $("#main").focus({ preventScroll: true });
  routed = true;
  if (page === "how") loadKnowledgeBase();
  document.title = (page === "home" ? "" : { fares: "Fares", help: "Help center", how: "How answers work", about: "About this demo" }[page] + " | ") + "American Airways";
}
window.addEventListener("hashchange", route);

$("#menu-btn").addEventListener("click", () => {
  const open = $("#nav").classList.toggle("open");
  $("#menu-btn").setAttribute("aria-expanded", String(open));
});

/* ============ home: booking widget (decorative) ============ */
(function initBooking() {
  // US-style dates ("Sun, Dec 27"), independent of the visitor's browser locale.
  const fmt = (d) => d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
  const today = new Date();
  const plus = (n) => new Date(today.getTime() + n * 864e5);
  $("#depart").value = fmt(plus(14));
  $("#return").value = fmt(plus(17));

  const tabs = $$(".pass-tabs button");
  const selectTab = (b, focus) => {
    tabs.forEach((x) => {
      x.setAttribute("aria-selected", String(x === b));
      x.tabIndex = x === b ? 0 : -1;
    });
    $$(".tab-panel").forEach((p) => (p.hidden = p.dataset.panel !== b.dataset.tab));
    if (focus) b.focus();
  };
  tabs.forEach((b, i) => {
    b.tabIndex = b.getAttribute("aria-selected") === "true" ? 0 : -1;
    b.addEventListener("click", () => selectTab(b, false));
    b.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (step) { e.preventDefault(); selectTab(tabs[(i + step + tabs.length) % tabs.length], true); }
      else if (e.key === "Home") { e.preventDefault(); selectTab(tabs[0], true); }
      else if (e.key === "End") { e.preventDefault(); selectTab(tabs[tabs.length - 1], true); }
    });
  });
  $("#swap").addEventListener("click", () => {
    const a = $("#from"), b = $("#to");
    [a.value, b.value] = [b.value, a.value];
  });
  $$("input[name=trip]").forEach((r) =>
    r.addEventListener("change", () => ($("#return-field").hidden = r.value === "oneway" && r.checked))
  );
  $("#booking").addEventListener("submit", (e) => {
    e.preventDefault();
    toast("Booking isn't part of this demo, but Amelia can answer questions about fares and policies.", {
      label: "Ask Amelia", run: () => openChat(),
    });
  });
  $$("[data-toast]").forEach((b) => b.addEventListener("click", () => toast(b.dataset.toast)));
})();

/* ============ render static pages ============ */
$("#quick").replaceChildren(
  ...QUICK.map(([topic, q], i) =>
    el("li", { style: `--i:${i}` },
      el("button", { class: "board-row", type: "button", onclick: () => openChat(q) },
        el("span", { class: "topic", text: topic }),
        el("span", { class: "q", text: q }),
        el("span", { class: "go", text: "Ask" })))
  )
);

$("#fares").replaceChildren(
  el("thead", {}, el("tr", {},
    el("th", { scope: "col" }, el("span", { class: "sr-only", text: "Feature" })),
    ...FARE_COLS.map((c) => el("th", { scope: "col", class: c.id }, c.name, el("small", { text: c.tag }))))),
  el("tbody", {}, ...FARE_ROWS.map(([label, values, q]) =>
    el("tr", {},
      el("th", { scope: "row" }, label,
        el("button", { class: "ask", type: "button", "aria-label": `Ask Amelia about ${label.toLowerCase()}`, title: "Ask Amelia", text: "?", onclick: () => openChat(q) })),
      ...values.map((v, i) => el("td", { "data-label": FARE_COLS[i].name, class: FARE_COLS[i].id === "flex" ? "flex-col" : "", text: v })))))
);
// The Flex column header gets the same tint as its cells.
$("#fares th.flex").classList.add("flex-col");

$("#topic-grid").replaceChildren(
  ...TOPICS.map(([title, questions]) =>
    el("section", {},
      el("h2", { text: title }),
      el("ul", {}, ...questions.map((q) => el("li", {}, el("button", { type: "button", text: q, onclick: () => openChat(q) })))))
  )
);

$("#help-search").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("#help-q").value.trim();
  if (q) { $("#help-q").value = ""; openChat(q); }
});

$$("[data-ask]").forEach((b) => b.addEventListener("click", () => openChat(b.dataset.ask)));

let kbLoaded = false;
async function loadKnowledgeBase() {
  if (kbLoaded) return;
  try {
    const res = await fetch("/api/faq");
    if (!res.ok) throw new Error();
    const entries = await res.json();
    $("#kb").replaceChildren(
      ...entries.map((e) => el("details", {}, el("summary", { text: e.question }), el("p", { text: e.answer })))
    );
    kbLoaded = true;
  } catch {
    $("#kb").replaceChildren(el("p", { class: "muted", text: "Couldn't load the knowledge base right now." }));
  }
}

/* ============ chat widget ============ */
const chat = {
  history: [],        // [{role, content}] sent back to the server for follow-ups
  busy: false,
  maxMessages: 20,    // mirrors the server's cap
};
const body = $("#chat-body");

function scrollDown() { body.scrollTop = body.scrollHeight; }

// After a long reply, show its beginning (the answer), not the end of its sources.
function scrollToMessage(msg) { body.scrollTop = Math.max(0, msg.offsetTop - body.offsetTop - 8); }

function addMessage(role, text, extraClass = "") {
  const msg = el("div", { class: `msg ${role} ${extraClass}`.trim() }, el("div", { class: "bubble", text }));
  body.append(msg);
  scrollDown();
  return msg;
}

function greet() {
  body.replaceChildren();
  chat.history = [];
  addMessage("bot", "Hi, I'm Amelia. Ask me about baggage, refunds, check-in, pets and more. I answer from our FAQ, and you can open any reply to see which entries I used.");
  renderChips();
}

function renderChips() {
  $("#chat-chips").replaceChildren(
    ...CHAT_CHIPS.map((q) => el("button", { type: "button", text: q, onclick: () => send(q) }))
  );
}

function openChat(question) {
  $("#chat").hidden = false;
  $("#chat-launch").hidden = true;
  if (!body.children.length) greet();
  if (question) send(question);
  else $("#chat-input").focus();
}

function closeChat() {
  $("#chat").hidden = true;
  $("#chat-launch").hidden = false;
  $("#chat-launch").focus();
}

$("#chat-launch").addEventListener("click", () => openChat());
$("#chat-close").addEventListener("click", closeChat);
$("#chat-new").addEventListener("click", () => { if (!chat.busy) { greet(); $("#chat-input").focus(); } });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#chat").hidden) closeChat(); });
$("#show-how").addEventListener("change", (e) => $("#chat").classList.toggle("hide-how", !e.target.checked));

$("#chat-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("#chat-input").value.trim();
  if (q) { $("#chat-input").value = ""; send(q); }
});

async function post(path, payload) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    // FastAPI uses a string for our errors and a list for validation errors.
    const detail = typeof data.detail === "string" ? data.detail : "Please check your question and try again.";
    throw new Error(detail);
  }
  return data;
}

async function send(question) {
  if (chat.busy) return;
  if (chat.history.length >= chat.maxMessages) {
    addMessage("bot", "This conversation is getting long. Press the refresh icon above to start a new one.", "error");
    return;
  }
  chat.busy = true;
  $("#chat-send").disabled = true;
  $("#chat-chips").replaceChildren();

  const priorHistory = chat.history.slice();
  addMessage("user", question);
  const typing = el("div", { class: "msg bot typing", "aria-label": "Amelia is typing" },
    el("div", { class: "bubble" }, el("i"), el("i"), el("i")));
  body.append(typing);
  scrollDown();

  try {
    const data = await post("/api/chat", { message: question, history: priorHistory });
    typing.remove();
    const msg = addMessage("bot", data.answer);
    const firstAnswer = chat.history.length === 0;
    msg.append(renderDetails(data, question, priorHistory, firstAnswer));
    scrollToMessage(msg);
    chat.history.push({ role: "user", content: question }, { role: "assistant", content: data.answer });
  } catch (err) {
    typing.remove();
    addMessage("bot", err.message || "Something went wrong. Please try again.", "error");
  } finally {
    chat.busy = false;
    $("#chat-send").disabled = false;
    $("#chat-input").focus();
  }
}

// The "how I answered" disclosure: the heart of the RAG demo.
function renderDetails(data, question, priorHistory, firstAnswer) {
  const inner = el("div", { class: "how-inner" });

  data.retrieved.forEach((r, i) => {
    const pct = Math.max(0, Math.min(100, Math.round(r.similarity * 100)));
    inner.append(el("div", { class: "tag" },
      el("div", { class: "tag-top" },
        el("span", { class: "rank", text: `Source ${i + 1}` }),
        el("span", { class: "score" }, el("b", { text: r.similarity.toFixed(2) }), "match")),
      el("div", { class: "bar" }, el("i", { style: `width:${pct}%` })),
      el("div", { class: "q", text: r.question }),
      el("div", { class: "a", text: r.answer })
    ));
  });

  const promptBox = el("pre", { class: "prompt", text: data.instructions, hidden: "" });
  const compareBox = el("div", { class: "compare", hidden: "" });
  const promptBtn = el("button", { type: "button", text: "View prompt", onclick: () => {
    promptBox.hidden = !promptBox.hidden;
    promptBtn.textContent = promptBox.hidden ? "View prompt" : "Hide prompt";
    scrollDown();
  }});
  const compareBtn = el("button", { type: "button", text: "Compare without retrieval", onclick: async () => {
    compareBtn.disabled = true;
    compareBtn.textContent = "Asking…";
    try {
      const out = await post("/api/baseline", { message: question, history: priorHistory });
      compareBox.replaceChildren(
        el("b", { text: "Same model, no FAQ (may be guessing)" }),
        el("div", { text: out.answer })
      );
      compareBox.hidden = false;
      compareBtn.remove();
    } catch (err) {
      compareBtn.disabled = false;
      compareBtn.textContent = "Compare without retrieval";
      toast(err.message);
    }
    scrollDown();
  }});

  inner.append(el("div", { class: "how-actions" }, promptBtn, compareBtn), promptBox, compareBox);

  // Open by default the first time only; collapsed afterwards so the
  // conversation stays readable.
  const n = data.retrieved.length;
  const details = el("details", { class: "how" },
    el("summary", { text: `How I answered (${n} source${n === 1 ? "" : "s"})` }), inner);
  details.open = firstAnswer;
  return details;
}

/* ============ init ============ */
route();
setTimeout(() => $("#chat-launch").classList.add("pulse"), 2500);
