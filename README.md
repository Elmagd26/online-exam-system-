# ☕ ExamFlow — Online Examination System

A full-stack online examination platform built with **FastAPI** (Python), **SQLite**, **Redis**, and a vanilla HTML/CSS/JS frontend. Supports role-based access control, timed exams, automatic grading, structured logging, and a Prometheus + Grafana monitoring stack.

---

## 📋 Table of Contents
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Setup Instructions](#setup-instructions)
- [API Documentation](#api-documentation)
- [Monitoring](#monitoring)
- [Team Members](#team-members)

---

## ✨ Features

| Feature | Description |
|---|---|
| JWT Authentication | Secure login with role-based access (Admin / Student) |
| Exam Management | Create, update, delete exams and questions |
| Timed Exams | Server-side enforcement of exam duration |
| Auto Grading | Objective question grading on submission |
| Results & Analytics | Score storage, retrieval, and exam analytics |
| Redis Caching | Cache-Aside pattern for exam lists, details, questions |
| Structured Logging | loguru — DEBUG/INFO/WARNING/ERROR to console & files |
| Prometheus Metrics | Request count, response time, error rate, auth events |
| Grafana Dashboard | Pre-configured dashboard for all API metrics |
| Custom Dashboard | HTML dashboard at `/dashboard` with live log viewer |
| Docker Support | Full docker-compose stack (API + Redis + Prometheus + Grafana) |
| Frontend | Vanilla HTML/CSS/JS with coffee theme |

---

## 🛠 Tech Stack

- **Backend:** FastAPI 0.135, Python 3.11+
- **Database:** SQLite (via SQLAlchemy 2.0)
- **Cache:** Redis 7 (Cache-Aside Pattern)
- **Auth:** JWT (python-jose) + bcrypt
- **Logging:** loguru
- **Monitoring:** Prometheus + Grafana
- **Testing:** pytest + FastAPI TestClient
- **Containerization:** Docker + docker-compose

---

## 📁 Project Structure

```
online_exam_system/
├── app/
│   ├── main.py              # FastAPI app + middleware + monitoring dashboard
│   ├── config.py            # JWT + password hashing + env vars
│   ├── database.py          # SQLAlchemy engine + DeclarativeBase
│   ├── cache.py             # Redis Cache-Aside helpers
│   ├── logger.py            # loguru configuration (3 log files)
│   ├── monitoring.py        # Prometheus metrics + request logging middleware
│   ├── models/models.py     # SQLAlchemy models
│   ├── schemas/schemas.py   # Pydantic schemas
│   ├── services/auth_service.py  # JWT dependencies
│   └── routes/
│       ├── auth.py          # Register / Login / Me
│       ├── users.py         # User management (admin)
│       ├── exams.py         # Exam + Question CRUD
│       └── results.py       # Submit / Results / Analytics
├── tests/
│   └── test_api.py          # 19 pytest tests
├── monitoring/
│   ├── prometheus.yml       # Prometheus scrape config
│   └── grafana/             # Grafana datasource + dashboard JSON
├── frontend/
│   └── index.html           # Vanilla JS frontend (coffee theme)
├── logs/                    # Auto-created: app.log, errors.log, auth.log
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## 🚀 Setup Instructions

### Option 1 — Local Development

**Prerequisites:** Python 3.11+, Redis (optional — app works without it)

```bash
# 1. Clone the repository
git clone https://github.com/YOUR_USERNAME/online-exam-system.git
cd online-exam-system

# 2. Create virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) Start Redis
redis-server

# 5. Run the server
uvicorn app.main:app --reload

# 6. Run tests
pytest tests/test_api.py -v
```

**Default superadmin credentials:**
```
username: superadmin
password: Admin@1234
```

### Option 2 — Docker (Full Stack)

```bash
# Starts: API + Redis + Prometheus + Grafana
docker-compose up --build

# Run in background
docker-compose up -d
```

**Service URLs:**
| Service | URL |
|---|---|
| API | http://localhost:8000 |
| Swagger Docs | http://localhost:8000/docs |
| Monitoring Dashboard | http://localhost:8000/dashboard |
| Prometheus Metrics | http://localhost:8000/metrics |
| Prometheus UI | http://localhost:9090 |
| Grafana | http://localhost:3000 (admin/admin) |
| Frontend | Open `frontend/index.html` in browser |

---

## 📡 API Documentation

Full interactive docs at **http://localhost:8000/docs**

### Key Endpoints

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/auth/register` | Public | Register as student |
| POST | `/auth/login` | Public | Login → JWT token |
| GET | `/auth/me` | Any | Current user info |
| GET | `/exams/` | Any | List exams |
| POST | `/exams/` | Admin | Create exam |
| DELETE | `/exams/{id}` | Admin | Delete exam |
| POST | `/exams/{id}/questions` | Admin | Add question |
| POST | `/results/start/{exam_id}` | Student | Start exam (registers timer) |
| POST | `/results/submit/{exam_id}` | Student | Submit answers |
| GET | `/results/my` | Student | My results |
| GET | `/results/all` | Admin | All results |
| GET | `/results/analytics/{id}` | Admin | Exam analytics |
| GET | `/users/` | Admin | List all users |
| PUT | `/users/{id}/role` | Admin | Promote/demote user |
| GET | `/metrics` | Public | Prometheus metrics |
| GET | `/dashboard` | Public | Monitoring dashboard |

---

## 📊 Monitoring

### Logging
Three log files are created automatically in `logs/`:

| File | Content |
|---|---|
| `logs/app.log` | All logs (DEBUG+) — API requests, CRUD, cache |
| `logs/errors.log` | ERROR+ only |
| `logs/auth.log` | Auth events (login, register, failures) |

### Prometheus Metrics
Available at `/metrics`:

| Metric | Type | Description |
|---|---|---|
| `http_requests_total` | Counter | Total requests by method/endpoint/status |
| `http_request_duration_seconds` | Histogram | Response time distribution |
| `http_active_requests` | Gauge | Currently in-flight requests |
| `http_errors_total` | Counter | 4xx/5xx errors |
| `auth_events_total` | Counter | login_success/login_failure/register |
| `cache_hits_total` | Counter | Redis cache hits |
| `cache_misses_total` | Counter | Redis cache misses |

### Grafana
Connect at `http://localhost:3000` (admin/admin).
Pre-configured dashboard **"ExamFlow API Dashboard"** shows all metrics above.

---

## 🧪 Running Tests

```bash
pytest tests/test_api.py -v
```

**19 tests covering:**
- Authentication (register, login, token validation)
- Role-based access control (403/401)
- Superadmin seeding
- Exam CRUD (create, read, protected delete)
- Question management
- Exam start + submission flow
- Business logic (prevent resubmit, wrong answers = 0 score)
- Analytics endpoint
- Validation error handler (422)

---

## 👥 Team Members

| Name | Role | Contributions |
|---|---|---|
| **Abdallah Adel** | Team Lead / Backend | FastAPI setup, JWT auth, exam & results logic, Redis caching, Prometheus monitoring |
| **[Member 2]** | Backend Developer | Database models, SQLAlchemy schemas, CRUD routes |
| **[Member 3]** | Backend / Testing | pytest test suite, error handling, API validation |
| **[Member 4]** | Frontend Developer | HTML/CSS/JS frontend, coffee theme UI |
| **[Member 5]** | DevOps | Docker setup, docker-compose, Grafana dashboards |
| **[Member 6]** | Documentation | README, API docs, Git workflow management |

---

## 🌿 Git Branching Strategy

```
main          ← stable production releases
develop       ← integration branch
├── feature/jwt-auth
├── feature/exam-management
├── feature/redis-caching
├── feature/logging-monitoring
├── feature/frontend
└── feature/docker-setup
```

**Workflow:**
1. Branch from `develop` → `feature/your-feature`
2. Open PR → `develop` with meaningful description
3. Review + merge
4. Periodic PR from `develop` → `main` for releases

---

## 📄 License

MIT License — free to use for educational purposes.
