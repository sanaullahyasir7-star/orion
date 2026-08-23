import json
from orion.core.database import Base, SessionLocal, engine
from orion.models.project import Project
from orion.core.orchestrator import Orchestrator
from orion.models.investigation import Investigation

def test_orchestrator_runs_baseline():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    try:
        project = Project(name="Orchestrator Test Project", description="Test")
        db.add(project)
        db.commit()
        db.refresh(project)
        
        orchestrator = Orchestrator(db)
        inv = orchestrator.run_baseline_investigation(project.id)
        
        # Because baseline is ~64% accurate, target is 85%, it should transition to DIAGNOSING
        assert inv.status == "DIAGNOSING"
        assert inv.baseline_metrics is not None
        
        metrics = json.loads(inv.baseline_metrics)
        assert "recall_at_k" in metrics
        assert "answer_correctness" in metrics
    finally:
        # Cleanup
        db.query(Project).delete()
        db.query(Investigation).delete() # Clean up investigations too
        db.commit()
        db.close()
        Base.metadata.drop_all(bind=engine)
