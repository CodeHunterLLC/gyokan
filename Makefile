# Convenience targets — sandbox + host. `make help` lists them.
PY ?= python3
export PYTHONPATH := src

help:           ## list targets
	@grep -E '^[a-z-]+:.*##' Makefile | sed 's/:.*##/  —/'

test:           ## run the test suite (pytest if present, else bundled runner)
	@$(PY) -c "import pytest" 2>/dev/null && $(PY) -m pytest -q \
		|| $(PY) scripts/runtests.py

e2e:            ## compile synthetic book (mock analysis) + run both evals
	$(PY) scripts/run_mock_e2e.py

checklist:      ## host doctor: what's missing + exact next commands
	$(PY) scripts/host_checklist.py

compile-synth:  ## compile the synthetic book into out/synthetic.sqlite
	$(PY) -m parallel_reader compile \
		--jp testdata/synthetic/book_jp.epub \
		--en testdata/synthetic/book_en.epub \
		-o out/synthetic.sqlite \
		--lexicon testdata/synthetic/lexicon.json \
		--jmdict testdata/synthetic/mini_jmdict.xml --no-analysis

doctor:         ## integrity-check a bundle: make doctor BUNDLE=path.sqlite
	$(PY) -m parallel_reader doctor $(BUNDLE)

fixtures:       ## regenerate synthetic + hostile fixtures after edits
	$(PY) scripts/build_synthetic.py
	$(PY) scripts/build_hostile_epubs.py

fetch-data:     ## HOST: download JMdict, install UniDic
	$(PY) scripts/fetch_data.py

serve:          ## HOST: run the API (reads .env)
	uvicorn parallel_reader.api.app:app --app-dir src --port 8500

pwa-build:      ## HOST: install/test/build the PWA
	cd pwa && npm install && npm test && npm run build

micro:          ## build 2-sentence EPUB pair + compile to bundles/micro.sqlite
	$(PY) scripts/run_micro_demo.py

micro-serve:    ## micro book + API+PWA at :8500
	$(PY) scripts/run_micro_demo.py --serve

live-analysis:  ## HOST: live Gemini run on the synthetic book + evals
	$(PY) scripts/run_live_analysis.py

.PHONY: help test e2e checklist compile-synth doctor fixtures fetch-data \
	serve pwa-build micro micro-serve live-analysis
