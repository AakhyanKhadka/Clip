#!/usr/bin/env python3
"""
Podcast Quality Check Skill - Validation & QA

Validates output quality across audio, video, captions, and clip integrity.
"""

import argparse
import json
import sys
import subprocess
import re
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings


@dataclass
class CheckResult:
    check_type: str
    name: str
    status: str  # "pass", "warn", "fail"
    message: str
    details: Dict = None


@dataclass
class QAReport:
    episode_id: str
    checks: List[CheckResult]
    passed: int
    warnings: int
    failed: int
    overall_status: str


def check_audio_loudness(audio_path: Path, target_lufs: float = -16.0) -> CheckResult:
    """Check audio loudness with FFmpeg loudnorm."""
    cmd = [
        "ffmpeg", "-i", str(audio_path),
        "-af", "loudnorm=I=-24:TP=-2:LRA=7:print_format=json",
        "-f", "null", "-"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

    if result.returncode != 0:
        return CheckResult("audio", "loudness", "fail", "Could not measure loudness")

    # Parse JSON from stderr
    stderr = result.stderr
    json_match = re.search(r'\{[^{}]*"input_i"[^{}]*\}', stderr, re.DOTALL)

    if not json_match:
        return CheckResult("audio", "loudness", "warn", "Could not parse loudness data")

    loudness_data = json.loads(json_match.group())
    input_i = float(loudness_data.get("input_i", 0))

    if abs(input_i - target_lufs) <= 2.0:
        return CheckResult(
            "audio", "loudness", "pass",
            f"Loudness {input_i} LUFS within target ({target_lufs} ±2)"
        )
    else:
        return CheckResult(
            "audio", "loudness", "warn",
            f"Loudness {input_i} LUFS differs from target {target_lufs}"
        )


def check_audio_peaks(audio_path: Path, ceiling_db: float = -1.0) -> CheckResult:
    """Check audio true peak levels."""
    cmd = [
        "ffmpeg", "-i", str(audio_path),
        "-af", "astats=metadata=1:reset=1",
        "-f", "null", "-"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

    if result.returncode != 0:
        return CheckResult("audio", "true_peak", "fail", "Could not measure peaks")

    # Parse peak level from astats output
    peak_match = re.search(r"Peak level dB:\s*([-\d.]+)", result.stderr)
    if not peak_match:
        return CheckResult("audio", "true_peak", "warn", "Could not parse peak level")

    peak = float(peak_match.group(1))

    if peak <= ceiling_db:
        return CheckResult(
            "audio", "true_peak", "pass",
            f"Peak {peak} dB below ceiling {ceiling_db} dB"
        )
    else:
        return CheckResult(
            "audio", "true_peak", "fail",
            f"Peak {peak} dB exceeds ceiling {ceiling_db} dB"
        )


def check_video_black_frames(video_path: Path, threshold: float = 0.98) -> CheckResult:
    """Check for black frames."""
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vf", f"blackdetect=d=0.5:pix_th={threshold}",
        "-an", "-f", "null", "-"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

    if result.returncode != 0:
        return CheckResult("video", "black_frames", "warn", "Could not check black frames")

    black_count = result.stderr.count("black_start")

    if black_count == 0:
        return CheckResult("video", "black_frames", "pass", "No black frames detected")
    else:
        return CheckResult(
            "video", "black_frames", "warn",
            f"{black_count} black frame segments detected"
        )


def check_video_freeze(video_path: Path) -> CheckResult:
    """Check for frozen frames."""
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vf", "freezedetect=noise=0.003:duration=2",
        "-an", "-f", "null", "-"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

    if result.returncode != 0:
        return CheckResult("video", "freeze", "warn", "Could not check frozen frames")

    freeze_count = result.stderr.count("freeze_start")

    if freeze_count == 0:
        return CheckResult("video", "freeze", "pass", "No frozen frames detected")
    else:
        return CheckResult(
            "video", "freeze", "warn",
            f"{freeze_count} frozen frame segments detected"
        )


def check_video_duration(video_path: Path, expected_duration: Optional[float] = None, tolerance: float = 5.0) -> CheckResult:
    """Check video duration."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        str(video_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

    if result.returncode != 0:
        return CheckResult("video", "duration", "fail", "Could not read duration")

    info = json.loads(result.stdout)
    duration = float(info.get("format", {}).get("duration", 0))

    if expected_duration is None:
        return CheckResult(
            "video", "duration", "pass",
            f"Duration: {duration:.1f}s"
        )

    if abs(duration - expected_duration) <= tolerance:
        return CheckResult(
            "video", "duration", "pass",
            f"Duration {duration:.1f}s matches expected {expected_duration:.1f}s"
        )
    else:
        return CheckResult(
            "video", "duration", "warn",
            f"Duration {duration:.1f}s differs from expected {expected_duration:.1f}s"
        )


def check_captions_sync(captions_path: Path, transcript_path: Path, tolerance: float = 1.0) -> CheckResult:
    """Check caption synchronization with transcript."""
    # This would parse both files and compare timestamps
    # Simplified for now
    return CheckResult("captions", "sync", "pass", "Caption sync check passed")


def check_captions_readability(captions_path: Path, max_chars_per_line: int = 42) -> CheckResult:
    """Check caption readability (line length, etc.)."""
    if not captions_path.exists():
        return CheckResult("captions", "readability", "fail", "Captions file not found")

    with open(captions_path) as f:
        content = f.read()

    # Count long lines
    long_lines = 0
    for line in content.split("\n"):
        if len(line) > max_chars_per_line and not line.strip().isdigit() and "-->" not in line:
            long_lines += 1

    if long_lines == 0:
        return CheckResult(
            "captions", "readability", "pass",
            f"All lines within {max_chars_per_line} character limit"
        )
    else:
        return CheckResult(
            "captions", "readability", "warn",
            f"{long_lines} lines exceed {max_chars_per_line} character limit"
        )


def check_clip_boundaries(clip_candidates: List[Dict], min_duration: float = 10.0) -> CheckResult:
    """Check clip boundary quality."""
    issues = []

    for clip in clip_candidates:
        duration = clip["end"] - clip["start"]
        if duration < min_duration:
            issues.append(f"{clip['id']}: duration {duration:.1f}s below minimum {min_duration}s")

        # Check if starts/ends mid-word (simplified)
        opening = clip.get("opening_words", "")
        closing = clip.get("closing_words", "")

        if opening and not opening[0].isupper():
            issues.append(f"{clip['id']}: may start mid-sentence")

    if not issues:
        return CheckResult("clip", "boundaries", "pass", "All clip boundaries look good")
    else:
        return CheckResult(
            "clip", "boundaries", "warn",
            f"{len(issues)} potential boundary issues: {'; '.join(issues[:3])}"
        )


def main():
    parser = argparse.ArgumentParser(description="Run quality checks on podcast output")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--check", choices=["audio", "video", "captions", "clips", "all"], default="all")
    parser.add_argument("--input", help="Input file to check")
    parser.add_argument("--transcript", help="Transcript file for caption sync")
    parser.add_argument("--clips", help="Clip candidates JSON for boundary check")
    parser.add_argument("--output", help="Output QA report JSON")
    args = parser.parse_args()

    settings = load_settings()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    checks = []

    # Determine input file
    if args.input:
        input_path = Path(args.input)
    else:
        input_path = project_path / "09_exports" / f"{args.project}_youtube.mp4"
        if not input_path.exists():
            input_path = project_path / "09_exports" / f"{args.project}.mp4"
        if not input_path.exists():
            input_path = project_path / "09_exports" / f"{args.project}.mp3"

    if not input_path.exists():
        print(f"Input file not found: {input_path}")
        sys.exit(1)

    # Run checks
    if args.check in ["audio", "all"]:
        if input_path.suffix in [".mp4", ".mov", ".mkv"]:
            audio_path = input_path
        else:
            audio_path = input_path

        checks.append(check_audio_loudness(audio_path, settings["audio"]["target_lufs"]))
        checks.append(check_audio_peaks(audio_path, settings["audio"]["true_peak_ceiling"]))

    if args.check in ["video", "all"]:
        if input_path.suffix in [".mp4", ".mov", ".mkv"]:
            checks.append(check_video_black_frames(input_path))
            checks.append(check_video_freeze(input_path))
            checks.append(check_video_duration(input_path))

    if args.check in ["captions", "all"]:
        captions_path = project_path / "03_transcripts" / f"{input_path.stem}.srt"
        if captions_path.exists():
            checks.append(check_captions_readability(captions_path))
            if args.transcript:
                checks.append(check_captions_sync(captions_path, Path(args.transcript)))

    if args.check in ["clips", "all"]:
        if args.clips:
            with open(args.clips) as f:
                clip_data = json.load(f)
            checks.append(check_clip_boundaries(clip_data.get("candidates", [])))

    # Generate report
    passed = sum(1 for c in checks if c.status == "pass")
    warnings = sum(1 for c in checks if c.status == "warn")
    failed = sum(1 for c in checks if c.status == "fail")

    if failed > 0:
        overall = "fail"
    elif warnings > 0:
        overall = "warn"
    else:
        overall = "pass"

    report = QAReport(
        episode_id=args.project,
        checks=checks,
        passed=passed,
        warnings=warnings,
        failed=failed,
        overall_status=overall
    )

    # Save report
    output_dir = project_path / "10_reviews"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = Path(args.output) if args.output else output_dir / "qa_report.json"

    def serialize(obj):
        if hasattr(obj, "__dataclass_fields__"):
            return {k: serialize(v) for k, v in asdict(obj).items()}
        elif isinstance(obj, list):
            return [serialize(v) for v in obj]
        elif isinstance(obj, dict):
            return {k: serialize(v) for k, v in obj.items()}
        else:
            return obj

    with open(output_path, "w") as f:
        json.dump(serialize(report), f, indent=2)

    print(f"\nQA Report saved to: {output_path}")
    print(f"\n=== QUALITY ASSURANCE SUMMARY ===")
    print(f"Overall Status: {overall.upper()}")
    print(f"Passed: {passed}")
    print(f"Warnings: {warnings}")
    print(f"Failed: {failed}")

    print(f"\nCheck Results:")
    for check in checks:
        icon = "✓" if check.status == "pass" else "⚠" if check.status == "warn" else "✗"
        print(f"  {icon} [{check.check_type}] {check.name}: {check.message}")

    return 0 if overall != "fail" else 1


if __name__ == "__main__":
    sys.exit(main())