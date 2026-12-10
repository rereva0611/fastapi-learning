import sqlite3
from typing import Annotated
from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query, Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from auth import get_current_user, require_admin, require_reviewer
from database import DBSession
from db_models import WorkRecord, WorkTitleRecord, TagRecord
from work_models import Work, WorkBrief, WorkCreate, WorkTitle, WorkUpdate

router = APIRouter(prefix="/works", tags=["Works"])
WorkID = Annotated[int, Path(gt=0)]

# 查询与响应转换


def get_pagination(
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> dict[str, int]:
    return {"skip": skip, "limit": limit}


Pagination = Annotated[dict[str, int], Depends(get_pagination)]


def get_record_or_404(db: Session, work_id: int) -> WorkRecord:
    record = db.get(WorkRecord, work_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Work not found")
    return record


def to_work_response(record: WorkRecord) -> Work:
    return Work(
        id=record.id,
        title=record.title,
        original_title=record.original_title,
        release_year=record.release_year,
        rating=record.rating,
        description=record.description,
        tags=[tag.name for tag in record.tags],
        alternative_titles=[
            WorkTitle(title=alt.title, language=alt.language)
            for alt in record.alternative_titles
        ],
    )


# 写入与事务


def commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        code = getattr(exc.orig, "sqlite_errorcode", None)
        if code in (
            sqlite3.SQLITE_CONSTRAINT_UNIQUE,
            sqlite3.SQLITE_CONSTRAINT_PRIMARYKEY,
        ):
            raise HTTPException(
                status_code=409, detail="Unique constraint conflict"
            ) from exc
        raise


def resolve_tags(db: Session, names: list[str]) -> dict[str, TagRecord]:
    if not names:
        return {}
    existing = db.scalars(select(TagRecord).where(TagRecord.name.in_(names))).all()
    tags_by_name = {tag.name.lower(): tag for tag in existing}
    for name in names:
        key = name.lower()
        if key not in tags_by_name:
            tags_by_name[key] = TagRecord(name=name)
    return tags_by_name


def apply_work(
    record: WorkRecord,
    work: WorkCreate,
    tags_by_name: dict[str, TagRecord],
    *,
    replace_tags: bool = True,
    replace_titles: bool = True,
) -> None:
    record.title = work.title
    record.original_title = work.original_title
    record.release_year = work.release_year
    record.description = work.description
    if replace_tags:
        record.tags = [tags_by_name[name.lower()] for name in work.tags]
    if replace_titles:
        record.alternative_titles = [
            WorkTitleRecord(title=alt.title, language=alt.language)
            for alt in work.alternative_titles
        ]


def save_db_works(items: list[WorkCreate], db: Session) -> list[Work]:
    names = [name for item in items for name in item.tags]
    tags_by_name = resolve_tags(db, names)
    records = []
    for item in items:
        record = WorkRecord()
        apply_work(record, item, tags_by_name)
        records.append(record)
    db.add_all(records)
    commit_or_conflict(db)
    return [to_work_response(record) for record in records]


def update_db_record(
    db: Session,
    record: WorkRecord,
    work: WorkCreate,
    *,
    replace_tags: bool = True,
    replace_titles: bool = True,
) -> Work:
    tags_by_name = resolve_tags(db, work.tags) if replace_tags else {}
    with db.no_autoflush:
        apply_work(
            record,
            work,
            tags_by_name,
            replace_tags=replace_tags,
            replace_titles=replace_titles,
        )
    commit_or_conflict(db)
    return to_work_response(record)


# GET：静态路径必须在 /{work_id} 前面注册


@router.get("", response_model=list[Work])
def get_works(
    db: DBSession,
    pagination: Pagination,
    keyword: Annotated[str | None, Query(max_length=100)] = None,
    min_rating: Annotated[float | None, Query(ge=0, le=10)] = None,
    descending: bool = False,
):
    stmt = select(WorkRecord).options(
        selectinload(WorkRecord.tags), selectinload(WorkRecord.alternative_titles)
    )
    if keyword:
        stmt = stmt.where(WorkRecord.title.icontains(keyword, autoescape=True))
    if min_rating is not None:
        stmt = stmt.where(WorkRecord.rating >= min_rating)
    if descending:
        stmt = stmt.order_by(WorkRecord.rating.desc(), WorkRecord.id)
    else:
        stmt = stmt.order_by(WorkRecord.id)
    stmt = stmt.offset(pagination["skip"]).limit(pagination["limit"])
    return [to_work_response(record) for record in db.scalars(stmt).all()]


@router.get("/top", response_model=Work | None)
def get_top_works(db: DBSession):
    stmt = (
        select(WorkRecord)
        .options(
            selectinload(WorkRecord.tags), selectinload(WorkRecord.alternative_titles)
        )
        .where(WorkRecord.rating.is_not(None))
        .order_by(WorkRecord.rating.desc(), WorkRecord.id)
        .limit(1)
    )
    record = db.scalar(stmt)
    return to_work_response(record) if record is not None else None


@router.get("/brief", response_model=list[WorkBrief])
def get_works_brief(db: DBSession, pagination: Pagination):
    stmt = (
        select(WorkRecord)
        .options(selectinload(WorkRecord.tags))
        .order_by(WorkRecord.id)
        .offset(pagination["skip"])
        .limit(pagination["limit"])
    )
    return [
        WorkBrief(
            id=r.id,
            title=r.title,
            rating=r.rating,
            release_year=r.release_year,
            tags=[t.name for t in r.tags],
        )
        for r in db.scalars(stmt).all()
    ]


@router.get("/{work_id}", response_model=Work)
def get_work(work_id: WorkID, db: DBSession):
    return to_work_response(get_record_or_404(db, work_id))


# POST


@router.post("", response_model=Work, status_code=201)
def create_work(
    work: WorkCreate, db: DBSession, user: Annotated[dict, Depends(get_current_user)]
):
    return save_db_works([work], db)[0]


@router.post("/batch", response_model=list[Work], status_code=201)
def batch_works(
    items: Annotated[list[WorkCreate], Body(min_length=1, max_length=100)],
    db: DBSession,
    user: Annotated[dict, Depends(require_admin)],
):
    return save_db_works(items, db)


# PUT / PATCH


@router.put("/{work_id}", response_model=Work)
def replace_work(
    work_id: WorkID,
    work: WorkCreate,
    db: DBSession,
    user: Annotated[dict, Depends(require_reviewer)],
):
    return update_db_record(db, get_record_or_404(db, work_id), work)


@router.patch("/{work_id}", response_model=Work)
def update_work(
    work_id: WorkID,
    work: WorkUpdate,
    db: DBSession,
    user: Annotated[dict, Depends(require_reviewer)],
):
    record = get_record_or_404(db, work_id)
    current = to_work_response(record).model_dump(exclude={"id", "rating"})
    updates = work.model_dump(exclude_unset=True)
    try:
        validated = WorkCreate.model_validate({**current, **updates})
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return update_db_record(
        db,
        record,
        validated,
        replace_tags="tags" in updates,
        replace_titles="alternative_titles" in updates,
    )


# DELETE


@router.delete("/{work_id}", status_code=204)
def delete_work(
    work_id: WorkID, db: DBSession, user: Annotated[dict, Depends(require_admin)]
):
    db.delete(get_record_or_404(db, work_id))
    db.commit()
    return Response(status_code=204)
