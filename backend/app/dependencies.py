"""
FastAPI Dependencies
Dependency injection for database sessions, Redis, etc.
"""

from typing import Generator

from sqlalchemy.orm import Session

from db.database import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency.
    Yields a database session and ensures it's closed after use.
    
    Usage:
        @app.get("/items")
        def get_items(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def get_redis():
    """
    Redis connection dependency (optional).
    
    Usage:
        @app.get("/cache")
        async def get_cached(redis = Depends(get_redis)):
            ...
    """
    from app.config import settings
    
    if not settings.redis_enabled or not settings.redis_url:
        yield None
        return
    
    # TODO: Implement when Redis is enabled
    # import redis.asyncio as aioredis
    # client = aioredis.from_url(settings.redis_url)
    # try:
    #     yield client
    # finally:
    #     await client.close()
    yield None


def get_current_user():
    """
    Get current authenticated user dependency.
    
    Usage:
        @app.get("/profile")
        async def get_profile(user = Depends(get_current_user)):
            ...
    """
    # TODO: Implement JWT authentication
    return None  # Placeholder for now
