import json
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuditLog, BackupJob, Endpoint, PatchLog, User


def _utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def collect_violations(
    session: Session, now: datetime | None = None
) -> tuple[list[dict], int, int]:
    checked_at = _utc_datetime(now or datetime.now(timezone.utc))
    today = checked_at.date()
    violations: list[dict] = []
    evaluated = 0

    for user in session.scalars(select(User)).all():
        evaluated += 1
        last_login = _utc_datetime(user.last_login)
        if user.account_status.lower() != "disabled" and last_login < checked_at - timedelta(days=30):
            violations.append(
                {
                    "id": f"user-{user.id}",
                    "category": "identity",
                    "severity": "high",
                    "title": f"Dormant account: {user.name}",
                    "description": (
                        f"{user.name} ({user.department}) has not signed in for "
                        f"{(checked_at - last_login).days} days."
                    ),
                    "resource": user.name,
                    "owner": user.department,
                    "detected_at": checked_at.isoformat(),
                }
            )

    endpoints = {
        endpoint.id: endpoint.hostname
        for endpoint in session.scalars(select(Endpoint)).all()
    }
    for patch in session.scalars(select(PatchLog)).all():
        if patch.priority.lower() != "critical":
            continue
        evaluated += 1
        if patch.status.lower() != "applied" and patch.due_date < today:
            violations.append(
                {
                    "id": f"patch-{patch.id}",
                    "category": "patch",
                    "severity": "critical",
                    "title": f"Overdue critical patch: {patch.patch_name}",
                    "description": (
                        f"{patch.patch_name} on {endpoints.get(patch.endpoint_id, 'unknown endpoint')} "
                        f"was due {patch.due_date.isoformat()}."
                    ),
                    "resource": endpoints.get(patch.endpoint_id, "Unknown endpoint"),
                    "owner": patch.patch_name,
                    "detected_at": checked_at.isoformat(),
                }
            )

    for backup in session.scalars(select(BackupJob)).all():
        evaluated += 1
        last_backup = _utc_datetime(backup.last_backup_at)
        age = checked_at - last_backup
        if backup.status.lower() != "success":
            severity = "critical"
            title = f"Backup failed: {backup.target_system}"
            description = f"The latest backup for {backup.target_system} did not complete successfully."
        elif age > timedelta(hours=48):
            severity = "high"
            title = f"Backup is overdue: {backup.target_system}"
            description = (
                f"The last successful backup for {backup.target_system} was "
                f"{age.days} days ago."
            )
        elif not backup.integrity_verified:
            severity = "high"
            title = f"Backup integrity not verified: {backup.target_system}"
            description = f"The latest backup for {backup.target_system} has not passed an integrity check."
        else:
            continue
        violations.append(
            {
                "id": f"backup-{backup.id}",
                "category": "backup",
                "severity": severity,
                "title": title,
                "description": description,
                "resource": backup.target_system,
                "owner": "Backup service",
                "detected_at": checked_at.isoformat(),
            }
        )

    score = 100 if evaluated == 0 else round(100 * (evaluated - len(violations)) / evaluated)
    return violations, score, evaluated


def run_compliance_check(
    session: Session,
    trigger: str = "manual",
    now: datetime | None = None,
) -> dict:
    checked_at = _utc_datetime(now or datetime.now(timezone.utc))
    violations, score, evaluated = collect_violations(session, checked_at)
    counts = {
        category: sum(item["category"] == category for item in violations)
        for category in ("identity", "patch", "backup")
    }
    result = {
        "compliance_score": score,
        "total_violations": len(violations),
        "counts": counts,
        "evaluated_controls": evaluated,
        "trigger": trigger,
    }
    audit = AuditLog(
        checked_at=checked_at,
        trigger=trigger,
        compliance_score=score,
        summary_json=json.dumps(result, sort_keys=True),
    )
    session.add(audit)
    session.commit()
    result["audit_id"] = audit.id
    result["checked_at"] = checked_at.isoformat()
    result["violations"] = violations
    return result
