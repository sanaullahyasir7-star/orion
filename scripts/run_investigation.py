"""Kicks off an ORION baseline investigation."""
from orion.core.database import Base, SessionLocal, engine
from orion.models.project import Project
from orion.core.orchestrator import Orchestrator
import json

def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    # Ensure we have a project
    project = db.query(Project).filter_by(name="Test RAG System").first()
    if not project:
        project = Project(name="Test RAG System", description="Baseline RAG")
        db.add(project)
        db.commit()
        db.refresh(project)

    print(f"Starting investigation for project: {project.name}")
    
    orchestrator = Orchestrator(db)
    investigation = orchestrator.run_baseline_investigation(project.id)
    
    print(f"\n--- INVESTIGATION COMPLETE ---")
    print(f"ID:     {investigation.id}")
    print(f"Status: {investigation.status}")
    print(f"Metrics: {investigation.baseline_metrics}")
    
    db.close()

if __name__ == "__main__":
    main()
