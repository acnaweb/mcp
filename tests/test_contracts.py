import pytest
from pydantic import ValidationError
from app.contracts import NewRequest, Event, event_for


def test_payload_rejects_invalid_fields():
    with pytest.raises(ValidationError):
        NewRequest(principal="ana@example.org", dataset_id="INVALID!", justification="curta")


def test_event_envelope():
    event = event_for("request.created", "123")
    parsed = Event.model_validate_json(event.model_dump_json())
    assert parsed.schema_version == 1
    assert parsed.correlation_id == "123"
    assert parsed.data["request_id"] == "123"
