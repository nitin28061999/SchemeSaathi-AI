
from app.services.case_store import CaseStore


def test_case_store_creates_and_retrieves_case(tmp_path):
    store = CaseStore(str(tmp_path / "cases.db"))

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


def test_case_store_rejects_wrong_access_token(tmp_path):
    store = CaseStore(str(tmp_path / "cases.db"))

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


def test_case_store_updates_profile(tmp_path):
    store = CaseStore(str(tmp_path / "cases.db"))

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


def test_case_store_does_not_update_with_wrong_token(tmp_path):
    store = CaseStore(str(tmp_path / "cases.db"))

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

def test_case_store_does_not_update_unknown_case(tmp_path):
    store = CaseStore(str(tmp_path / "cases.db"))

    updated = store.update_profile(
        case_id="unknown-case",
        access_token="some-valid-looking-token",
        profile={"name": "Changed Citizen"},
    )

    assert updated is False


def test_case_store_rejects_empty_or_wrong_token(tmp_path):
    store = CaseStore(str(tmp_path / "cases.db"))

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


def test_case_store_persists_profile_across_instances(tmp_path):
    db_path = str(tmp_path / "persistent-cases.db")

    first_store = CaseStore(db_path)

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
    second_store = CaseStore(db_path)

    saved = second_store.get_case(
        "case-restart-test",
        "persistent-secret-token",
    )

    assert saved is not None
    assert saved["profile"]["name"] == "Demo Citizen"
    assert saved["profile"]["state"] == "Rajasthan"
    assert saved["profile"]["age"] == 34
