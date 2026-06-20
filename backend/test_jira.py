from datetime import datetime
from app.models.enums import SeverityLevel
from app.models.schemas import StructuredQAReport
from app.nodes.jira import create_jira_issue, build_jira_issue_payload, build_adf_description

report = StructuredQAReport(
    report_id="test-1",
    issue_summary="Checkout accepts invalid credit card",
    reproduction_steps=["Go to checkout", "Enter card 0000", "Submit"],
    expected_behavior="Card rejected with error",
    actual_behavior="Order placed with invalid card",
    severity_level=SeverityLevel.HIGH,
    evidence_summary="No validation network call fired",
    recommended_fix="Validate card before submit",
    generated_at=datetime.now(),
)

payload = build_jira_issue_payload(report)
adf = build_adf_description(report, run_id="smoke-test-001")
key, url = create_jira_issue(payload, adf)
print("RESULT:", key, url)
