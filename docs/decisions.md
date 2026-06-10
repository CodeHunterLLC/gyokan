# Decisions log (judgment calls not covered by SPEC)

- Repo lives in sandbox, mirrored to project folder + git bundle: mounted FS corrupts .git metadata.
- Python 3.10 compatibility target: sandbox has no 3.11; spec's 3.11+ re-verified on host.
- All network egress blocked in sandbox: stdlib-first implementation; pytest-style tests + minimal local runner; FastAPI app code isolated from testable services; npm build deferred to host.
- EPUB I/O via stdlib zipfile + lxml instead of ebooklib (spec lists ebooklib as "e.g."; sandbox can't install it; zipfile+lxml is dependency-free and sufficient).
- No real .env requested from owner: sandbox cannot reach any API, keys would be unusable; host fills .env from .env.example.
- Validation: hand-rolled schema validator (pure stdlib) instead of pydantic/jsonschema (uninstallable here); swap-friendly.
