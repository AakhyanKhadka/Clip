#!/usr/bin/env python3
"""
Podcast Captions Skill - Professional Subtitle Generation

Creates professional, readable subtitles with speaker labels, word highlighting,
and multiple output formats (SRT, VTT, burned-in).
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings
from PROJECT_CONFIG import load_hosts


@dataclass
class Caption:
    id: int
    start: float
    end: float
    text: str
    speaker: Optional[str] = None
    words: List[Dict] = None
    style: str = "normal"


def load_transcript(transcript_path: Path) -> Dict:
    """Load transcript JSON."""
    with open(transcript_path) as f:
        return json.load(f)


def format_srt_time(seconds: float) -> str:
    """Format timestamp for SRT (HH:MM:SS,mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def format_vtt_time(seconds: float) -> str:
    """Format timestamp for VTT (HH:MM:SS.mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def wrap_text(text: str, max_chars: int = 42, max_lines: int = 2) -> str:
    """Wrap text into multiple lines."""
    if len(text) <= max_chars:
        return text

    words = text.split()
    lines = []
    current_line = ""

    for word in words:
        if len(current_line) + len(word) + 1 <= max_chars:
            current_line += (" " if current_line else "") + word
        else:
            if current_line:
                lines.append(current_line)
            current_line = word

    if current_line:
        lines.append(current_line)

    # Limit to max_lines
    if len(lines) > max_lines:
        # Merge last lines
        lines = lines[:max_lines-1] + [" ".join(lines[max_lines-1:])]

    return "\n".join(lines)


def generate_srt(transcript: Dict, style: str = "professional") -> str:
    """Generate SRT subtitle file."""
    srt_lines = []

    for i, segment in enumerate(transcript.get("segments", []), 1):
        start = format_srt_time(segment["start"])
        end = format_srt_time(segment["end"])
        speaker = segment.get("speaker", "")

        text = segment["text"]
        if style == "with_speaker" and speaker:
            text = f"[{speaker.upper()}] {text}"

        # Wrap text
        text = wrap_text(text)

        srt_lines.append(f"{i}\n{start} --> {end}\n{text}\n")

    return "\n".join(srt_lines)


def generate_vtt(transcript: Dict, style: str = "professional") -> str:
    """Generate WebVTT subtitle file."""
    vtt_lines = ["WEBVTT\n"]

    for segment in transcript.get("segments", []):
        start = format_vtt_time(segment["start"])
        end = format_vtt_time(segment["end"])
        speaker = segment.get("speaker", "")

        text = segment["text"]
        if style == "with_speaker" and speaker:
            text = f"<v {speaker}>{text}"

        # Wrap text
        text = wrap_text(text)

        vtt_lines.append(f"{start} --> {end}\n{text}\n")

    return "\n".join(vtt_lines)


def generate_ass(transcript: Dict, config: Dict, style: str = "professional") -> str:
    """Generate ASS subtitle file with advanced styling."""
    # ASS header
    ass = """[Script Info]
Title: Podcast Captions
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Inter,48,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,1,2,80,80,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    for segment in transcript.get("segments", []):
        start = format_ass_time(segment["start"])
        end = format_ass_time(segment["end"])
        speaker = segment.get("speaker", "")
        text = segment["text"]

        # Word-by-word highlighting
        if style == "word_highlight" and segment.get("words"):
            text = ""
            for word in segment["words"]:
                word_start = format_ass_time(word["start"])
                word_end = format_ass_time(word["end"])
                # Simple karaoke effect
                text += f"{{\\k{int((word['end'] - word['start']) * 100)}}}{word['word']} "

        # Speaker label
        if style in ["with_speaker", "professional"] and speaker:
            text = f"{speaker.upper()}: {text}"

        ass += f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}\n"

    return ass


def format_ass_time(seconds: float) -> str:
    """Format timestamp for ASS (H:MM:SS.cc)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    centis = int((seconds % 1) * 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def generate_html_captions(transcript: Dict, config: Dict) -> str:
    """Generate HTML caption overlay for rendering."""
    # This would be used with a headless browser to render captions
    html = """<!DOCTYPE html>
<html>
<head>
<style>
body { margin: 0; background: transparent; }
.caption {
    position: absolute;
    bottom: 150px;
    left: 50%;
    transform: translateX(-50%);
    color: white;
    font-family: Inter, sans-serif;
    font-size: 48px;
    font-weight: 600;
    text-shadow: 2px 2px 4px rgba(0,0,0,0.8);
    text-align: center;
    max-width: 80%;
}
.speaker {
    color: #3B82F6;
    font-weight: 700;
}
</style>
</head>
<body>
"""

    for segment in transcript.get("segments", []):
        start = segment["start"]
        end = segment["end"]
        speaker = segment.get("speaker", "")
        text = segment["text"]

        # Wrap text
        text = wrap_text(text, max_chars=42, max_lines=2)

        # HTML escape
        text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        speaker_html = f'<span class="speaker">[{speaker.upper()}]</span> ' if speaker else ""

        html += f'<div class="caption" data-start="{start}" data-end="{end}">{speaker_html}{text}</div>\n'

    html += "</body>\n</html>"
    return html


def main():
    parser = argparse.ArgumentParser(description="Generate professional captions")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--transcript-dir", help="Transcript directory")
    parser.add_argument("--style", choices=["professional", "minimalist", "word_highlight", "with_speaker"], default="professional")
    parser.add_argument("--format", choices=["srt", "vtt", "ass", "html"], required=True)
    parser.add_argument("--output", help="Output file path")
    parser.add_argument("--config", help="Caption configuration JSON")
    args = parser.parse_args()

    settings = load_settings()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    if args.transcript_dir:
        transcript_dir = Path(args.transcript_dir)
    else:
        transcript_dir = project_path / "03_transcripts"

    # Load config
    if args.config:
        with open(args.config) as f:
            caption_config = json.load(f)
    else:
        caption_config = {}

    # Find transcript files
    transcript_files = list(transcript_dir.glob("*.transcript.json"))
    if not transcript_files:
        print(f"No transcript files found in {transcript_dir}")
        sys.exit(1)

    # Use first transcript (or combine)
    transcript = load_transcript(transcript_files[0])

    # Generate output
    if args.format == "srt":
        output = generate_srt(transcript, args.style)
    elif args.format == "vtt":
        output = generate_vtt(transcript, args.style)
    elif args.format == "ass":
        output = generate_ass(transcript, caption_config, args.style)
    elif args.format == "html":
        output = generate_html_captions(transcript, caption_config)

    # Save output
    output_dir = project_path / "03_transcripts"
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = output_dir / f"{transcript_files[0].stem}.{args.format}"

    with open(output_path, "w") as f:
        f.write(output)

    print(f"Captions saved to: {output_path}")
    print(f"Style: {args.style}")
    print(f"Format: {args.format}")
    print(f"Segments: {len(transcript.get('segments', []))}")

    return 0


if __name__ == "__main__":
    sys.exit(main())