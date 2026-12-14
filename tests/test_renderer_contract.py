from pathlib import Path
import importlib.util

MODULE = Path(__file__).resolve().parents[1] / "render_engine" / "assemble_episode.py"
spec = importlib.util.spec_from_file_location("assemble_episode", MODULE)
assembler = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(assembler)


def test_srt_time_format_is_valid_at_episode_boundary():
    assert assembler.srt_time(0) == "00:00:00,000"
    assert assembler.srt_time(70) == "00:01:10,000"


def test_webvtt_sentence_cues_are_parsed_with_real_timestamps(tmp_path):
    vtt = tmp_path / "narration.vtt"
    vtt.write_text(
        "WEBVTT\n\n"
        "00:00:00.120 --> 00:00:02.400\n"
        "<v Speaker>Pip thought the mountain was asleep.</v>\n\n"
        "00:00:02.600 --> 00:00:05.900\n"
        "<v Speaker>Earth's heat can melt solid rock.</v>\n",
        encoding="utf-8",
    )
    cues = assembler.parse_vtt_captions(vtt)
    assert cues[0] == (0.12, 2.4, "Pip thought the mountain was asleep.")
    assert cues[1] == (2.6, 5.9, "Earth's heat can melt solid rock.")


def test_captions_are_derived_from_speech_timing_and_grouped_readably(tmp_path):
    vtt = tmp_path / "narration.vtt"
    vtt.write_text(
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:00.400\n<v Speaker>Pip</v>\n\n"
        "00:00:00.400 --> 00:00:00.700\n<v Speaker>thought</v>\n\n"
        "00:00:00.700 --> 00:00:01.000\n<v Speaker>the</v>\n\n"
        "00:00:01.000 --> 00:00:01.500\n<v Speaker>mountain</v>\n\n"
        "00:00:01.500 --> 00:00:02.000\n<v Speaker>was</v>\n\n"
        "00:00:02.000 --> 00:00:02.500\n<v Speaker>asleep.</v>\n",
        encoding="utf-8",
    )
    captions = assembler.captions_from_vtt(vtt)
    assert len(captions) == 1
    assert captions[0] == (0.0, 2.5, "Pip thought the mountain was asleep.")


def test_speech_cue_grouping_preserves_timeline_order_and_bounds(tmp_path):
    vtt = tmp_path / "timed.vtt"
    vtt.write_text(
        "WEBVTT\\n\\n"
        "00:00:00.000 --> 00:00:00.250\\n<v Speaker>One</v>\\n\\n"
        "00:00:00.250 --> 00:00:00.500\\n<v Speaker>two</v>\\n\\n"
        "00:00:01.500 --> 00:00:01.800\\n<v Speaker>three</v>\\n",
        encoding="utf-8",
    )
    captions = assembler.captions_from_vtt(vtt)
    assert captions[0][0] == 0.0
    assert captions[-1][1] <= assembler.DURATION
    assert all(end > start for start, end, _ in captions)
    assert all(left[1] <= right[1] for left, right in zip(captions, captions[1:]))


def test_caption_parser_rejects_empty_or_invalid_subtitle_files(tmp_path):
    vtt = tmp_path / "empty.vtt"
    vtt.write_text("WEBVTT\n\n", encoding="utf-8")
    try:
        assembler.parse_vtt_captions(vtt)
    except RuntimeError as exc:
        assert "usable" in str(exc)
    else:
        raise AssertionError("Empty WebVTT must fail closed")


def test_narration_has_suitable_minimum_story_length():
    assert len(assembler.NARRATION.split()) >= 150
