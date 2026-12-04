# BrainLattice Video Factory

This branch isolates video rendering from the Render web service.

- HyperFrames renders the HTML/SVG/GSAP composition to MP4.
- The composition is original vector animation, not stock footage and not a paid generative-video API.
- A character/narrator voice track is generated during CI with Edge TTS; an original ambient score is synthesized locally with NumPy.
- The GitHub Actions workflow uses a standard runner. Standard GitHub-hosted runners are free for public repositories.
- Every output must pass ffprobe checks before it is published as a GitHub Release asset.
- This does not publish to TikTok or any social platform.

## Episode 001

**Why Do Volcanoes Erupt?** — 70 seconds, English, vertical 1080×1920, 24 fps.

The look is cinematic 2.5D vector animation with a consistent original Pip fox mascot. It is not a Pixar/AI-generated 3D film. That limitation is intentional for the first zero-credit, reproducible test.


CI note: the renderer runs without a GPU. The npm setup skips ONNX Runtime's optional CUDA provider downloads and keeps the standard CPU runtime; HyperFrames' renderer itself does not require CUDA.
