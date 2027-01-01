import os
import re
import time
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from pydantic import BaseModel, EmailStr
from app.api.deps import get_db, get_current_user, require_roles
from app.core.security import verify_password, get_password_hash, create_access_token
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.auth import Token, LoginRequest, RegisterRequest

router = APIRouter(prefix="/auth", tags=["Autenticação"])

# Rate limiter em memória contra força bruta no login (máx. 8 falhas / 60s por IP+email)
_LOGIN_FAILURES: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT_WINDOW_SEC = 60
_RATE_LIMIT_MAX_ATTEMPTS = 8


def _check_login_rate_limit(key: str):
    now = time.monotonic()
    recent = [t for t in _LOGIN_FAILURES[key] if now - t < _RATE_LIMIT_WINDOW_SEC]
    _LOGIN_FAILURES[key] = recent
    if len(recent) >= _RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de login. Aguarde 1 minuto e tente novamente.",
        )


def _record_login_failure(key: str):
    _LOGIN_FAILURES[key].append(time.monotonic())


def _clear_login_failures(key: str):
    _LOGIN_FAILURES.pop(key, None)


def _demo_seed_enabled() -> bool:
    return os.getenv("ENABLE_DEMO_SEED", "1").strip() != "0"

def slugify(text: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    slug = re.sub(r"[\s_-]+", "-", slug)
    return slug

@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    if os.getenv("ALLOW_PUBLIC_REGISTER", "1").strip() == "0":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cadastro público desativado neste ambiente.",
        )
    base_slug = slugify(request.company_name) or "empresa"
    slug = base_slug
    counter = 1
    while db.query(Tenant).filter(Tenant.slug == slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    tenant = Tenant(name=request.company_name, slug=slug)
    db.add(tenant)
    db.flush()

    existing_user = db.query(User).filter(User.email == request.email).first()
    if existing_user:
        db.rollback()
        raise HTTPException(status_code=400, detail="Este e-mail já está em uso")

    user = User(
        tenant_id=tenant.id,
        name=request.admin_name,
        email=request.email,
        password_hash=get_password_hash(request.password),
        role="ADMIN",
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.id, tenant_id=tenant.id, role=user.role)
    return Token(
        access_token=token,
        tenant_id=tenant.id,
        user_id=user.id,
        role=user.role,
        user_name=user.name
    )

@router.post("/login", response_model=Token)
def login(request: LoginRequest, http_request: Request, db: Session = Depends(get_db)):
    clean_email = request.email.strip().lower()
    client_ip = (http_request.client.host if http_request.client else "unknown")
    rate_key = f"{client_ip}:{clean_email}"
    _check_login_rate_limit(rate_key)

    user = db.query(User).filter(User.email == clean_email).first()

    # Fallback auto-seed apenas quando ENABLE_DEMO_SEED != 0
    if not user and _demo_seed_enabled() and (clean_email in ["admin@demo.com", "operador@demo.com", "teste@demo.com", "teste@teste.com"] or db.query(User).count() == 0):
        try:
            from app.seed import seed_database
            seed_database()
            user = db.query(User).filter(User.email == clean_email).first()
        except Exception:
            pass

    if not user or not verify_password(request.password, user.password_hash):
        _record_login_failure(rate_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha incorretos"
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário inativo")

    _clear_login_failures(rate_key)
    token = create_access_token(subject=user.id, tenant_id=user.tenant_id, role=user.role)
    return Token(
        access_token=token,
        tenant_id=user.tenant_id,
        user_id=user.id,
        role=user.role,
        user_name=user.name
    )

@router.post("/token", response_model=Token)
def login_for_swagger(http_request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    clean_email = (form_data.username or "").strip().lower()
    client_ip = (http_request.client.host if http_request.client else "unknown")
    rate_key = f"{client_ip}:{clean_email}"
    _check_login_rate_limit(rate_key)

    user = db.query(User).filter(User.email == clean_email).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        _record_login_failure(rate_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais inválidas"
        )
    _clear_login_failures(rate_key)
    token = create_access_token(subject=user.id, tenant_id=user.tenant_id, role=user.role)
    return Token(
        access_token=token,
        tenant_id=user.tenant_id,
        user_id=user.id,
        role=user.role,
        user_name=user.name
    )

@router.get("/me")
def read_current_user(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tenant = db.query(Tenant).filter(Tenant.id == current_user.tenant_id).first()
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role,
        "tenant": {
            "id": tenant.id if tenant else None,
            "name": tenant.name if tenant else None,
            "slug": tenant.slug if tenant else None
        }
    }


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


@router.post("/change-password")
def change_own_password(
    payload: ChangePasswordIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Senha atual incorreta.")
    if len((payload.new_password or "").strip()) < 6:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A nova senha deve ter pelo menos 6 caracteres.")
    current_user.password_hash = get_password_hash(payload.new_password.strip())
    from app.models.operations import AuditLog
    db.add(AuditLog(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        user_name=current_user.name,
        action="PASSWORD_CHANGE",
        entity="Conta & Segurança",
        details=f"Usuário {current_user.email} alterou a própria senha.",
    ))
    db.commit()
    return {"message": "Senha alterada com sucesso!"}


class CreateTenantUserRequest(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = "OPERATOR"  # ADMIN ou OPERATOR


@router.get("/users")
def list_tenant_users(
    current_user: User = Depends(require_roles(["ADMIN"])),
    db: Session = Depends(get_db),
):
    users = db.query(User).filter(User.tenant_id == current_user.tenant_id).order_by(User.created_at.asc()).all()
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "is_active": u.is_active,
        }
        for u in users
    ]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_tenant_user(
    payload: CreateTenantUserRequest,
    current_user: User = Depends(require_roles(["ADMIN"])),
    db: Session = Depends(get_db),
):
    clean_email = payload.email.strip().lower()
    if db.query(User).filter(User.email == clean_email).first():
        raise HTTPException(status_code=400, detail="Este e-mail já está cadastrado")
    role_val = "ADMIN" if payload.role.upper() == "ADMIN" else "OPERATOR"
    new_user = User(
        tenant_id=current_user.tenant_id,
        name=payload.name.strip(),
        email=clean_email,
        password_hash=get_password_hash(payload.password),
        role=role_val,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {
        "id": new_user.id,
        "name": new_user.name,
        "email": new_user.email,
        "role": new_user.role,
        "is_active": new_user.is_active,
    }


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tenant_user(
    user_id: str,
    current_user: User = Depends(require_roles(["ADMIN"])),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Você não pode excluir o próprio usuário logado")
    target = db.query(User).filter(User.id == user_id, User.tenant_id == current_user.tenant_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    db.delete(target)
    db.commit()
    return None

