
import hashlib
import hmac
import json
import sqlite3
from pathlib import Path
from typing import Any


class CaseStore:
    """SQLite repository for citizen assistance cases."""

    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS assistance_cases (
                    case_id TEXT PRIMARY KEY,
                    access_token_hash TEXT NOT NULL,
                    profile_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def create_case(
        self,
        case_id: str,
        access_token: str,
        profile: dict[str, Any],
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO assistance_cases (
                    case_id, access_token_hash, profile_json
                )
                VALUES (?, ?, ?)
                """,
                (
                    case_id,
                    self._hash_token(access_token),
                    json.dumps(profile),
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
                       created_at, updated_at
                FROM assistance_cases
                WHERE case_id = ?
                """,
                (case_id,),
            ).fetchone()

        if row is None:
            return None

        supplied_hash = self._hash_token(access_token)

        if not hmac.compare_digest(
            supplied_hash,
            row["access_token_hash"],
        ):
            return None

        return {
            "case_id": row["case_id"],
            "profile": json.loads(row["profile_json"]),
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

        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE assistance_cases
                SET profile_json = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE case_id = ?
                  AND access_token_hash = ?
                """,
                (
                    json.dumps(profile),
                    case_id,
                    supplied_hash,
                ),
            )

        return cursor.rowcount == 1
