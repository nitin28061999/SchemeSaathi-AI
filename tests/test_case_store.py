import hashlib
import json
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from app.services.case_store import CaseStore


def test_case_store_rejects_missing_encryption_key(tmp_path):
    with pytest.raises(
        ValueError,
        match="Case encryption key is required",
    ):
        CaseStore(
            str(tmp_path / "missing-key.db"),
            encryption_key="",
        )


def test_case_store_rejects_invalid_encryption_key(tmp_path):
    with pytest.raises(
        ValueError,
        match="Invalid case encryption key",
    ):
        CaseStore(
            str(tmp_path / "invalid-key.db"),
            encryption_key="not-a-valid-fernet-key",
        )


def test_case_store_creates_and_retrieves_case(
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "cases.db"),
        encryption_key=test_encryption_key,
    )

    profile = {
        "name": "Demo Citizen",
        "occupation": "farmer",
        "age": 34,
    }

    store.create_case(
        case_id="case-001",
        access_token="test-secret-token",
        profile=profile,
    )

    result = store.get_case(
        "case-001",
        "test-secret-token",
    )

    assert result is not None
    assert result["case_id"] == "case-001"
    assert result["profile"] == profile


def test_case_store_rejects_wrong_access_token(
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "cases.db"),
        encryption_key=test_encryption_key,
    )

    store.create_case(
        case_id="case-002",
        access_token="correct-token",
        profile={"occupation": "farmer"},
    )

    result = store.get_case(
        "case-002",
        "wrong-token",
    )

    assert result is None


def test_case_store_updates_profile(
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "cases.db"),
        encryption_key=test_encryption_key,
    )

    store.create_case(
        case_id="case-003",
        access_token="test-token",
        profile={"occupation": "farmer"},
    )

    updated_profile = {
        "occupation": "farmer",
        "age": 34,
    }

    updated = store.update_profile(
        "case-003",
        "test-token",
        updated_profile,
    )

    result = store.get_case("case-003", "test-token")

    assert updated is True
    assert result is not None
    assert result["profile"] == updated_profile


def test_case_store_does_not_update_with_wrong_token(
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "cases.db"),
        encryption_key=test_encryption_key,
    )

    store.create_case(
        case_id="case-004",
        access_token="correct-token",
        profile={"occupation": "farmer"},
    )

    updated = store.update_profile(
        "case-004",
        "wrong-token",
        {"age": 34},
    )

    assert updated is False

    result = store.get_case("case-004", "correct-token")

    assert result is not None
    assert result["profile"] == {"occupation": "farmer"}


def test_case_store_does_not_update_unknown_case(
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "cases.db"),
        encryption_key=test_encryption_key,
    )

    updated = store.update_profile(
        case_id="unknown-case",
        access_token="some-valid-looking-token",
        profile={"name": "Changed Citizen"},
    )

    assert updated is False


def test_case_store_rejects_empty_or_wrong_token(
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "cases.db"),
        encryption_key=test_encryption_key,
    )

    store.create_case(
        "case-token-test",
        "correct-secret-token",
        {"name": "Demo Citizen"},
    )

    assert store.get_case("case-token-test", "") is None
    assert store.get_case(
        "case-token-test",
        "incorrect-secret-token",
    ) is None


def test_case_store_persists_profile_across_instances(
    tmp_path,
    test_encryption_key,
):
    db_path = str(tmp_path / "persistent-cases.db")

    first_store = CaseStore(
        db_path,
        encryption_key=test_encryption_key,
    )

    first_store.create_case(
        "case-restart-test",
        "persistent-secret-token",
        {
            "name": "Demo Citizen",
            "state": "Rajasthan",
            "age": 34,
        },
    )

    # Simulate a new application instance opening the same database.
    second_store = CaseStore(
        db_path,
        encryption_key=test_encryption_key,
    )

    saved = second_store.get_case(
        "case-restart-test",
        "persistent-secret-token",
    )

    assert saved is not None
    assert saved["profile"]["name"] == "Demo Citizen"
    assert saved["profile"]["state"] == "Rajasthan"
    assert saved["profile"]["age"] == 34


def test_case_store_rejects_expired_token(
    tmp_path,
    test_encryption_key,
):
    db_path = str(tmp_path / "expired.db")
    store = CaseStore(
        db_path,
        encryption_key=test_encryption_key,
    )

    store.create_case(
        "case-expired",
        "expired-secret-token",
        {"name": "Demo Citizen"},
    )

    # Simulate an expired token by setting its expiry in the database.
    with sqlite3.connect(db_path) as connection:
        columns = [
            row[1]
            for row in connection.execute("PRAGMA table_info(assistance_cases)")
        ]
        expiry_column = next(
            column for column in columns if "expir" in column.lower()
        )
        connection.execute(
            f'UPDATE assistance_cases SET "{expiry_column}" = ? WHERE case_id = ?',
            (
                (datetime.now(UTC) - timedelta(days=1)).isoformat(),
                "case-expired",
            ),
        )

    result = store.get_case(
        "case-expired",
        "expired-secret-token",
    )

    assert result is None


def test_case_store_rotates_access_token(
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "rotation.db"),
        encryption_key=test_encryption_key,
    )

    store.create_case(
        "case-rotation",
        "original-secret-token",
        {"name": "Demo Citizen"},
    )

    rotated = store.rotate_token(
        "case-rotation",
        "original-secret-token",
        "replacement-secret-token",
    )

    assert rotated is True

    assert store.get_case(
        "case-rotation",
        "original-secret-token",
    ) is None

    assert store.get_case(
        "case-rotation",
        "replacement-secret-token",
    ) is not None


def test_case_store_revokes_case_access(
    tmp_path,
    test_encryption_key,
):
    store = CaseStore(
        str(tmp_path / "revocation.db"),
        encryption_key=test_encryption_key,
    )

    store.create_case(
        "case-revoked",
        "revocable-secret-token",
        {"name": "Demo Citizen"},
    )

    revoked = store.revoke_case(
        "case-revoked",
        "revocable-secret-token",
    )

    assert revoked is True

    assert store.get_case(
        "case-revoked",
        "revocable-secret-token",
    ) is None


def test_case_store_migrates_existing_database(
    tmp_path,
    test_encryption_key,
):
    db_path = tmp_path / "legacy.db"

    # Simulate the Phase 1 database schema.
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE assistance_cases (
                case_id TEXT PRIMARY KEY,
                access_token_hash TEXT NOT NULL,
                profile_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        token_hash = hashlib.sha256(
            b"legacy-secret-token"
        ).hexdigest()

        connection.execute(
            """
            INSERT INTO assistance_cases (
                case_id,
                access_token_hash,
                profile_json
            )
            VALUES (?, ?, ?)
            """,
            (
                "legacy-case",
                token_hash,
                json.dumps({"name": "Legacy Citizen"}),
            ),
        )

    # Opening the new store should migrate the old schema
    # and encrypt existing citizen profiles.
    store = CaseStore(
        str(db_path),
        encryption_key=test_encryption_key,
    )

    # Legacy tokens must not remain valid after migration.
    assert store.get_case(
        "legacy-case",
        "legacy-secret-token",
    ) is None

    # Verify that the database stores encrypted data.
    with sqlite3.connect(db_path) as connection:
        row = connection.execute(
            """
            SELECT profile_json
            FROM assistance_cases
            WHERE case_id = ?
            """,
            ("legacy-case",),
        ).fetchone()

    assert row is not None
    assert row[0].startswith("enc:v1:")
    assert "Legacy Citizen" not in row[0]

    # Verify that the original profile is recoverable.
    decrypted_profile = store._decrypt_profile(row[0])

    assert decrypted_profile == {"name": "Legacy Citizen"}
