import json
import os
import sqlite3
import sys

from cryptography.fernet import Fernet


def main():
    old_key = os.environ["CASE_ENCRYPTION_KEY"]
    new_key = sys.stdin.readline().strip()

    if not new_key:
        raise ValueError("New encryption key was not provided.")

    old_cipher = Fernet(old_key.encode())
    new_cipher = Fernet(new_key.encode())

    if old_key == new_key:
        raise ValueError("Old and new encryption keys must differ.")

    connection = sqlite3.connect(
        "/app/data/schemesaathi_cases.db",
        timeout=30,
    )

    try:
        connection.execute("BEGIN IMMEDIATE")

        rows = connection.execute(
            "SELECT case_id, profile_json FROM assistance_cases"
        ).fetchall()

        if not rows:
            raise RuntimeError("No case records found; refusing migration.")

        migrated = []

        for case_id, stored in rows:
            if not stored.startswith("enc:v1:"):
                raise RuntimeError(
                    "Unexpected profile encryption format; migration aborted."
                )

            encrypted = stored[len("enc:v1:"):]
            plaintext = old_cipher.decrypt(encrypted.encode())
            profile = json.loads(plaintext.decode())

            if not isinstance(profile, dict):
                raise RuntimeError("Invalid profile structure.")

            replacement = "enc:v1:" + new_cipher.encrypt(plaintext).decode()
            migrated.append((replacement, case_id))

        connection.executemany(
            "UPDATE assistance_cases SET profile_json = ? WHERE case_id = ?",
            migrated,
        )

        # Verify every updated profile with the new key before committing.
        updated_rows = connection.execute(
            "SELECT profile_json FROM assistance_cases"
        ).fetchall()

        for (stored,) in updated_rows:
            if not stored.startswith("enc:v1:"):
                raise RuntimeError("Post-migration format verification failed.")

            plaintext = new_cipher.decrypt(
                stored[len("enc:v1:"):].encode()
            )
            if not isinstance(json.loads(plaintext.decode()), dict):
                raise RuntimeError("Post-migration profile verification failed.")

        connection.commit()
        print(f"Key rotation successful. Profiles migrated: {len(migrated)}")

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    main()
