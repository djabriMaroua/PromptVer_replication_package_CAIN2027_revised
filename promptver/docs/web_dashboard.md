# Web Dashboard

## If `pvt: command not found`

The `pvt` / `pv` commands exist only after installing the package, or via the repo script:

```bash
cd prompt-versioning-tool
python3 -m pip install -e .    # installs `pvt` onto your PATH (can take a while — downloads ML deps)

# No install — use the bundled launcher (or PYTHONPATH):
./scripts/pvt serve -r /path/to/pv-test-repo --open
# equivalent:
PYTHONPATH=. python3 -m interfaces.cli.main serve -r /path/to/pv-test-repo --open
```

The web UI is a FastAPI app. Run the server **from the tool repo** (`prompt-versioning-tool/`), but point the UI at the **prompts/test repo** (e.g. `pv-test-repo`) so diff, graph, and commits use the right Git tree:

```bash
cd prompt-versioning-tool
pvt serve -r /path/to/pv-test-repo --open
# or relative:
pvt serve -r ../pv-test-repo --open
```

This sets `PV_WEB_REPO` for the process. You can also put `PV_WEB_REPO=/path/to/pv-test-repo` in `.env`.

Plain `pvt serve` uses the current working directory as the default repo (if it is a Git checkout).

```bash
uvicorn interfaces.web.app:create_app --factory --host 0.0.0.0 --port 8000
# With uvicorn, export PV_WEB_REPO first if the cwd is not your prompts repo.
```

Optional: open `http://127.0.0.1:8000/?repo=/path/to/pv-test-repo` to force the browser client to pass `repo=` on every API call (overrides for that session).

## Routes

- Dashboard: overview and risk
- Prompts: list, detail, edit
- Version graph: visualization
- Diff: side-by-side semantic diff
- Merge: interactive merge
- Tests: run and view results
- Settings: configuration

## API

All API routes are under `/api/`. See [API Reference](api_reference.md).
