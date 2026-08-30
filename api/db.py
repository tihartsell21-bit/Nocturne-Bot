"""Engine and session helpers."""

from collections.abc import Iterator

from sqlmodel import Session, SQLModel, create_engine

import config

connect_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(config.DATABASE_URL, echo=False, pool_pre_ping=True, connect_args=connect_args)


def init_db() -> None:
    import models  # noqa: F401  (registers tables on SQLModel.metadata)

    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
