# TeklifOS

TeklifOS is a full-stack service-management prototype for repair businesses. It
covers the workflow from customer intake and device photos to quotation,
appointment selection, work-order tracking and dashboard reporting.

The application was derived from the EsnafOS foundation, but its domain model
and user journeys are centred on technical-service operations. The main design
goal is traceability: a quote must be tied to an intake record, accepted work
must follow valid state transitions, and dashboard figures must be calculated
from tenant-scoped records rather than hard-coded counters.

## Core workflow

1. A customer submits contact, device and fault information.
2. Uploaded photos are checked for usable sharpness and lighting.
3. The backend matches the request against the service catalogue and produces
   an estimated price and duration.
4. Available appointment alternatives are calculated without overlapping
   existing bookings.
5. Once accepted, the request becomes a work order governed by explicit state
   transition rules.
6. Service staff manage the queue and review realised and estimated metrics on
   the dashboard.

Supported work-order states include `REQUESTED`, `ESTIMATED`, `ACCEPTED`,
`IN_PROGRESS`, `WAITING_FOR_PART`, `COMPLETED` and `CANCELLED`. Invalid
transitions are rejected by the service layer.

## Architecture

```text
Expo / React Native client
          |
          v
FastAPI routers and schemas
          |
          +---- customer intake and portal
          +---- catalogue and quotation services
          +---- appointment availability
          +---- work-order state machine
          +---- dashboard metrics
          +---- photo-quality service integration
          |
          v
SQLModel + Alembic ---- SQLite / PostgreSQL
```

Tenant identity is applied at the persistence and service boundaries. Demo data
is seeded through an idempotent command and reads its password from the
`TEKLIFOS_DEMO_PASSWORD` environment variable; credentials are not embedded in
source files.

## Repository layout

```text
ekip-calismalari/eren/
  backend/
    migrations/                    Alembic revisions
    scripts/                       Demo and maintenance commands
    src/esnafos_backend/teklifos/  Domain models, routers and services
    tests/                         API and service regression tests
  app/client/
    src/api/                       Typed API client and shared contracts
    src/features/customer/         Intake and customer tracking flows
    src/features/service/          Dashboard, pool and work-order screens
  integration/                     Backend/CV contracts and live smoke flows
ekip-calismalari/ethem/computer-vision/
                                    Photo-quality service
.github/workflows/quality.yml       CI pipeline
```

Personal journals, presentation-generation helpers, binary backups and internal
planning reports are deliberately kept outside the public Git tree.

## Technology

- Python 3.10+, FastAPI, Pydantic and SQLModel
- Alembic migrations with SQLite and PostgreSQL support
- React Native, Expo and TypeScript
- Pillow-based photo-quality analysis
- `unittest`, Node's test runner, Ruff, Bandit and GitHub Actions

## Backend setup

```powershell
cd ekip-calismalari\eren\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -e ".[test]"
python -m pip install -e "..\optimization[test]"
python -m pip install -e "..\..\ethem\computer-vision[test]"

fastapi dev src/esnafos_backend/main.py
```

Swagger UI is available at `http://127.0.0.1:8000/docs`.

## Client setup

```powershell
cd ekip-calismalari\eren\app\client
npm ci
npm run web
```

The same client can be exported for Android and iOS through Expo. Native bundle
generation is part of CI, but physical-device behaviour must still be validated
on real hardware before a release.

## Demo data

Set a local password and run the seed command from the backend environment:

```powershell
$env:TEKLIFOS_DEMO_PASSWORD = "your-local-demo-password"
python scripts\seed_teklifos_demo.py
```

The command is repeatable and does not require a credential in the repository.

## Verification

```powershell
# Backend tests
cd ekip-calismalari\eren\backend
python -m unittest discover -s tests -v

# Client checks
cd ..\app\client
npm run lint
npm run typecheck
npm test
npm run build:web
```

CI additionally runs the Python suites across supported versions, checks
PostgreSQL migrations, audits dependencies, scans the tree for secrets and
exports Android/iOS Hermes bundles.

## Scope and limitations

TeklifOS is an MVP and portfolio project. It demonstrates the complete business
flow and its failure states, but a production rollout would still need managed
observability, deployment automation, operational backups and physical-device
acceptance testing. Live PostgreSQL and mobile hardware validation should not be
inferred from local SQLite or bundle-export results.

## License

Released under the MIT License. See [LICENSE](LICENSE).
