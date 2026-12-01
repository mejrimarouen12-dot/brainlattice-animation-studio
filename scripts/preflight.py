import os, shutil, sys
checks = {
    'AGNES_API_KEY server secret': bool(os.getenv('AGNES_API_KEY','').strip()),
    'ffmpeg': bool(shutil.which('ffmpeg')),
    'ffprobe': bool(shutil.which('ffprobe')),
    'edge-tts': bool(shutil.which('edge-tts')),
}
for name, ok in checks.items():
    print(('OK  ' if ok else 'MISSING  ') + name)
sys.exit(0 if all(checks.values()) else 2)
