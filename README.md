# vybe-backend

FastAPI service powering Vybe's emotional-arc music discovery. Integrates the
Spotify Web API and Anthropic Claude.

## Local setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Running tests

Install dev dependencies (adds pytest + respx + testcontainers):

```bash
pip install -r requirements-dev.txt
```

Run the full suite (Docker required for integration + e2e tests, which spin up
Postgres via testcontainers):

```bash
pytest
```

Run only the fast unit tests (no Docker, no network):

```bash
pytest tests/unit
```

Run with coverage:

```bash
pytest --cov=app --cov-report=term-missing
```

Test layout:

- `tests/unit/` — pure logic, mocked external HTTP, fast
- `tests/integration/` — real Postgres, mocked Spotify/Claude
- `tests/e2e/` — end-to-end happy paths through FastAPI + DB + mocked externals
- `tests/fixtures/` — recorded Spotify and Claude payloads

Integration and e2e tests are marked with `@pytest.mark.integration`; they are
automatically skipped when Docker is unavailable.
