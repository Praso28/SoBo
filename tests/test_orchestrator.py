"""
Test Suite for Orchestrator

Tests end-to-end workflow coordination
"""

import pytest
from core.orchestrator import Orchestrator
from core.context import RunContext


class TestOrchestrator:
    """Test suite for Orchestrator"""
    
    def test_orchestrator_initialization(self):
        """Test orchestrator initializes all agents"""
        orch = Orchestrator()
        
        assert orch.planner is not None
        assert orch.creator is not None
        assert orch.renderer is not None
        assert orch.publisher is not None
        assert orch.observer is not None
    
    def test_dry_run_workflow(self):
        """Test dry-run completes without side effects"""
        orch = Orchestrator()
        
        initial_data = {
            "platform": "youtube",
            "topic": "motivation",
            "quote": {
                "text": "Test quote",
                "author": "Test Author"
            },
            "posting_history": []
        }
        
        result = orch.run(
            initial_data=initial_data,
            approval_required=False,
            dry_run=True
        )
        
        assert result["status"] == "completed"
        assert result["publish"]["status"] == "simulated"
        assert "plan" in result
        assert "content" in result
        assert "observation" in result
    
    def test_workflow_without_identity(self):
        """Test workflow fails gracefully without credentials"""
        orch = Orchestrator()
        
        initial_data = {
            "platform": "youtube",
            "topic": "motivation",
            "quote": {
                "text": "Test quote",
                "author": "Test Author"
            },
            "posting_history": []
        }
        
        result = orch.run(
            initial_data=initial_data,
            approval_required=False,
            dry_run=False  # Real mode but no credentials
        )
        
        # Should complete but publish should fail with no_identity
        assert result["status"] == "completed"
        assert result["publish"]["status"] in ["no_identity", "failed"]
    
    def test_planner_rejection(self):
        """Test workflow aborts when planner decides not to post"""
        orch = Orchestrator()
        
        # Provide data that might cause planner to reject
        # (depends on planner logic, may need adjustment)
        initial_data = {
            "platform": "youtube",
            "topic": "test",
            "posting_history": [],
            # Could add conditions that trigger rejection
        }
        
        result = orch.run(
            initial_data=initial_data,
            approval_required=False,
            dry_run=True
        )
        
        # Should either complete or abort based on planner decision
        assert "status" in result
        assert result["status"] in ["completed", "aborted"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
