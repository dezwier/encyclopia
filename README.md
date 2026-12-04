# Adaptive Mastery

A Flutter client and a FastAPI service for one shared knowledge graph. Sign in, look at the nodes and edges, and extend the graph. Past extend requests from every user stay on the graph.

The product contract is `docs/SPEC.md`. Architecture is in `docs/ARCHITECTURE.md`.

## Learning modules (target design)

Four layers share one graph. Trajectory and content do not talk to each other directly — they both read **learner state**, and sparse events decide what to replan or regenerate.

![Learning modules: universe, learner state, trajectory, and content](docs/images/learning-modules.jpg)

### Concrete walkthrough

| Step | What happens | Example |
|------|----------------|---------|
| Request | Focus / expand into the shared universe | Goal node: **Transformers** |
| Universe | Neighborhood already has (or grows) related topics | Embeddings, Attention, Softmax, Positional encoding, … |
| Trajectory | Planner picks a short path from known → goal | `Embeddings → Softmax → Dot-product attention → Multi-head → Transformers` |
| Learn | Generate only when the user opens a tile | Open **Attention**: 1 screen explanation, 1 worked QKV example, 1 comprehension check |
| Retain | Schedule retrieval separately from “reading” | Next day: cloze on “query vs key”; compare attention vs convolution |
| Feedback | Typed signal → patch state → maybe replan | Fail check on Attention → insert **Dot product** before it; bump Attention content to a simpler band — do **not** regenerate the whole path |

UI lenses on the same graph: **canvas** = explore universe, **path overlay / queue** = trajectory, **tile sheet** = learn + retain.

## Local API

Postgres is required. Docker Compose publishes Postgres 16 on port **5433** so it does not collide with a Postgres already listening on 5432:

```bash
docker compose up -d
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -e ".[dev]"
DATABASE_URL=postgresql+psycopg://mastery:mastery@localhost:5433/adaptive_mastery \
  .venv/bin/alembic upgrade head
ENVIRONMENT=test .venv/bin/uvicorn app.main:app --reload --port 8000
```

On this machine, Homebrew Postgres on port 5432 also works. Create `adaptive_mastery` and point `DATABASE_URL` at `postgresql+psycopg://desiredewaele@localhost:5432/adaptive_mastery`.

In another shell, from `backend`:

```bash
ENVIRONMENT=test .venv/bin/python -m app.workers
ENVIRONMENT=test .venv/bin/python -m scripts.seed
```

`make backend-test`, `make worker`, `make migrate`, and `make seed` wrap the same commands. Seed creates the empty shared graph when it is missing. The worker applies extend requests. `ENVIRONMENT=test` (what the tests use) swaps every LLM call for a built-in fake, so no OpenAI key is needed.

A real worker calls OpenAI through the shared `lfd-llm` package. Set on the API and worker:

- `OPENAI_API_KEY` (+ optional `OPENAI_MODEL=gpt-5-mini`, `OPENAI_IMAGE_MODEL=gpt-image-2.5-flare`, `OPENAI_IMAGE_QUALITY=low`)
- `LLM_DAILY_LIMIT_USD` (default 3): the daily spend cap across all users
- `LFD_USAGE_KEY` on the API, so the learnfromdata platform can chart usage and cost

See [LLM usage](#llm-usage) below.

## Flutter

```bash
cd flutter
flutter pub get
flutter analyze
flutter test
flutter run -d chrome --dart-define=API_BASE_URL=http://localhost:8000
```

The same Flutter UI is served at https://web-production-82d46b.up.railway.app. It is a release build of this client, with `API_BASE_URL` set to the API. `make deploy-web` uploads `flutter/` and Railway builds it.

Sign-in uses this app's `learnfromai` Firebase project, including the Adaptive Mastery web app. Do not reuse an Archipelago, Mesozoica, or CycleTravels Firebase app. For the Auth emulator, run the emulator and set `FIREBASE_AUTH_EMULATOR_HOST` on the API.

The API JWT is stored with `flutter_secure_storage`.

## Tests

```bash
cd backend && .venv/bin/ruff check app tests scripts && .venv/bin/pytest
cd flutter && flutter analyze && flutter test
```

Backend tests use database `adaptive_mastery_test` on local Postgres. `tests/test_alembic_empty.py` upgrades an empty `adaptive_mastery_alembic` database and checks that an old published release flattens into nodes and edges.

## Deploy

The Railway project is `adaptive-mastery` (`1e9dd5da-db31-413a-a5d6-6924ce1d04f7`) in the production environment. It has its own Postgres, API, worker, daily ranking cron, and web service. It does not share a project or variables with the other apps.

The API is at https://api-production-b1075.up.railway.app and `GET /health` returns `{"status":"ok"}`. Alembic runs once, as the API pre-deploy command. The worker and cron do not run migrations. The worker calls OpenAI through `lfd-llm`. The cron service (`python -m app.cron`, `0 6 * * *`) only enqueues ranked jobs. A new `SECRET_KEY` was generated for this project.

```bash
make deploy-api
make deploy-worker
make deploy-cron
railway ssh --service api -- python -m scripts.seed
```

`railway up` is run from `backend` with `--path-as-root`, so the image build matches `backend/Dockerfile`. The API start command is `sh -c "uvicorn app.main:app --host 0.0.0.0 --port $PORT"` because Railway does not expand `$PORT` otherwise.

## LLM usage

All LLM calls (neighborhoods, sameness, content, topic images) go to OpenAI through `lfd-llm` (`learnfromdata/shared/llm`). Each call is recorded with its feature, model, tokens and USD cost in the `lfd_llm_usage` table. Calls stop for the day once `LLM_DAILY_LIMIT_USD` is spent. The learnfromdata platform reads `GET /api/v1/internal/llm-usage` (header `X-Usage-Key: $LFD_USAGE_KEY`) and shows the charts next to Railway.

