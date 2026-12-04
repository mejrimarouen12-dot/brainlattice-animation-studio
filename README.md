# BrainLattice Animation Studio v0.3

A self-hosted prototype for the first BrainLattice episode, designed to produce a 70-second vertical MP4.

## Production stages
1. Generate seven 10-second scenes with `agnes-video-2.5-flash`.
2. Poll the asynchronous task endpoint and retry transient API errors with backoff.
3. Normalize and join footage to 1080x1920 / 24fps.
4. Generate English narration using Edge TTS; fit the narration track to the finished picture duration.
5. Burn timed captions and add a quiet, procedurally synthesized ambient bed.
6. Validate duration, dimensions, codecs, audio presence, subtitle file and final file size before enabling download.

## Important truth about quality and cost
- Video generation is performed by the external Agnes service, not by a locally owned model.
- The Flash model is 720P. A 1080x1920 export requires cropping/upscaling; it is not native 1080p source quality.
- Pip continuity is prompt-guided, not guaranteed. A human must review the MP4 before publishing.
- The generated ambient bed is a simple synthesized sound bed, not a professional score.
- Agnes availability, queueing, free promotion, quotas and terms can change. Confirm them in your Agnes account before starting a production job.
- No automatic publishing is included.
- Current job metadata is in process memory and generated files are on local disk. This is not yet a durable multi-user production service; use a persistent disk and a single instance.

## Secure deployment
- The studio uses a mobile-friendly server-rendered sign-in page and an HTTP-only, Secure, SameSite session cookie.
- Set `APP_USERNAME` and `APP_PASSWORD` only as private server environment variables. Never commit credentials or paste them into chat.
- Set `AGNES_API_KEY` as a server-side secret in the host dashboard. Never paste the key into ChatGPT, frontend JavaScript, source code or a public repository.
- Keep paid model fallback disabled. Do not deploy to a paid service without explicit approval.
- Do not remove authentication: the generation endpoint must remain private.

## Local run
```bash
docker build -t brainlattice-studio .
docker run --rm -p 8000:8000 -e AGNES_API_KEY="$AGNES_API_KEY" -e APP_USERNAME="$APP_USERNAME" -e APP_PASSWORD="$APP_PASSWORD" brainlattice-studio
```
Open `http://localhost:8000`.

## Endpoints
- `GET /login` and `POST /login`
- `GET /logout`
- `GET /api/health`
- `POST /api/projects/volcano`
- `GET /api/jobs/{job_id}`
- `GET /api/jobs/{job_id}/download` (available only after validation)
