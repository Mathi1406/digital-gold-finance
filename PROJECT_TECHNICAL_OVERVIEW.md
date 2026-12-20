# Digital Gold Finance — Project Technical Overview

> **Document purpose:** Technical overview of the repository as inspected on 20 December 2026. Describes the implementation currently present in the main branch. It is not a claim of production readiness or independently completed penetration testing.

## 1. Project summary

Digital Gold Finance is a full-stack digital-gold CRM and finance-management prototype. It includes employee-facing CRM/operations capabilities and customer-facing account capabilities in one web application.

The implementation uses fictional demo data, demo gold rates and simulated payments only. It does not transfer real money or gold, connect to a live gold-price provider, or integrate a real payment gateway. It must not collect actual financial credentials or sensitive identity documents.

## 2. Architecture

### Current architecture: Modular monolith

The backend is one FastAPI application organized into API routers, models, schemas, services, permissions and shared core infrastructure. The modules are separated in code but run and deploy together.

- **Presentation:** React single-page application (SPA).
- **API/application:** FastAPI REST API under /api/v1.
- **Business logic:** Python service functions for gold transactions, payment simulation and audit logging.
- **Data access:** SQLAlchemy ORM models and sessions.
- **Persistence:** PostgreSQL by default; SQLite supported for local development through DATABASE_URL.
- **Migrations:** Alembic.
- **Local orchestration:** Docker Compose starts PostgreSQL, backend and frontend.

This is **not microservices**: modules share one backend deployment and database.

### High-level request flow

```text
Browser
  |
React + TypeScript SPA
  | Axios HTTP client / Bearer access token
FastAPI REST API (/api/v1)
  |-- Authentication and current-user resolution
  |-- Backend role / permission checks
  |-- API routers
Business services
  |-- Customer and staff workflows
  |-- Gold account and trading workflows
  |-- Orders, payments and scheme workflows
  |-- Audit / activity logging
SQLAlchemy ORM
  |
PostgreSQL (SQLite fallback for local development)
```

## 3. Technology stack

### Frontend

| Technology | Purpose |
|---|---|
| React 18 | Component-based UI |
| TypeScript | Static typing |
| Vite | Development server and build tool |
| Tailwind CSS | Utility-first styling |
| React Router | Client-side navigation |
| TanStack Query | Server-state fetching/caching |
| Axios | HTTP client |
| React Hook Form | Form state |
| Zod + resolver | Frontend schema validation |
| Recharts | Charts |
| Lucide React | Icons |
| Vitest + Testing Library | Unit/component tests |
| Playwright | Browser end-to-end tests |

### Backend

| Technology | Purpose |
|---|---|
| Python 3.12+ | Backend runtime |
| FastAPI | REST API framework |
| Uvicorn | ASGI server |
| Pydantic v2 / pydantic-settings | Validation and configuration |
| SQLAlchemy 2.x | ORM and database access |
| Alembic | Schema migrations |
| psycopg 3 | PostgreSQL driver |
| PyJWT | JWT access/refresh tokens |
| argon2-cffi | Password hashing |
| SlowAPI | Request rate limiting |
| ReportLab | PDF generation |
| Pytest + HTTPX | Backend tests / API test client |

### Database and DevOps

- PostgreSQL 16 (Docker image postgres:16-alpine).
- SQLite fallback when DATABASE_URL uses SQLite.
- Docker and Docker Compose for local multi-container setup.
- Environment variables through Pydantic Settings.
- Alembic migrations under backend/alembic.

## 4. Current business areas and roles

The repository includes API areas for authentication, customers, digital gold accounts/trading, gold rates, products, orders, payments (simulated), schemes, staff, reports and notifications.

The current role model has **five roles**:

1. **Super Admin** — full application access, including role/permission and settings administration.
2. **Admin** — broad business administration across customers, gold, products, orders, schemes and reports.
3. **Operation Staff** — operational customer, account, order and scheme workflows within assigned permissions.
4. **Finance Staff** — payment, reconciliation and finance-report permissions.
5. **Customer** — own profile, gold account, orders, payments and schemes, subject to ownership checks.

The backend defines a permission catalogue and role-to-permission mapping in backend/app/permissions/rbac.py. Effective permissions can be loaded from role/permission database relationships, with a code-defined fallback map.

Earlier project discussions considered four roles. That is a potential future requirements change, not the current repository implementation. Do not remove or merge roles until the final role model is agreed.

## 5. Security mechanisms found in source

The following controls are visible in the inspected source:

| Control | Current implementation |
|---|---|
| Password hashing | Argon2 via argon2-cffi |
| Password verification | Argon2 verification helper |
| Authentication | JWT Bearer access token |
| Refresh flow | Separate refresh token type and refresh endpoint |
| Token expiry | Configurable access and refresh lifetimes |
| Token type validation | Protected API rejects refresh tokens as access tokens |
| Current-user validation | FastAPI dependency resolves active user from database |
| RBAC | Backend role and permission dependencies |
| Customer ownership | Customer IDs are derived from authenticated customer profile in relevant list endpoints |
| Login rate limit | SlowAPI: 20 login requests per minute per remote address |
| Activity logging | Login/logout and business actions can be logged |
| Audit logging | Audit records can store action/entity and before/after state |
| CORS | Configurable allowed origins |
| Input/output validation | Pydantic schemas |
| Password change | Current password is verified before updating hash |
| Demo endpoint guard | Demo-account listing disabled outside development mode |

### Security limitations to review

These are source-inspection observations, not results of a full security audit:

1. **Browser token storage:** frontend stores access and refresh tokens in localStorage. JavaScript-accessible storage can expose tokens if an XSS issue exists. Review an HttpOnly/Secure/SameSite cookie design or another carefully reviewed token-storage approach before production.
2. **Development defaults:** .env.example contains a sample demo password and placeholder secret key. Replace all defaults with unique strong secrets; never deploy example values.
3. **CORS/deployment:** production origins must be explicitly restricted. Current Compose setup is local-development oriented.
4. **Logout/revocation:** inspected logout logs the event and frontend clears local tokens. A server-side token revocation/refresh-token rotation store was not established from inspected files; review this before production.
5. **Rate limiting:** login has an explicit 20/minute limit. Do not assume all sensitive endpoints have rate limits.
6. **Transport security:** local Compose does not configure HTTPS/TLS. Production TLS must be provided by the deployment/reverse proxy.
7. **Secrets management:** use a deployment secret manager; do not commit a real .env file.
8. **Financial integrity:** payment and gold-credit workflows need dedicated concurrency, transaction-boundary, authorization and idempotency testing before considering any real gateway.
9. **Sensitive data:** preserve the prototype boundary: no real Aadhaar/PAN or card/UPI secrets.
10. **Assurance:** this document does not claim penetration testing, formal threat modelling, dependency vulnerability scanning or regulatory certification.

## 6. Simulated payment and gold-credit flow

The payment service creates a pending payment record. Simulation services can mark it successful or failed. The success service updates associated payment/order state and can record the corresponding gold transaction. The code includes an idempotency-key lookup and a guard against marking an already successful payment successful again.

This is **simulation only**. A successful demo response does not represent a bank/UPI/card transaction. A real gateway would require provider-side signature/webhook verification, secret management, reconciliation, refund handling, failure recovery, robust idempotency and compliance review.

## 7. Repository layout

Key paths observed:

```text
digital-gold-finance/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── DigitalGold_Finance_User_Guide.docx
├── PROJECT_TECHNICAL_OVERVIEW.md
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/versions/
│   └── app/
│       ├── api/v1/       # FastAPI routers
│       ├── core/         # config, database, security
│       ├── models/       # SQLAlchemy models
│       ├── permissions/  # role/permission enforcement
│       ├── schemas/      # Pydantic schemas
│       ├── services/     # business logic
│       ├── seed/         # demo seed data
│       ├── utils/        # shared utilities
│       └── main.py
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── vite.config.ts
    ├── vitest.config.ts
    ├── playwright.config.ts
    └── src/
        ├── api/
        ├── components/
        ├── contexts/
        ├── layouts/
        ├── modules/
        ├── pages/
        ├── test/
        ├── types/
        └── utils/
```

## 8. Local setup

### Docker Compose

1. Copy .env.example to .env.
2. Replace development secrets and passwords with local-only values.
3. Run:

```bash
docker compose up --build
```

Local endpoints:

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- Swagger / OpenAPI docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

### Separate backend and frontend

Backend:

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed.run_seed
uvicorn app.main:app --reload --port 8000
```

Frontend, in another terminal:

```bash
cd frontend
npm install
npm run dev
```

Set backend DATABASE_URL and frontend VITE_API_BASE_URL for the chosen local environment.

## 9. Tests

Backend:

```bash
cd backend
python -m pytest -v
```

Frontend unit/component tests:

```bash
cd frontend
npm test
```

End-to-end tests:

```bash
cd frontend
npx playwright test
```

## 10. Demo account warning

The existing README describes seeded demo roles and a configurable demo password. Use demo accounts only locally. Do not reuse sample passwords or expose demo credentials on a public deployment.

## 11. Scope boundaries

- Prototype with fictional data and simulated transactions.
- No live gold-rate API currently connected.
- No real payment gateway currently connected.
- Current role model contains five roles.
- This document reflects the main branch inspected on 20 December 2026 and should be revised when architecture, dependencies, roles or workflows change.

## 12. Suggested review before future changes

Agree on the final business scope and four modules, the final role model (four vs. the current five), permission boundaries and data ownership, authentication token storage/revocation, payment simulation invariants, and the UI/workflow change list.

No source-code changes are implied by this overview.
