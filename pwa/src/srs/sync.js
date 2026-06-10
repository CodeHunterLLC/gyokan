// Sync client (SPEC §6 Offline: reviews queue locally, sync on Tailscale).
import { allCards, markSynced, pendingSyncPayload, saveCards } from "./store.js";
import { mergeServerCards } from "./logic.js";

const BASE = import.meta.env.VITE_API_BASE || "";

function deviceId() {
  let id = localStorage.getItem("pr-device-id");
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem("pr-device-id", id);
  }
  return id;
}

/** Push dirty cards + queued logs; pull canonical state. Safe to call
 * opportunistically — resolves false when offline. */
export async function syncNow() {
  let payload;
  try {
    payload = await pendingSyncPayload(deviceId());
    const res = await fetch(`${BASE}/srs/sync`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(6000),
    });
    if (!res.ok) return false;
    const server = await res.json();
    const merged = mergeServerCards(await allCards(), server.cards);
    await saveCards(merged);
    await markSynced(payload.cards.map((c) => c.id),
                     payload.review_logs.map((l) => l.id));
    return true;
  } catch {
    return false;
  }
}
