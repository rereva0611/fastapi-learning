
from typing import Annotated, Literal, Self

from fastapi import FastAPI, Query, Path, Body, HTTPException, Response
from pydantic import (
    BaseModel,
    Field,
    model_validator,
    field_validator,
    ValidationError
)


app = FastAPI(
    title="Yuri Archive API",
    description="公共百合资料库后端",
    version="0.1.0"
)


# ==================== 数据模型 ====================


class WorkTitle(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    language: Literal["zh", "ja", "en"] = "zh"

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = value.strip()

        if not cleaned:
            raise ValueError("Title cannot be blank")

        return cleaned


class WorkCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    original_title: str | None = None

    release_year: int | None = Field(
        default=None, ge=1900, le=2100
    )

    description: str = Field(
        default="", max_length=2000
    )

    tags: list[str] = Field(
        default_factory=list, max_length=10
    )

    alternative_titles: list[WorkTitle] = Field(
        default_factory=list
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = value.strip()

        if not cleaned:
            raise ValueError("Title cannot be blank")

        return cleaned

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        cleaned_tags: list[str] = []
        seen: set[str] = set()

        for tag in value:
            cleaned = tag.strip()

            if not cleaned:
                raise ValueError("Tag cannot be blank")

            key = cleaned.lower()

            if key in seen:
                raise ValueError(f"Duplicate tag: {cleaned}")

            seen.add(key)
            cleaned_tags.append(cleaned)

        return cleaned_tags

    @model_validator(mode="after")
    def validate_alternative_titles(self) -> Self:
        main_title = self.title.strip().lower()

        for alt in self.alternative_titles:
            if alt.title.strip().lower() == main_title:
                raise ValueError(
                    "Alternative title cannot be the same "
                    "as the main title"
                )

        return self


class Work(WorkCreate):
    id: int = Field(gt=0)

    rating: float | None = Field(
        default=None, ge=0, le=10
    )


class WorkBrief(BaseModel):
    id: int
    title: str
    rating: float | None = None
    release_year: int | None = None
    tags: list[str] = Field(default_factory=list)


class WorkUpdate(BaseModel):
    title: str | None = Field(
        default=None, min_length=1, max_length=200
    )

    original_title: str | None = None

    release_year: int | None = Field(
        default=None, ge=1900, le=2100
    )

    description: str | None = Field(
        default=None, max_length=2000
    )

    tags: list[str] | None = Field(
        default=None, max_length=10
    )

    alternative_titles: list[WorkTitle] | None = None


class Statistics(BaseModel):
    total: int = Field(ge=0)
    average_rating: float | None = Field(ge=0, le=10)


# ==================== 模拟数据库 ====================


works = [
    {"id": 1, "title": "终将成为你", "rating": 10.0},
    {"id": 2, "title": "安达与岛村", "rating": 9.5},
    {"id": 3, "title": "我爱艾米", "rating": 8.5},
    {"id": 4, "title": "citrus", "rating": 8.0},
    {"id": 5, "title": "摇曳百合", "rating": None},
    {"id": 6, "title": "citrus+", "rating": 9.0}
]


# ==================== 工具函数 ====================


def normalize_title(title: str) -> str:
    """统一用于标题比较的格式。"""

    return title.strip().lower()


def calculate_average(
    ratings: list[float | None]
) -> float | None:
    """计算平均评分，忽略未评分作品。"""

    valid_ratings = [
        rating for rating in ratings
        if rating is not None
    ]

    return (
        sum(valid_ratings) / len(valid_ratings)
        if valid_ratings else None
    )


def find_work_index(work_id: int) -> int:
    """根据作品 ID 查找列表索引，不存在则返回 404。"""

    for index, work in enumerate(works):
        if work["id"] == work_id:
            return index

    raise HTTPException(
        status_code=404,
        detail=f"Work with id {work_id} not found"
    )


def check_duplicate_title(
    title: str,
    exclude_id: int | None = None
) -> None:
    """检查标题冲突，可排除正在修改的作品自身。"""

    key = normalize_title(title)

    for work in works:
        if work["id"] == exclude_id:
            continue

        if normalize_title(work["title"]) == key:
            raise HTTPException(
                status_code=409,
                detail=f"Duplicate title: {title}"
            )


def save_works(items: list[WorkCreate]) -> list[dict]:
    """统一处理单个或多个作品的创建。"""

    # 1. 检查已有作品和本次投稿内部的重复标题

    seen = {
        normalize_title(work["title"])
        for work in works
    }

    for item in items:
        key = normalize_title(item.title)

        if key in seen:
            raise HTTPException(
                status_code=409,
                detail=f"Work already exists: {item.title}"
            )

        seen.add(key)

    # 2. 分配 ID 并构造全部新作品

    created = []

    next_id = max(
        (work["id"] for work in works),
        default=0
    ) + 1

    for item in items:
        new_work = Work(
            id=next_id,
            **item.model_dump()
        )

        created.append(new_work.model_dump())
        next_id += 1

    # 3. 全部检查通过后，统一保存

    works.extend(created)

    return created


# ==================== 基础接口 ====================


@app.get("/")
def read_root():
    return {"message": "Yuri Archive API"}


@app.get("/health")
def get_health():
    return {"status": "healthy"}


@app.get("/statistics", response_model=Statistics)
def get_statistics():
    average = calculate_average(
        [work["rating"] for work in works]
    )

    return {
        "total": len(works),
        "average_rating": (
            round(average, 2)
            if average is not None else None
        )
    }


# ==================== GET：读取作品 ====================


@app.get("/works", response_model=list[Work])
def get_works(
    keyword: Annotated[
        str | None, Query(max_length=100)
    ] = None,

    min_rating: Annotated[
        float | None, Query(ge=0, le=10)
    ] = None,

    descending: bool = False,

    skip: Annotated[int, Query(ge=0)] = 0,

    limit: Annotated[int, Query(ge=1, le=100)] = 10
):
    filtered_works = works

    # 1. 关键词搜索

    if keyword:
        filtered_works = [
            work for work in filtered_works
            if keyword.lower() in work["title"].lower()
        ]

    # 2. 评分筛选

    if min_rating is not None:
        filtered_works = [
            work for work in filtered_works
            if work["rating"] is not None
            and work["rating"] >= min_rating
        ]

    # 3. 评分排序

    if descending:
        filtered_works = sorted(
            filtered_works,
            key=lambda work: (
                work["rating"]
                if work["rating"] is not None
                else float("-inf")
            ),
            reverse=True
        )

    # 4. 分页

    return filtered_works[skip:skip + limit]


@app.get("/works/top", response_model=Work | None)
def get_top_works():
    return max(
        (
            work for work in works
            if work["rating"] is not None
        ),
        key=lambda work: work["rating"],
        default=None
    )


@app.get("/works/brief", response_model=list[WorkBrief])
def get_works_brief():
    return works


@app.get("/works/{work_id}", response_model=Work)
def get_work(
    work_id: Annotated[int, Path(gt=0)]
):
    index = find_work_index(work_id)

    return works[index]


# ==================== POST：创建作品 ====================


@app.post(
    "/works",
    response_model=Work,
    status_code=201
)
def create_work(work: WorkCreate):
    return save_works([work])[0]


@app.post(
    "/works/batch",
    response_model=list[Work],
    status_code=201
)
def batch_works(
    items: Annotated[
        list[WorkCreate],
        Body(min_length=1, max_length=100)
    ]
):
    return save_works(items)


# ==================== PUT：整体更新 ====================


@app.put("/works/{work_id}", response_model=Work)
def replace_work(
    work_id: Annotated[int, Path(gt=0)],
    work: WorkCreate
):
    # 1. 查找原作品

    index = find_work_index(work_id)

    # 2. 检查标题冲突

    check_duplicate_title(
        work.title,
        exclude_id=work_id
    )

    # 3. 构造完整的新作品，保留 ID 和评分

    new_work = Work(
        id=work_id,
        rating=works[index]["rating"],
        **work.model_dump()
    )

    # 4. 替换原数据

    works[index] = new_work.model_dump()

    return new_work


# ==================== PATCH：局部更新 ====================


@app.patch("/works/{work_id}", response_model=Work)
def update_work(
    work_id: Annotated[int, Path(gt=0)],
    work: WorkUpdate
):
    # 1. 查找原作品

    index = find_work_index(work_id)

    # 2. 提取客户端明确提交的字段

    updates = work.model_dump(exclude_unset=True)

    # 3. 合并原始数据与更新数据

    merged = {
        **works[index],
        **updates
    }

    # 4. 重新校验完整模型

    try:
        updated_work = Work.model_validate(merged)

    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    # 5. 检查标题冲突

    check_duplicate_title(
        updated_work.title,
        exclude_id=work_id
    )

    # 6. 全部检查通过后保存

    works[index] = updated_work.model_dump()

    return updated_work


# ==================== DELETE：删除作品 ====================


@app.delete(
    "/works/{work_id}",
    status_code=204
)
def delete_work(
    work_id: Annotated[int, Path(gt=0)]
):
    index = find_work_index(work_id)

    works.pop(index)

    return Response(status_code=204)
