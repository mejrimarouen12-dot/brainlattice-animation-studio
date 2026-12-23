# BrainLattice topic-driven 3D render engine

The script path turns a user-supplied 115–200-word English narration into seven 10-second story beats. The planner preserves the narration and chooses handcrafted, procedural Blender environments by topic keywords: space, ocean, forest, weather, volcano, animal habitat and general science.

## 3D production contract

- 70 seconds, 1080 × 1920, 24 fps (1,680 frames).
- Blender 4.5.17 / Cycles with NVIDIA OptiX or CUDA. Full production refuses CPU fallback.
- One consistent procedural Pip fox rig with visible eye whites, pupils, highlights, aviator goggles, muzzle and mouth; independently animated body, head, arms, legs, tail and blinking.
- Seven actual animated 3D environments with props and moving objects, plus cinematic camera animation. No still-image pan/zoom workflow.
- Edge TTS `en-US-AvaNeural`; speech-timed WebVTT is parsed into readable subtitle cues and the same intervals animate Pip's mouth.
- FFmpeg output: H.264 + AAC, 48 kHz stereo, with burned-in captions and procedural audio bed.
- FFprobe checks duration, resolution, frame rate, codecs, full-length audio, subtitle metadata and output size.

## Main files

- `../app/script_pipeline.py`: deterministic script validation, scene splitting and environment selection.
- `blender_script_episode.py`: general 7-beat scene generator, character, set pieces, camera and GPU configuration.
- `blender_episode.py`: shared Pip character rig and procedural helpers, retained for the original volcano scene.
- `assemble_episode.py`: narration, captions, ambient sound, MP4 assembly and validation.
- `../colab/BrainLattice_Free_Blender_Render.ipynb`: queued free-Colab worker that claims a private site job, resumes frames from Drive, previews, renders, validates and uploads the MP4.

## What the planner does not claim

The story and facts come from the supplied narration. Scene selection is keyword/template-based and offline; it does not generate arbitrary custom models, unrestricted photorealistic scenery or phoneme-level lip-sync. When no specialized topic matches, the planner uses the general science set. Full-quality review is still required before a video is adopted or published.

## Free worker

Open the Colab notebook, select a free GPU runtime and run all cells. The worker checks the private BrainLattice queue every 20 seconds for up to four hours while the Colab runtime remains active. Free GPU access is not guaranteed. A preview of seven rendered frames is displayed before the 1,680-frame render. Completed frame chunks are saved in Drive and reused after a reconnect.

The website queue and finished MP4 manifests are stored in the separate private Supabase bucket through the `brainlattice-video-storage` Edge Function. A shared internal token is required in Supabase, Render preview and Colab Secrets. The current bucket cap is 50 MB per video.

A successful technical report certifies the MP4 structure and tracks, not artistic quality. Play the finished MP4 and inspect Pip's expressions, environmental motion, framing, pacing and voice before production release.
