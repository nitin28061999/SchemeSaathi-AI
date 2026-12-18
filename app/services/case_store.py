
import hashlib
import hmac
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken


class CaseStore:
    """Encrypted SQLite repository with secure token lifecycle management."""

    def __init__(
        self,
        db_path: str,
        encryption_key: str,
        token_ttl_seconds: int = 30 * 24 * 60 * 60,
    ):
        if token_ttl_seconds <= 0:
            raise ValueError("Token lifetime must be positive.")

        if not encryption_key:
            raise ValueError("Case encryption key is required.")

        try:
            self.cipher = Fernet(encryption_key.encode("utf-8"))
        except (ValueError, TypeError) as exc:
            raise ValueError("Invalid case encryption key.") from exc

        self.db_path = Path(db_path)
        self.token_ttl_seconds = token_ttl_seconds

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def health_check(self) -> bool:
        """Check whether the existing SQLite database is accessible."""
        try:
            database_uri = (
                f"{self.db_path.resolve().as_uri()}?mode=rw"
            )

            with sqlite3.connect(
                database_uri,
                uri=True,
                timeout=2,
            ) as connection:
                connection.execute("SELECT 1").fetchone()

            return True

        except sqlite3.Error:
            return False

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC)

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _new_expiry(self) -> str:
        expiry = self._now() + timedelta(
            seconds=self.token_ttl_seconds
        )
        return expiry.isoformat()

    def _encrypt_profile(self, profile: dict[str, Any]) -> str:
        serialized = json.dumps(profile).encode("utf-8")
        encrypted = self.cipher.encrypt(serialized)
        return "enc:v1:" + encrypted.decode("utf-8")

    def _decrypt_profile(self, stored_value: str) -> dict[str, Any]:
        if not stored_value.startswith("enc:v1:"):
            raise ValueError("Profile encryption format is invalid.")

        encrypted = stored_value[len("enc:v1:"):]

        try:
            decrypted = self.cipher.decrypt(
                encrypted.encode("utf-8")
            )
            profile = json.loads(decrypted.decode("utf-8"))
        except (InvalidToken, ValueError) as exc:
            raise ValueError(
                "Unable to decrypt stored citizen profile."
            ) from exc

        if not isinstance(profile, dict):
            raise TypeError("Stored citizen profile is invalid.")

        return profile

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS assistance_cases (
                    case_id TEXT PRIMARY KEY,
                    access_token_hash TEXT NOT NULL,
                    profile_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    access_token_expires_at TEXT,
                    revoked_at TEXT
                )
                """
            )

            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(assistance_cases)"
                ).fetchall()
            }

            legacy_expiry_column = (
                "access_token_expires_at" not in columns
            )

            if legacy_expiry_column:
                connection.execute(
                    """
                    ALTER TABLE assistance_cases
                    ADD COLUMN access_token_expires_at TEXT
                    """
                )

                connection.execute(
                    """
                    UPDATE assistance_cases
                    SET access_token_expires_at = ?
                    """,
                    ("1970-01-01T00:00:00+00:00",),
                )

            if "revoked_at" not in columns:
                connection.execute(
                    """
                    ALTER TABLE assistance_cases
                    ADD COLUMN revoked_at TEXT
                    """
                )

            # Encrypt all legacy plaintext profiles transactionally.
            rows = connection.execute(
                """
                SELECT case_id, profile_json
                FROM assistance_cases
                """
            ).fetchall()

            for row in rows:
                stored_profile = row["profile_json"]

                if stored_profile.startswith("enc:v1:"):
                    continue

                try:
                    profile = json.loads(stored_profile)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"Invalid legacy profile for case {row['case_id']}."
                    ) from exc

                if not isinstance(profile, dict):
                    raise TypeError(
                        f"Invalid legacy profile for case {row['case_id']}."
                    )

                connection.execute(
                    """
                    UPDATE assistance_cases
                    SET profile_json = ?
                    WHERE case_id = ?
                    """,
                    (
                        self._encrypt_profile(profile),
                        row["case_id"],
                    ),
                )

    def create_case(
        self,
        case_id: str,
        access_token: str,
        profile: dict[str, Any],
    ) -> None:
        encrypted_profile = self._encrypt_profile(profile)

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO assistance_cases (
                    case_id,
                    access_token_hash,
                    profile_json,
                    access_token_expires_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    case_id,
                    self._hash_token(access_token),
                    encrypted_profile,
                    self._new_expiry(),
                ),
            )

    def get_case(
        self,
        case_id: str,
        access_token: str,
    ) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT case_id, access_token_hash, profile_json,
                       created_at, updated_at,
                       access_token_expires_at, revoked_at
                FROM assistance_cases
                WHERE case_id = ?
                """,
                (case_id,),
            ).fetchone()

        if row is None:
            return None

        if row["revoked_at"] is not None:
            return None

        expiry_value = row["access_token_expires_at"]

        if not expiry_value:
            return None

        expiry = datetime.fromisoformat(expiry_value)

        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        else:
            expiry = expiry.astimezone(UTC)

        if expiry <= self._now():
            return None

        supplied_hash = self._hash_token(access_token)

        if not hmac.compare_digest(
            supplied_hash,
            row["access_token_hash"],
        ):
            return None

        profile = self._decrypt_profile(row["profile_json"])

        return {
            "case_id": row["case_id"],
            "profile": profile,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def update_profile(
        self,
        case_id: str,
        access_token: str,
        profile: dict[str, Any],
    ) -> bool:
        supplied_hash = self._hash_token(access_token)
        encrypted_profile = self._encrypt_profile(profile)
        now = self._now().isoformat()

        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE assistance_cases
                SET profile_json = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE case_id = ?
                  AND access_token_hash = ?
                  AND access_token_expires_at > ?
                  AND revoked_at IS NULL
                """,
                (
                    encrypted_profile,
                    case_id,
                    supplied_hash,
                    now,
                ),
            )

        return cursor.rowcount == 1

    def update_profile_and_rotate_token(
        self,
        case_id: str,
        current_token: str,
        new_token: str,
        profile: dict[str, Any],
    ) -> bool:
        current_hash = self._hash_token(current_token)
        new_hash = self._hash_token(new_token)

        if hmac.compare_digest(current_hash, new_hash):
            return False

        encrypted_profile = self._encrypt_profile(profile)
        now = self._now().isoformat()
        new_expiry = self._new_expiry()

        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE assistance_cases
                SET profile_json = ?,
                    access_token_hash = ?,
                    access_token_expires_at = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE case_id = ?
                  AND access_token_hash = ?
                  AND access_token_expires_at > ?
                  AND revoked_at IS NULL
                """,
                (
                    encrypted_profile,
                    new_hash,
                    new_expiry,
                    case_id,
                    current_hash,
                    now,
                ),
            )

        return cursor.rowcount == 1

    def rotate_token(
        self,
        case_id: str,
        current_token: str,
        new_token: str,
    ) -> bool:
        current_hash = self._hash_token(current_token)
        new_hash = self._hash_token(new_token)

        if hmac.compare_digest(current_hash, new_hash):
            return False

        now = self._now().isoformat()

        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE assistance_cases
                SET access_token_hash = ?,
                    access_token_expires_at = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE case_id = ?
                  AND access_token_hash = ?
                  AND access_token_expires_at > ?
                  AND revoked_at IS NULL
                """,
                (
                    new_hash,
                    self._new_expiry(),
                    case_id,
                    current_hash,
                    now,
                ),
            )

        return cursor.rowcount == 1

    def revoke_case(
        self,
        case_id: str,
        access_token: str,
    ) -> bool:
        supplied_hash = self._hash_token(access_token)
        now = self._now().isoformat()

        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE assistance_cases
                SET revoked_at = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE case_id = ?
                  AND access_token_hash = ?
                  AND access_token_expires_at > ?
                  AND revoked_at IS NULL
                """,
                (
                    now,
                    case_id,
                    supplied_hash,
                    now,
                ),
            )

        return cursor.rowcount == 1

    def expire_token_for_testing(self, case_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE assistance_cases
                SET access_token_expires_at = ?
                WHERE case_id = ?
                """,
                (
                    "1970-01-01T00:00:00+00:00",
                    case_id,
                ),
            )
