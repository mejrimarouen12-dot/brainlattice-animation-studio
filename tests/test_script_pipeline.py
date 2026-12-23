from app.script_pipeline import make_script_plan, MIN_WORDS, MAX_WORDS

SCRIPT = """
A tiny seed can become a giant tree, but how does it happen? First, a seed rests in the soil.
When rain brings water, the seed begins to wake. A small root pushes down and anchors the plant.
A green shoot reaches toward the sunlight. The leaves capture light and use it with water and air
to make sugar. Scientists call this process photosynthesis. The plant uses that sugar for energy
to grow taller and stronger. As the tree grows, its roots spread through the ground and collect
more water and minerals. Its trunk becomes thick and supports branches high above the forest floor.
Birds can build nests in those branches, while insects visit flowers and help move pollen.
In time, the tree produces new seeds. Wind, water, and animals can carry those seeds to new places.
A new plant may grow there, and the amazing cycle begins again. Pip has discovered that a forest
is not just a group of trees: it is a living community connected by sunlight, water, soil, and animals.
"""

def test_plan_has_seven_ordered_ten_second_beats():
    plan = make_script_plan("How a Seed Becomes a Tree", SCRIPT)
    assert plan["scene_count"] == 7
    assert len(plan["scenes"]) == 7
    assert plan["duration_seconds"] == 70
    assert plan["scenes"][0]["start"] == 0
    assert plan["scenes"][-1]["end"] == 70
    assert all(scene["end"] > scene["start"] for scene in plan["scenes"])
    assert all(scene["narration"] for scene in plan["scenes"])

def test_narration_is_preserved_across_scene_chunks():
    plan = make_script_plan("Seed to Tree", SCRIPT)
    joined = " ".join(scene["narration"] for scene in plan["scenes"])
    assert joined == plan["narration"]
    assert plan["word_count"] >= MIN_WORDS
    assert plan["word_count"] <= MAX_WORDS

def test_topic_keywords_choose_relevant_3d_sets():
    plan = make_script_plan("A Forest", SCRIPT)
    assert "forest" in [scene["environment"] for scene in plan["scenes"]]
    assert any("layered_trees" in scene["assets"] for scene in plan["scenes"])

def test_plant_water_does_not_turn_a_tree_story_into_an_ocean_scene():
    plan = make_script_plan("How a Seed Becomes a Tree", SCRIPT)
    environments = [scene["environment"] for scene in plan["scenes"]]
    assert "forest" in environments
    assert "ocean" not in environments

def test_explicit_underwater_topic_selects_ocean_assets():
    ocean_script = """
    Explore the underwater ocean where colorful fish swim around coral reefs.
    A dolphin moves through the sea while bubbles rise from the seabed.
    Waves and tides shape the coast and marine animals find food in the reef.
    Submarines travel deep below the surface to study sharks and whales.
    """
    # Repeat the facts without adding irrelevant topic words to satisfy the episode length.
    ocean_script = (ocean_script + " ") * 3
    plan = make_script_plan("Life Under the Ocean", ocean_script)
    assert "ocean" in [scene["environment"] for scene in plan["scenes"]]

def test_rejects_short_and_overlong_scripts():
    try:
        make_script_plan("Too short", "Pip sees a star.")
    except ValueError as exc:
        assert "words" in str(exc)
    else:
        raise AssertionError("Short scripts must fail validation")
    long_script = " ".join(["sunlight"] * (MAX_WORDS + 1))
    try:
        make_script_plan("Too long", long_script)
    except ValueError as exc:
        assert "words" in str(exc)
    else:
        raise AssertionError("Overlong scripts must fail validation")

def test_blank_title_is_derived_without_changing_narration():
    plan = make_script_plan("", SCRIPT)
    assert plan["title"]
    assert plan["narration"] == " ".join(SCRIPT.split())
