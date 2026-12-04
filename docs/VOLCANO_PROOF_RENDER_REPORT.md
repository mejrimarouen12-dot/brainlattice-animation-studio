# Volcanic shot proof — local render report

Date: 2026-12-04
Branch: experiment/anidoodle-prototype
Status: EXPERIMENTAL / REJECTED FOR FINAL USE

## Render produced

A local, deterministic 5-second vertical proof was rendered with Pillow + FFmpeg, without Agnes, external APIs, paid credits, or downloaded media.

- Container: MP4 (H.264 video + AAC audio)
- Frame size: 720 x 1280 (9:16)
- Frame rate: 24 fps
- Duration: 5.000 seconds
- Frames: 120
- Audio: 48 kHz mono AAC
- File size: 1,904,400 bytes

ffprobe confirmed both audio and video streams and the expected dimensions, frame rate and duration.

## Visual review

The file was inspected as rendered frames, not inferred from a successful encode.

It is NOT accepted as a production-quality BrainLattice shot:
- Pip currently reads as a flat illustrated puppet, not the requested polished 3D cinematic character.
- The pose and body construction need refinement; secondary motion and camera choreography are not at the required level.
- The volcano environment is layered illustration, not a convincing 3D environment.
- The generated ambience is a procedural sound bed, not finished sound design.
- This is only a 5-second visual test, not a 60+ second episode; it has no narration or captions.

## What this test proves

The local render pipeline can create and technically encode a vertical MP4 with both streams without consuming provider credits. It does NOT prove that this renderer meets the channel's visual target or that it can replace a true 3D animation pipeline.

## Gate

Do not merge this prototype into main or deploy it. The visual gate remains FAILED. The next implementation must improve the character design/rig and scene depth, then pass a fresh frame review before any longer render is attempted.
