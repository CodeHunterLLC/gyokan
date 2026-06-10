// Device-local SRS store (SPEC §5 device-local schema) — sql.js DB persisted
// to OPFS as srs.sqlite. HOST-VERIFY with the rest of the sql.js stack; all
// non-trivial behavior lives in logic.js (node-tested).
import initSqlJs from "sql.js";
import wasmUrl from "sql.js/dist/sql-wasm.wasm?url";

const FILE = "srs.sqlite";
const SCHEMA = `
CREATE TABLE IF NOT EXISTS card (
  id TEXT PRIMARY KEY, book_id TEXT, token_ref INTEGER, paragraph_ref INTEGER,
  front_config TEXT NOT NULL, fields TEXT NOT NULL, fsrs_state TEXT,
  due TEXT, last_reviewed_at TEXT, deleted INTEGER NOT NULL DEFAULT 0,
  dirty INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review_log (
  id TEXT PRIMARY KEY, card_id TEXT NOT NULL, reviewed_at TEXT NOT NULL,
  rating INTEGER NOT NULL, fsrs_snapshot TEXT NOT NULL,
  synced INTEGER NOT NULL DEFAULT 0
);`;

let dbPromise = null;

async function open() {
  if (!dbPromise) {
    dbPromise = (async () => {
      const SQL = await initSqlJs({ locateFile: () => wasmUrl });
      let bytes = null;
      try {
        const root = await navigator.storage.getDirectory();
        const fh = await root.getFileHandle(FILE);
        bytes = new Uint8Array(await (await fh.getFile()).arrayBuffer());
      } catch { /* first run */ }
      const db = bytes ? new SQL.Database(bytes) : new SQL.Database();
      db.exec(SCHEMA);
      return db;
    })();
  }
  return dbPromise;
}

async function persist(db) {
  const root = await navigator.storage.getDirectory();
  const fh = await root.getFileHandle(FILE, { create: true });
  const w = await fh.createWritable();
  await w.write(db.export());
  await w.close();
}

function rowToCard(r) {
  return {
    id: r.id, book_id: r.book_id, token_ref: r.token_ref,
    paragraph_ref: r.paragraph_ref,
    front_config: JSON.parse(r.front_config),
    fields: JSON.parse(r.fields),
    fsrs_state: r.fsrs_state ? JSON.parse(r.fsrs_state) : null,
    due: r.due, last_reviewed_at: r.last_reviewed_at,
    deleted: !!r.deleted, dirty: !!r.dirty, updated_at: r.updated_at,
  };
}

export async function allCards() {
  const db = await open();
  const stmt = db.prepare("SELECT * FROM card");
  const out = [];
  while (stmt.step()) out.push(rowToCard(stmt.getAsObject()));
  stmt.free();
  return out;
}

export async function saveCards(cards) {
  const db = await open();
  const stmt = db.prepare(
    `INSERT OR REPLACE INTO card
     (id,book_id,token_ref,paragraph_ref,front_config,fields,fsrs_state,due,
      last_reviewed_at,deleted,dirty,updated_at)
     VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`);
  for (const c of cards) {
    stmt.run([c.id, c.book_id, c.token_ref, c.paragraph_ref,
              JSON.stringify(c.front_config), JSON.stringify(c.fields),
              c.fsrs_state ? JSON.stringify(c.fsrs_state) : null,
              c.due, c.last_reviewed_at ?? null, c.deleted ? 1 : 0,
              c.dirty ? 1 : 0, c.updated_at]);
  }
  stmt.free();
  await persist(db);
}

export async function appendLog(log) {
  const db = await open();
  db.run("INSERT OR REPLACE INTO review_log VALUES (?,?,?,?,?,0)",
         [log.id, log.card_id, log.reviewed_at, log.rating,
          JSON.stringify(log.fsrs_snapshot)]);
  await persist(db);
}

export async function pendingSyncPayload(deviceId) {
  const db = await open();
  const cards = (await allCards()).filter((c) => c.dirty);
  const logs = [];
  const stmt = db.prepare("SELECT * FROM review_log WHERE synced=0");
  while (stmt.step()) {
    const r = stmt.getAsObject();
    logs.push({ id: r.id, card_id: r.card_id, reviewed_at: r.reviewed_at,
                rating: r.rating, fsrs_snapshot: JSON.parse(r.fsrs_snapshot) });
  }
  stmt.free();
  return { device_id: deviceId, cards: cards.map(({ dirty, ...c }) => c),
           review_logs: logs };
}

export async function markSynced(cardIds, logIds) {
  const db = await open();
  for (const id of cardIds) db.run("UPDATE card SET dirty=0 WHERE id=?", [id]);
  for (const id of logIds) {
    db.run("UPDATE review_log SET synced=1 WHERE id=?", [id]);
  }
  await persist(db);
}
