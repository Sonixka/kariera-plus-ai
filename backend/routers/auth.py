from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime

from backend.models.user import PasswordChange, UserCreate, UserLogin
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