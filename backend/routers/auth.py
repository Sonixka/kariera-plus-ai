from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timedelta
import secrets

from backend.models.user import (
    ForgotPasswordRequest,
    PasswordChange,
    ResetPasswordRequest,
    UserCreate,
    UserLogin,
)
from backend.database.database import get_connection
from backend.services.auth_service import hash_password
from backend.services.auth_service import verify_password
from backend.utils.auth import get_current_user
from backend.utils.security import create_access_token


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post("/register")
def register_user(user: UserCreate):
    name = user.name.strip()
    email = str(user.email).strip().lower()

    if not name:
        raise HTTPException(status_code=422, detail="Jméno nesmí být prázdné.")
    if len(user.password) < 6:
        raise HTTPException(status_code=422, detail="Heslo musí mít alespoň 6 znaků.")

    conn = get_connection()
    cursor = conn.cursor()

    # Kontrola, zda už účet s tímto e-mailem existuje
    cursor.execute(
        "SELECT id FROM users WHERE email = ?",
        (email,),
    )

    existing_user = cursor.fetchone()

    if existing_user:
        conn.close()

        raise HTTPException(
            status_code=400,
            detail="Uživatel s tímto e-mailem již existuje.",
        )

    # Zahashování hesla
    password_hash = hash_password(user.password)

    # Vytvoření uživatele
    cursor.execute(
        """
        INSERT INTO users (
            name,
            email,
            password_hash,
            created_at
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            name,
            email,
            password_hash,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )

    conn.commit()
    conn.close()

    return {
        "message": "Registrace proběhla úspěšně.",
        "name": name,
        "email": email,
    }


@router.post("/login")
def login_user(user: UserLogin):
    email = str(user.email).strip().lower()

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, name, email, password_hash
        FROM users
        WHERE email = ?
        """,
        (email,),
    )

    existing_user = cursor.fetchone()

    conn.close()

    if not existing_user:
        raise HTTPException(
            status_code=401,
            detail="Nesprávný e-mail nebo heslo.",
        )

    user_id, name, email, password_hash = existing_user

    if not verify_password(user.password, password_hash):
        raise HTTPException(
            status_code=401,
            detail="Nesprávný e-mail nebo heslo.",
        )

    access_token = create_access_token(
        {
            "sub": str(user_id),
            "name": name,
            "email": email,
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user_id,
            "name": name,
            "email": email,
        },
    }


@router.post("/change-password")
def change_password(
    password_change: PasswordChange,
    user_id: int = Depends(get_current_user),
):
    if len(password_change.new_password) < 6:
        raise HTTPException(
            status_code=422,
            detail="Nové heslo musí mít alespoň 6 znaků.",
        )

    if password_change.current_password == password_change.new_password:
        raise HTTPException(
            status_code=400,
            detail="Nové heslo se musí lišit od současného hesla.",
        )

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (user_id,),
        )
        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=401,
                detail="Uživatelský účet nebyl nalezen.",
            )

        if not verify_password(password_change.current_password, user[0]):
            raise HTTPException(
                status_code=400,
                detail="Současné heslo není správné.",
            )

        cursor.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(password_change.new_password), user_id),
        )
        conn.commit()
    finally:
        conn.close()

    return {"message": "Heslo bylo úspěšně změněno."}


@router.post("/forgot-password")
def forgot_password(request: ForgotPasswordRequest):
    email = str(request.email).strip().lower()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,),
        )
        user = cursor.fetchone()

        if not user:
            return {
                "message": "Pokud účet s tímto e-mailem existuje, byl vygenerován kód pro obnovení hesla."
            }

        user_id = user[0]
        reset_token = secrets.token_urlsafe(24)
        expires_at = (datetime.now() + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        cursor.execute(
            """
            INSERT INTO password_reset_tokens (user_id, token, expires_at, used)
            VALUES (?, ?, ?, 0)
            """,
            (user_id, reset_token, expires_at),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "message": "Kód pro obnovení hesla byl vygenerován (platí 15 minut).",
        "reset_token": reset_token,
    }


@router.post("/reset-password")
def reset_password(request: ResetPasswordRequest):
    token = request.token.strip()

    if not token:
        raise HTTPException(status_code=422, detail="Resetovací kód nesmí být prázdný.")
    if len(request.new_password) < 6:
        raise HTTPException(status_code=422, detail="Nové heslo musí mít alespoň 6 znaků.")

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        cursor.execute(
            """
            SELECT id, user_id, expires_at, used
            FROM password_reset_tokens
            WHERE token = ?
            """,
            (token,),
        )
        row = cursor.fetchone()

        if not row:
            raise HTTPException(status_code=400, detail="Neplatný kód pro obnovení hesla.")

        token_id, user_id, expires_at_str, used = row

        if used:
            raise HTTPException(status_code=400, detail="Tento kód už byl použit.")

        expires_at = datetime.strptime(expires_at_str, "%Y-%m-%d %H:%M:%S")
        if datetime.now() > expires_at:
            raise HTTPException(status_code=400, detail="Platnost kódu vypršela.")

        cursor.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(request.new_password), user_id),
        )
        cursor.execute(
            "UPDATE password_reset_tokens SET used = 1 WHERE id = ?",
            (token_id,),
        )
        conn.commit()
    finally:
        conn.close()

    return {"message": "Heslo bylo úspěšně obnoveno. Nyní se můžeš přihlásit."}