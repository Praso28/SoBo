"""
End-to-end render: a short background clip is looped to the full 15s target,
composited with the quote overlay and audio, and passes validation.
"""

import numpy as np
import pytest
from moviepy import AudioClip, ColorClip
from PIL import ImageFont

from agents.renderer import RendererAgent
from core.context import RunContext
from core.schemas import Content, ContentType, PlatformType, VisualStyle

pytestmark = pytest.mark.slow


def _find_font():
    for name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf", "Carlito-Bold.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, 20).path
        except OSError:
            continue
    import glob

    fonts = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)
    if not fonts:
        pytest.skip("No TrueType font available")
    return fonts[0]


def test_render_loops_short_background(tmp_path):
    bg_dir = tmp_path / "bg_videos"
    bg_dir.mkdir()
    ColorClip(size=(270, 480), color=(40, 90, 160), duration=3).write_videofile(
        str(bg_dir / "bg.mp4"), fps=24, codec="libx264", audio=False, logger=None
    )
    audio_path = tmp_path / "audio.mp3"
    AudioClip(lambda t: 0.2 * np.sin(2 * np.pi * 330 * t), duration=4, fps=44100).write_audiofile(
        str(audio_path), fps=44100, logger=None
    )

    renderer = RendererAgent(
        bg_videos_dir=str(bg_dir),
        output_dir=str(tmp_path / "out"),
        audio_path=str(audio_path),
        font_path=_find_font(),
    )
    ctx = RunContext(run_id="render-test")
    ctx.data["content"] = Content(
        title="Test",
        text="Stay hungry, stay foolish.",
        platform=PlatformType.YOUTUBE,
        content_type=ContentType.QUOTE_VIDEO,
        visual_style=VisualStyle.MINIMAL,
        quote="Stay hungry, stay foolish.",
        author="Stewart Brand",
    )

    result = renderer.act(ctx)

    assert result.duration == pytest.approx(15.0, abs=0.2)
    assert result.resolution == (1080, 1920)
    assert result.has_audio
    assert (tmp_path / "out" / "render-test.mp4").exists()
