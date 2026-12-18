import json
import logging

import pytest

from app.core.logging_config import JsonFormatter
from app.core.request_context import request_id_var
from app.services.audit import log_audit_event


def test_audit_event_contains_safe_fields(caplog):
    request_id = "test-request-123"
    token = request_id_var.set(request_id)

    try:
        with caplog.at_level(
            logging.INFO,
            logger="scheme_saathi.audit",
        ):
            log_audit_event(
                "case_created",
                case_id="test-case-001",
            )
    finally:
        request_id_var.reset(token)

    record = next(
        record
        for record in caplog.records
        if record.name == "scheme_saathi.audit"
    )

    assert record.event == "case_created"
    assert record.case_id == "test-case-001"
    assert record.outcome == "success"
    assert record.request_id == request_id


def test_invalid_audit_event_is_rejected():
    with pytest.raises(ValueError, match="Unsupported audit event"):
        log_audit_event(
            "invalid_event",
            case_id="test-case-001",
        )


def test_json_formatter_excludes_sensitive_fields():
    record = logging.LogRecord(
        name="scheme_saathi.audit",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Citizen case audit event",
        args=(),
        exc_info=None,
    )

    record.event = "case_created"
    record.case_id = "test-case-001"
    record.outcome = "success"
    record.request_id = "test-request-123"

    record.access_token = "secret-token-value"
    record.profile = {"name": "Sensitive Citizen"}
    record.encryption_key = "secret-encryption-key"

    formatted = JsonFormatter().format(record)
    payload = json.loads(formatted)

    assert payload["event"] == "case_created"
    assert payload["case_id"] == "test-case-001"
    assert payload["request_id"] == "test-request-123"

    assert "access_token" not in payload
    assert "profile" not in payload
    assert "encryption_key" not in payload

    assert "secret-token-value" not in formatted
    assert "Sensitive Citizen" not in formatted
    assert "secret-encryption-key" not in formatted
