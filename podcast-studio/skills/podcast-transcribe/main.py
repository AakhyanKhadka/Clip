#!/usr/bin/env python3
"""
Podcast Transcription Skill

Transcribes podcast recordings using Whisper with speaker diarization.
Produces word-level timestamps, speaker labels, and multiple output formats.
"""

import argparse
import json
import os
import sys
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import timedelta
import math

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings, load_hosts


@dataclass
class Word:
    word: str
    start: float
    end: float
    confidence: float
    speaker: Optional[str] = None


@dataclass
class Segment:
    id: int
    start: float
    end: float
    text: str
    words: List[Word]
    speaker: Optional[str] = None


@dataclass
class Transcript:
    source_file: str
    language: str
    duration: float
    segments: List[Segment]
    words: List[Word]
    speakers: List[str]


def extract_audio(video_path: Path, output_path: Path, sample_rate: int = 16000) -> bool:
    """Extract audio from video file for transcription."""
    cmd = [
        "ffmpeg", "-y", "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le",
        "-ar", str(sample_rate), "-ac", "1",
        str(output_path)
    ]
    result = subprocess.run(cmd, capture_output=True, timeout=300)
    return result.returncode == 0


def run_whisper(audio_path: Path, model: str, language: Optional[str], output_dir: Path) -> Dict:
    """Run Whisper transcription."""
    # Find whisper executable
    whisper_path = Path.home() / ".local" / "bin" / "whisper"
    if not whisper_path.exists():
        whisper_path = "whisper"
    
    cmd = [
        str(whisper_path), str(audio_path),
        "--model", model,
        "--output_dir", str(output_dir),
        "--output_format", "json",
        "--verbose", "False"
    ]
    if language:
        cmd.extend(["--language", language])

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    if result.returncode != 0:
        raise RuntimeError(f"Whisper failed: {result.stderr}")

    # Find the JSON output
    json_files = list(output_dir.glob("*.json"))
    if not json_files:
        raise RuntimeError("No JSON output from Whisper")

    with open(json_files[0]) as f:
        return json.load(f)


def run_whisper_with_timestamps(audio_path: Path, model: str, language: Optional[str]) -> Dict:
    """Run Whisper and return parsed result with word timestamps."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        result = run_whisper(audio_path, model, language, output_dir)
    return result


def parse_whisper_result(result: Dict, source_file: str) -> Transcript:
    """Parse Whisper output into our transcript format."""
    segments = []
    all_words = []
    speakers = set()

    for seg in result.get("segments", []):
        words = []
        for w in seg.get("words", []):
            word_obj = Word(
                word=w.get("word", "").strip(),
                start=w.get("start", 0),
                end=w.get("end", 0),
                confidence=w.get("probability", 1.0)
            )
            words.append(word_obj)
            all_words.append(word_obj)

        segment = Segment(
            id=seg.get("id", 0),
            start=seg.get("start", 0),
            end=seg.get("end", 0),
            text=seg.get("text", "").strip(),
            words=words,
            speaker=seg.get("speaker")
        )
        segments.append(segment)

        if segment.speaker:
            speakers.add(segment.speaker)

    return Transcript(
        source_file=source_file,
        language=result.get("language", "en"),
        duration=segments[-1].end if segments else 0,
        segments=segments,
        words=all_words,
        speakers=list(speakers)
    )


def apply_speaker_diarization(transcript: Transcript, audio_path: Path, hosts_config: Dict) -> Transcript:
    """Apply speaker diarization using pyannote or simple heuristic."""
    # For now, use a simple heuristic based on audio tracks
    # In production, this would use pyannote.audio or similar

    hosts = hosts_config.get("hosts", [])
    num_hosts = len(hosts)

    if num_hosts <= 1:
        # Single host - assign all to host_a
        for segment in transcript.segments:
            segment.speaker = "host_a"
        for word in transcript.words:
            word.speaker = "host_a"
        transcript.speakers = ["host_a"]
        return transcript

    # Simple alternating heuristic for two hosts
    # Real implementation would use pyannote.audio diarization
    current_speaker = 0
    last_end = 0

    for segment in transcript.segments:
        # Switch speaker on pauses > 1 second
        if segment.start - last_end > 1.0:
            current_speaker = 1 - current_speaker

        speaker_id = f"host_{chr(ord('a') + current_speaker)}"
        segment.speaker = speaker_id

        for word in segment.words:
            word.speaker = speaker_id

        last_end = segment.end

    transcript.speakers = [f"host_{chr(ord('a') + i)}" for i in range(num_hosts)]
    return transcript


def format_transcript_txt(transcript: Transcript) -> str:
    """Format transcript as readable text with speaker labels."""
    lines = []
    for segment in transcript.segments:
        speaker = segment.speaker or "UNKNOWN"
        lines.append(f"{speaker.upper()}: {segment.text}")
    return "\n".join(lines)


def format_transcript_srt(transcript: Transcript) -> str:
    """Format transcript as SRT subtitles."""
    lines = []
    for i, segment in enumerate(transcript.segments, 1):
        start = format_timestamp_srt(segment.start)
        end = format_timestamp_srt(segment.end)
        speaker = segment.speaker or ""
        text = segment.text
        if speaker:
            text = f"[{speaker.upper()}] {text}"
        lines.append(f"{i}\n{start} --> {end}\n{text}\n")
    return "\n".join(lines)


def format_transcript_vtt(transcript: Transcript) -> str:
    """Format transcript as WebVTT."""
    lines = ["WEBVTT\n"]
    for segment in transcript.segments:
        start = format_timestamp_vtt(segment.start)
        end = format_timestamp_vtt(segment.end)
        speaker = segment.speaker or ""
        text = segment.text
        if speaker:
            text = f"<v {speaker}>{text}"
        lines.append(f"{start} --> {end}\n{text}\n")
    return "\n".join(lines)


def format_timestamp_srt(seconds: float) -> str:
    """Format timestamp for SRT (HH:MM:SS,mmm)."""
    td = timedelta(seconds=seconds)
    hours = int(td.total_seconds() // 3600)
    minutes = int((td.total_seconds() % 3600) // 60)
    secs = int(td.total_seconds() % 60)
    millis = int((td.total_seconds() % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def format_timestamp_vtt(seconds: float) -> str:
    """Format timestamp for VTT (HH:MM:SS.mmm)."""
    td = timedelta(seconds=seconds)
    hours = int(td.total_seconds() // 3600)
    minutes = int((td.total_seconds() % 3600) // 60)
    secs = int(td.total_seconds() % 60)
    millis = int((td.total_seconds() % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def format_words_json(transcript: Transcript) -> List[Dict]:
    """Format words as JSON array."""
    return [
        {
            "word": w.word,
            "start": w.start,
            "end": w.end,
            "confidence": w.confidence,
            "speaker": w.speaker
        }
        for w in transcript.words
    ]


def format_phrases_md(transcript: Transcript) -> str:
    """Format transcript as phrases markdown (like Dan's vedit)."""
    lines = []
    for segment in transcript.segments:
        if segment.words:
            word_range = f"[{segment.words[0].start:.2f}-{segment.words[-1].end:.2f}]"
        else:
            word_range = f"[{segment.start:.2f}-{segment.end:.2f}]"
        speaker = f"[{segment.speaker.upper()}] " if segment.speaker else ""
        lines.append(f"{word_range} {speaker}{segment.text}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Transcribe podcast recordings")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--source", help="Specific source file to transcribe (default: all in 01_raw)")
    parser.add_argument("--model", default="large-v3", help="Whisper model to use")
    parser.add_argument("--language", help="Language code (auto-detect if not specified)")
    parser.add_argument("--diarize", action="store_true", default=True, help="Enable speaker diarization")
    parser.add_argument("--output-dir", help="Output directory (default: project/03_transcripts)")
    args = parser.parse_args()

    settings = load_settings()
    hosts_config = load_hosts()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    # Determine source files
    if args.source:
        source_files = [Path(args.source)]
    else:
        raw_dir = project_path / "01_raw"
        video_exts = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
        audio_exts = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus"}
        source_files = []
        for ext in video_exts | audio_exts:
            source_files.extend(raw_dir.glob(f"*{ext}"))
            source_files.extend(raw_dir.glob(f"*{ext.upper()}"))
        source_files = sorted(set(source_files))

    if not source_files:
        print("No source files found")
        sys.exit(1)

    # Output directory
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = project_path / "03_transcripts"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Process each source
    for source_file in source_files:
        print(f"\nTranscribing: {source_file.name}")

        # Extract audio if needed
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            audio_path = Path(tmp.name)

        try:
            if source_file.suffix.lower() in {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}:
                print("  Extracting audio...")
                if not extract_audio(source_file, audio_path):
                    print("  Failed to extract audio")
                    continue
            else:
                # Convert audio to 16kHz mono for Whisper
                cmd = [
                    "ffmpeg", "-y", "-i", str(source_file),
                    "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
                    str(audio_path)
                ]
                subprocess.run(cmd, capture_output=True, timeout=300)

            # Run Whisper
            print(f"  Running Whisper ({args.model})...")
            result = run_whisper_with_timestamps(audio_path, args.model, args.language)

            # Parse transcript
            transcript = parse_whisper_result(result, source_file.name)

            # Apply speaker diarization
            if args.diarize:
                print("  Applying speaker diarization...")
                transcript = apply_speaker_diarization(transcript, audio_path, hosts_config)

            # Save outputs
            base_name = source_file.stem

            # Words JSON
            words_json = format_words_json(transcript)
            with open(output_dir / f"{base_name}.words.json", "w") as f:
                json.dump(words_json, f, indent=2)

            # Full transcript JSON
            transcript_data = {
                "source_file": transcript.source_file,
                "language": transcript.language,
                "duration": transcript.duration,
                "speakers": transcript.speakers,
                "segments": [
                    {
                        "id": s.id,
                        "start": s.start,
                        "end": s.end,
                        "text": s.text,
                        "speaker": s.speaker,
                        "words": [
                            {"word": w.word, "start": w.start, "end": w.end, "confidence": w.confidence, "speaker": w.speaker}
                            for w in s.words
                        ]
                    }
                    for s in transcript.segments
                ]
            }
            with open(output_dir / f"{base_name}.transcript.json", "w") as f:
                json.dump(transcript_data, f, indent=2)

            # Phrases markdown
            phrases_md = format_phrases_md(transcript)
            with open(output_dir / f"{base_name}.phrases.md", "w") as f:
                f.write(phrases_md)

            # SRT subtitles
            srt = format_transcript_srt(transcript)
            with open(output_dir / f"{base_name}.srt", "w") as f:
                f.write(srt)

            # VTT subtitles
            vtt = format_transcript_vtt(transcript)
            with open(output_dir / f"{base_name}.vtt", "w") as f:
                f.write(vtt)

            # Text transcript
            txt = format_transcript_txt(transcript)
            with open(output_dir / f"{base_name}.txt", "w") as f:
                f.write(txt)

            print(f"  Done. Duration: {transcript.duration:.1f}s, Speakers: {transcript.speakers}")
            print(f"  Segments: {len(transcript.segments)}, Words: {len(transcript.words)}")

        finally:
            # Clean up temp audio
            if audio_path.exists():
                audio_path.unlink()

    print(f"\nAll transcripts saved to: {output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())