from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.database import get_db
from app.models.user import User
from app.schemas.auth import UserRegister, UserLogin, Token
from app.schemas.user import UserResponse
from app.services.auth import AuthService, get_current_user

router = APIRouter(tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserRegister, db: AsyncSession = Depends(get_db)):
    """
    Registers a new user on the platform.
    """
    # Check if user already exists
    query = select(User).where(User.email == user_data.email)
    result = await db.execute(query)
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email address already exists."
        )

    # Hash password and store user
    hashed_pwd = AuthService.hash_password(user_data.password)
    new_user = User(
        full_name=user_data.full_name,
        email=user_data.email,
        password_hash=hashed_pwd
    )
    
    db.add(new_user)
    await db.flush()  # Populates user id
    return new_user


@router.post("/login", response_model=Token)
async def login(response: Response, login_data: UserLogin, db: AsyncSession = Depends(get_db)):
    """
    Authenticates user and returns a token.
    Sets access_token in browser cookies for frontend views.
    """
    query = select(User).where(User.email == login_data.email)
    result = await db.execute(query)
    user = result.scalar_one_or_none()
    
    if not user or not AuthService.verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    # Generate token
    token = AuthService.create_access_token(user.id)
    
    # Store token in HTTP-only cookie
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        max_age=3600,
        expires=3600,
        samesite="lax",
        secure=False  # True in production
    )
    
    return {"access_token": token, "token_type": "bearer"}


@router.get("/profile", response_model=UserResponse)
async def get_profile(current_user: User = Depends(get_current_user)):
    """
    Returns the current logged-in user profile.
    """
    return current_user


@router.post("/logout")
async def logout(response: Response):
    """
    Clears the login session cookie.
    """
    response.delete_cookie("access_token")
    return {"message": "Successfully logged out."}
