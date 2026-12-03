#!/usr/bin/env python3
"""
Podcast Export Skill - Render & Deliver

Handles final rendering and export of podcast videos in multiple formats
optimized for different platforms.
"""

import argparse
import json
import sys
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings


def get_platform_profile(platform: str) -> Dict:
    """Get export profile for platform."""
    profiles = {
        "youtube": {
            "resolution": "1920x1080",
            "fps": 30,
            "codec": "libx264",
            "crf": 18,
            "preset": "slow",
            "audio_codec": "aac",
            "audio_bitrate": "192k"
        },
        "shorts": {
            "resolution": "1080x1920",
            "fps": 30,
            "codec": "libx264",
            "crf": 20,
            "preset": "medium",
            "audio_codec": "aac",
            "audio_bitrate": "128k"
        },
        "reels": {
            "resolution": "1080x1920",
            "fps": 30,
            "codec": "libx264",
            "crf": 20,
            "preset": "medium",
            "audio_codec": "aac",
            "audio_bitrate": "128k"
        },
        "tiktok": {
            "resolution": "1080x1920",
            "fps": 30,
            "codec": "libx264",
            "crf": 20,
            "preset": "medium",
            "audio_codec": "aac",
            "audio_bitrate": "128k"
        },
        "podcast": {
            "resolution": None,  # Audio only
            "fps": None,
            "codec": None,
            "crf": None,
            "preset": None,
            "audio_codec": "libmp3lame",
            "audio_bitrate": "128k",
            "sample_rate": 44100
        }
    }
    return profiles.get(platform, profiles["youtube"])


def render_video(
    source_path: Path,
    output_path: Path,
    profile: Dict,
    duration: Optional[float] = None,
    start_time: Optional[float] = None,
    audio_filter: Optional[str] = None
) -> bool:
    """Render video with given profile."""
    cmd = ["ffmpeg", "-y"]

    # Input
    cmd.extend(["-i", str(source_path)])

    # Trim if needed
    if start_time is not None:
        cmd.extend(["-ss", str(start_time)])
    if duration is not None:
        cmd.extend(["-t", str(duration)])

    # Video codec
    if profile.get("codec"):
        cmd.extend(["-c:v", profile["codec"]])
        if profile.get("crf"):
            cmd.extend(["-crf", str(profile["crf"])])
        if profile.get("preset"):
            cmd.extend(["-preset", profile["preset"]])
        if profile.get("resolution"):
            cmd.extend(["-s", profile["resolution"]])
        if profile.get("fps"):
            cmd.extend(["-r", str(profile["fps"])])
        cmd.extend(["-pix_fmt", "yuv420p"])

    # Audio codec
    if profile.get("audio_codec"):
        cmd.extend(["-c:a", profile["audio_codec"]])
        if profile.get("audio_bitrate"):
            cmd.extend(["-b:a", profile["audio_bitrate"]])
        if profile.get("sample_rate"):
            cmd.extend(["-ar", str(profile["sample_rate"])])

    # Audio filter
    if audio_filter:
        cmd.extend(["-af", audio_filter])

    cmd.append(str(output_path))

    print(f"Rendering: {' '.join(cmd[:10])}...")
    result = subprocess.run(cmd, capture_output=True, timeout=3600)

    if result.returncode == 0:
        print(f"Render complete: {output_path}")
        return True
    else:
        print(f"Render failed: {result.stderr.decode()}")
        return False


def render_audio(
    source_path: Path,
    output_path: Path,
    profile: Dict,
    duration: Optional[float] = None,
    start_time: Optional[float] = None,
    audio_filter: Optional[str] = None
) -> bool:
    """Render audio only."""
    cmd = ["ffmpeg", "-y"]

    cmd.extend(["-i", str(source_path)])

    if start_time is not None:
        cmd.extend(["-ss", str(start_time)])
    if duration is not None:
        cmd.extend(["-t", str(duration)])

    cmd.extend(["-vn", "-c:a", profile.get("audio_codec", "libmp3lame")])
    if profile.get("audio_bitrate"):
        cmd.extend(["-b:a", profile["audio_bitrate"]])
    if profile.get("sample_rate"):
        cmd.extend(["-ar", str(profile["sample_rate"])])

    if audio_filter:
        cmd.extend(["-af", audio_filter])

    cmd.append(str(output_path))

    result = subprocess.run(cmd, capture_output=True, timeout=3600)

    if result.returncode == 0:
        print(f"Audio render complete: {output_path}")
        return True
    else:
        print(f"Audio render failed: {result.stderr.decode()}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Render and export podcast media")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--platform", choices=["youtube", "shorts", "reels", "tiktok", "podcast"], required=True)
    parser.add_argument("--input", help="Input file to render")
    parser.add_argument("--output", help="Output file path")
    parser.add_argument("--start", type=float, help="Start time in seconds")
    parser.add_argument("--duration", type=float, help="Duration in seconds")
    parser.add_argument("--audio-filter", help="FFmpeg audio filter")
    parser.add_argument("--preview", action="store_true", help="Render preview quality")
    args = parser.parse_args()

    settings = load_settings()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    # Get profile
    profile = get_platform_profile(args.platform)

    if args.preview:
        profile["crf"] = 23
        profile["preset"] = "fast"

    # Determine input
    if args.input:
        input_path = Path(args.input)
    else:
        # Look for main edit
        edit_path = project_path / "edit_work" / "preview.mp4"
        if not edit_path.exists():
            edit_path = project_path / "09_exports" / f"{args.project}.mp4"

        input_path = edit_path

    if not input_path.exists():
        print(f"Input file not found: {input_path}")
        sys.exit(1)

    # Determine output
    if args.output:
        output_path = Path(args.output)
    else:
        exports_dir = project_path / "09_exports"
        exports_dir.mkdir(parents=True, exist_ok=True)

        if args.platform == "podcast":
            ext = "mp3"
        else:
            ext = "mp4"

        output_path = exports_dir / f"{args.project}_{args.platform}.{ext}"

    # Render
    if args.platform == "podcast":
        success = render_audio(
            input_path, output_path, profile,
            args.duration, args.start, args.audio_filter
        )
    else:
        success = render_video(
            input_path, output_path, profile,
            args.duration, args.start, args.audio_filter
        )

    if success:
        # Verify output
        if output_path.exists():
            probe = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(output_path)],
                capture_output=True, text=True
            )
            if probe.returncode == 0:
                info = json.loads(probe.stdout)
                duration = info.get("format", {}).get("duration", "unknown")
                size = info.get("format", {}).get("size", "unknown")
                print(f"Output duration: {duration}s")
                print(f"Output size: {size} bytes")

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())