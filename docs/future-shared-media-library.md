# Future idea — shared media pool + reusable bookshelf (noted 2026-06-17)

Status: spec + opt-in implementation now exist — see **docs/spec-shared-media-index.md** and `media_index/`. Still default-OFF; not wired into the running app.

## The idea
Hunter's literature/media apps each maintain their own uploads today. He wants
them to share ONE local media pool so a file uploaded in any app is available to
all of them:

- **Parallel Reader** (this app) — JP/EN EPUB pairs → compiled bundles
- his **audiobook generator**
- his **ebook AV reader**

Shared item types: EPUBs, audiobooks, audiobook-clip collections, and assets
(backgrounds, character images).

## Sketch (not a commitment)
- A small **local DB spun up as a shared server** (the apps point at it instead
  of per-app storage). Could be a thin FastAPI/SQLite service alongside the
  existing Parallel Reader API, exposing a media index:
  `media(id, kind, title_jp, title_en, cover_ref, source_paths_json, has_audio, added_at)`.
- Apps read/write that index; uploads register there once and surface everywhere.
- A common, reusable **bookshelf/library UI component** with a stable item
  contract (id, kind, titles, cover, source paths, has_audio) so all three apps
  render the same shelf.

## Why note it here
The Parallel Reader library/upload (App.jsx, IngestView.jsx, LibraryCard.jsx) is
the natural first place this lands. When that area is next touched, design the
storage layer to point at (or sync with) a shared index rather than a private
store, and factor the library view so it can be lifted into a shared package.
