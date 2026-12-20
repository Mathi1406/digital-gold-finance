# Aurelia Gold CRM — Enterprise Digital Gold CRM & Finance Management System

A full-stack enterprise Digital Gold CRM & Finance Management System prototype built with **React + TypeScript + Tailwind CSS + Recharts** on the frontend, **Python + FastAPI + SQLAlchemy 2.0 + Alembic** on the backend, and **PostgreSQL** (with Docker Compose support and SQLite local-dev fallback).

> **IMPORTANT PRODUCTION-READINESS BOUNDARY**
> This is a functional enterprise prototype using **fictional Indian demo data**, **fictional DEMO gold rates**, and **simulated payments only**.
> - No actual money or physical/digital gold is transferred.
> - No live gold pricing API or real payment gateway is connected.
> - No real Aadhaar, PAN, card numbers, UPI PINs, banking passwords, or OTPs are collected or verified.
> - Before commercial deployment, appropriate legal, financial, security, privacy, KYC/AML, and regulatory reviews must be completed.

---

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, React Hook Form, Zod, Recharts, Lucide React, Axios, Vitest, Playwright
- **Backend**: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PyJWT, Argon2 (`argon2-cffi`), SlowAPI rate limiting, Pytest
- **Database**: PostgreSQL 16 (via `docker-compose.yml` or local PostgreSQL; SQLite fallback supported via `DATABASE_URL` for local offline testing)

---

## Demo Login Credentials

All seeded demo accounts share the configurable password `Demo@1234` (configured via `DEMO_USER_PASSWORD` in `.env`) and are also selectable on the development login page:

| Role | Email | Access Scope |
| --- | --- | --- |
| **Super Admin** | `admin@demo.com` | Full application, RBAC, staff, settings, all reports |
| **Admin** | `manager@demo.com` | Customers, gold accounts, rates, products, orders, schemes, reports |
| **Operation Staff** | `operations@demo.com` | Customer registration/profiles, gold account viewing, orders, scheme enrolment |
| **Finance Staff** | `finance@demo.com` | Payments, simulated settlement, reconciliation, financial reports |
| **Customer** | `customer@demo.com` | Own profile, own gold accounts, own orders, own payments, own schemes only |

---

## Quick Start (Docker Compose — PostgreSQL + Backend + Frontend)

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- Swagger OpenAPI Docs: `http://localhost:8000/docs`

---

## Local Development Setup (Without Docker)

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt

# Configure backend/.env (PostgreSQL or sqlite:///./digital_gold_dev.db)
alembic upgrade head
python -m app.seed.run_seed
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

---

## Running Tests

### Backend (Pytest)
```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
```

### Frontend Unit & Component Tests (Vitest)
```bash
cd frontend
npm test
```

### End-to-End Tests (Playwright)
Start both backend (`8000`) and frontend (`5173`), then run:
```bash
cd frontend
npx playwright test
```
