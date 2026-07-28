from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import HTTPException, status

from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_connection


@dataclass
class UserRecord:
    id: int
    email: str
    password_hash: str


@dataclass
class AuthResult:
    access_token: str
    user: UserRecord


def register_user(email: str, password: str) -> AuthResult:
    normalized_email = email.strip().lower()
    existing_user = get_user_by_email(normalized_email)
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    password_hash = hash_password(password)
    created_at = datetime.now(UTC).isoformat()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO users (email, password_hash, created_at)
            VALUES (?, ?, ?)
            """,
            (normalized_email, password_hash, created_at),
        )
        connection.commit()
        user_id = int(cursor.lastrowid)

    user = UserRecord(
        id=user_id,
        email=normalized_email,
        password_hash=password_hash,
    )
    return AuthResult(
        access_token=create_access_token(user.id, user.email),
        user=user,
    )


def authenticate_user(email: str, password: str) -> AuthResult:
    normalized_email = email.strip().lower()
    user = get_user_by_email(normalized_email)
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    return AuthResult(
        access_token=create_access_token(user.id, user.email),
        user=user,
    )


def get_user_by_email(email: str) -> UserRecord | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, email, password_hash
            FROM users
            WHERE email = ?
            """,
            (email,),
        ).fetchone()

    if row is None:
        return None

    return UserRecord(
        id=int(row["id"]),
        email=row["email"],
        password_hash=row["password_hash"],
    )


def get_user_by_id(user_id: int) -> UserRecord | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, email, password_hash
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

    if row is None:
        return None

    return UserRecord(
        id=int(row["id"]),
        email=row["email"],
        password_hash=row["password_hash"],
    )
