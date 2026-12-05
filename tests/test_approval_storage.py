"""
Integration tests for the PostgreSQL-backed approval store.

Skipped unless PG_HOST is set (CI provides a Postgres service).
"""

import os
from datetime import datetime, timedelta

import pytest

pytestmark = pytest.mark.integration

if not os.getenv("PG_HOST"):
    pytest.skip("PG_HOST not set; skipping Postgres integration tests", allow_module_level=True)

from core.approval import ApprovalRecord, ApprovalStatus, ApprovalStorage  # noqa: E402


@pytest.fixture
def storage():
    store = ApprovalStorage()
    yield store
    store.close()


def _record(run_id: str, expires_at=None) -> ApprovalRecord:
    return ApprovalRecord(
        id=None,
        run_id=run_id,
        content_type="plan",
        content_preview="preview",
        full_content={"platform": "youtube"},
        status=ApprovalStatus.PENDING,
        requested_at=datetime.utcnow(),
        responded_at=None,
        approver=None,
        notes=None,
        expires_at=expires_at,
    )


def test_save_and_update_roundtrip(storage):
    run_id = "it-" + os.urandom(4).hex()
    record_id = storage.save(_record(run_id))
    storage.update_status(record_id, ApprovalStatus.APPROVED, "tester", "ok")

    [stored] = storage.get_by_run_id(run_id)
    assert stored.id == record_id
    assert stored.status == ApprovalStatus.APPROVED
    assert stored.approver == "tester"
    assert stored.full_content == {"platform": "youtube"}


def test_cleanup_marks_expired(storage):
    run_id = "it-" + os.urandom(4).hex()
    storage.save(_record(run_id, expires_at=datetime.utcnow() - timedelta(minutes=1)))

    assert storage.cleanup_expired() >= 1
    [stored] = storage.get_by_run_id(run_id)
    assert stored.status == ApprovalStatus.EXPIRED


def test_long_run_ids_are_accepted(storage):
    run_id = "custom-run-id-longer-than-eight-chars"
    storage.save(_record(run_id))
    assert storage.get_by_run_id(run_id)
