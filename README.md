# BrainLattice Script-to-3D Studio

BrainLattice turns a short English narration into a **70-second vertical animated 3D episode** starring Pip, a repeatable orange fox explorer with expressive eyes, brown aviator goggles and a teal backpack.

## Current production flow

1. Submit a title and 115–200-word English narration at `/api/script-jobs` from the private website.
2. `app/script_pipeline.py` preserves the supplied narration, splits it into seven timed beats, and selects a reusable procedural 3D environment for each beat (space, ocean, forest, weather, volcano, animal habitat or general science).
3. A user-started free Google Colab GPU worker claims the durable private job, generates Edge TTS narration and WebVTT-derived captions, and uses the exact speech intervals for Pip's mouth animation.
4. `render_engine/blender_script_episode.py` builds seven animated Blender/Cycles sets, camera moves and a shared articulated Pip character. It renders 1,680 frames at 1080×1920 / 24 fps.
5. `render_engine/assemble_episode.py` combines the animation with English voice, speech-timed burned-in captions and a procedural ambient bed. FFprobe validates dimensions, duration, codecs, audio and subtitle outputs.
6. The validated MP4 uploads through the private Supabase Edge Function into the private episode library. The website then offers playback and download.

## Honest creative boundary

- The narration is supplied by the user. The planner does not invent or rewrite educational facts.
- The planner is deterministic and offline. It chooses from handcrafted procedural 3D templates; it is **not** unrestricted text-to-video or photorealistic scene synthesis.
- Each beat has a topic-related animated 3D set. The 3D set pieces, Pip rig, articulated motion and camera are real Blender objects and animation, not a slideshow or Ken-Burns movement over still images.
- Pip's face includes eyes, pupils, eye highlights, aviator goggles and a mouth. The mouth opens/closes over Edge TTS speech cue intervals; this is not phoneme-level lip-sync.
- A GPU frame-preview gate runs before the full render. Technical validation is not a substitute for watching the finished MP4 for visual quality.

## Free compute and limits

- Production rendering uses a user-started Google Colab **free NVIDIA GPU** session. Free GPU assignment and session duration are not guaranteed.
- No CPU production fallback exists. CI may use explicit low-resolution CPU mode for a smoke test only.
- No Agnes, Runway, Higgsfield, paid generation API or paid compute fallback is used. The old provider-based volcano endpoint is permanently disabled.
- The worker listens for up to four hours while the Colab session remains active. It is not an always-on GPU server and will not render while Colab is stopped.
- The private starter bucket currently rejects MP4s above 50 MB rather than silently omitting the website upload.
- Publishing to TikTok/YouTube is not automated.

## One-time private setup

Use the **separate BrainLattice Video Library** Supabase project. Do not use the MAROUS Supabase project.

Create a random secret of at least 48 characters and configure the exact same value in:
- Render preview environment as `BRAINLATTICE_STORAGE_TOKEN`
- Supabase Edge Function Secrets for `brainlattice-video-storage` as `BRAINLATTICE_STORAGE_TOKEN`
- Google Colab Secrets as `BRAINLATTICE_STORAGE_TOKEN`

Also configure `SUPABASE_URL`, `APP_USERNAME`, `APP_PASSWORD`, and `APP_SESSION_SECRET` in the **preview Render service only**. Never commit credentials or paste them into chat. The browser uses the secure studio login. The Colab worker authenticates separately with the shared internal token.

## Branch and deployment safety

- Work branch: `feat/free-blender-pipeline`
- Draft PR base: `preview/pip-studio-static`
- This work is isolated from the production Render service, production branch and MAROUS.
- Do not merge the draft PR or deploy to production until a complete GPU MP4 has been rendered, saved in the private website library, played end-to-end, and visually reviewed.

## Local tests

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q
python -m py_compile app/main.py app/storage.py app/script_pipeline.py render_engine/*.py
```

CI checks Python/notebook contracts and builds/renders seven low-resolution frames from a generated tree-science script. This is a scene smoke test, not the final full-resolution episode.
