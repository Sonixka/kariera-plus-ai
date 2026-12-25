import json
import logging
import os
import urllib.request

from fastapi import BackgroundTasks
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timedelta, timezone
import hashlib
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


def send_reset_email(email: str, token: str):
    body = {
        "sender": {"name": "Kariéra+ AI", "email": os.getenv("MAIL_FROM")},
        "to": [{"email": email}],
        "subject": "Obnovení hesla",
        "textContent": f"Tvůj kód pro obnovení hesla: {token}\nPlatí 15 minut.",
    }
    request = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "api-key": os.getenv("BREVO_API_KEY", ""),
            "content-type": "application/json",
        },
    )
    try:
        urllib.request.urlopen(request, timeout=10).close()
    except Exception:
        logging.exception("Odeslání e-mailu pro obnovení hesla selhalo")


@router.post("/forgot-password")
def forgot_password(request: ForgotPasswordRequest, background_tasks: BackgroundTasks):
    # Bez nastaveného e-mailu je obnovení hesla vypnuté
    if not os.getenv("BREVO_API_KEY") or not os.getenv("MAIL_FROM"):
        raise HTTPException(status_code=503, detail="Obnovení hesla je dočasně nedostupné.")

    email = str(request.email).strip().lower()
    response = {"message": "Pokud účet existuje, poslali jsme na e-mail kód (platí 15 minut)."}

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()
        if not user:
            return response

        token = secrets.token_urlsafe(24)
        now = datetime.now(timezone.utc)
        cursor.execute("DELETE FROM password_reset_tokens WHERE user_id = ?", (user[0],))
        cursor.execute(
            """
            INSERT INTO password_reset_tokens (user_id, token_hash, expires_at, used_at, created_at)
            VALUES (?, ?, ?, NULL, ?)
            """,
            (
                user[0],
                hashlib.sha256(token.encode("utf-8")).hexdigest(),
                (now + timedelta(minutes=15)).isoformat(),
                now.isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    background_tasks.add_task(send_reset_email, email, token)
    return response


@router.post("/reset-password")
def reset_password(request: ResetPasswordRequest):
    token = request.token.strip()

    if not token:
        raise HTTPException(status_code=422, detail="Resetovací kód nesmí být prázdný.")
    if len(request.new_password) < 6:
        raise HTTPException(status_code=422, detail="Nové heslo musí mít alespoň 6 znaků.")

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, user_id, expires_at, used_at
            FROM password_reset_tokens
            WHERE token_hash = ?
            """,
            (token_hash,),
        )
        row = cursor.fetchone()

        if not row:
            raise HTTPException(status_code=400, detail="Neplatný kód pro obnovení hesla.")

        token_id, user_id, expires_at_str, used_at = row

        if used_at is not None:
            raise HTTPException(status_code=400, detail="Tento kód už byl použit.")

        expires_at = datetime.fromisoformat(expires_at_str)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires_at:
            raise HTTPException(status_code=400, detail="Platnost kódu vypršela.")

        cursor.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(request.new_password), user_id),
        )
        cursor.execute(
            "UPDATE password_reset_tokens SET used_at = ? WHERE id = ?",
            (datetime.now(timezone.utc).isoformat(), token_id),
        )
        conn.commit()
    finally:
        conn.close()

    return {"message": "Heslo bylo úspěšně obnoveno. Nyní se můžeš přihlásit."}