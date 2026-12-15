# BrainLattice independent 3D render path

This branch adds an independent Blender/Cycles renderer for the first Pip episode, **Why Do Volcanoes Erupt?** It does not call Agnes, Runway, Higgsfield, or any paid generation API. Pip is a repeatable procedural 3D fox with a clear face, aviator goggles, teal backpack, tail, blinking eyes and animated body/head/arm/leg/tail controls. The opening begins on a face-readable close-up, pulls back to reveal the volcano, and returns to a three-quarter Pip hero shot. The volcano, front-facing magma cutaway, gas bubbles, ash plume, lava channels, textured basalt, lighting and camera shots are created inside Blender.

## Render contract

- Native vertical render: 1080 × 1920, 24 fps, 70 seconds (1,680 frames).
- Blender 4.5 LTS Cycles with NVIDIA GPU via OptiX/CUDA. There is deliberately no silent CPU fallback.
- English voice: Edge TTS `en-US-AvaNeural`.
- Burned-in English subtitles are generated from Edge TTS WebVTT speech timings, grouped into readable lines, and the same cue timing drives Pip's mouth activity. Procedural ambient bed and eruption rumble. Facial animation includes synchronized blinks and stylized mouth opening/closing driven by the generated narration cue intervals; it is not phoneme-level lip-sync.
- MP4: H.264 video + AAC audio, validated using `ffprobe` before the notebook reports `PRODUCTION_COMPLETE`.

## Run in a free Colab session

Open `colab/BrainLattice_Free_Blender_Render.ipynb` in Google Colab. Select a free GPU runtime, then use **Runtime → Run all**. It generates narration and timed subtitles before the 3D scene so Pip's mouth animation follows the speech intervals. It downloads the official Blender 4.5.17 Linux build, creates the scene, renders seven GPU test frames (intro close-up, pull-back, talking-mouth check, magma cutaway, crater, eruption, and closing character shot), renders the full animation, and assembles the MP4. After technical validation, the final notebook cell uploads the file to the site's private episode library using a short-lived signed upload URL, commits the validated manifest, and also downloads a local copy.

Google Colab's free GPU is not guaranteed and limits fluctuate. Free sessions are interactive and may terminate; this is a user-started notebook workflow, not an always-on private server. No paid plan, card, API key, or paid fallback is used. If Colab does not assign a GPU, the notebook stops before rendering instead of spending hours on CPU.

### Private website delivery setup

The website preview uses a separate Supabase project and a private `brainlattice-episodes` bucket. Before the first site upload, configure the same random value (at least 48 characters) as `BRAINLATTICE_STORAGE_TOKEN` in both the Supabase Edge Function secrets for `brainlattice-video-storage` and the Render preview service environment. Add that same value to Google Colab Secrets under `BRAINLATTICE_STORAGE_TOKEN`, or enter it in the notebook's masked prompt at the final upload step. Also configure `APP_USERNAME`, `APP_PASSWORD`, and `APP_SESSION_SECRET` on the Render preview service to enable the private site login. Never commit or paste these values into source code or a chat message. The bucket is private and capped at 50 MB per video on this starter configuration; the Supabase free-plan storage and bandwidth quotas also apply.

## Scope and honest quality boundary

This is a handcrafted stylized 3D episode, not text-to-video diffusion. It creates animated 3D geometry and camera work rather than moving still pictures. This first renderer is intentionally locked to the volcano episode until the render has been visually reviewed; changing the title alone does not change the science story or scene design. No phoneme-level lip-sync is claimed. Pip's mouth now opens and closes during the actual speech cue intervals, while body/head/arm/leg/tail controls remain independently animated.

GitHub Actions also builds the scene in an isolated low-resolution CPU test mode and renders six preview frames; this is a scene-validation gate, not the production renderer. The Colab notebook refuses CPU fallback for the full-resolution animation.\n\nGitHub Actions checks the subtitle-timing parser and builds/renders seven low-resolution scene frames in an isolated CPU-only test mode. The full MP4 mux and its H.264/AAC, frame-rate, dimensions, duration and audio checks run in the Colab notebook after the real GPU render. A successful MP4 technical validation proves file integrity, timing, dimensions, and audio/subtitle presence. It does not by itself certify feature-film visual quality; watch the full MP4 before adopting this renderer for a series.
