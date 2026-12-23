from pathlib import Path
import ast

ROOT = Path(__file__).parents[1]
MAIN = (ROOT / "app/main.py").read_text(encoding="utf-8")
PLANNER = (ROOT / "app/script_pipeline.py").read_text(encoding="utf-8")
BLENDER = (ROOT / "render_engine/blender_script_episode.py").read_text(encoding="utf-8")
NOTEBOOK = ROOT / "colab/BrainLattice_Free_Blender_Render.ipynb"

def test_python_sources_parse():
    for path in (ROOT / "app/main.py", ROOT / "app/script_pipeline.py",
                 ROOT / "app/storage.py", ROOT / "render_engine/blender_script_episode.py",
                 ROOT / "render_engine/blender_episode.py", ROOT / "render_engine/assemble_episode.py"):
        ast.parse(path.read_text(encoding="utf-8"))

def test_script_submission_and_private_worker_routes_exist():
    for route in ("/api/script-jobs", "/api/worker/claim", "/api/worker/progress",
                  "/api/worker/complete", "/api/worker/fail"):
        assert route in MAIN
    assert "make_script_plan(payload.title,payload.script)" in MAIN
    assert "authorize_worker(request)" in MAIN
    assert "BRAINLATTICE_STORAGE_TOKEN" in MAIN
    assert "lease_owner" in MAIN
    assert "worker_id" in MAIN

def test_legacy_paid_generation_code_has_been_removed():
    assert "AGNES_API_KEY" not in MAIN
    assert "apihub.agnes" not in MAIN
    assert "/api/projects/volcano" not in MAIN

def test_script_planner_enforces_runtime_contract():
    assert "MIN_WORDS = 115" in PLANNER
    assert "MAX_WORDS = 200" in PLANNER
    assert "SCENE_COUNT = 7" in PLANNER
    for environment in ("space", "ocean", "forest", "weather", "volcano", "animal", "science"):
        assert f'"{environment}"' in PLANNER

def test_blender_script_creates_animated_topic_specific_sets():
    assert "BUILDERS =" in BLENDER
    assert "remap_beat_animation(obj, start, end)" in BLENDER
    assert "group.location = (-3.2, -2.0, 0.0)" in BLENDER
    assert "group.scale = (0.70, 0.70, 0.70)" in BLENDER
    assert "unparented = [obj.name for obj in beat_objects if obj.parent != group]" in BLENDER
    assert "SCENE_GROUP_VISIBILITY" in BLENDER
    assert "animate_visibility(obj, start, end)" in BLENDER
    assert 'keyframe_insert(data_path="hide_render"' in BLENDER
    assert "visible_objects = [obj for obj in objects if not obj.hide_render]" in BLENDER
    assert "active_groups != [expected_index + 1]" in BLENDER
    assert "rig.build_pip(" in BLENDER
    assert "scene.cycles.device = \"GPU\"" in BLENDER
    assert "No supported NVIDIA GPU" in BLENDER
    assert "pip_script_episode.blend" in BLENDER

def test_worker_notebook_does_not_use_paid_generators():
    import json
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    code = "\n".join("".join(cell.get("source", [])) for cell in notebook["cells"] if cell.get("cell_type") == "code")
    assert "nvidia-smi" in code
    assert "/api/worker/claim" in code
    assert "prepare_upload" in code
    assert "def progress(job_id, worker_id" in code
    assert '"worker_id": worker_id' in code
    assert 'job.get("lease_owner"' in code
    assert "files.download" not in code
    assert "AGNES_API_KEY" not in code
    assert "higgsfield" not in code.lower()
    assert "runway" not in code.lower()

def test_generic_audio_and_free_library_size_contract():
    assembler = (ROOT / "render_engine/assemble_episode.py").read_text(encoding="utf-8")
    assert "discovery_chime.wav" in assembler
    assert "eruption_rumble.wav" not in assembler
    assert '"-maxrate", "4M", "-bufsize", "8M"' in assembler
    assert '"-preset", "medium", "-crf", "22"' in assembler


def test_forest_stage_is_passed_explicitly_per_script_beat():
    assert "def build_forest(group, m, stage=0):" in BLENDER
    assert "builder(group, m, index)" in BLENDER
    assert "BL_SCENE_INDEX" not in BLENDER

def test_scene_parenting_preserves_authored_prop_scales():
    assert "location = obj.location.copy()" in BLENDER
    assert "scale = obj.scale.copy()" in BLENDER
    assert "obj.matrix_parent_inverse.identity()" in BLENDER
    assert "obj.matrix_world = world" not in BLENDER
