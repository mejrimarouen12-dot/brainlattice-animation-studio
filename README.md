# BrainLattice Script-to-3D Studio

BrainLattice turns a short English narration into a **70-second vertical animated 3D episode** starring Pip, a repeatable orange fox explorer with expressive eyes, brown aviator goggles and a teal backpack.

## Current production flow

1. Submit a title and 115–200-word English narration in the private website.
2. `app/script_pipeline.py` preserves the supplied narration, splits it into seven timed beats, and selects a reusable procedural 3D environment for each beat: space, ocean, forest, weather, volcano, animal habitat or general science.
3. A user-started free Google Colab GPU worker atomically claims one durable job from the private PostgreSQL queue. Worker leases prevent two Colab sessions from rendering the same job, and stale workers cannot update a job after its lease has moved.
4. The worker generates Edge TTS narration and WebVTT-derived captions. The speech cue intervals drive Pip's mouth animation.
5. `render_engine/blender_script_episode.py` builds seven animated Blender/Cycles sets, camera moves and a shared articulated Pip character. It renders 1,680 frames at 1080×1920 / 24 fps.
6. The worker checks that each environment is isolated to its own beat, renders a seven-frame GPU preview, then renders the full episode in resumable Drive batches.
7. `render_engine/assemble_episode.py` combines the animation with English voice, speech-timed burned-in captions and a procedural ambient bed. FFprobe validates the MP4 dimensions, duration, codecs, frame rate, audio and subtitles.
8. The validated MP4 uploads through the private Supabase Edge Function into the private episode library. The website then offers playback and download.

## Honest creative boundary

- The narration and educational facts are supplied by the user. The planner does not invent or rewrite facts.
- The planner is deterministic and offline. It chooses from handcrafted procedural 3D templates; it is **not** unrestricted text-to-video, arbitrary model generation or photorealistic scene synthesis.
- Each beat has a topic-related animated 3D set. The props, Pip rig, articulated motion and camera are actual Blender objects and animation, not a slideshow or Ken Burns movement over still images.
- Pip's face includes eye whites, pupils, highlights, goggles, muzzle and a speaking mouth. The mouth opens and closes over generated speech cue intervals; this is not phoneme-level lip-sync.
- The renderer checks object-parent grouping and verifies that only the expected environment group is visible at each scene midpoint.
- A successful technical render check is not a substitute for watching the finished MP4 for artistic quality.

## Free compute and limits

- Production rendering uses a user-started Google Colab **free NVIDIA GPU** session. Free GPU assignment and session duration are not guaranteed.
- No CPU production fallback exists. CI may use explicit low-resolution CPU mode for smoke tests only.
- No Agnes, Runway, Higgsfield, paid generation API or paid compute fallback is used. The old provider-based volcano endpoint and its server-side generation code have been removed.
- The worker listens for up to four hours while the Colab session remains active. It is not an always-on GPU server and will not render while Colab is stopped.
- The private episode bucket rejects MP4s above 50 MB rather than silently omitting a website upload.
- Publishing to TikTok/YouTube is not automated.

## Private queue and storage

The dedicated BrainLattice Video Library Supabase project is separate from the MAROUS database.

- Job metadata and plans are stored in `public.brainlattice_video_jobs` with RLS enabled and no read/write access for `anon` or `authenticated`. Only `service_role` can access the table.
- The claim function uses `FOR UPDATE SKIP LOCKED` and a six-hour renewable worker lease. Worker updates are conditional on the active lease owner.
- Finished MP4 objects and validated manifests are stored in the private `brainlattice-episodes` Storage bucket, capped at 50 MB per video.
- The service-role key remains inside the Edge Function. Render and Colab use a separate 48+ character shared internal token.

## One-time private setup

Create a random secret of at least 48 characters and configure the exact same value in:
- Render preview environment as `BRAINLATTICE_STORAGE_TOKEN`
- Supabase Edge Function Secrets for `brainlattice-video-storage` as `BRAINLATTICE_STORAGE_TOKEN`
- Google Colab Secrets as `BRAINLATTICE_STORAGE_TOKEN`

Also configure `SUPABASE_URL`, `APP_USERNAME`, `APP_PASSWORD`, and `APP_SESSION_SECRET` in the **preview Render service only**. Never commit credentials or paste them into chat. The browser uses the private studio login. The Colab worker authenticates separately with the shared internal token.

## Branch and deployment safety

- Work branch: `feat/free-blender-pipeline`
- Draft PR base: `preview/pip-studio-static`
- This work is isolated from the production Render service, production branch and MAROUS.
- Do not merge the draft PR or deploy to production until the preview is deployed, private secrets are configured, a complete GPU MP4 is saved to the private website library, and the full episode has been watched and visually reviewed.

## Local tests

```bash
python -m pip install -r requirements.txt pytest
python -m pytest -q
python -m py_compile app/main.py app/storage.py app/script_pipeline.py render_engine/*.py
```

GitHub Actions compiles the app and Colab notebook, runs script-planner/worker/storage tests, then builds a generated forest-science scene in Blender and renders seven low-resolution midpoint frames. This is an automated scene smoke test, not the final full-resolution episode.
