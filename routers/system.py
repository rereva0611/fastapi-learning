from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from database import DBSession
from db_models import WorkRecord

router = APIRouter(tags=["System"])


class Statistics(BaseModel):
    total: int = Field(ge=0)
    average_rating: float | None = Field(ge=0, le=10)


@router.get("/")
def read_root():
    return {"message": "Yuri Archive API"}


@router.get("/health")
def get_health():
    return {"status": "healthy"}


@router.get("/statistics", response_model=Statistics)
def get_statistics(db: DBSession):
    stmt = select(func.count(WorkRecord.id), func.avg(WorkRecord.rating))
    total, average = db.execute(stmt).one()
    return {
        "total": total,
        "average_rating": round(average, 2) if average is not None else None,
    }
