from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import BackupJob, Endpoint, PatchLog, User


def seed_database(session: Session) -> None:
    if session.scalar(select(func.count()).select_from(User)):
        return

    now = datetime.now(timezone.utc)
    people = [
        ("Amelia Chen", "Finance", "Finance Analyst"),
        ("Noah Williams", "Finance", "Accounts Payable Officer"),
        ("Olivia Patel", "Finance", "Finance Manager"),
        ("Liam Johnson", "Human Resources", "HR Business Partner"),
        ("Sophia Garcia", "Human Resources", "Recruitment Officer"),
        ("Ethan Brown", "Human Resources", "HR Manager"),
        ("Mia Davis", "Operations", "Operations Coordinator"),
        ("Lucas Wilson", "Operations", "Facilities Officer"),
        ("Isabella Martinez", "Operations", "Operations Manager"),
        ("Mason Anderson", "ICT", "Systems Administrator"),
        ("Harper Thomas", "ICT", "Service Desk Analyst"),
        ("Evelyn Taylor", "ICT", "Network Engineer"),
        ("James Moore", "ICT", "ICT Officer"),
        ("Charlotte Jackson", "Legal", "Legal Counsel"),
        ("Benjamin Martin", "Legal", "Contracts Officer"),
        ("Abigail Lee", "Customer Service", "Customer Support Lead"),
        ("Elijah Perez", "Customer Service", "Customer Support Officer"),
        ("Emily Thompson", "Customer Service", "Customer Support Officer"),
        ("Henry White", "Procurement", "Procurement Officer"),
        ("Ella Harris", "Procurement", "Procurement Manager"),
        ("Alexander Clark", "Communications", "Communications Officer"),
        ("Avery Lewis", "Communications", "Content Editor"),
        ("Michael Robinson", "Executive", "Chief Operating Officer"),
        ("Sofia Walker", "Executive", "Executive Assistant"),
        ("Daniel Young", "Research", "Research Analyst"),
        ("Scarlett Allen", "Research", "Research Manager"),
        ("Jack King", "Operations", "Warehouse Supervisor"),
        ("Grace Wright", "Finance", "Payroll Officer"),
    ]
    for index, (name, department, role) in enumerate(people):
        days_since_login = (75, 48, 36, 92, 63, 2, 1)[index % 7]
        status = "disabled" if index == 3 else "active"
        session.add(
            User(
                name=name,
                department=department,
                role=role,
                last_login=now - timedelta(days=days_since_login),
                account_status=status,
            )
        )

    endpoint_specs = [
        ("FIN-LAP-014", "Amelia Chen", "Windows 11 23H2", 1),
        ("FIN-WS-006", "Noah Williams", "Windows 10 22H2", 3),
        ("HR-LAP-009", "Liam Johnson", "Windows 11 23H2", 2),
        ("OPS-WS-021", "Mia Davis", "Windows 11 23H2", 1),
        ("ICT-SRV-APP01", "ICT Team", "Windows Server 2022", 0),
        ("ICT-SRV-FILE01", "ICT Team", "Windows Server 2019", 2),
        ("ICT-LAP-003", "James Moore", "Windows 11 23H2", 1),
        ("LEGAL-LAP-004", "Charlotte Jackson", "Windows 11 23H2", 4),
        ("CS-WS-017", "Abigail Lee", "Windows 10 22H2", 1),
        ("PROC-LAP-002", "Ella Harris", "Windows 11 23H2", 2),
        ("RES-WS-008", "Daniel Young", "Ubuntu 22.04 LTS", 1),
        ("EXEC-LAP-001", "Michael Robinson", "Windows 11 23H2", 0),
    ]
    endpoints = []
    for hostname, owner, os_version, days_ago in endpoint_specs:
        endpoint = Endpoint(
            hostname=hostname,
            owner=owner,
            os_version=os_version,
            last_seen=now - timedelta(days=days_ago),
        )
        session.add(endpoint)
        endpoints.append(endpoint)
    session.flush()

    patches = [
        ("Critical Windows Security Update KB5035845", 0, "pending", 14, None, "critical"),
        ("Critical OpenSSL CVE-2025-1234", 5, "failed", 6, None, "critical"),
        ("Critical Windows Server Update KB5034441", 1, "pending", 2, None, "critical"),
        ("Microsoft Edge Stable Update", 2, "pending", -3, None, "high"),
        ("Critical Linux Kernel Security Patch", 10, "pending", 8, None, "critical"),
        ("Microsoft Defender Definitions", 3, "applied", 10, 8, "high"),
        ("Critical Windows Security Update KB5035857", 7, "pending", 5, None, "critical"),
        ("Office Monthly Update", 8, "pending", -2, None, "medium"),
        ("Critical SQL Server Security Update", 4, "pending", 1, None, "critical"),
        ("Critical Windows Security Update KB5034765", 9, "applied", 11, 9, "critical"),
        ("Critical Ubuntu Kernel Update", 10, "pending", 4, None, "critical"),
        ("Chrome Stable Update", 11, "pending", -1, None, "medium"),
        ("Critical Windows Server Security Update", 5, "pending", 9, None, "critical"),
        ("Microsoft Defender Definitions", 6, "applied", 4, 3, "high"),
        ("Critical .NET Runtime Security Update", 0, "pending", -4, None, "critical"),
        ("VPN Client Update", 6, "pending", 7, None, "medium"),
        ("Critical Windows Security Update KB5034122", 1, "pending", 3, None, "critical"),
        ("Linux OpenSSH Security Patch", 10, "applied", 12, 10, "critical"),
        ("Critical Database Engine Patch", 4, "pending", 6, None, "critical"),
        ("Zoom Workplace Update", 9, "applied", 5, 4, "low"),
    ]
    for patch_name, endpoint_index, status, due_days, applied_days, priority in patches:
        session.add(
            PatchLog(
                endpoint_id=endpoints[endpoint_index].id,
                patch_name=patch_name,
                status=status,
                due_date=(now + timedelta(days=due_days)).date(),
                applied_date=(now - timedelta(days=applied_days)).date() if applied_days is not None else None,
                priority=priority,
            )
        )

    backups = [
        ("Finance SQL database", 15, "success", True),
        ("HR shared drive", 1, "success", True),
        ("Operations ERP", 3, "failed", False),
        ("ICT identity directory", 2, "success", False),
        ("Legal document store", 64, "success", True),
        ("Customer service CRM", 8, "success", True),
        ("Research data archive", 57, "success", True),
        ("Executive file share", 1, "success", True),
    ]
    for system, hours_ago, status, verified in backups:
        session.add(
            BackupJob(
                target_system=system,
                last_backup_at=now - timedelta(hours=hours_ago),
                status=status,
                integrity_verified=verified,
            )
        )
    session.commit()
