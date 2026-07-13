"""
Base Repository pattern for Stavian — generic OOP data access layer.
All concrete repositories inherit from BaseRepository[T].
"""
from typing import Generic, TypeVar, Type, Optional, List, Any
from sqlalchemy.orm import Session
from app.core.database import Base

T = TypeVar("T", bound=Base)


class BaseRepository(Generic[T]):
    """
    Generic repository providing standard CRUD operations for any SQLAlchemy model.
    Concrete repositories extend this class and inject model-specific query logic.
    """

    def __init__(self, model: Type[T], db: Session):
        self.model = model
        self.db = db

    def get(self, id: Any) -> Optional[T]:
        return self.db.query(self.model).filter(self.model.id == id).first()

    def list(self, limit: int = 100, offset: int = 0) -> List[T]:
        return self.db.query(self.model).offset(offset).limit(limit).all()

    def create(self, obj: T) -> T:
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update(self) -> None:
        self.db.commit()

    def delete(self, obj: T) -> None:
        self.db.delete(obj)
        self.db.commit()

    def save(self, obj: T) -> T:
        """Add and commit, return refreshed object."""
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj
