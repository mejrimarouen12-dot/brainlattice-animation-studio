from pathlib import Path
import importlib.util

MODULE = Path(__file__).resolve().parents[1] / "render_engine" / "assemble_episode.py"
spec = importlib.util.spec_from_file_location("assemble_episode", MODULE)
assembler = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(assembler)


def test_caption_timeline_covers_full_episode_without_gaps():
    assert assembler.CAPTIONS[0][0] == 0
    assert assembler.CAPTIONS[-1][1] == assembler.DURATION
    for current, following in zip(assembler.CAPTIONS, assembler.CAPTIONS[1:]):
        assert current[1] == following[0]
        assert current[1] > current[0]


def test_srt_time_format_is_valid_at_episode_boundary():
    assert assembler.srt_time(0) == "00:00:00,000"
    assert assembler.srt_time(70) == "00:01:10,000"


def test_narration_has_suitable_minimum_story_length():
    assert len(assembler.NARRATION.split()) >= 150
