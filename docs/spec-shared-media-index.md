# Shared media index — spec (v0.1)

A small **local** catalog service that several of Hunter's literature/media apps
point at, so a file uploaded in any of them is visible to all. Source files stay
where they are; the index only stores pointers + metadata. **Additive and
opt-in** — nothing in this repo imports it at runtime until you turn it on.

Apps in scope: Parallel Reader (this app), the audiobook generator, the ebook
AV reader.

## Architecture

```
            ┌──────────────────────────────────────────┐
            │  media-index service (FastAPI + SQLite)   │
            │  media_index/app.py  ·  one media.sqlite  │
            └───────▲───────────────▲───────────────▲────┘
                    │ HTTP          │               │
        Parallel Reader      audiobook gen     ebook AV reader
        (pwa/src/mediaIndex.js)   (its client)     (its client)
```

One tiny service, one SQLite file, on the same machine (Tailscale-reachable like
the Parallel Reader API). Each app has a thin client that reads/writes it and
**falls back to its own catalog when the index is off or unreachable.**

## Data model — `media_item`

| field | notes |
|-------|-------|
| `id` | app-provided stable slug or content hash (PK) |
| `kind` | `epub` · `epub_pair` · `audiobook` · `audio_clips` · `bundle` · `image_background` · `image_character` · `other` |
| `title_jp`, `title_en`, `series`, `volume` | display metadata |
| `cover_ref` | path/URL to a cover image (nullable) |
| `source_paths` | JSON `{role: path}` — e.g. `{"jp_epub":"…","en_epub":"…","audiobook":"…"}` |
| `has_audio` | bool |
| `langs` | JSON list, e.g. `["ja","en"]` |
| `origin_app` | who registered it (`parallel-reader` / `audiobook-gen` / `av-reader`) |
| `checksum` | optional, for dedupe across apps |
| `meta` | free-form JSON (bundle counts, sizes, anything app-specific) |
| `deleted`, `added_at`, `updated_at` | bookkeeping (soft delete; LWW on update) |

Implemented + tested in `media_index/store.py` (`tests/test_media_index.py`).

## HTTP API (`media_index/app.py`)

- `GET  /health` → `{ok, stats}`
- `GET  /media?kind=&q=&origin=&has_audio=` → list
- `GET  /media/{id}` → one (404 if missing/deleted)
- `POST /media` → register/upsert (body = item; 422 on bad kind / missing id)
- `DELETE /media/{id}` → soft delete

CORS is open so each app's dev origin can call it.

## Running the service (host)

```bash
pip install fastapi 'uvicorn[standard]'
MEDIA_INDEX_DB=~/.local/share/media-index/media.sqlite \
  uvicorn media_index.app:app --host 127.0.0.1 --port 8700
# inspect without a server:
python -m media_index.cli stats ~/.local/share/media-index/media.sqlite
```

## Turning it on in Parallel Reader (non-breaking)

The client (`pwa/src/mediaIndex.js`) is already in the repo and **dormant**:
with no URL configured, every call returns null/false and the app uses its
existing catalog. To enable:

1. Run the service (above).
2. Point the app at it — either build-time `VITE_MEDIA_INDEX_URL=http://localhost:8700`,
   or at runtime `localStorage.setItem("pr-media-index-url","http://localhost:8700")`
   (a Settings field is the natural home — one line to add).
3. Merge shared items into the library. Suggested minimal change to `App.jsx`
   `refresh()` — additive, guarded, leaves current behavior intact when off:

   ```js
   import { fetchSharedMedia, mediaIndexEnabled } from "./mediaIndex.js";

   const shared = mediaIndexEnabled() ? await fetchSharedMedia() : null;
   // shared is null when off/unreachable -> existing catalog only
   setCatalog(mergeById(serverCatalog, shared || []));
   ```

   `fetchSharedMedia()` already returns items in the library's catalog shape
   (filtered to reader-usable kinds: `bundle`, `epub_pair`).
4. On upload (IngestView), after compiling, call `registerSharedMedia({...})`
   so the new book appears in your other apps too.

## Adoption by the other apps

Each app implements the same two calls against `/media`: `GET` to list (map to
its own card shape) and `POST` to register on upload. The audiobook generator
registers `kind:"audiobook"`/`audio_clips`; the AV reader registers and consumes
`image_background`/`image_character` plus EPUBs. Because everything keys off the
shared `media_item` contract, the **bookshelf/library UI can be lifted into a
shared component** later (item contract: id, kind, titles, cover, source_paths,
has_audio).

## Status / not yet done
- Service + store + client are built and tested; **wiring into App.jsx/IngestView
  is left as the opt-in step above** so the current app is untouched.
- File streaming (`GET /media/{id}/file/{role}`) is intentionally omitted v0.1 —
  apps on the same host read `source_paths` directly; add streaming when an app
  needs remote file access over Tailscale.
