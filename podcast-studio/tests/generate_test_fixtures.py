#!/usr/bin/env python3
"""
Generate synthetic test fixtures for pipeline testing.
Creates fake podcast recordings with known properties.
"""

import subprocess
import sys
from pathlib import Path

def generate_test_audio(output_path: Path, duration: int = 60, sample_rate: int = 16000):
    """Generate a test audio file with sine waves and noise."""
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}",
        "-f", "lavfi", "-i", f"sine=frequency=880:duration={duration}",
        "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first",
        "-ar", str(sample_rate),
        "-ac", "1",
        str(output_path)
    ]
    subprocess.run(cmd, capture_output=True, timeout=60)
    print(f"Generated test audio: {output_path}")

def generate_test_video(output_path: Path, duration: int = 60, width: int = 1280, height: int = 720):
    """Generate a test video file with test pattern."""
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"testsrc=duration={duration}:size={width}x{height}:rate=30",
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}",
        "-c:v", "libx264", "-preset", "ultrafast",
        "-c:a", "aac",
        "-shortest",
        str(output_path)
    ]
    subprocess.run(cmd, capture_output=True, timeout=120)
    print(f"Generated test video: {output_path}")

def generate_test_episode(episode_dir: Path):
    """Generate a complete test episode with multiple sources."""
    raw_dir = episode_dir / "01_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    # Generate two camera angles
    generate_test_video(raw_dir / "camera_1.mp4", duration=120, width=1920, height=1080)
    generate_test_video(raw_dir / "camera_2.mp4", duration=120, width=1920, height=1080)

    # Generate audio track
    generate_test_audio(raw_dir / "audio_track.wav", duration=120)

    print(f"\nTest episode created at: {episode_dir}")
    print("Files generated:")
    for f in raw_dir.iterdir():
        print(f"  - {f.name}")

def main():
    if len(sys.argv) < 2:
        print("Usage: generate_test_fixtures.py <output_directory>")
        sys.exit(1)

    output_dir = Path(sys.argv[1])
    generate_test_episode(output_dir)
    return 0

if __name__ == "__main__":
    sys.exit(main())