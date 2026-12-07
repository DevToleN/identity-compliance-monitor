from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.compliance_engine import collect_violations, run_compliance_check
from app.database import Base, initialize_schema
from app.models import AuditLog, BackupJob, Endpoint, PatchLog, User


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    initialize_schema(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_compliance_rules_flag_dormant_users_overdue_critical_patches_and_backups():
    session = make_session()
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    endpoint = Endpoint(
        hostname="ICT-TEST-01",
        owner="ICT Team",
        os_version="Windows 11",
        last_seen=now,
    )
    session.add(endpoint)
    session.flush()
    session.add_all(
        [
            User(
                name="Dormant User",
                department="Finance",
                role="Analyst",
                last_login=now - timedelta(days=31),
                account_status="active",
            ),
            User(
                name="Disabled User",
                department="HR",
                role="Officer",
                last_login=now - timedelta(days=90),
                account_status="disabled",
            ),
            PatchLog(
                endpoint_id=endpoint.id,
                patch_name="Critical security patch",
                status="pending",
                due_date=now.date() - timedelta(days=1),
                priority="critical",
            ),
            PatchLog(
                endpoint_id=endpoint.id,
                patch_name="Routine browser update",
                status="pending",
                due_date=now.date() - timedelta(days=10),
                priority="medium",
            ),
            BackupJob(
                target_system="Healthy backup",
                last_backup_at=now - timedelta(hours=12),
                status="success",
                integrity_verified=True,
            ),
            BackupJob(
                target_system="Failed backup",
                last_backup_at=now - timedelta(hours=4),
                status="failed",
                integrity_verified=False,
            ),
            BackupJob(
                target_system="Stale backup",
                last_backup_at=now - timedelta(hours=49),
                status="success",
                integrity_verified=True,
            ),
            BackupJob(
                target_system="Unverified backup",
                last_backup_at=now - timedelta(hours=2),
                status="success",
                integrity_verified=False,
            ),
        ]
    )
    session.commit()

    violations, score, evaluated = collect_violations(session, now)
    assert {item["resource"] for item in violations} == {
        "Dormant User",
        "ICT-TEST-01",
        "Failed backup",
        "Stale backup",
        "Unverified backup",
    }
    assert score == 29
    assert evaluated == 7
    session.close()


def test_run_check_records_immutable_audit_snapshot():
    session = make_session()
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)

    result = run_compliance_check(session, trigger="manual", now=now)

    assert result["compliance_score"] == 100
    assert result["audit_id"] == 1
    assert session.scalar(select(AuditLog).where(AuditLog.id == 1)).trigger == "manual"
    try:
        session.execute(
            AuditLog.__table__.update().values(compliance_score=0)
        )
        session.commit()
        assert False, "SQLite trigger should reject audit log updates"
    except Exception as error:
        session.rollback()
        assert "immutable" in str(error)
    session.close()


def test_policy_thresholds_are_strictly_greater_than_the_cutoffs():
    session = make_session()
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    endpoint = Endpoint(
        hostname="ICT-BOUNDARY-01",
        owner="ICT Team",
        os_version="Windows 11",
        last_seen=now,
    )
    session.add(endpoint)
    session.flush()
    session.add_all(
        [
            User(
                name="Recently Active",
                department="Operations",
                role="Coordinator",
                last_login=now - timedelta(days=30),
                account_status="active",
            ),
            PatchLog(
                endpoint_id=endpoint.id,
                patch_name="Critical patch due today",
                status="pending",
                due_date=now.date(),
                priority="critical",
            ),
            BackupJob(
                target_system="Backup at exact cutoff",
                last_backup_at=now - timedelta(hours=48),
                status="success",
                integrity_verified=True,
            ),
        ]
    )
    session.commit()

    violations, score, evaluated = collect_violations(session, now)

    assert violations == []
    assert score == 100
    assert evaluated == 3
    session.close()
