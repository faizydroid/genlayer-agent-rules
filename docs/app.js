import { readView } from "./genlayer-calldata.js";
import { LABELS, TONE, normalizeUrl } from "./rules.js";

const RPC = "https://rpc.clarke.genlayer.com";
const CONTRACT = "0x3c5FAfC25e9fB4BB3739502e5D47F84601526074";
const EXPLORER = "https://scan.testnet-chain.genlayer.com";
const PAGE_SIZE = 20;
const FIELDS = ["agents", "multiple_accounts", "kyc"];
const $ = (id) => document.getElementById(id);

// Builds DOM nodes. Text is always inserted as text, never as HTML: quotes come from third-party pages.
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key === "href") { if (/^https:\/\//.test(value)) node.setAttribute("href", value); }
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child !== null && child !== undefined && child !== false) node.append(child instanceof Node ? child : String(child));
  }
  return node;
}

const external = (href, text) => el("a", { href, rel: "noopener noreferrer", target: "_blank" }, text);
const shortAddress = (a) => (typeof a === "string" && a.length > 12 ? `${a.slice(0, 6)}…${a.slice(-4)}` : String(a));
const call = (method, args = []) => readView({ rpc: RPC, address: CONTRACT, method, args, timeoutMs: 30000 });

async function withRetry(fn, attempts = 3) {
  let last;
  for (let i = 0; i < attempts; i++) {
    try { return await fn(); } catch (error) { last = error; await new Promise((r) => setTimeout(r, 1500 * (i + 1))); }
  }
  throw last;
}

function setStatus(text, kind = "") {
  const status = $("status");
  status.textContent = text;
  status.className = kind;
}

function answer(record, field) {
  const label = LABELS[field];
  const value = record[field];
  const quote = record[`${field}_quote`];
  return el("div", { class: "answer" },
    el("div", { class: "answer-head" },
      el("span", { class: "question" }, label.title),
      el("span", { class: `badge ${TONE[value] || "none"}` }, label.values[value] || String(value))),
    quote ? el("blockquote", {}, quote) : null);
}

function when(iso) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? String(iso) : `${date.toISOString().slice(0, 16).replace("T", " ")} UTC`;
}

function historyList(records) {
  if (!records || records.length < 2) return null;
  return el("details", { class: "history" },
    el("summary", {}, `${records.length} checks of this page`),
    el("ol", {}, records.map((r) => el("li", {}, `${when(r.checked_at)}: `,
      FIELDS.map((f) => `${LABELS[f].title} ${(LABELS[f].values[r[f]] || r[f]).toLowerCase()}`).join("; ")))));
}

function recordCard(record, records) {
  return el("article", { class: "card" },
    el("p", { class: "source" }, "Page: ", external(record.url, record.url)),
    FIELDS.map((field) => answer(record, field)),
    el("p", { class: "meta" },
      `Checked ${when(record.checked_at)}. ${record.page_chars} characters read. Requested by `,
      external(`${EXPLORER}/address/${record.requested_by}`, shortAddress(record.requested_by)), "."),
    historyList(records));
}

function notChecked(url) {
  return el("article", { class: "card" },
    el("p", {}, "This page hasn't been checked yet: ", el("code", {}, url)),
    el("p", { class: "meta" }, "A check is a transaction on GenLayer; see \u201cRequest a check\u201d below."));
}

async function lookup(raw) {
  let url;
  try { url = normalizeUrl(raw); } catch (error) { setStatus(error.message, "error"); return; }
  $("result").replaceChildren();
  setStatus("Reading the contract\u2026");
  try {
    const record = await withRetry(() => call("get_check", [url]));
    window.history.replaceState(null, "", `?url=${encodeURIComponent(url)}`);
    if (!record || !record.url) { setStatus(""); $("result").replaceChildren(notChecked(url)); return; }
    const records = await withRetry(() => call("get_history", [url, 0, 100])).catch(() => null);
    setStatus("");
    $("result").replaceChildren(recordCard(record, records));
  } catch (error) {
    setStatus(`Couldn't read the contract right now (${error.message}). GenLayer's testnet node sometimes times out; try again in a minute.`, "error");
  }
}

let nextStart = 0;

async function loadPages() {
  const more = $("more");
  more.disabled = true;
  try {
    const urls = await withRetry(() => call("list_urls", [nextStart, PAGE_SIZE]));
    for (const url of urls) {
      const button = el("button", { type: "button", class: "link" }, url);
      button.addEventListener("click", () => { $("url").value = url; lookup(url); window.scrollTo({ top: 0, behavior: "smooth" }); });
      $("pages").append(el("li", {}, button));
    }
    nextStart += urls.length;
    more.hidden = urls.length < PAGE_SIZE;
    if (!nextStart) $("pages").append(el("li", { class: "muted" }, "No pages checked yet."));
  } catch (error) {
    $("pages").append(el("li", { class: "error" }, `Couldn't load the list (${error.message}).`));
  } finally {
    more.disabled = false;
  }
}

async function loadStats() {
  try {
    const stats = await withRetry(() => call("get_stats"));
    $("stats").textContent = `(${stats.pages} ${stats.pages === 1 ? "page" : "pages"}, ${stats.checks} ${stats.checks === 1 ? "check" : "checks"})`;
  } catch { /* the list below shows read errors */ }
}

$("lookup").addEventListener("submit", (event) => { event.preventDefault(); lookup($("url").value); });
$("more").addEventListener("click", loadPages);
$("contract").replaceChildren(external(`${EXPLORER}/address/${CONTRACT}`, CONTRACT));

const initial = new URLSearchParams(location.search).get("url");
if (initial) { $("url").value = initial; lookup(initial); }
loadStats();
loadPages();
