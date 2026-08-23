import uuid

from orion.core.database import Base, SessionLocal, engine
from orion.models.project import Project


def test_database_setup_and_project_creation():
    Base.metadata.create_all(bind=engine)

    # Unique name so the test never collides with existing data
    unique_name = f"Test Project {uuid.uuid4()}"

    db = SessionLocal()
    try:
        new_project = Project(
            name=unique_name,
            description="A baseline RAG app for ORION to improve.",
        )
        db.add(new_project)
        db.commit()
        db.refresh(new_project)

        retrieved = db.query(Project).filter_by(name=unique_name).first()

        assert retrieved is not None, "Project was not saved!"
        assert retrieved.name == unique_name
        assert retrieved.id is not None
    finally:
        db.close()

    Base.metadata.drop_all(bind=engine)
