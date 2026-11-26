from pydantic import BaseModel, Field

class Work(BaseModel):
    id: int = Field(ge=1)
    title: str = Field(max_length=200, min_length=1)
    original_title: str | None = Field(default=None)
    rating: float | None = Field(default=None, ge=0, le=10)
    release_year: int | None = Field(default=None, ge=1900, le=2100)
    description: str | None = Field(default="", max_length=1000)
    tags: list[str] | None = Field(default_factory=list, max_length=10)

data = {
    "id": "12",
    "title": "摇曳百合",
    "release_year": "2008",
    "rating": "9.5",
    "tags": ["轻百", "校园"]
}

work = Work.model_validate(data)

print(work.model_dump())

print(work.model_dump_json())