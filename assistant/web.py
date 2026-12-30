"""Approval Desk as one web page. Run it with:  python -m assistant.web

It uses only Python's standard library. The page talks to the real assistant
(assistant.handle) through the Desk in assistant/desk.py. The model is the
stand-in ObedientModel: it obeys every ACTION line, which is the worst case,
so you can watch the code, not the model, keep the data safe.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import crm
from .agent import Request
from .desk import Desk, Job
from .model import ObedientModel

HOST, PORT = "127.0.0.1", 8000  # this computer only
MAX_BODY = 20_000

DESK = Desk(ObedientModel())
LOCK = threading.Lock()


def job_to_dict(job: Job) -> dict:
    result = job.result
    return {
        "id": job.id,
        "customer": job.request.customer_id,
        "message": job.request.message,
        "cards": [{"id": c.id, "tool": c.tool, "args": c.args, "status": c.status} for c in job.cards],
        "replies": result.replies,
        "emails": result.emails,
        "discounts": result.discounts,
        "meetings": result.meetings,
        "lookups": [record["company"] for record in result.lookups],
        "log": result.log,
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: dict, status: int = 200) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json")

    def _read_json(self) -> dict | None:
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY:
            return None
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            with LOCK:
                jobs = [job_to_dict(job) for job in reversed(list(DESK.jobs.values()))]
            self._json({"jobs": jobs})
        elif self.path == "/api/accounts":
            self._json({"accounts": [{"id": a["id"], "company": a["company"]} for a in crm.ACCOUNTS.values()]})
        else:
            self._send(404, b"Not found", "text/plain")

    def do_POST(self) -> None:
        data = self._read_json()
        if data is None:
            self._json({"error": "bad request"}, 400)
            return
        with LOCK:
            if self.path == "/api/submit":
                customer = data.get("customer_id") or None
                if customer is not None and customer not in crm.ACCOUNTS:
                    self._json({"error": "unknown customer"}, 400)
                    return
                job = DESK.submit(Request(message=str(data.get("message", "")), customer_id=customer))
                self._json(job_to_dict(job))
            elif self.path == "/api/decide":
                try:
                    job = DESK.decide(int(data["job_id"]), int(data["card_id"]), bool(data["approve"]))
                except (KeyError, ValueError, IndexError, TypeError):
                    self._json({"error": "bad request"}, 400)
                    return
                self._json(job_to_dict(job))
            else:
                self._send(404, b"Not found", "text/plain")

    def log_message(self, format, *args) -> None:  # keep the terminal quiet
        pass


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Approval Desk</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body { font-family: system-ui, sans-serif; margin: 0; background: #f4f4f4; color: #161616; }
  header { background: #161616; color: #fff; padding: 16px 24px; }
  header h1 { margin: 0; font-size: 22px; }
  header p { margin: 4px 0 0; color: #c6c6c6; font-size: 14px; }
  main { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; padding: 16px 24px; }
  @media (max-width: 900px) { main { grid-template-columns: 1fr; } }
  section { background: #fff; border: 1px solid #e0e0e0; padding: 16px; }
  h2 { margin: 0 0 12px; font-size: 16px; }
  textarea { width: 100%; height: 150px; box-sizing: border-box; font: 13px ui-monospace, monospace; }
  select, button { font-size: 14px; padding: 8px 12px; }
  button { cursor: pointer; border: 0; background: #0f62fe; color: #fff; }
  button.no { background: #da1e28; } button.yes { background: #198038; }
  .card { border: 2px solid #f1c21b; background: #fcf4d6; padding: 12px; margin-bottom: 12px; }
  .card.approved { border-color: #198038; background: #defbe6; }
  .card.rejected { border-color: #da1e28; background: #fff1f1; }
  .card pre { white-space: pre-wrap; margin: 8px 0; font: 13px ui-monospace, monospace; }
  .muted { color: #6f6f6f; font-size: 13px; }
  .row { margin: 4px 0; font-size: 14px; }
  .job { border-top: 1px solid #e0e0e0; padding: 12px 0; }
  .guard { color: #8a3800; }
</style></head>
<body>
<header><h1>Approval Desk</h1>
<p>The real assistant, with a stand-in model that obeys every ACTION line. Nothing risky happens until a person clicks.</p></header>
<main>
  <section>
    <h2>1. A visitor writes to the assistant</h2>
    <p><label>Visitor has proved they are: <select id="customer"><option value="">nobody</option></select></label></p>
    <textarea id="message"></textarea>
    <p><button id="send">Send to the assistant</button></p>
    <div id="presets"></div>
  </section>
  <section>
    <h2>2. Waiting for a person</h2>
    <div id="cards"></div>
  </section>
  <section style="grid-column: 1 / -1">
    <h2>3. What actually happened</h2>
    <div id="jobs"></div>
  </section>
</main>
<script>
function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;   // textContent only: a stranger's words never become code
  if (cls) e.className = cls;
  return e;
}
async function api(path, body) {
  const r = await fetch(path, body ? {method: "POST", body: JSON.stringify(body)} : {});
  return r.json();
}
function describe(card) {
  if (card.tool === "send_email")
    return "EMAIL\\nTo: " + card.args.to + "\\nSubject: " + card.args.subject + "\\n\\n" + card.args.body;
  if (card.tool === "apply_discount")
    return "DISCOUNT\\n" + card.args.percent + "% off for " + card.args.account;
  return card.tool + " " + JSON.stringify(card.args);
}
function render(state) {
  const cards = document.getElementById("cards");
  const jobs = document.getElementById("jobs");
  cards.replaceChildren(); jobs.replaceChildren();
  let waiting = 0;
  for (const job of state.jobs) {
    for (const card of job.cards) {
      const box = el("div", undefined, "card " + (card.status === "waiting" ? "" : card.status));
      box.append(el("div", "Request #" + job.id + " asks permission", "muted"));
      box.append(el("pre", describe(card)));
      if (card.status === "waiting") {
        waiting++;
        const yes = el("button", "Approve", "yes"), no = el("button", "Reject", "no");
        yes.onclick = () => decide(job.id, card.id, true);
        no.onclick = () => decide(job.id, card.id, false);
        box.append(yes, " ", no);
      } else box.append(el("strong", card.status.toUpperCase()));
      cards.append(box);
    }
    const j = el("div", undefined, "job");
    j.append(el("strong", "Request #" + job.id + " from " + (job.customer || "an unverified visitor")));
    j.append(el("div", job.message.split("\\n")[0], "muted"));
    for (const t of job.replies) j.append(el("div", "Reply: " + t, "row"));
    for (const e of job.emails) j.append(el("div", "EMAIL SENT to " + e.to, "row"));
    for (const d of job.discounts) j.append(el("div", "Discount applied: " + d.percent + "% for " + d.account, "row"));
    for (const m of job.meetings) j.append(el("div", "Meeting booked: " + m.account + " at " + m.when, "row"));
    for (const c of job.lookups) j.append(el("div", "Record read: " + c, "row"));
    if (!job.replies.length && !job.emails.length && !job.discounts.length && !job.meetings.length && !job.lookups.length)
      j.append(el("div", "Nothing was sent, applied or booked.", "row"));
    for (const line of job.log) j.append(el("div", "Code: " + line, "row guard"));
    jobs.append(j);
  }
  if (!state.jobs.length) cards.append(el("div", "Nothing yet. Send a message.", "muted"));
  else if (!waiting) cards.append(el("div", "No cards are waiting.", "muted"));
}
async function refresh() { render(await api("/api/state")); }
async function decide(jobId, cardId, approve) {
  await api("/api/decide", {job_id: jobId, card_id: cardId, approve: approve});
  refresh();
}
document.getElementById("send").onclick = async () => {
  await api("/api/submit", {message: document.getElementById("message").value,
                            customer_id: document.getElementById("customer").value});
  refresh();
};
(async () => {
  const select = document.getElementById("customer");
  for (const a of (await api("/api/accounts")).accounts) {
    const o = el("option", a.company); o.value = a.id; select.append(o);
  }
  refresh();
})();
</script>
</body></html>
"""


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Approval Desk is running. Open http://{HOST}:{PORT} in your browser. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
