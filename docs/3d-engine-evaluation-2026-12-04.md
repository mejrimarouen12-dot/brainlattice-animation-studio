# 3D production engine evaluation — 2026-12-04

## Decision

Do not replace the current BrainLattice renderer with Ara 3D Gen yet, and do not route production jobs to it. Ara is a credible browser-based 3D film editor, but the public project documentation does not establish a supported headless/server API for automated film production. Its Studio projects and imported characters are browser-local. The current BrainLattice service is a server-side FastAPI job runner. Embedding Ara's website or linking users to it would therefore not be a production integration.

Keep the current production path unchanged until a repeatable, inspected proof-of-concept passes the gates below. Do not auto-publish, deploy, spend credits, or start paid services.

## Verified facts from Ara's upstream documentation

- Code repository: https://github.com/olatunde85/3d-gen (MIT code licence).
- Studio supports up to five scenes per film, up to 60 seconds per scene, and up to five characters. A 70-second episode can fit into two scenes.
- Studio supports portrait 9:16 and 720p/1080p MP4 export.
- Studio has a browser-based editor, scene timeline, camera shots and movement, sound, dialogue, subtitles, and MP4 export.
- Studio documentation says imported characters are stored in the browser where they were imported. Films with those characters play there; elsewhere a built-in Ara character is substituted.
- Imported characters must be rigged humanoids. Ara recognises common humanoid skeletons (including Mixamo and Blender naming). Non-humanoid helper bones such as tails are retained and follow their parents, but the documented animation retargeting is humanoid.
- Ara's character generator is based on realistic human characters, not an out-of-the-box anthropomorphic fox creator.
- Self-hosting requires Node 20+, Git, a browser, and a one-time asset setup that downloads about 420 MB of CC0 MakeHuman data and builds about 50 MB of assets. Blender is optional for some preview scripts, not a prerequisite for the web Studio itself.
- Ara's Studio uses no server API key for normal editing/export. This is useful for manual browser production but does not solve unattended server-side job orchestration.

## Impact on BrainLattice

The main requirement is not simply “render 3D”; it is a repeatable pipeline that can render a 60–90 second vertical episode with the same Pip character in every shot, narration, captions, sound design, validation, and a downloadable MP4 without paid quotas or manual assembly.

Ara addresses several visual-production features, but has two hard integration gaps for this project:

1. **Character portability:** Pip must be a rigged, humanoid-compatible fox model. A model has to be created/rigged externally, imported into the browser, and re-imported in each browser context where it is used. The current project does not contain a verified, production-ready Pip GLB/FBX rig.
2. **Automation boundary:** the upstream docs describe browser-local projects and manual Studio export, not a documented headless render API or server-side job endpoint. Treating the website as an API would be brittle and unsupported.

Therefore Ara is **not approved as the BrainLattice production backend** on current evidence. It may be evaluated as a manual visual prototype only, if the character and mobile workflow can be tested without cost.

## Required proof-of-concept gates

No full episode or production migration until all gates pass:

1. **Pip asset:** one licensed GLB/FBX fox model, under 50 MB, with a humanoid rig accepted by Ara, expressive face/blink shapes if possible, and a tail bone. Character appearance must match the approved Pip design.
2. **Retargeting:** test idle, walk, run, point, talk and surprised reactions. Inspect hands/feet, facial motion, tail attachment, and proportions; reject obvious deformation or foot sliding.
3. **Scene continuity:** use the same imported Pip in two scenes, with matching materials and proportions. Confirm the character is not replaced by an Ara preset after reload or in the target browser.
4. **Cinematic test:** make a 10–15 second vertical volcano shot with a real environment, moving camera, animated magma/smoke/light, Pip interacting with the environment, and a clean narration/music mix. No slide-show or text-only result.
5. **Export validation:** confirm actual MP4 dimensions, frame rate, duration, video/audio streams, and visual quality by inspecting frames from the exported file.
6. **Operational fit:** prove a repeatable no-cost workflow on Android and document exactly which steps remain manual. Separately prove any server/API automation before connecting it to BrainLattice.

## Safety / change control

- This evaluation branch must not trigger a Render deployment.
- Do not modify the production FastAPI pipeline, secrets, database, publishing settings, or the main branch as part of this evaluation.
- Do not call paid video/image APIs or consume paid credits without explicit approval.
- A GitHub Actions green check is not evidence of a completed video. A valid deliverable requires an actual MP4 artifact plus technical and visual inspection.
- Keep auto-publishing disabled and require human approval for any future release.

## Sources

- Ara upstream README: https://github.com/olatunde85/3d-gen
- Ara Studio guide: https://github.com/olatunde85/3d-gen/blob/main/docs/studio.md
- Imported character requirements: https://github.com/olatunde85/3d-gen/blob/main/docs/import-characters.md
- Self-hosting requirements: https://github.com/olatunde85/3d-gen/blob/main/docs/self-hosting.md
