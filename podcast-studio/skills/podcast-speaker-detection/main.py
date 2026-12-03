#!/usr/bin/env python3
"""
Podcast Speaker Detection & Camera Mapping Skill

Identifies speakers from transcripts and audio, maps them to cameras,
and creates speaker timeline for multicamera editing.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from collections import Counter

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings
from PROJECT_CONFIG import load_hosts


@dataclass
class SpeakerSegment:
    speaker_id: str
    start: float
    end: float
    duration: float
    text: str
    confidence: float
    source_file: str


@dataclass
class SpeakerTimeline:
    episode_id: str
    speakers: Dict[str, Dict]
    segments: List[SpeakerSegment]
    camera_mapping: Dict[str, str]
    audio_track_mapping: Dict[str, int]
    total_speech_time: Dict[str, float]
    overlap_regions: List[Dict]


def load_transcript(transcript_path: Path) -> Dict:
    """Load transcript JSON."""
    with open(transcript_path) as f:
        return json.load(f)


def analyze_speaker_distribution(transcript: Dict) -> Dict[str, float]:
    """Calculate total speech time per speaker."""
    speaker_time = Counter()

    for segment in transcript.get("segments", []):
        speaker = segment.get("speaker", "unknown")
        duration = segment.get("end", 0) - segment.get("start", 0)
        speaker_time[speaker] += duration

    return dict(speaker_time)


def identify_main_speakers(speaker_time: Dict[str, float], min_percentage: float = 5.0) -> List[str]:
    """Identify main speakers vs noise/interjections."""
    total = sum(speaker_time.values())
    if total == 0:
        return []

    main_speakers = []
    for speaker, time in speaker_time.items():
        percentage = (time / total) * 100
        if percentage >= min_percentage:
            main_speakers.append(speaker)

    return sorted(main_speakers, key=lambda s: speaker_time[s], reverse=True)


def map_speakers_to_hosts(speakers: List[str], hosts_config: Dict, inventory: Dict) -> Dict[str, str]:
    """Map detected speakers to configured hosts."""
    hosts = hosts_config.get("hosts", [])
    camera_assignments = inventory.get("camera_assignments", {})

    mapping = {}
    host_idx = 0

    for speaker in speakers:
        if host_idx < len(hosts):
            host = hosts[host_idx]
            mapping[speaker] = host["id"]
            host_idx += 1
        else:
            mapping[speaker] = f"guest_{host_idx - len(hosts) + 1}"
            host_idx += 1

    return mapping


def detect_overlaps(transcript: Dict, min_overlap: float = 0.5) -> List[Dict]:
    """Detect overlapping speech regions."""
    overlaps = []
    segments = transcript.get("segments", [])

    for i in range(len(segments) - 1):
        curr = segments[i]
        next_seg = segments[i + 1]

        if curr.get("speaker") != next_seg.get("speaker"):
            overlap = curr.get("end", 0) - next_seg.get("start", 0)
            if overlap > min_overlap:
                overlaps.append({
                    "start": next_seg.get("start", 0),
                    "end": curr.get("end", 0),
                    "duration": overlap,
                    "speaker_a": curr.get("speaker"),
                    "speaker_b": next_seg.get("speaker"),
                    "text_a": curr.get("text", "")[-50:],
                    "text_b": next_seg.get("text", "")[:50]
                })

    return overlaps


def create_speaker_segments(transcript: Dict, speaker_mapping: Dict[str, str]) -> List[SpeakerSegment]:
    """Create unified speaker segments with mapped host IDs."""
    segments = []

    for seg in transcript.get("segments", []):
        original_speaker = seg.get("speaker", "unknown")
        mapped_speaker = speaker_mapping.get(original_speaker, original_speaker)

        segments.append(SpeakerSegment(
            speaker_id=mapped_speaker,
            start=seg.get("start", 0),
            end=seg.get("end", 0),
            duration=seg.get("end", 0) - seg.get("start", 0),
            text=seg.get("text", ""),
            confidence=1.0,  # Would come from diarization confidence
            source_file=transcript.get("source_file", "")
        ))

    return segments


def build_camera_mapping(speaker_mapping: Dict[str, str], inventory: Dict, hosts_config: Dict) -> Dict[str, str]:
    """Build final camera-to-host mapping."""
    camera_mapping = {}
    hosts = hosts_config.get("hosts", [])

    # Use inventory camera assignments as base
    for camera_file, assigned_host in inventory.get("camera_assignments", {}).items():
        camera_mapping[camera_file] = assigned_host

    return camera_mapping


def build_audio_track_mapping(speaker_mapping: Dict[str, str], hosts_config: Dict) -> Dict[str, int]:
    """Build speaker-to-audio-track mapping."""
    audio_mapping = {}
    hosts = hosts_config.get("hosts", [])

    for host in hosts:
        host_id = host["id"]
        audio_mapping[host_id] = host.get("audio_track", 0)

    return audio_mapping


def main():
    parser = argparse.ArgumentParser(description="Speaker detection and camera mapping")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--transcript-dir", help="Transcript directory (default: project/03_transcripts)")
    parser.add_argument("--inventory", help="Recording inventory JSON (default: project/04_analysis/recording_inventory.json)")
    parser.add_argument("--output", help="Output speaker timeline JSON")
    args = parser.parse_args()

    settings = load_settings()
    hosts_config = load_hosts()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    # Load inventory
    if args.inventory:
        inventory_path = Path(args.inventory)
    else:
        inventory_path = project_path / "04_analysis" / "recording_inventory.json"

    if not inventory_path.exists():
        print(f"Inventory not found: {inventory_path}")
        print("Run podcast-analyze first")
        sys.exit(1)

    with open(inventory_path) as f:
        inventory = json.load(f)

    # Load transcripts
    if args.transcript_dir:
        transcript_dir = Path(args.transcript_dir)
    else:
        transcript_dir = project_path / "03_transcripts"

    transcript_files = list(transcript_dir.glob("*.transcript.json"))
    if not transcript_files:
        print(f"No transcript files found in {transcript_dir}")
        print("Run podcast-transcribe first")
        sys.exit(1)

    # Combine all transcripts
    all_segments = []
    source_file = ""
    for tf in transcript_files:
        transcript = load_transcript(tf)
        source_file = transcript.get("source_file", tf.name)
        all_segments.extend(transcript.get("segments", []))

    # Sort by start time
    all_segments.sort(key=lambda s: s.get("start", 0))

    combined_transcript = {
        "source_file": source_file,
        "segments": all_segments
    }

    # Analyze speaker distribution
    speaker_time = analyze_speaker_distribution(combined_transcript)
    print(f"Speaker time distribution: {speaker_time}")

    # Identify main speakers
    main_speakers = identify_main_speakers(speaker_time)
    print(f"Main speakers: {main_speakers}")

    # Map to hosts
    speaker_mapping = map_speakers_to_hosts(main_speakers, hosts_config, inventory)
    print(f"Speaker mapping: {speaker_mapping}")

    # Detect overlaps
    overlaps = detect_overlaps(combined_transcript)
    print(f"Overlap regions: {len(overlaps)}")

    # Create speaker segments
    segments = create_speaker_segments(combined_transcript, speaker_mapping)

    # Build mappings
    camera_mapping = build_camera_mapping(speaker_mapping, inventory, hosts_config)
    audio_mapping = build_audio_track_mapping(speaker_mapping, hosts_config)

    # Speaker info
    speakers_info = {}
    for host in hosts_config.get("hosts", []):
        host_id = host["id"]
        speakers_info[host_id] = {
            "name": host.get("display_name", host_id),
            "color": host.get("visual", {}).get("accent_color", "#FFFFFF"),
            "camera": camera_mapping.get(f"{host_id}.mp4", "unknown"),
            "audio_track": audio_mapping.get(host_id, 0)
        }

    # Create timeline
    timeline = SpeakerTimeline(
        episode_id=args.project,
        speakers=speakers_info,
        segments=segments,
        camera_mapping=camera_mapping,
        audio_track_mapping=audio_mapping,
        total_speech_time=speaker_time,
        overlap_regions=overlaps
    )

    # Save output
    output_dir = project_path / "04_analysis"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = Path(args.output) if args.output else output_dir / "speaker_timeline.json"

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
        json.dump(serialize(timeline), f, indent=2)

    print(f"\nSpeaker timeline saved to: {output_path}")

    # Print summary
    print("\n=== SPEAKER TIMELINE SUMMARY ===")
    for speaker_id, info in timeline.speakers.items():
        time = timeline.total_speech_time.get(speaker_id, 0)
        print(f"  {speaker_id} ({info['name']}): {time:.1f}s speech, camera: {info['camera']}, audio: {info['audio_track']}")

    print(f"\nTotal segments: {len(timeline.segments)}")
    print(f"Overlap regions: {len(timeline.overlap_regions)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())