# bootstrap.py - Run once, then delete.
import shutil
from pathlib import Path

# 1. Delete old broken folders
for folder in ["src", "tests"]:
    p = Path(folder)
    if p.exists():
        shutil.rmtree(p)
        print(f"Deleted old {folder}/ folder")

# 2. Create clean structure
folders = [
    "src/orion/core", "src/orion/models", "src/orion/agents",
    "src/orion/engine", "src/orion/api", "src/orion/llm",
    "src/orion/utils", "tests",
]
for folder in folders:
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    (path / "__init__.py").touch(exist_ok=True)
Path("src/orion/__init__.py").touch(exist_ok=True)
print("Directory structure created")

# 3. Write the 4 core files automatically
Path("src/orion/core/config.py").write_text('''
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "ORION"
    VERSION: str = "0.1.0"
    DATABASE_URL: str = "sqlite:///./orion_local.db"
    SECRET_KEY: str = "change-this-in-production"
    MAX_EXPERIMENT_COST_USD: float = 1.00
    MAX_INVESTIGATION_COST_USD: float = 5.00

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
'''.lstrip(), encoding="utf-8")
print("Wrote config.py")

Path("src/orion/core/database.py").write_text('''
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from orion.core.config import settings

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
'''.lstrip(), encoding="utf-8")
print("Wrote database.py")

Path("src/orion/models/project.py").write_text('''
import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from orion.core.database import Base


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    system_config: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<Project(id={self.id}, name={self.name})>"
'''.lstrip(), encoding="utf-8")
print("Wrote project.py")

Path("tests/test_database.py").write_text('''
from orion.core.database import Base, SessionLocal, engine
from orion.models.project import Project


def test_database_setup_and_project_creation():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        new_project = Project(
            name="Test RAG System",
            description="A baseline RAG app for ORION to improve.",
        )
        db.add(new_project)
        db.commit()
        db.refresh(new_project)

        retrieved = db.query(Project).filter_by(name="Test RAG System").first()

        assert retrieved is not None, "Project was not saved!"
        assert retrieved.name == "Test RAG System"
        assert retrieved.id is not None
    finally:
        db.close()

    Base.metadata.drop_all(bind=engine)
'''.lstrip(), encoding="utf-8")
print("Wrote test_database.py")

print("✅ BOOTSTRAP COMPLETE! Now run: uv run pytest -v")