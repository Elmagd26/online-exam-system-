import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.logger import logger
from app.monitoring import RequestLoggingMiddleware, metrics_response
from app.database import engine, Base, SessionLocal
from app.models import models  # ensure models are registered
from app.models.models import User
from app.config import hash_password
from app.routes import auth, users, exams, results

# ── Create log dir & tables ───────────────────────────────────────────────────
os.makedirs("logs", exist_ok=True)
Base.metadata.create_all(bind=engine)
logger.info("Database tables created / verified")

# ── Seed superadmin on first run ──────────────────────────────────────────────
SUPERADMIN_USERNAME = "superadmin"
SUPERADMIN_PASSWORD = "Admin@1234"
SUPERADMIN_EMAIL    = "superadmin@examflow.com"

def seed_superadmin():
    db = SessionLocal()
    try:
        exists = db.query(User).filter(User.username == SUPERADMIN_USERNAME).first()
        if not exists:
            admin = User(
                username=SUPERADMIN_USERNAME,
                email=SUPERADMIN_EMAIL,
                hashed_password=hash_password(SUPERADMIN_PASSWORD),
                role="admin",
            )
            db.add(admin)
            db.commit()
            logger.info(f"AUTH | Superadmin created → username: {SUPERADMIN_USERNAME}")
        else:
            logger.info("AUTH | Superadmin already exists, skipping seed")
    finally:
        db.close()

seed_superadmin()

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Online Examination System",
    description="A backend system for conducting and managing online examinations.",
    version="1.0.0",
)

# ── Middleware (order matters — outermost first) ───────────────────────────────
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Custom validation error handler ───────────────────────────────────────────
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        field = " → ".join(str(x) for x in error["loc"] if x != "body")
        errors.append({"field": field, "message": error["msg"]})
    logger.warning(f"Validation error on {request.method} {request.url.path}: {errors}")
    return JSONResponse(
        status_code=422,
        content={"detail": "Validation failed", "errors": errors},
    )

# ── Prometheus metrics endpoint ───────────────────────────────────────────────
@app.get("/metrics", include_in_schema=False)
async def prometheus_metrics():
    return metrics_response()

# ── Monitoring dashboard (custom HTML) ───────────────────────────────────────
@app.get("/dashboard", include_in_schema=False)
async def monitoring_dashboard():
    from fastapi.responses import HTMLResponse
    from app.cache import get_redis
    import json, datetime

    r = get_redis()
    redis_status = "✅ Connected" if r else "❌ Disconnected"

    # Read last 50 lines from log file
    log_lines = []
    try:
        with open("logs/app.log", "r") as f:
            log_lines = f.readlines()[-50:]
    except Exception:
        log_lines = ["Log file not found yet."]

    logs_html = "".join(
        f'<div class="log-line {"error" if "ERROR" in l else "warn" if "WARNING" in l else ""}">{l.strip()}</div>'
        for l in reversed(log_lines)
    )

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8"/>
<meta http-equiv="refresh" content="10"/>
<title>ExamFlow — Monitoring Dashboard</title>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ font-family:'Segoe UI',sans-serif; background:#0f1117; color:#e2e8f0; }}
  .header {{ background:#1a1f2e; padding:20px 32px; border-bottom:1px solid #2d3748; display:flex; justify-content:space-between; align-items:center; }}
  .header h1 {{ font-size:20px; color:#f6ad55; }}
  .header .sub {{ font-size:12px; color:#718096; }}
  .grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:16px; padding:24px; }}
  .card {{ background:#1a1f2e; border:1px solid #2d3748; border-radius:10px; padding:20px; }}
  .card .label {{ font-size:11px; color:#718096; text-transform:uppercase; letter-spacing:.08em; margin-bottom:8px; }}
  .card .val {{ font-size:28px; font-weight:700; color:#f6ad55; }}
  .card .sub {{ font-size:12px; color:#4a5568; margin-top:4px; }}
  .section {{ margin:0 24px 24px; background:#1a1f2e; border:1px solid #2d3748; border-radius:10px; padding:20px; }}
  .section h2 {{ font-size:14px; color:#a0aec0; margin-bottom:16px; }}
  .log-line {{ font-family:monospace; font-size:12px; padding:3px 0; border-bottom:1px solid #2d3748; color:#a0aec0; }}
  .log-line.error {{ color:#fc8181; }}
  .log-line.warn  {{ color:#f6ad55; }}
  .badge {{ display:inline-block; padding:3px 10px; border-radius:20px; font-size:11px; font-weight:700; }}
  .badge.green {{ background:rgba(72,187,120,.15); color:#68d391; }}
  .badge.red   {{ background:rgba(252,129,129,.15); color:#fc8181; }}
  .metrics-link {{ display:inline-block; margin-top:8px; color:#63b3ed; font-size:12px; text-decoration:none; }}
</style>
</head>
<body>
<div class="header">
  <div><h1>☕ ExamFlow — Monitoring Dashboard</h1><div class="sub">Auto-refreshes every 10 seconds</div></div>
  <div>
    <span class="badge {'green' if '✅' in redis_status else 'red'}">{redis_status}</span>
    &nbsp;
    <span style="font-size:12px;color:#718096">{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</span>
  </div>
</div>

<div class="grid">
  <div class="card"><div class="label">Prometheus</div><div class="val" style="font-size:14px">Active</div><div class="sub"><a class="metrics-link" href="/metrics">/metrics endpoint →</a></div></div>
  <div class="card"><div class="label">Log Files</div><div class="val" style="font-size:14px">3 Files</div><div class="sub">app.log · errors.log · auth.log</div></div>
  <div class="card"><div class="label">Redis Cache</div><div class="val" style="font-size:14px">{'Online' if '✅' in redis_status else 'Offline'}</div><div class="sub">Cache-Aside Pattern</div></div>
  <div class="card"><div class="label">API Docs</div><div class="val" style="font-size:14px">Swagger</div><div class="sub"><a class="metrics-link" href="/docs">/docs →</a></div></div>
</div>

<div class="section">
  <h2>📋 Recent Logs (last 50 lines — newest first)</h2>
  <div style="max-height:500px;overflow-y:auto">{logs_html}</div>
</div>

<div class="section">
  <h2>📊 Grafana Integration</h2>
  <p style="font-size:13px;color:#718096">
    Prometheus metrics available at <a class="metrics-link" href="/metrics">/metrics</a>.
    Connect Grafana → Add datasource → Prometheus → URL: <code style="color:#f6ad55">http://localhost:8000/metrics</code><br/>
    Or run the full stack: <code style="color:#f6ad55">docker-compose up</code> — Grafana available at <code style="color:#f6ad55">http://localhost:3000</code>
  </p>
</div>
</body>
</html>"""
    return HTMLResponse(html)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(exams.router)
app.include_router(results.router)

@app.get("/", tags=["Root"])
def root():
    logger.debug("Root endpoint hit")
    return {"message": "Online Examination System API", "docs": "/docs", "dashboard": "/dashboard", "metrics": "/metrics"}
