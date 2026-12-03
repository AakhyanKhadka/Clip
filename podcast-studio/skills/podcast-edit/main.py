#!/usr/bin/env python3
"""
Podcast Edit Skill - Long-form Editing & Multicamera Compositions

Handles rough cut generation, multicamera editing decisions, and full video rendering.
"""

import argparse
import json
import sys
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from collections import defaultdict

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings
from PROJECT_CONFIG import load_hosts
from PROJECT_CONFIG import load_editing_preferences


@dataclass
class Cut:
    id: str
    type: str  # "silence", "filler", "repetition", "custom"
    source_file: str
    start: float
    end: float
    duration: float
    reason: str
    confidence: float
    status: str = "proposed"  # proposed, approved, rejected


@dataclass
class EditDecision:
    cuts: List[Cut]
    keep_silences: List[Dict]
    custom_cuts: List[Dict]


@dataclass
class CameraComposition:
    name: str
    type: str  # "closeup_a", "closeup_b", "side_by_side", "vertical_split", "pip", "reaction"
    start: float
    end: float
    primary_speaker: Optional[str]
    secondary_speaker: Optional[str] = None
    parameters: Dict = None


@dataclass
class EditPlan:
    episode_id: str
    source_files: List[str]
    cuts: List[Cut]
    compositions: List[CameraComposition]
    total_duration: float
    edited_duration: float
    status: str = "draft"


def load_transcript_words(transcript_dir: Path, source_file: str) -> List[Dict]:
    """Load word-level transcript."""
    words_file = transcript_dir / f"{Path(source_file).stem}.words.json"
    if words_file.exists():
        with open(words_file) as f:
            return json.load(f)
    return []


def load_speaker_timeline(analysis_dir: Path) -> Dict:
    """Load speaker timeline."""
    timeline_file = analysis_dir / "speaker_timeline.json"
    if timeline_file.exists():
        with open(timeline_file) as f:
            return json.load(f)
    return {}


def detect_silences(words: List[Dict], min_silence: float = 1.5) -> List[Cut]:
    """Detect silence gaps between words."""
    cuts = []
    for i in range(len(words) - 1):
        gap = words[i + 1]["start"] - words[i]["end"]
        if gap >= min_silence:
            cuts.append(Cut(
                id=f"silence_{i}",
                type="silence",
                source_file=words[i].get("source_file", ""),
                start=words[i]["end"],
                end=words[i + 1]["start"],
                duration=gap,
                reason=f"Silence gap of {gap:.1f}s",
                confidence=0.8
            ))
    return cuts


def detect_fillers(words: List[Dict], filler_words: List[str] = None) -> List[Cut]:
    """Detect filler words (um, uh, like, etc.)."""
    if filler_words is None:
        filler_words = ["um", "uh", "er", "ah", "like", "you know", "i mean", "actually", "basically"]

    cuts = []
    for i, word in enumerate(words):
        if word["word"].lower().strip(".,!?") in filler_words:
            # Check if it's a standalone filler (surrounded by pauses)
            prev_end = words[i - 1]["end"] if i > 0 else 0
            next_start = words[i + 1]["start"] if i < len(words) - 1 else word["end"]

            if (word["start"] - prev_end > 0.3) and (next_start - word["end"] > 0.3):
                cuts.append(Cut(
                    id=f"filler_{i}",
                    type="filler",
                    source_file=word.get("source_file", ""),
                    start=word["start"],
                    end=word["end"],
                    duration=word["end"] - word["start"],
                    reason=f"Filler word: '{word['word']}'",
                    confidence=0.7
                ))
    return cuts


def generate_camera_compositions(
    speaker_timeline: Dict,
    cuts: List[Cut],
    editing_prefs: Dict
) -> List[CameraComposition]:
    """Generate camera composition plan based on speaker timeline and cuts."""
    compositions = []
    segments = speaker_timeline.get("segments", [])
    prefs = editing_prefs.get("compositions", {})
    switching = editing_prefs.get("camera_switching", {})

    if not segments:
        return compositions

    min_shot = switching.get("min_shot_duration", 2.0)
    prefer_split = switching.get("prefer_split_screen_on_exchange", True)
    split_threshold = switching.get("split_screen_threshold", 3.0)

    current_composition = None
    composition_start = 0

    for i, segment in enumerate(segments):
        speaker = segment["speaker_id"]
        start = segment["start"]
        end = segment["end"]
        duration = segment["duration"]

        # Determine composition for this segment
        composition_type = determine_composition(
            speaker, segment, segments, i, prefs, prefer_split, split_threshold
        )

        if current_composition != composition_type:
            # Close previous composition
            if current_composition is not None:
                compositions.append(CameraComposition(
                    name=current_composition,
                    type=current_composition,
                    start=composition_start,
                    end=start,
                    primary_speaker=segments[i-1]["speaker_id"] if i > 0 else None
                ))

            # Start new composition
            current_composition = composition_type
            composition_start = start

    # Close final composition
    if current_composition is not None:
        compositions.append(CameraComposition(
            name=current_composition,
            type=current_composition,
            start=composition_start,
            end=segments[-1]["end"],
            primary_speaker=segments[-1]["speaker_id"]
        ))

    # Merge compositions shorter than min_shot
    merged = merge_short_compositions(compositions, min_shot)

    return merged


def determine_composition(
    speaker: str,
    segment: Dict,
    all_segments: List[Dict],
    index: int,
    prefs: Dict,
    prefer_split: bool,
    split_threshold: float
) -> str:
    """Determine the best composition for a segment."""
    duration = segment["duration"]
    
    # Check if next segment is different speaker (exchange)
    if index < len(all_segments) - 1:
        next_segment = all_segments[index + 1]
        next_speaker = next_segment["speaker_id"]
        next_duration = next_segment["duration"]

        if speaker != next_speaker and prefer_split:
            # This is an exchange - consider split screen
            if duration >= split_threshold and next_duration >= split_threshold:
                return "side_by_side"
            elif duration < split_threshold and next_duration < split_threshold:
                return "dynamic_switching"

    # Check for reaction shot opportunity
    if index > 0:
        prev_segment = all_segments[index - 1]
        if prev_segment["speaker_id"] != speaker:
            # Previous speaker was talking, now this speaker responds
            # Could be a reaction
            pass

    # Default to closeup of current speaker
    return f"closeup_{speaker.split('_')[-1]}"


def merge_short_compositions(compositions: List[CameraComposition], min_duration: float) -> List[CameraComposition]:
    """Merge compositions shorter than minimum duration."""
    if not compositions:
        return []

    merged = [compositions[0]]
    for comp in compositions[1:]:
        last = merged[-1]
        if (comp.start - last.end) < 0.1 and (comp.end - last.start) < min_duration:
            # Merge with previous
            last.end = comp.end
        else:
            merged.append(comp)

    return merged


def apply_cuts_to_timeline(
    segments: List[Dict],
    cuts: List[Cut],
    approved_only: bool = True
) -> List[Dict]:
    """Apply approved cuts to speaker segments."""
    if approved_only:
        active_cuts = [c for c in cuts if c.status == "approved"]
    else:
        active_cuts = cuts

    # Sort cuts by start time
    active_cuts.sort(key=lambda c: c.start)

    # Build edited segments
    edited = []
    cut_idx = 0

    for segment in segments:
        seg_start = segment["start"]
        seg_end = segment["end"]

        # Find cuts that overlap this segment
        while cut_idx < len(active_cuts) and active_cuts[cut_idx].end <= seg_start:
            cut_idx += 1

        current_start = seg_start
        while cut_idx < len(active_cuts) and active_cuts[cut_idx].start < seg_end:
            cut = active_cuts[cut_idx]
            if cut.start > current_start:
                # Keep portion before cut
                edited.append({
                    "speaker_id": segment["speaker_id"],
                    "start": current_start,
                    "end": min(cut.start, seg_end),
                    "text": segment["text"],
                    "original_start": current_start,
                    "original_end": min(cut.start, seg_end)
                })
            current_start = max(current_start, cut.end)
            cut_idx += 1

        if current_start < seg_end:
            edited.append({
                "speaker_id": segment["speaker_id"],
                "start": current_start,
                "end": seg_end,
                "text": segment["text"],
                "original_start": current_start,
                "original_end": seg_end
            })

    return edited


def generate_ffmpeg_filter_complex(
    plan: EditPlan,
    sources: List[Dict],
    camera_mapping: Dict[str, str],
    output_resolution: str = "1920x1080"
) -> str:
    """Generate FFmpeg filter complex for multicamera editing."""
    # This is a simplified version - full implementation would be more complex
    # For now, return a basic filter that selects the first video source

    width, height = map(int, output_resolution.split("x"))

    filter_parts = []

    # Input labeling
    for i, source in enumerate(sources):
        if source.get("is_video"):
            filter_parts.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2[v{i}]")

    # For simplicity, just use first video source
    if sources:
        filter_parts.append(f"[v0]format=yuv420p[outv]")

    return ";".join(filter_parts)


def render_preview(plan: EditPlan, project_path: Path, work_dir: Path) -> bool:
    """Render a preview of the edit."""
    work_dir.mkdir(parents=True, exist_ok=True)
    preview_path = work_dir / "preview.mp4"

    # Load source info
    sources = []
    for src_file in plan.source_files:
        src_path = project_path / "01_raw" / src_file
        if src_path.exists():
            probe = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", str(src_path)],
                capture_output=True, text=True
            )
            if probe.returncode == 0:
                info = json.loads(probe.stdout)
                video_streams = [s for s in info.get("streams", []) if s["codec_type"] == "video"]
                audio_streams = [s for s in info.get("streams", []) if s["codec_type"] == "audio"]
                sources.append({
                    "path": str(src_path),
                    "filename": src_file,
                    "is_video": len(video_streams) > 0,
                    "is_audio": len(audio_streams) > 0
                })

    # Build filter complex
    filter_complex = generate_ffmpeg_filter_complex(plan, sources, {}, "1280x720")

    # Build FFmpeg command
    inputs = []
    for src in sources:
        inputs.extend(["-i", src["path"]])

    cmd = [
        "ffmpeg", "-y"
    ] + inputs + [
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-map", "0:a?",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-t", str(plan.edited_duration),
        str(preview_path)
    ]

    print(f"Rendering preview: {' '.join(cmd[:10])}...")
    result = subprocess.run(cmd, capture_output=True, timeout=600)

    if result.returncode == 0:
        print(f"Preview saved to: {preview_path}")
        return True
    else:
        print(f"Preview render failed: {result.stderr.decode()}")
        return False


def export_fcp_xml(plan: EditPlan, project_path: Path, output_path: Path) -> bool:
    """Export edit plan as FCP7 XML for Premiere/FCP/DaVinci."""
    # Simplified FCP7 XML export
    # Full implementation would create proper timeline with clips, cuts, keyframes

    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE xmeml>
<xmeml version="5">
    <sequence id="sequence-1">
        <name>{plan.episode_id}</name>
        <duration>{int(plan.edited_duration * 30000)}</duration>
        <rate>
            <timebase>30000</timebase>
            <ntsc>TRUE</ntsc>
        </rate>
        <timecode>
            <string>00:00:00:00</string>
            <frame>0</frame>
            <displayformat>NDF</displayformat>
        </timecode>
        <media>
            <video>
                <track>
                    <!-- Video clips would go here -->
                </track>
            </video>
            <audio>
                <track>
                    <!-- Audio clips would go here -->
                </track>
            </audio>
        </media>
    </sequence>
</xmeml>'''

    output_path.write_text(xml)
    print(f"FCP7 XML exported to: {output_path}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Podcast long-form editing")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--stage", choices=["rough", "build", "preview", "export"], default="rough")
    parser.add_argument("--transcript-dir", help="Transcript directory")
    parser.add_argument("--analysis-dir", help="Analysis directory")
    parser.add_argument("--output", help="Output file for edit plan")
    parser.add_argument("--decisions", help="Edit decisions JSON file")
    args = parser.parse_args()

    settings = load_settings()
    hosts_config = load_hosts()
    editing_prefs = load_editing_preferences()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    # Default directories
    if args.transcript_dir:
        transcript_dir = Path(args.transcript_dir)
    else:
        transcript_dir = project_path / "03_transcripts"

    if args.analysis_dir:
        analysis_dir = Path(args.analysis_dir)
    else:
        analysis_dir = project_path / "04_analysis"

    work_dir = project_path / "edit_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    # Load speaker timeline
    speaker_timeline = load_speaker_timeline(analysis_dir)
    if not speaker_timeline:
        print("No speaker timeline found. Run podcast-speaker-detection first.")
        sys.exit(1)

    # Load inventory for source files
    inventory_path = analysis_dir / "recording_inventory.json"
    if not inventory_path.exists():
        print("No recording inventory found. Run podcast-analyze first.")
        sys.exit(1)

    with open(inventory_path) as f:
        inventory = json.load(f)

    source_files = [s["filename"] for s in inventory["sources"]]

    if args.stage == "rough":
        # Generate rough cut proposals
        print("Generating rough cut proposals...")

        all_words = []
        for src_file in source_files:
            words = load_transcript_words(transcript_dir, src_file)
            for w in words:
                w["source_file"] = src_file
            all_words.extend(words)

        all_words.sort(key=lambda w: w["start"])

        # Detect cuts
        silence_cuts = detect_silences(all_words, min_silence=2.0)
        filler_cuts = detect_fillers(all_words)

        all_cuts = silence_cuts + filler_cuts

        print(f"Found {len(silence_cuts)} silence cuts, {len(filler_cuts)} filler cuts")

        # Generate camera compositions
        compositions = generate_camera_compositions(speaker_timeline, all_cuts, editing_prefs)
        print(f"Generated {len(compositions)} camera compositions")

        # Create edit plan
        total_duration = speaker_timeline["segments"][-1]["end"] if speaker_timeline["segments"] else 0
        cut_duration = sum(c.duration for c in all_cuts)
        edited_duration = total_duration - cut_duration

        plan = EditPlan(
            episode_id=args.project,
            source_files=source_files,
            cuts=all_cuts,
            compositions=compositions,
            total_duration=total_duration,
            edited_duration=edited_duration,
            status="draft"
        )

        # Save edit plan
        output_path = Path(args.output) if args.output else work_dir / "edit_plan.json"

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
            json.dump(serialize(plan), f, indent=2)

        print(f"\nEdit plan saved to: {output_path}")
        print(f"Original duration: {total_duration:.1f}s")
        print(f"Edited duration: {edited_duration:.1f}s")
        print(f"Time removed: {cut_duration:.1f}s ({cut_duration/total_duration*100:.1f}%)")

        # Also save human-readable cut list
        cut_list_path = work_dir / "cut_list.md"
        with open(cut_list_path, "w") as f:
            f.write(f"# Rough Cut Proposals - {args.project}\n\n")
            f.write(f"Original: {total_duration:.1f}s → Edited: {edited_duration:.1f}s\n\n")

            for cut in all_cuts:
                f.write(f"- **{cut.id}** ({cut.type}): {cut.start:.1f}s-{cut.end:.1f}s ({cut.duration:.1f}s) - {cut.reason}\n")

        print(f"Cut list saved to: {cut_list_path}")

    elif args.stage == "build":
        # Build final edit with approved decisions
        print("Building final edit...")

        if not args.decisions:
            print("No decisions file provided. Use --decisions to specify approved cuts.")
            sys.exit(1)

        with open(args.decisions) as f:
            decisions = json.load(f)

        # Load edit plan
        plan_path = work_dir / "edit_plan.json"
        if not plan_path.exists():
            print("No edit plan found. Run --stage rough first.")
            sys.exit(1)

        with open(plan_path) as f:
            plan_data = json.load(f)

        # Apply decisions to cuts
        for cut_data in plan_data["cuts"]:
            cut_id = cut_data["id"]
            if cut_id in decisions:
                cut_data["status"] = decisions[cut_id]

        # Recalculate durations
        approved_cuts = [c for c in plan_data["cuts"] if c["status"] == "approved"]
        cut_duration = sum(c["duration"] for c in approved_cuts)
        plan_data["edited_duration"] = plan_data["total_duration"] - cut_duration
        plan_data["status"] = "approved"

        # Save final plan
        final_plan_path = work_dir / "edit_plan_final.json"
        with open(final_plan_path, "w") as f:
            json.dump(plan_data, f, indent=2)

        print(f"Final edit plan saved to: {final_plan_path}")
        print(f"Final duration: {plan_data['edited_duration']:.1f}s")

    elif args.stage == "preview":
        # Render preview
        plan_path = work_dir / "edit_plan_final.json"
        if not plan_path.exists():
            plan_path = work_dir / "edit_plan.json"

        if not plan_path.exists():
            print("No edit plan found.")
            sys.exit(1)

        with open(plan_path) as f:
            plan_data = json.load(f)

        # Convert to EditPlan object (simplified)
        plan = EditPlan(
            episode_id=plan_data["episode_id"],
            source_files=plan_data["source_files"],
            cuts=[],  # Would need full deserialization
            compositions=[],
            total_duration=plan_data["total_duration"],
            edited_duration=plan_data["edited_duration"]
        )

        preview_dir = project_path / "10_reviews" / "previews"
        render_preview(plan, project_path, preview_dir)

    elif args.stage == "export":
        # Export FCP7 XML
        plan_path = work_dir / "edit_plan_final.json"
        if not plan_path.exists():
            print("No final edit plan found. Run --stage build first.")
            sys.exit(1)

        with open(plan_path) as f:
            plan_data = json.load(f)

        plan = EditPlan(
            episode_id=plan_data["episode_id"],
            source_files=plan_data["source_files"],
            cuts=[],
            compositions=[],
            total_duration=plan_data["total_duration"],
            edited_duration=plan_data["edited_duration"]
        )

        export_dir = project_path / "11_project_files"
        export_dir.mkdir(parents=True, exist_ok=True)

        export_fcp_xml(plan, project_path, export_dir / f"{args.project}.xml")

    return 0


if __name__ == "__main__":
    sys.exit(main())