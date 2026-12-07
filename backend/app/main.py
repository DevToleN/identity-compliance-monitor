import csv
import io
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .compliance_engine import collect_violations, run_compliance_check
from .database import build_engine, create_session_factory, initialize_schema
from .models import AuditLog
from seed_data import seed_database


def create_app(database_url: str | None = None) -> FastAPI:
    engine = build_engine(database_url)
    session_factory = create_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        initialize_schema(engine)
        with session_factory() as session:
            seed_database(session)
            if session.scalar(select(AuditLog.id).limit(1)) is None:
                run_compliance_check(session, trigger="scheduled")
        yield
        engine.dispose()

    app = FastAPI(
        title="Infrastructure Compliance Monitor",
        version="1.0.0",
        description="Identity, patch, and backup compliance monitoring API.",
        lifespan=lifespan,
    )
    app.state.session_factory = session_factory
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(","),
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    def get_session():
        with session_factory() as session:
            yield session

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/summary")
    def summary(session: Session = Depends(get_session)):
        violations, score, evaluated = collect_violations(session)
        counts = {
            category: sum(item["category"] == category for item in violations)
            for category in ("identity", "patch", "backup")
        }
        today = datetime.now(timezone.utc).date()
        since = today - timedelta(days=6)
        audits = session.scalars(
            select(AuditLog)
            .where(AuditLog.checked_at >= datetime.combine(since, datetime.min.time(), timezone.utc))
            .order_by(AuditLog.checked_at)
        ).all()
        by_day: dict[str, AuditLog] = {}
        for audit in audits:
            by_day[audit.checked_at.date().isoformat()] = audit
        trend = [
            {
                "date": (since + timedelta(days=index)).isoformat(),
                "score": by_day[(since + timedelta(days=index)).isoformat()].compliance_score
                if (since + timedelta(days=index)).isoformat() in by_day
                else None,
            }
            for index in range(7)
        ]
        return {
            "compliance_score": score,
            "counts": counts,
            "total_violations": len(violations),
            "evaluated_controls": evaluated,
            "backup_health": max(
                0, 100 - round(100 * counts["backup"] / max(1, evaluated - counts["identity"] - counts["patch"]))
            ),
            "trend": trend,
        }

    @app.get("/api/violations")
    def violations(
        category: str | None = Query(default=None, pattern="^(identity|patch|backup)$"),
        severity: str | None = Query(default=None, pattern="^(critical|high|medium|low)$"),
        session: Session = Depends(get_session),
    ):
        items, _score, _evaluated = collect_violations(session)
        if category:
            items = [item for item in items if item["category"] == category]
        if severity:
            items = [item for item in items if item["severity"] == severity]
        return {"items": items, "total": len(items)}

    @app.post("/api/checks/run")
    def run_check(session: Session = Depends(get_session)):
        return run_compliance_check(session, trigger="manual")

    @app.get("/api/report/weekly")
    def weekly_report(
        format: str | None = Query(default=None),
        session: Session = Depends(get_session),
    ):
        if format not in (None, "csv"):
            raise HTTPException(status_code=400, detail="format must be 'csv' when specified")

        since = datetime.now(timezone.utc) - timedelta(days=7)
        audits = session.scalars(
            select(AuditLog)
            .where(AuditLog.checked_at >= since)
            .order_by(AuditLog.checked_at)
        ).all()
        latest = json.loads(audits[-1].summary_json) if audits else {
            "compliance_score": 100,
            "total_violations": 0,
            "counts": {"identity": 0, "patch": 0, "backup": 0},
        }
        score = latest["compliance_score"]
        counts = latest["counts"]
        if score >= 90:
            status_sentence = "Overall, the organization is meeting most of its routine technology safeguards."
        elif score >= 70:
            status_sentence = "Several routine technology safeguards need attention to reduce avoidable risk."
        else:
            status_sentence = "Important technology safeguards need prompt attention to protect day-to-day operations."
        summary_text = (
            f"Weekly technology safeguards report. {status_sentence} "
            f"The current compliance score is {score}%. "
            f"There are {counts.get('identity', 0)} user accounts that need review, "
            f"{counts.get('patch', 0)} overdue critical software updates, and "
            f"{counts.get('backup', 0)} backup concerns. "
            "IT should review these items with their owners and confirm they are resolved."
        )
        if format == "csv":
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["Report", "Category", "Count", "Compliance score"])
            writer.writerow(["Weekly compliance", "Identity", counts.get("identity", 0), score])
            writer.writerow(["Weekly compliance", "Critical patches", counts.get("patch", 0), score])
            writer.writerow(["Weekly compliance", "Backups", counts.get("backup", 0), score])
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": 'attachment; filename="weekly-compliance-report.csv"'},
            )
        return {
            "summary": summary_text,
            "compliance_score": score,
            "counts": counts,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "csv_url": "/api/report/weekly?format=csv",
        }

    return app


app = create_app()
