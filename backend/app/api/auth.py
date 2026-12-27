from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.errors import DuplicateKeyError

from ..core.database import get_database
from ..core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from ..repositories.users import (
    create_user,
    find_user_by_email,
    find_user_by_id,
    update_user_profile,
)
from ..schemas.auth import (
    AuthResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileUpdate,
    RegisterRequest,
    UserResponse,
)

router = APIRouter(prefix="/api", tags=["authentication"])
bearer = HTTPBearer(auto_error=False)


def public_user(document: dict) -> UserResponse:
    return UserResponse(
        id=document["id"],
        email=document["email"],
        name=document["name"],
        profile=document["profile"],
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        user_id = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    user = find_user_by_id(get_database(), user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    return user


@router.post("/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest) -> AuthResponse:
    database = get_database()
    if find_user_by_email(database, str(payload.email)):
        raise HTTPException(status_code=409, detail="Email already registered")
    profile = payload.profile.model_dump(exclude_none=True) if payload.profile else {}
    if "diet" in profile:
        profile["diet"] = profile["diet"].value
    if "addresses" in profile:
        profile["addresses"] = [
            address.model_dump() if hasattr(address, "model_dump") else address
            for address in payload.profile.addresses
        ]
    if "default_budget" in profile:
        profile["default_budget"] = profile.pop("default_budget")
    try:
        user = create_user(
            database,
            email=str(payload.email),
            password_hash=hash_password(payload.password),
            name=payload.name,
            profile=profile,
        )
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="Email already registered") from exc
    token = create_access_token(user["id"])
    return AuthResponse(user=public_user(user), token=token)


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest) -> AuthResponse:
    user = find_user_by_email(get_database(), str(payload.email))
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return AuthResponse(
        user=public_user(user),
        token=create_access_token(user["id"]),
    )


@router.get("/users/me", response_model=UserResponse)
def get_profile(current_user: dict = Depends(get_current_user)) -> UserResponse:
    return public_user(current_user)


@router.patch("/users/me", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdate,
    current_user: dict = Depends(get_current_user),
) -> UserResponse:
    updates = payload.model_dump(exclude_none=True)
    name = updates.pop("name", None)
    if "diet" in updates:
        updates["diet"] = updates["diet"].value
    if "addresses" in updates:
        updates["addresses"] = [
            address.model_dump() for address in payload.addresses
        ]
    if "default_budget" in updates:
        updates["default_budget"] = updates.pop("default_budget")
    updated = update_user_profile(
        get_database(),
        current_user["id"],
        updates,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="User not found")
    if name is not None:
        updated = get_database()["users"].find_one_and_update(
            {"id": current_user["id"]},
            {"$set": {"name": name.strip()}},
            return_document=True,
        )
    return public_user(updated)


@router.post("/eval/token", response_model=EvalTokenResponse)
def eval_token(payload: EvalTokenRequest) -> EvalTokenResponse:
    database = get_database()
    from uuid import uuid4

    unique_id = str(uuid4())
    user = create_user(
        database,
        email=f"eval-{unique_id}@example.com",
        password_hash=hash_password(unique_id),
        name=f"Evaluation User {unique_id[:8]}",
        profile={
            "addresses": [{
                "label": "Evaluation",
                "city": payload.city,
                "is_default": True,
            }],
            "diet": payload.diet.value,
            "allergens": [item.strip().lower() for item in payload.allergens if item.strip()],
            "default_budget": payload.budget,
        },
    )
    return EvalTokenResponse(token=create_access_token(user["id"]))
