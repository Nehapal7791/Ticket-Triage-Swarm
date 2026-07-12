from app.audit import AuditRecord, JsonlAuditSink


def _record(i: int) -> AuditRecord:
    return AuditRecord(
        audit_id=f"a{i}", ts="2026-07-04T00:00:00Z", request_id="r1",
        ticket_id=f"T{i}", customer_id="C1", category="billing",
        classified_by="llm", specialist="BillingSpecialist", status="resolved",
        decision={"delta": 45, "explained_by": "roaming_charge"},
        rationale="ok", llm={"provider": "ollama", "calls": 0}, total_latency_ms=3,
    )


def test_jsonl_sink_writes_one_line_per_record(tmp_path):
    sink = JsonlAuditSink(tmp_path / "audit.jsonl")
    for i in range(15):
        sink.write(_record(i))
    lines = (tmp_path / "audit.jsonl").read_text().strip().splitlines()
    assert len(lines) == 15


def test_jsonl_sink_is_append_only(tmp_path):
    path = tmp_path / "audit.jsonl"
    JsonlAuditSink(path).write(_record(1))
    JsonlAuditSink(path).write(_record(2))  # second run appends, not truncates
    assert len(path.read_text().strip().splitlines()) == 2
