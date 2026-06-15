"""pwa/src/srs/logic.js via node (crypto.randomUUID exists in node 19+)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGIC = (ROOT / "pwa" / "src" / "srs" / "logic.js").as_uri()


def _node(script):
    res = subprocess.run(["node", "--input-type=module", "-e", script],
                         capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_card_creation_and_fronts():
    out = _node(f"""
import {{ newCardFromToken, renderFront, renderBack }} from {json.dumps(LOGIC)};
const token = {{ surface: "言わなかった", lemma: "言う", reading_kana: "いわなかった",
                pos: "verb", jmdict_id: 5000123, paragraph_id: 7 }};
const entry = {{ reading: "いう", glosses: ["to say"] }};
const card = newCardFromToken(token, "ハルカは何も言わなかった。",
                              "Haruka said nothing.", "synthetic", entry);
const cloze = renderFront(card);
card.front_config = {{ type: "word" }};
const word = renderFront(card);
card.front_config = {{ type: "en2jp" }};
const en2jp = renderFront(card);
console.log(JSON.stringify({{
  cloze: cloze.prompt, word: word.prompt, en2jp: en2jp.prompt,
  back: renderBack(card), due_is_now: !!card.due, dirty: card.dirty,
  token_ref: card.token_ref }}));
""")
    assert out["cloze"] == "ハルカは何も＿＿。"
    assert out["word"] == "言わなかった"
    assert out["en2jp"] == "to say"
    assert out["back"]["expression"] == "言う"
    assert out["back"]["reading"] == "いう"
    assert out["dirty"] is True and out["token_ref"] == 5000123


def test_due_queue_and_review_application():
    out = _node(f"""
import {{ dueCards, applyReview }} from {json.dumps(LOGIC)};
const now = new Date("2026-06-10T12:00:00Z");
const mk = (id, due, deleted=false) => ({{
  id, due, deleted, fields: {{}}, front_config: {{type:"word"}},
  fsrs_state: null, updated_at: "2026-06-01T00:00:00Z" }});
const cards = [
  mk("overdue", "2026-06-08T00:00:00Z"),
  mk("today", "2026-06-10T11:00:00Z"),
  mk("future", "2026-07-01T00:00:00Z"),
  mk("gone", "2026-06-01T00:00:00Z", true),
];
const q = dueCards(cards, now);
const {{ card, log }} = applyReview(q[0], 3, now);
console.log(JSON.stringify({{
  queue: q.map((c) => c.id),
  newDueLater: card.due > now.toISOString(),
  reps: card.fsrs_state.reps, logRating: log.rating,
  logCard: log.card_id, dirty: card.dirty }}));
""")
    assert out["queue"] == ["overdue", "today"]
    assert out["newDueLater"] is True
    assert out["reps"] == 1 and out["logRating"] == 3
    assert out["logCard"] == "overdue" and out["dirty"] is True


def test_merge_server_cards_lww_with_dirty_local():
    out = _node(f"""
import {{ mergeServerCards }} from {json.dumps(LOGIC)};
const local = [
  {{ id: "a", updated_at: "2026-06-10T10:00:00Z", dirty: true, v: "local" }},
  {{ id: "b", updated_at: "2026-06-09T00:00:00Z", dirty: false, v: "local" }},
  {{ id: "new-local", updated_at: "2026-06-10T11:00:00Z", dirty: true, v: "local" }},
];
const server = [
  {{ id: "a", updated_at: "2026-06-09T00:00:00Z", v: "server" }},
  {{ id: "b", updated_at: "2026-06-10T00:00:00Z", v: "server" }},
  {{ id: "server-only", updated_at: "2026-06-08T00:00:00Z", v: "server" }},
];
const m = mergeServerCards(local, server);
console.log(JSON.stringify(Object.fromEntries(m.map((c) => [c.id, c.v]))));
""")
    assert out == {"a": "local",          # dirty + newer: local wins
                   "b": "server",         # server newer: server wins
                   "server-only": "server",
                   "new-local": "local"}  # not yet on server: kept
