import hashlib
import secrets


class TokenAuth:
    """Anonymous bearer tokens. Only a SHA-256 hash is stored in the database."""

    @staticmethod
    def issue() -> tuple[str, str]:
        token = secrets.token_urlsafe(32)
        return token, TokenAuth.hash(token)

    @staticmethod
    def hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    @staticmethod
    def parse_header(authorization: str) -> str | None:
        scheme, _, token = authorization.partition(" ")
        return token if scheme.lower() == "bearer" and token else None
