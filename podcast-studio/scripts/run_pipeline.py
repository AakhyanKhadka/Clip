#!/usr/bin/env python3
"""
Pipeline orchestrator for podcast-studio.

Runs all stages in sequence with appropriate caching and error handling.
"""

import argparse
import json
import sys
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from PROJECT_CONFIG.settings import load_settings


def run_stage(stage: str, project: str, **kwargs) -> bool:
    """Run a single pipeline stage."""
    stage_scripts = {
        "analyze": "skills/podcast-analyze/main.py",
        "transcribe": "skills/podcast-transcribe/main.py",
        "speaker-detection": "skills/podcast-speaker-detection/main.py",
        "edit-rough": "skills/podcast-edit/main.py",
        "edit-build": "skills/podcast-edit/main.py",
        "visual-edit": "skills/podcast-visual-edit/main.py",
        "captions": "skills/podcast-captions/main.py",
        "clipping": "skills/podcast-clipping/main.py",
        "export": "skills/podcast-export/main.py",
        "quality-check": "skills/podcast-quality-check/main.py"
    }

    if stage not in stage_scripts:
        print(f"Unknown stage: {stage}")
        return False

    script_path = Path(__file__).parent.parent / stage_scripts[stage]

    cmd = [sys.executable, str(script_path), "--project", project]

    # Add stage-specific arguments
    if stage == "edit-rough":
        cmd.extend(["--stage", "rough"])
    elif stage == "edit-build":
        cmd.extend(["--stage", "build"])
    elif stage == "captions":
        cmd.extend(["--format", "srt"])
    elif stage == "export":
        cmd.extend(["--platform", "youtube"])

    # Add any additional kwargs
    for key, value in kwargs.items():
        if value is not None:
            cmd.extend([f"--{key.replace('_', '-')}", str(value)])

    print(f"\n{'='*60}")
    print(f"Running stage: {stage}")
    print(f"Command: {' '.join(cmd)}")
    print(f"{'='*60}\n")

    result = subprocess.run(cmd, cwd=Path(__file__).parent.parent)

    if result.returncode == 0:
        print(f"\n✓ Stage '{stage}' completed successfully")
        return True
    else:
        print(f"\n✗ Stage '{stage}' failed with exit code {result.returncode}")
        return False


def check_prerequisites(project: str) -> bool:
    """Check if project has necessary prerequisites for pipeline."""
    settings = load_settings()
    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / project

    if not project_path.exists():
        print(f"Error: Project not found: {project_path}")
        return False

    # Check for raw files
    raw_dir = project_path / "01_raw"
    if not raw_dir.exists():
        print(f"Error: Raw directory not found: {raw_dir}")
        return False

    video_exts = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
    audio_exts = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus"}

    source_files = []
    for ext in video_exts | audio_exts:
        source_files.extend(raw_dir.glob(f"*{ext}"))
        source_files.extend(raw_dir.glob(f"*{ext.upper()}"))

    if not source_files:
        print(f"Error: No source files found in {raw_dir}")
        return False

    print(f"Found {len(source_files)} source file(s)")
    return True


def run_pipeline(
    project: str,
    stages: Optional[List[str]] = None,
    start_stage: Optional[str] = None,
    stop_stage: Optional[str] = None,
    dry_run: bool = False
) -> bool:
    """Run the full pipeline or selected stages."""
    all_stages = [
        "analyze",
        "transcribe",
        "speaker-detection",
        "edit-rough",
        # User approval gate here
        "edit-build",
        "visual-edit",
        "captions",
        "clipping",
        # User approval gate here
        "export",
        "quality-check"
    ]

    if stages:
        pipeline_stages = stages
    else:
        pipeline_stages = all_stages
        if start_stage:
            start_idx = all_stages.index(start_stage) if start_stage in all_stages else 0
            pipeline_stages = all_stages[start_idx:]
        if stop_stage:
            stop_idx = all_stages.index(stop_stage) if stop_stage in all_stages else len(all_stages)
            pipeline_stages = pipeline_stages[:stop_idx]

    if dry_run:
        print("DRY RUN - Would execute stages:")
        for stage in pipeline_stages:
            print(f"  - {stage}")
        return True

    if not check_prerequisites(project):
        return False

    for stage in pipeline_stages:
        if not run_stage(stage, project):
            print(f"\nPipeline stopped at stage: {stage}")
            return False

    print(f"\n{'='*60}")
    print(f"PIPELINE COMPLETE")
    print(f"{'='*60}")
    print(f"All stages completed successfully for project: {project}")

    return True


def main():
    parser = argparse.ArgumentParser(description="Run the podcast production pipeline")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--stage", choices=["analyze", "transcribe", "speaker-detection", "edit-rough", "edit-build", "visual-edit", "captions", "clipping", "export", "quality-check"], help="Run specific stage only")
    parser.add_argument("--start", help="Start from this stage")
    parser.add_argument("--stop", help="Stop at this stage")
    parser.add_argument("--stages", nargs="+", help="Run specific stages")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be run without executing")
    args = parser.parse_args()

    if args.stage:
        success = run_stage(args.stage, args.project)
    elif args.stages:
        success = run_pipeline(args.project, stages=args.stages, dry_run=args.dry_run)
    else:
        success = run_pipeline(
            args.project,
            start_stage=args.start,
            stop_stage=args.stop,
            dry_run=args.dry_run
        )

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())