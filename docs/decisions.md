# Decisions log (judgment calls not covered by SPEC)

- Repo lives in sandbox, mirrored to project folder + git bundle: mounted FS corrupts .git metadata.
- Python 3.10 compatibility target: sandbox has no 3.11; spec's 3.11+ re-verified on host.
