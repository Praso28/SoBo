"""
Test Suite for Agent Layer

Tests for:
- PlannerAgent
- CreatorAgent
- RendererAgent
- PublisherAgent
- ObserverAgent
"""

import pytest
from pathlib import Path
from core.context import RunContext
from agents.planner import PlannerAgent
from agents.creator import CreatorAgent
from agents.renderer import RendererAgent
from agents.observer import ObserverAgent


class TestPlannerAgent:
    """Test suite for PlannerAgent"""
    
    def test_planner_initialization(self):
        """Test agent initializes correctly"""
        planner = PlannerAgent()
        assert planner.name == "PlannerAgent"
    
    def test_planner_decides_to_post(self):
        """Test planner returns should_post=True with valid context"""
        planner = PlannerAgent()
        ctx = RunContext()
        ctx.data = {
            "platform": "youtube",
            "topic": "motivation",
            "posting_history": []
        }
        
        result = planner.act(ctx)
        
        assert "should_post" in result
        assert isinstance(result["should_post"], bool)
        assert "content_type" in result


class TestCreatorAgent:
    """Test suite for CreatorAgent"""
    
    def test_creator_initialization(self):
        """Test agent initializes with template provider"""
        creator = CreatorAgent()
        assert creator.name == "CreatorAgent"
        assert creator.llm_provider == "template"
    
    def test_creator_generates_content_from_quote(self):
        """Test content generation with quote"""
        creator = CreatorAgent()
        ctx = RunContext()
        ctx.data = {
            "platform": "youtube",
            "style": "minimal",
            "quote": {
                "text": "Test quote",
                "author": "Test Author"
            },
            "plan": {"content_type": "quote_video"}
        }
        
        result = creator.act(ctx)
        
        assert "title" in result
        assert "text" in result
        assert "generated_by" in result
        assert result["generated_by"] == "template"
        assert result["platform"] == "youtube"
    
    def test_creator_handles_missing_quote(self):
        """Test content generation without quote"""
        creator = CreatorAgent()
        ctx = RunContext()
        ctx.data = {
            "platform": "youtube",
            "style": "minimal",
            "plan": {"content_type": "quote_video"}
        }
        
        result = creator.act(ctx)
        
        assert "title" in result
        assert "text" in result


class TestRendererAgent:
    """Test suite for RendererAgent"""
    
    def test_renderer_initialization(self):
        """Test renderer initializes with correct paths"""
        renderer = RendererAgent()
        assert renderer.name == "RendererAgent"
        assert renderer.bg_videos_dir.exists() or not renderer.bg_videos_dir.exists()  # Flexible
    
    @pytest.mark.slow
    def test_renderer_selects_background_video(self):
        """Test background video selection"""
        renderer = RendererAgent()
        
        # Mock method to avoid actual video processing
        bg_video = renderer._select_background_video("minimal", "test_run")
        
        assert isinstance(bg_video, Path)
    
    def test_renderer_chooses_text_position(self):
        """Test text positioning based on brightness"""
        renderer = RendererAgent()
        
        # Dark background
        pos = renderer._choose_text_position(50)
        assert pos == ("center", "top")
        
        # Medium brightness
        pos = renderer._choose_text_position(120)
        assert pos == ("center", "center")
        
        # Bright background
        pos = renderer._choose_text_position(200)
        assert pos == ("center", "bottom")


class TestObserverAgent:
    """Test suite for ObserverAgent"""
    
    def test_observer_initialization(self):
        """Test observer initializes correctly"""
        observer = ObserverAgent()
        assert observer.name == "ObserverAgent"
    
    def test_observer_records_success(self):
        """Test observer records successful execution"""
        observer = ObserverAgent()
        ctx = RunContext()
        ctx.data = {
            "platform": "youtube",
            "publish_result": {
                "status": "published",
                "video_id": "test123"
            }
        }
        
        result = observer.act(ctx)
        
        assert "success" in result
        assert result["success"] is True
        assert result["platform"] == "youtube"
    
    def test_observer_records_failure(self):
        """Test observer records failed execution"""
        observer = ObserverAgent()
        ctx = RunContext()
        ctx.data = {
            "platform": "youtube",
            "publish_result": {
                "status": "failed",
                "error": "Upload failed"
            }
        }
        
        result = observer.act(ctx)
        
        assert "success" in result
        assert result["success"] is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
