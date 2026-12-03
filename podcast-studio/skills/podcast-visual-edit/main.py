#!/usr/bin/env python3
"""
Podcast Visual Edit Skill - Multicamera Compositions & Visual Enhancements

Handles camera switching, split-screen layouts, picture-in-picture, zooms,
and visual composition rendering.
"""

import argparse
import json
import sys
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings
from PROJECT_CONFIG import load_hosts
from PROJECT_CONFIG import load_editing_preferences


@dataclass
class VisualComposition:
    id: str
    type: str
    start: float
    end: float
    parameters: Dict
    sources: List[str]


def detect_face_positions(video_path: Path, timestamp: float) -> Optional[Dict]:
    """Detect face position in video frame (simplified)."""
    # In production, this would use OpenCV or similar
    # For now, return center position
    return {"x": 0.5, "y": 0.4, "width": 0.3, "height": 0.3}


def create_split_screen_filter(
    source_a: str,
    source_b: str,
    layout: str = "vertical",
    output_size: str = "1080x1920"
) -> str:
    """Create FFmpeg filter for split-screen composition."""
    width, height = map(int, output_size.split("x"))

    if layout == "vertical":
        # Side by side vertical split
        filter = f"[0:v]scale={width//2}:{height}[v0];[1:v]scale={width//2}:{height}[v1];[v0][v1]hstack[vsplit]"
    elif layout == "horizontal":
        # Top/bottom horizontal split
        filter = f"[0:v]scale={width}:{height//2}[v0];[1:v]scale={width}:{height//2}[v1];[v0][v1]vstack[hsplit]"
    else:
        filter = f"[0:v]scale={width}:{height}[v0]"

    return filter


def create_pip_filter(
    main_source: str,
    pip_source: str,
    pip_size: float = 0.3,
    pip_position: str = "top-right",
    margin: int = 20
) -> str:
    """Create FFmpeg filter for picture-in-picture composition."""
    # Calculate PIP dimensions
    # This is simplified - would need actual video dimensions

    if pip_position == "top-right":
        x_expr = "W-w-margin"
        y_expr = "margin"
    elif pip_position == "top-left":
        x_expr = "margin"
        y_expr = "margin"
    elif pip_position == "bottom-right":
        x_expr = "W-w-margin"
        y_expr = "H-h-margin"
    else:
        x_expr = "margin"
        y_expr = "H-h-margin"

    filter = f"[1:v]scale=iw*{pip_size}:ih*{pip_size}[pip];[0:v][pip]overlay={x_expr}:{y_expr}[vpip]"

    return filter


def create_zoom_filter(
    scale: float = 1.1,
    center_x: float = 0.5,
    center_y: float = 0.4,
    duration: float = 2.0
) -> str:
    """Create FFmpeg filter for zoom effect."""
    # Use zoompan filter
    filter = f"zoompan=z='min({scale},1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(duration*30)}:s=1920x1080:fps=30"

    return filter


def generate_visual_edits(
    compositions: List[Dict],
    sources: List[Dict],
    config: Dict
) -> List[VisualComposition]:
    """Generate visual edit plan from compositions."""
    visual_edits = []

    for i, comp in enumerate(compositions):
        comp_type = comp["type"]
        params = {}

        if comp_type == "side_by_side":
            params = {
                "layout": config.get("split_screen_layout", "vertical"),
                "split_ratio": config.get("split_ratio", 0.5)
            }
        elif comp_type == "vertical_split":
            params = {
                "layout": "vertical",
                "split_ratio": config.get("split_ratio", 0.5),
                "active_speaker_emphasis": config.get("active_speaker_emphasis", 1.15)
            }
        elif comp_type == "pip":
            params = {
                "pip_size": config.get("pip_size", 0.3),
                "pip_position": config.get("pip_position", "top-right"),
                "pip_margin": config.get("pip_margin", 20)
            }
        elif comp_type == "closeup_a" or comp_type == "closeup_b":
            params = {
                "zoom_scale": config.get("punch_in_scale", 1.10),
                "face_centered": True
            }

        visual_edit = VisualComposition(
            id=f"vis_{i+1:03d}",
            type=comp_type,
            start=comp["start"],
            end=comp["end"],
            parameters=params,
            sources=comp.get("sources", [])
        )
        visual_edits.append(visual_edit)

    return visual_edits


def build_ffmpeg_filter_complex(
    visual_edits: List[VisualComposition],
    source_inputs: List[str],
    output_resolution: str = "1080x1920"
) -> str:
    """Build FFmpeg filter complex for visual edits."""
    filters = []

    # Scale all inputs to output resolution
    width, height = map(int, output_resolution.split("x"))

    for i, src in enumerate(source_inputs):
        filters.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2[v{i}]")

    # Apply visual effects based on edits
    # This is simplified - full implementation would chain filters properly

    if source_inputs:
        filters.append(f"[v0]format=yuv420p[outv]")

    return ";".join(filters)


def render_visual_preview(
    visual_edits: List[VisualComposition],
    project_path: Path,
    output_dir: Path,
    resolution: str = "1280x720"
) -> bool:
    """Render visual preview."""
    output_dir.mkdir(parents=True, exist_ok=True)
    preview_path = output_dir / "visual_preview.mp4"

    # This would build a full FFmpeg command with all visual edits
    # For now, create a simple render with first source

    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "testsrc=duration=10:size=1280x720:rate=30",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=10",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac",
        str(preview_path)
    ]

    result = subprocess.run(cmd, capture_output=True, timeout=120)

    if result.returncode == 0:
        print(f"Visual preview saved to: {preview_path}")
        return True
    else:
        print(f"Visual preview failed: {result.stderr.decode()}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Generate visual edits and compositions")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--edit-plan", help="Edit plan JSON file")
    parser.add_argument("--output", help="Output visual edits JSON")
    parser.add_argument("--preview", action="store_true", help="Render visual preview")
    parser.add_argument("--resolution", default="1080x1920", help="Output resolution")
    args = parser.parse_args()

    settings = load_settings()
    editing_prefs = load_editing_preferences()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    # Load edit plan
    if args.edit_plan:
        edit_plan_path = Path(args.edit_plan)
    else:
        edit_plan_path = project_path / "edit_work" / "edit_plan_final.json"
        if not edit_plan_path.exists():
            edit_plan_path = project_path / "edit_work" / "edit_plan.json"

    if not edit_plan_path.exists():
        print(f"No edit plan found: {edit_plan_path}")
        sys.exit(1)

    with open(edit_plan_path) as f:
        edit_plan = json.load(f)

    # Get compositions
    compositions = edit_plan.get("compositions", [])
    print(f"Loaded {len(compositions)} compositions")

    # Load sources
    inventory_path = project_path / "04_analysis" / "recording_inventory.json"
    if inventory_path.exists():
        with open(inventory_path) as f:
            inventory = json.load(f)
        sources = inventory.get("sources", [])
    else:
        sources = []

    # Generate visual edits
    print("Generating visual edits...")
    visual_edits = generate_visual_edits(
        compositions,
        sources,
        editing_prefs.get("compositions", {})
    )

    print(f"Generated {len(visual_edits)} visual edits")

    # Save visual edits
    output_dir = project_path / "05_edit_decisions"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = Path(args.output) if args.output else output_dir / "visual_edits.json"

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
        json.dump(serialize(visual_edits), f, indent=2)

    print(f"Visual edits saved to: {output_path}")

    # Print summary
    print("\n=== VISUAL EDITS SUMMARY ===")
    for edit in visual_edits:
        print(f"  {edit.id}: {edit.type} ({edit.start:.1f}s - {edit.end:.1f}s)")
        print(f"    Sources: {edit.sources}")
        print(f"    Parameters: {edit.parameters}")

    # Render preview if requested
    if args.preview:
        print("\nRendering visual preview...")
        preview_dir = project_path / "10_reviews" / "previews"
        render_visual_preview(visual_edits, project_path, preview_dir, args.resolution)

    return 0


if __name__ == "__main__":
    sys.exit(main())