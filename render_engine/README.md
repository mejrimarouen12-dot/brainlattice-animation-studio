# BrainLattice topic-driven 3D render engine

The script path turns a user-supplied 115–200-word English narration into seven 10-second story beats. The planner preserves the narration and chooses handcrafted procedural Blender environments by topic keywords: space, ocean, forest, weather, volcano, animal habitat and general science.

## 3D production contract

- 70 seconds, 1080 × 1920, 24 fps (1,680 frames).
- Blender 4.5.17 / Cycles with NVIDIA OptiX or CUDA. Full production refuses CPU fallback.
- One consistent procedural Pip fox rig with visible eye whites, pupils, highlights, aviator goggles, muzzle and mouth; independently animated body, head, arms, legs, tail and blinking.
- Seven topic-matched 3D environments with animated props and camera motion. No still-image pan/zoom workflow.
- Speech-timed Edge TTS `en-US-AvaNeural`; WebVTT captions are grouped into readable cues and the same timing drives Pip's mouth. It is stylized cue-driven mouth animation, not phoneme-level lip-sync.
- FFmpeg output: H.264 + AAC, 48 kHz stereo, with burned-in captions and procedural ambient audio.
- FFprobe checks duration, resolution, frame rate, codecs, full-length audio, subtitle metadata and output size.

## Main files

- `../app/script_pipeline.py`: deterministic script validation, scene splitting and environment selection.
- `blender_script_episode.py`: general seven-beat scene builder, procedural environments, Pip rig, camera and GPU configuration.
- `blender_episode.py`: shared Pip character rig and procedural helpers.
- `assemble_episode.py`: narration, captions, audio mix, MP4 assembly and validation.
- `../colab/BrainLattice_Free_Blender_Render.ipynb`: free-Colab worker that claims a private site job, resumes frame batches from Drive, previews, renders, validates and uploads the MP4.

## Renderer safety and scene QA

- Every object created by a scene builder must be parented to that beat's environment group.
- Blender evaluates all seven story midpoints and fails the build if any frame has zero or multiple active environment groups.
- The worker renders seven midpoint previews before the full-resolution episode.
- CI builds a generated forest-science topic in CPU test mode and renders seven 50%-of-540×960 midpoint previews. This is a smoke test only, not a production-quality certificate.

## Private job queue and MP4 library

Job plans and status live in a dedicated PostgreSQL table with RLS enabled and service-role-only privileges. The atomic claim function uses `FOR UPDATE SKIP LOCKED`; each worker receives a lease-owner UUID and lease expiry, and progress updates are accepted only from the current owner.

Validated MP4s and manifests live in the private `brainlattice-episodes` Storage bucket. The Edge Function retains the Supabase service-role key; Render and Colab only receive short-lived signed URLs and the separate internal shared token. The current bucket cap is 50 MB per MP4.

## Creative limits and free worker

The story and facts come from the supplied narration. Scene selection is keyword/template-based and offline; it does not generate arbitrary custom models, unrestricted photorealistic scenery or phoneme-level lip-sync.

Open the Colab notebook, select a free GPU runtime and run all cells. The worker checks the private BrainLattice queue every 20 seconds for up to four hours while the Colab runtime remains active. Free GPU access is not guaranteed. It previews seven scene midpoints before the 1,680-frame render. Completed frame chunks are saved in Drive and reused after a reconnect.

A successful technical report certifies MP4 structure and tracks, not artistic quality. Play the finished MP4 and inspect Pip's expressions, environmental motion, framing, pacing and voice before production release.
