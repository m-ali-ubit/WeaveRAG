from cryptography.fernet import Fernet, InvalidToken


class SecretVault:
    """Root key supplied outside DB; purpose-bound authenticated encryption."""

    def __init__(self, key: str) -> None:
        self.fernet = Fernet(key.encode())

    def encrypt(self, value: str, purpose: str) -> str:
        return self.fernet.encrypt((purpose + "\0" + value).encode()).decode()

    def decrypt(self, ciphertext: str, purpose: str) -> str:
        value = self.fernet.decrypt(ciphertext.encode()).decode()
        prefix = purpose + "\0"
        if not value.startswith(prefix):
            raise InvalidToken
        return value[len(prefix) :]
