"""
Test Suite for Agent Layer

Tests for:
- PlannerAgent
- CreatorAgent
- RendererAgent
- PublisherAgent
- ObserverAgent

Phase 1: Updated to use typed schemas
"""

import pytest
from pathlib import Path
from core.context import RunContext
from core.schemas import Plan, Content, RenderResult, ContentType, PlatformType, VisualStyle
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
        """Test planner returns Plan object with valid context"""
        planner = PlannerAgent()
        ctx = RunContext()
        ctx.data = {
            "platform": "youtube",
            "topic": "motivation",
            "posting_history": []
        }
        
        result: Plan = planner.act(ctx)
        
        # Typed checks
        assert isinstance(result, Plan)
        assert isinstance(result.should_post, bool)
        assert result.should_post == True
        assert result.content_type == ContentType.QUOTE_VIDEO
        assert result.platform == PlatformType.YOUTUBE
        assert "daily_limit" in result.constraints


class TestCreatorAgent:
    """Test suite for CreatorAgent"""
    
    def test_creator_initialization(self):
        """Test agent initializes with template provider"""
        creator = CreatorAgent()
        assert creator.name == "CreatorAgent"
        assert creator.llm_provider == "template"
    
    def test_creator_generates_content_from_quote(self):
        """Test content generation with quote (returns Content object)"""
        creator = CreatorAgent()
        ctx = RunContext()
        ctx.data = {
            "platform": "youtube",
            "style": "minimal",
            "quote": {
                "text": "Test quote",
                "author": "Test Author"
            },
            "plan": Plan(
                should_post=True,
                content_type=ContentType.QUOTE_VIDEO,
                platform=PlatformType.YOUTUBE,
                constraints={}
            )
        }
        
        result: Content = creator.act(ctx)
        
        # Typed checks
        assert isinstance(result, Content)
        assert result.title
        assert result.text
        assert result.platform == PlatformType.YOUTUBE
        assert result.content_type == ContentType.QUOTE_VIDEO
        assert result.visual_style == VisualStyle.MINIMAL
        assert result.metadata["generated_by"] == "template"
        assert result.author == "Test Author"
        assert result.quote == "Test quote"
    
    def test_creator_handles_missing_quote(self):
        """Test content generation without quote"""
        creator = CreatorAgent()
        ctx = RunContext()
        ctx.data = {
            "platform": "youtube",
            "style": "minimal",
            "plan": Plan(
                should_post=True,
                content_type=ContentType.QUOTE_VIDEO,
                platform=PlatformType.YOUTUBE,
                constraints={}
            )
        }
        
        result: Content = creator.act(ctx)
        
        # Typed checks
        assert isinstance(result, Content)
        assert result.title
        assert result.text


class TestRendererAgent:
    """Test suite for RendererAgent"""
    
    def test_renderer_initialization(self):
        """Test renderer initializes with modular components"""
        renderer = RendererAgent()
        assert renderer.name == "RendererAgent"
        
        # Check modular components exist
        assert hasattr(renderer, 'selector')
        assert hasattr(renderer, 'compositor')
        assert hasattr(renderer, 'encoder')
        assert hasattr(renderer, 'validator')
        assert isinstance(renderer.output_dir, Path)
    
    @pytest.mark.slow
    def test_renderer_selects_background_video(self):
        """Test background video selection via selector module"""
        renderer = RendererAgent()
        
        # Test selector module directly
        try:
            bg_video = renderer.selector.select("minimal", "test_run")
            assert isinstance(bg_video, Path)
        except FileNotFoundError:
            # No background videos available in test environment
            pytest.skip("No background videos available for testing")
    
    def test_renderer_chooses_text_position(self):
        """Test text positioning based on brightness via compositor"""
        renderer = RendererAgent()
        
        # Dark background
        pos = renderer.compositor._choose_text_position(50)
        assert pos == ("center", "top")
        
        # Medium brightness
        pos = renderer.compositor._choose_text_position(120)
        assert pos == ("center", "center")
        
        # Bright background
        pos = renderer.compositor._choose_text_position(200)
        assert pos == ("center", "bottom")


class TestObserverAgent:
    """Test suite for ObserverAgent"""
    
    def test_observer_initialization(self):
        """Test observer initializes correctly"""
        observer = ObserverAgent()
        assert observer.name == "ObserverAgent"
    
    def test_observer_records_success(self):
        """Test observer records successful execution"""
        from core.schemas import PublishResult, ExecutionStatus, PlatformType
        
        observer = ObserverAgent()
        ctx = RunContext()
        
        # Create typed PublishResult
        publish_result = PublishResult(
            status=ExecutionStatus.SUCCESS,
            platform=PlatformType.YOUTUBE,
            run_id="test123",
            post_id="test123",
            post_url="https://youtube.com/watch?v=test123"
        )
        
        ctx.data = {
            "platform": "youtube",
            "publish_result": publish_result
        }
        
        result = observer.act(ctx)
        
        # Typed checks
        from core.schemas import Observation
        assert isinstance(result, Observation)
        assert result.publish_status == ExecutionStatus.SUCCESS
        assert result.platform == PlatformType.YOUTUBE
    
    def test_observer_records_failure(self):
        """Test observer records failed execution"""
        from core.schemas import PublishResult, ExecutionStatus, PlatformType
        
        observer = ObserverAgent()
        ctx = RunContext()
        
        # Create typed PublishResult with failure
        publish_result = PublishResult(
            status=ExecutionStatus.FAILED,
            platform=PlatformType.YOUTUBE,
            run_id="test456",
            error="Upload failed"
        )
        
        ctx.data = {
            "platform": "youtube",
            "publish_result": publish_result
        }
        
        result = observer.act(ctx)
        
        # Typed checks
        from core.schemas import Observation
        assert isinstance(result, Observation)
        assert result.publish_status == ExecutionStatus.FAILED
        # Error message is in metadata, not a direct field
        assert result.run_id == ctx.run_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
