# Development Testing Workflow (Phase A)

Production Docker images (`Dockerfile`) intentionally install only `requirements.txt` and **do not** include `pytest`, `httpx`, or `ruff`. Development and test runs use separate `Dockerfile.dev` images and `docker-compose.test.yml` (dedicated Compose project `civicbridge-test`), running as the non-root `civicbridge` user with `network_mode: "none"` (no exposed ports, no shared DB networks, no risk of mutating live databases or affecting production containers).

## Prerequisites

- Docker Desktop running (`desktop-linux` context).
- Run all commands from the repository root in PowerShell.

## 1. Build the Development Test Images

```powershell
docker compose -f docker-compose.test.yml build
```

## 2. Run Citizen Portal Tests

```powershell
docker compose -f docker-compose.test.yml run --rm citizen-portal-test
```

## 3. Run Scholarship Services Tests

```powershell
docker compose -f docker-compose.test.yml run --rm scholarship-services-test
```

## 4. Run Both Test Suites

```powershell
docker compose -f docker-compose.test.yml run --rm citizen-portal-test; if ($LASTEXITCODE -eq 0) { docker compose -f docker-compose.test.yml run --rm scholarship-services-test }
```

## 5. Clean Up Development-Only Containers and Images

Test runs use `--rm`, so containers are removed automatically on exit. To remove any leftover test containers and dev-test images (isolated under project `civicbridge-test`):

```powershell
docker compose -f docker-compose.test.yml down --rmi local
```

*(Does not affect `docker-compose.yml` production containers, networks, or database volumes.)*

## Optional: Local Virtual Environment Workflow

From either backend directory (`apps/citizen-portal/backend` or `apps/scholarship-services/backend`):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -v
```

`tests/conftest.py` resolves `shared/` automatically in both the monorepo layout and the container `/app` layout.
