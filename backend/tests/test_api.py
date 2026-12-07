from fastapi.testclient import TestClient

from app.main import create_app


def test_summary_violations_check_and_weekly_report(tmp_path):
    database_url = f"sqlite:///{tmp_path.as_posix()}/api-test.db"
    app = create_app(database_url)

    with TestClient(app) as client:
        summary = client.get("/api/summary")
        assert summary.status_code == 200
        summary_data = summary.json()
        assert 0 <= summary_data["compliance_score"] <= 100
        assert len(summary_data["trend"]) == 7
        assert summary_data["counts"]["identity"] > 0

        flagged = client.get("/api/violations", params={"category": "patch"})
        assert flagged.status_code == 200
        assert all(item["category"] == "patch" for item in flagged.json()["items"])

        run = client.post("/api/checks/run")
        assert run.status_code == 200
        assert run.json()["audit_id"] == 2
        assert run.json()["trigger"] == "manual"

        report = client.get("/api/report/weekly")
        assert report.status_code == 200
        assert "Weekly technology safeguards report" in report.json()["summary"]

        csv_response = client.get("/api/report/weekly?format=csv")
        assert csv_response.status_code == 200
        assert "text/csv" in csv_response.headers["content-type"]
        assert "Critical patches" in csv_response.text
