#!/usr/bin/env python3
"""
Podcast Input Analysis Skill

Discovers and analyzes source recordings for a podcast episode.
Identifies audio/video streams, synchronization, camera assignments, and generates inventory.
"""

import argparse
import json
import os
import sys
import subprocess
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import timedelta

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings, load_hosts


@dataclass
class StreamInfo:
    index: int
    codec_type: str
    codec_name: str
    codec_long_name: str
    width: Optional[int] = None
    height: Optional[int] = None
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    channel_layout: Optional[str] = None
    duration: Optional[float] = None
    bit_rate: Optional[int] = None
    language: Optional[str] = None
    tags: Dict = None


@dataclass
class SourceFile:
    path: str
    filename: str
    size_bytes: int
    sha256: str
    duration: float
    format_name: str
    format_long_name: str
    bit_rate: int
    streams: List[StreamInfo]
    is_video: bool
    is_audio: bool
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    audio_channels: int = 0
    audio_sample_rate: Optional[int] = None


@dataclass
class RecordingInventory:
    episode_id: str
    project_path: str
    sources: List[SourceFile]
    total_duration: float
    has_multiple_cameras: bool
    has_separate_audio_tracks: bool
    sync_candidates: List[Dict]
    camera_assignments: Dict[str, str]
    issues: List[str]
    warnings: List[str]


def run_ffprobe(filepath: Path) -> Dict:
    """Run ffprobe and return JSON output."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_format", "-show_streams",
        str(filepath)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr}")
    return json.loads(result.stdout)


def compute_sha256(filepath: Path) -> str:
    """Compute SHA256 hash of file."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def parse_stream(stream: Dict) -> StreamInfo:
    """Parse stream info from ffprobe output."""
    return StreamInfo(
        index=stream.get("index", 0),
        codec_type=stream.get("codec_type", ""),
        codec_name=stream.get("codec_name", ""),
        codec_long_name=stream.get("codec_long_name", ""),
        width=stream.get("width"),
        height=stream.get("height"),
        sample_rate=int(stream["sample_rate"]) if stream.get("sample_rate") else None,
        channels=stream.get("channels"),
        channel_layout=stream.get("channel_layout"),
        duration=float(stream["duration"]) if stream.get("duration") else None,
        bit_rate=int(stream["bit_rate"]) if stream.get("bit_rate") else None,
        language=stream.get("tags", {}).get("language"),
        tags=stream.get("tags", {})
    )


def analyze_source_file(filepath: Path) -> SourceFile:
    """Analyze a single source file."""
    probe = run_ffprobe(filepath)
    format_info = probe.get("format", {})
    streams = [parse_stream(s) for s in probe.get("streams", [])]

    video_streams = [s for s in streams if s.codec_type == "video"]
    audio_streams = [s for s in streams if s.codec_type == "audio"]

    # Get primary video stream info
    primary_video = video_streams[0] if video_streams else None
    primary_audio = audio_streams[0] if audio_streams else None

    # Calculate FPS
    fps = None
    if primary_video and primary_video.duration:
        # Try to get from r_frame_rate
        pass  # Would need to parse from stream tags

    return SourceFile(
        path=str(filepath),
        filename=filepath.name,
        size_bytes=filepath.stat().st_size,
        sha256=compute_sha256(filepath),
        duration=float(format_info.get("duration", 0)),
        format_name=format_info.get("format_name", ""),
        format_long_name=format_info.get("format_long_name", ""),
        bit_rate=int(format_info.get("bit_rate", 0)),
        streams=streams,
        is_video=len(video_streams) > 0,
        is_audio=len(audio_streams) > 0,
        width=primary_video.width if primary_video else None,
        height=primary_video.height if primary_video else None,
        fps=fps,
        audio_channels=sum(s.channels or 0 for s in audio_streams),
        audio_sample_rate=primary_audio.sample_rate if primary_audio else None
    )


def detect_sync_points(sources: List[SourceFile]) -> List[Dict]:
    """Detect potential synchronization points between sources."""
    sync_candidates = []

    # For now, return basic info - full sync detection would use audio fingerprinting
    video_sources = [s for s in sources if s.is_video]
    audio_sources = [s for s in sources if s.is_audio and not s.is_video]

    if len(video_sources) > 1:
        sync_candidates.append({
            "type": "multi_camera",
            "sources": [s.filename for s in video_sources],
            "method": "audio_waveform_matching",
            "confidence": "needs_analysis"
        })

    if len(audio_sources) > 0 and len(video_sources) > 0:
        sync_candidates.append({
            "type": "separate_audio",
            "video_sources": [s.filename for s in video_sources],
            "audio_sources": [s.filename for s in audio_sources],
            "method": "audio_waveform_matching",
            "confidence": "needs_analysis"
        })

    return sync_candidates


def suggest_camera_assignments(sources: List[SourceFile], hosts_config: Dict) -> Dict[str, str]:
    """Suggest camera-to-host mappings based on available sources."""
    assignments = {}
    video_sources = [s for s in sources if s.is_video]
    hosts = hosts_config.get("hosts", [])

    # Simple heuristic: assign cameras in order to hosts
    for i, source in enumerate(video_sources):
        if i < len(hosts):
            host_id = hosts[i]["id"]
            assignments[source.filename] = host_id
        else:
            assignments[source.filename] = f"camera_{i+1}"

    return assignments


def check_issues(sources: List[SourceFile]) -> tuple[List[str], List[str]]:
    """Check for common issues and warnings."""
    issues = []
    warnings = []

    durations = [s.duration for s in sources if s.duration > 0]
    if durations:
        max_dur = max(durations)
        min_dur = min(durations)
        if max_dur - min_dur > 5.0:  # More than 5 seconds difference
            warnings.append(f"Duration mismatch: sources vary by {max_dur - min_dur:.1f}s")

    video_sources = [s for s in sources if s.is_video]
    if len(video_sources) == 1:
        warnings.append("Only one video source - multicamera editing limited")
    elif len(video_sources) == 0:
        issues.append("No video sources found - audio-only podcast")

    for source in sources:
        if source.is_video and source.width and source.height:
            if source.width < 1280 or source.height < 720:
                warnings.append(f"Low resolution: {source.filename} ({source.width}x{source.height})")

        if source.audio_sample_rate and source.audio_sample_rate < 44100:
            warnings.append(f"Low sample rate: {source.filename} ({source.audio_sample_rate}Hz)")

    return issues, warnings


def generate_contact_sheet(source: SourceFile, output_dir: Path, interval: float = 30.0) -> List[str]:
    """Generate contact sheet frames from video source."""
    if not source.is_video or not source.duration:
        return []

    output_dir.mkdir(parents=True, exist_ok=True)
    frames = []

    num_frames = min(int(source.duration / interval) + 1, 20)
    for i in range(num_frames):
        timestamp = (i * source.duration) / max(num_frames - 1, 1)
        frame_path = output_dir / f"{source.filename}_frame_{i:03d}.jpg"

        cmd = [
            "ffmpeg", "-y", "-ss", str(timestamp), "-i", source.path,
            "-vframes", "1", "-q:v", "2", str(frame_path)
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=30)
        if result.returncode == 0 and frame_path.exists():
            frames.append(str(frame_path))

    return frames


def main():
    parser = argparse.ArgumentParser(description="Analyze podcast source recordings")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--raw-dir", help="Raw recordings directory (default: projects/<project>/01_raw)")
    parser.add_argument("--output", help="Output inventory JSON path")
    parser.add_argument("--contact-sheets", action="store_true", help="Generate contact sheets")
    args = parser.parse_args()

    # Load configurations
    settings = load_settings()
    hosts_config = load_hosts()

    # Determine paths
    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    if args.raw_dir:
        raw_dir = Path(args.raw_dir)
    else:
        raw_dir = project_path / "01_raw"

    if not raw_dir.exists():
        print(f"Error: Raw directory not found: {raw_dir}")
        sys.exit(1)

    # Find source files
    video_extensions = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mpg", ".mpeg"}
    audio_extensions = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus"}

    source_files = []
    for ext in video_extensions | audio_extensions:
        source_files.extend(raw_dir.glob(f"*{ext}"))
        source_files.extend(raw_dir.glob(f"*{ext.upper()}"))

    source_files = sorted(set(source_files))

    if not source_files:
        print(f"Error: No source files found in {raw_dir}")
        sys.exit(1)

    print(f"Found {len(source_files)} source file(s)")
    for f in source_files:
        print(f"  - {f.name}")

    # Analyze each source
    sources = []
    for filepath in source_files:
        print(f"\nAnalyzing {filepath.name}...")
        try:
            source = analyze_source_file(filepath)
            sources.append(source)
            print(f"  Duration: {source.duration:.1f}s")
            print(f"  Video: {source.is_video} ({source.width}x{source.height})" if source.is_video else "  Video: No")
            print(f"  Audio: {source.is_audio} ({source.audio_channels}ch, {source.audio_sample_rate}Hz)" if source.is_audio else "  Audio: No")
            print(f"  Format: {source.format_name}")
        except Exception as e:
            print(f"  Error: {e}")
            sys.exit(1)

    # Detect sync points
    sync_candidates = detect_sync_points(sources)

    # Suggest camera assignments
    camera_assignments = suggest_camera_assignments(sources, hosts_config)

    # Check for issues
    issues, warnings = check_issues(sources)

    # Generate contact sheets if requested
    contact_sheet_dir = project_path / "10_reviews" / "contact_sheets"
    if args.contact_sheets:
        print("\nGenerating contact sheets...")
        for source in sources:
            if source.is_video:
                frames = generate_contact_sheet(source, contact_sheet_dir / source.filename.stem)
                print(f"  {source.filename}: {len(frames)} frames")

    # Create inventory
    inventory = RecordingInventory(
        episode_id=args.project,
        project_path=str(project_path),
        sources=sources,
        total_duration=max(s.duration for s in sources) if sources else 0,
        has_multiple_cameras=len([s for s in sources if s.is_video]) > 1,
        has_separate_audio_tracks=len([s for s in sources if s.is_audio and not s.is_video]) > 0,
        sync_candidates=sync_candidates,
        camera_assignments=camera_assignments,
        issues=issues,
        warnings=warnings
    )

    # Save inventory
    output_dir = project_path / "04_analysis"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = Path(args.output) if args.output else output_dir / "recording_inventory.json"

    # Convert to serializable dict
    def serialize(obj):
        if hasattr(obj, "__dataclass_fields__"):
            return {k: serialize(v) for k, v in asdict(obj).items()}
        elif isinstance(obj, list):
            return [serialize(v) for v in obj]
        elif isinstance(obj, dict):
            return {k: serialize(v) for k, v in obj.items()}
        elif isinstance(obj, Path):
            return str(obj)
        else:
            return obj

    with open(output_path, "w") as f:
        json.dump(serialize(inventory), f, indent=2)

    print(f"\nInventory saved to: {output_path}")

    # Print summary
    print("\n=== RECORDING INVENTORY SUMMARY ===")
    print(f"Episode: {inventory.episode_id}")
    print(f"Total sources: {len(inventory.sources)}")
    print(f"Total duration: {timedelta(seconds=int(inventory.total_duration))}")
    print(f"Multiple cameras: {inventory.has_multiple_cameras}")
    print(f"Separate audio tracks: {inventory.has_separate_audio_tracks}")

    if inventory.warnings:
        print("\nWarnings:")
        for w in inventory.warnings:
            print(f"  ⚠ {w}")

    if inventory.issues:
        print("\nIssues:")
        for i in inventory.issues:
            print(f"  ✗ {i}")

    print("\nCamera assignments:")
    for cam, host in inventory.camera_assignments.items():
        print(f"  {cam} → {host}")

    print("\nSync candidates:")
    for sc in inventory.sync_candidates:
        print(f"  {sc['type']}: {sc.get('sources', sc.get('video_sources', []))}")

    return 0


if __name__ == "__main__":
    sys.exit(main())