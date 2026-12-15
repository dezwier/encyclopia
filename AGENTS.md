# AGENTS.md

Adaptive Mastery is a Flutter client and a FastAPI service. Read `docs/SPEC.md` before changing the graph.

- Backend features live under `backend/app/features/<name>/`. Routers stay thin. Graph merge rules do not import FastAPI.
- There is one shared graph of nodes and edges. An extend merges new nodes and edges into that graph. Do not add a second graph, proposals, or private overlays.
- Loading UI uses `PulsePlaceholder` at the size of the finished block.
- Do not copy credentials, Firebase app ids, or Railway projects from Archipelago, Mesozoica, or CycleTravels.

## File size

Soft target **~400 lines** for production `.dart` / `.py`. Soft ceiling **~800** only for true orchestration (`graph_screen`, `GraphController`)—extract before growing further. One primary responsibility per file.

Knowledge graph layout:

```text
flutter/lib/features/knowledge_graph/
  graph_screen.dart              # orchestration only
  graph_controller.dart
  models.dart
  layout/                        # placement, geometry, title_wrap
  ui/                            # graph_view, topic_detail, search, trail, jobs, learn_sheet

backend/app/features/knowledge_graph/
  neighborhood/                  # expand, dedupe, resolve_link, subgraph
```

New UI goes under `ui/`, not into `graph_screen.dart`. Prefer the `learn_sheet` pattern (small public API + Provider). Exempt Alembic migrations and generated code.

## Account

Sign-in, the Account tab and `DELETE /account*` follow the shared spec in `learnfromdata/shared/account/SPEC.md`. Credential logic (Firebase linking, password, email) comes from the `lfd_account` package; `AuthController` is its `AccountBackend`. Change behaviour in the spec and package first, not here.

## App Check

Firebase App Check comes from the shared `lfd_app_check` (app: `LfdAppCheck.activate()` in `main.dart`, the token on every `ApiClient` request) and `lfd-app-check` (API middleware in `app/main.py`); see `learnfromdata/shared/app_check/SPEC.md`. It only counts requests (search `App Check` in the API logs): the web build sends no token, so no path is enforced while it calls the same API.

## Before a push

`make hooks` once per clone: every `git push` then checks file sizes and lint as CI runs them (`make prepush`; `make lint-fix` sorts the imports; learnfromdata `shared/ci/SPEC.md`). It does not run the tests: before pushing backend changes, run `make backend-test` and push only when it passes.

## Release

`make release` tags what `main` holds on GitHub with the next version and build number and pushes the tag (nothing is committed; `version:` in `flutter/pubspec.yaml` is only a floor); the tag makes GitHub Actions build both apps and release them: Android to everyone at once, iOS submitted for review and released when approved. `make release beta` tags `development` and goes to TestFlight and Play internal testing only; `minor` and `major` pick the version part; `ios` or `android` releases to that store only. Write the "What's new" text in `store/release_notes.txt` before releasing. Work lands on `development`. Pushes to it never release by themselves, and never reach the backend users talk to: Railway's production environment deploys `main`, which `make promote` moves to `development` once its CI passed (`make promote status`: what's waiting; `make rollback SHA=<commit>`). Promote the backend before releasing an app that needs it. Railway's **staging** environment deploys `development` (https://api-staging-99279361.up.railway.app): its own empty Postgres, media on its own disk instead of the R2 bucket, Sentry environment `staging`. `make run-app` debugs against staging, `make run-app-prod` against production; `make phone` and `make release beta` (TestFlight, Play internal testing) build against staging too, so you and the testers try `development`; `make phone-prod`, `make release`, `make ios` and `make android` build against production. `make secrets` sets the release secrets on GitHub from files on this Mac.

`make phone` puts a release build of this checkout (against staging) on the connected phone, `make phone-prod` one of `main` (against production, what users have); `make ios` and `make android` build for the stores locally. All of it runs the shared module in learnfromdata (`shared/deploy/`, see its README), which needs this repo checked out next to `learnfromdata`. Encyclopia has no build-time keys; if it gets one, put it in `flutter/.dart_defines.json` (gitignored) and list it in a committed `flutter/.dart_defines.json.example`. Don't add per-app build, run or release scripts.
