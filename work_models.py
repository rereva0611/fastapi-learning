from typing import Literal, Self
from pydantic import BaseModel, Field, field_validator, model_validator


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
    release_year: int | None = Field(default=None, ge=1900, le=2100)
    description: str = Field(default="", max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=10)
    alternative_titles: list[WorkTitle] = Field(default_factory=list)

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
            if len(cleaned) > 200:
                raise ValueError("Tag is too long")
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
                    "Alternative title cannot be the same as the main title"
                )
        return self


class Work(WorkCreate):
    id: int = Field(gt=0)
    rating: float | None = Field(default=None, ge=0, le=10)


class WorkUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    original_title: str | None = None
    release_year: int | None = Field(default=None, ge=1900, le=2100)
    description: str | None = Field(default=None, max_length=2000)
    tags: list[str] | None = Field(default=None, max_length=10)
    alternative_titles: list[WorkTitle] | None = None


class WorkBrief(BaseModel):
    id: int
    title: str
    rating: float | None = None
    release_year: int | None = None
    tags: list[str] = Field(default_factory=list)
