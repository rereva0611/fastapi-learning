from sqlalchemy import String, Text, Index, ForeignKey, Table, Column, BigInteger
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


work_tags = Table(
    "work_tags",
    Base.metadata,
    Column("work_id", ForeignKey("works.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class WorkRecord(Base):
    __tablename__ = "works"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    release_year: Mapped[int | None] = mapped_column()
    rating: Mapped[float | None] = mapped_column()
    original_title: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str] = mapped_column(
        String(2000), default="", server_default=""
    )

    alternative_titles: Mapped[list["WorkTitleRecord"]] = relationship(
        back_populates="work", cascade="all, delete-orphan"
    )
    tags: Mapped[list["TagRecord"]] = relationship(
        secondary=work_tags, back_populates="works"
    )


class WorkTitleRecord(Base):
    __tablename__ = "work_titles"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_id: Mapped[int] = mapped_column(ForeignKey("works.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    language: Mapped[str] = mapped_column(String(2))
    work: Mapped["WorkRecord"] = relationship(back_populates="alternative_titles")


class TagRecord(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200, collation="NOCASE"), unique=True)
    works: Mapped[list["WorkRecord"]] = relationship(
        secondary=work_tags, back_populates="tags"
    )


title_unique_index = Index(
    "ux_works_title", WorkRecord.title.collate("NOCASE"), unique=True
)


class UserRecord(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    username: Mapped[str] = mapped_column(String(32), unique=True)

    email: Mapped[str] = mapped_column(String(254), unique=True)

    hashed_password: Mapped[str] = mapped_column(String(255))

    role: Mapped[str] = mapped_column(String(20), default="user")

    is_active: Mapped[bool] = mapped_column(default=True)


class RefreshTokenRecord(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    token_hash: Mapped[str] = mapped_column(String(64), unique=True)

    family_id: Mapped[str] = mapped_column(String(32), index=True)

    created_at: Mapped[int] = mapped_column(BigInteger)

    expires_at: Mapped[int] = mapped_column(BigInteger)

    used_at: Mapped[int | None] = mapped_column(BigInteger)

    revoked_at: Mapped[int | None] = mapped_column(BigInteger)
