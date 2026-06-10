# Deploy (home server, RTX 5090)

All HOST work. Target layout: repo at /opt/parallel-reader.

1. `git clone repo.git.bundle /opt/parallel-reader && cd /opt/parallel-reader`
2. `python3.11 -m venv .venv && .venv/bin/pip install -e-style deps:`
   `pip install fastapi 'uvicorn[standard]' requests python-dotenv pytest`
   (+ later: fugashi unidic sentence-transformers genanki whisperx fsrs)
3. `cp .env.example .env` and fill keys; set `BUNDLES_DIR=/opt/parallel-reader/bundles`
4. PWA: `cd pwa && npm install && npm run build`; serve `pwa/dist` either via
   any static server on the Tailscale IP or add a StaticFiles mount in
   api/app.py (one-liner; left to host so CORS/base-path choices are explicit).
5. systemd: see parallel-reader-api.service (edit Tailscale IP + user).
6. Phone: install the PWA from `http://<ts-ip>:<port>`; everything except
   /ask and sync works offline afterwards.

Sanity checks: `pytest` (all green), `python3 scripts/run_mock_e2e.py`,
then `python3 scripts/run_live_analysis.py` (uses .env).
