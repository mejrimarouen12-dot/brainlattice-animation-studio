# BrainLattice animation engine decision (prototype branch)

Status: evaluation only. This document does not change production behaviour.

## Goal

Produce a genuinely animated, vertical educational story for BrainLattice:
- 9:16 delivery, target 1080x1920, at least 60 seconds.
- Pip is a recurring orange fox with expressive eyes, brown aviator goggles resting on the head, and a teal backpack.
- Continuous environmental motion, deliberate camera movement, lighting, particles, and character acting. No slideshow, text-only motion, or stock-footage montage.
- English narration and timed captions.
- Human review and manual publishing remain mandatory.

## Findings

The Anidoodle engine is a credible candidate, not a drop-in video API:
- Its film contract is a deterministic function of frame number; shots tile the full duration.
- Its 3D layer is Three.js rendered into the same frame pipeline as captions and export.
- It includes a rig kit, camera moves, easing/timelines, lighting looks, outlines, shadows, grain, and frame/export gates.
- Its documented worked example is a 47-second, 1080x1080 code-drawn film.
- The character-consistency workflow describes a single canon/rig/model-sheet source of truth, but its illustrator-first visible-mass layer is explicitly marked IN PROGRESS. This means Pip consistency must be authored and visually proven; it cannot be assumed from the engine.
- The documented Playwright backend requires Chromium. The Remotion backend is optional. The current BrainLattice Render Docker image is Python 3.11 + FFmpeg and does not currently provide Node, Chromium, or the Anidoodle toolchain.

## Decision

Do not add Anidoodle to the production Render image yet. Do not replace the Agnes path or alter main. Keep this work isolated on `experiment/anidoodle-prototype`.

The first implementation experiment should be a bounded 3D vertical proof, not a 70-second render:
1. Create one authored Pip character model with fixed proportions, palette roles, goggles, backpack, and a small validated pose library.
2. Build one volcanic environment with a clear foreground/midground/background, animated lava flow, smoke/embers, volumetric-looking light, and a controlled camera move.
3. Render a 3–5 second 9:16 proof at a modest internal resolution, then inspect the actual frames at full size.
4. Benchmark cold start, peak memory, frame time, render time, and output size on the intended free runtime before attempting 60+ seconds.
5. Verify deterministic frame hashes by rendering selected frames in different orders; run ffprobe checks for dimensions, frame rate, duration, video stream, and audio stream.
6. Review Pip's silhouette, facial readability, prop attachment, and identity across front/three-quarter/profile views. Reject if any defining feature drifts.
7. Only after the proof passes, build the full episode and its narration/captions. No paid APIs, external media downloads, auto-publishing, or production deployment are part of this experiment.

## Hard acceptance gates

A prototype is not accepted merely because a command exits successfully.

- Visual: a moving character interacts with the environment; no static-slide sequence; no cheap default capsule/box character; no mismatched 2D/3D compositing.
- Identity: Pip's distinctive features and proportions remain stable in every shot.
- Motion: something meaningful changes continuously; camera and effects have intentional timing.
- Technical: reproducible frames, valid MP4, correct vertical aspect ratio, readable captions, and verified audio/video duration and sync.
- Runtime: measured free-tier feasibility, not an estimate presented as a fact.
- Safety/cost: no paid service, paid credits, secret, or production setting is touched without explicit approval.

## Current truth

This branch is an experiment. No Anidoodle runtime has been installed here, no prototype MP4 has been rendered, and no video has passed visual or technical QA. The production app and Render deployment remain unchanged.
