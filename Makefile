BACKEND=backend
FLUTTER=flutter
PY=$(BACKEND)/.venv/bin

.PHONY: release patch minor major beta secrets shared status promote rollback staging-refresh phone phone-prod ios android backend-install backend-test backend-run worker cron migrate seed run-app run-app-prod flutter-test flutter-analyze deploy-api deploy-worker deploy-cron hotspot-check hotspot-baseline prepush lint-fix hooks

backend-install:
	python3.13 -m venv $(BACKEND)/.venv
	$(PY)/pip install -e "$(BACKEND)[dev]"

backend-test:
	cd $(BACKEND) && .venv/bin/pytest

backend-run:
	cd $(BACKEND) && .venv/bin/uvicorn app.main:app --reload --port 8000

worker:
	cd $(BACKEND) && .venv/bin/python -m app.workers

cron:
	cd $(BACKEND) && .venv/bin/python -m app.cron

migrate:
	cd $(BACKEND) && .venv/bin/alembic upgrade head

seed:
	cd $(BACKEND) && .venv/bin/python -m scripts.seed

# Debug against the staging API (Railway environment staging, deploys development); run-app-prod: against production.
STAGING_API ?= https://api-staging-99279361.up.railway.app
run-app:
	cd $(FLUTTER) && flutter run $(if $(wildcard $(FLUTTER)/.dart_defines.json),--dart-define-from-file=.dart_defines.json) --dart-define=API_BASE_URL=$(STAGING_API)

run-app-prod:
	cd $(FLUTTER) && flutter run $(if $(wildcard $(FLUTTER)/.dart_defines.json),--dart-define-from-file=.dart_defines.json)

flutter-test:
	cd $(FLUTTER) && flutter test

flutter-analyze:
	cd $(FLUTTER) && flutter analyze

deploy-api:
	railway up backend --path-as-root --service api --environment production --detach -m "Deploy Adaptive Mastery API"

deploy-worker:
	railway up backend --path-as-root --service worker --environment production --detach -m "Deploy Adaptive Mastery worker"

deploy-cron:
	railway up backend --path-as-root --service cron --environment production --detach -m "Deploy Adaptive Mastery cron"

# Your phone and the stores: learnfromdata/shared/deploy, next to this repo.
DEPLOY ?= ../learnfromdata/shared/deploy/deploy

# In `make release ios|android` those words pick the store; they don't build.
# make phone: this checkout (development) against staging; make phone-prod: main against production.
phone ios android:
	$(if $(filter release,$(MAKECMDGOALS)),@:,cd $(FLUTTER) && $(if $(filter phone,$@),API_BASE_URL=$(STAGING_API) )$(abspath $(DEPLOY)) $@)

phone-prod:
	cd $(FLUTTER) && $(abspath $(DEPLOY)) phone-prod

# make release [patch|minor|major] [ios|android] [beta]: tag main (a beta: development) with the next version and push the tag; GitHub Actions then releases it
# (to both stores, or only the one named).
release:
	cd $(FLUTTER) && $(abspath $(DEPLOY)) bump $(filter patch minor major ios android beta,$(MAKECMDGOALS))

patch minor major beta:
	@:

# The release secrets on GitHub, from files on this Mac (learnfromdata shared/deploy/README.md).
secrets:
	cd $(FLUTTER) && $(abspath $(DEPLOY)) secrets

# Every learnfromdata package on one commit, the latest on GitHub (learnfromdata shared/deploy/README.md);
# make shared status: the commits in use.
shared:
	$(abspath $(DEPLOY)) shared $(filter status,$(MAKECMDGOALS))

# Backend to production: Railway's production environment deploys main, not development
# (learnfromdata shared/deploy/README.md). make promote: development, once its checks passed;
# make promote status: what development has that main lacks; make rollback SHA=<commit>.
promote:
	$(abspath $(DEPLOY)) promote $(filter status,$(MAKECMDGOALS))

rollback:
	$(abspath $(DEPLOY)) rollback $(SHA)

# Staging gets a scrubbed copy of production: database (backend/scripts/staging_scrub.sql runs on it), media
# bucket, then api redeploys so its migrations run on the copy (learnfromdata shared/deploy/README.md).
staging-refresh:
	RAILWAY_PROJECT=1e9dd5da-db31-413a-a5d6-6924ce1d04f7 STAGING_SCRUB=backend/scripts/staging_scrub.sql STAGING_REDEPLOY="api" \
	STAGING_MEDIA_SERVICE="api" $(abspath $(DEPLOY)) staging-refresh

status:
	@:

# File-size budget (learnfromdata shared/ci/check_hotspots.py; CI runs it too): no file past its cap,
# known big ones in hotspot_allowlist.json may not grow. After a split: make hotspot-baseline.
HOTSPOTS ?= ../learnfromdata/shared/ci/check_hotspots.py
hotspot-check:
	python3 $(HOTSPOTS)

hotspot-baseline:
	python3 $(HOTSPOTS) --baseline

# The fast part of CI before a push (learnfromdata shared/ci/prepush): file sizes and lint on what is
# committed. make hooks runs it on every git push; make lint-fix sorts imports in the working tree.
PREPUSH ?= ../learnfromdata/shared/ci/prepush
prepush:
	$(PREPUSH)

lint-fix:
	$(PREPUSH) fix

hooks:
	$(PREPUSH) install
