import pytest
from cryptography.fernet import Fernet


@pytest.fixture(scope="session")
def test_encryption_key():
    """Shared encryption key for the complete pytest session."""
    return Fernet.generate_key().decode("utf-8")
