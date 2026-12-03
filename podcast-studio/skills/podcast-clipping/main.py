#!/usr/bin/env python3
"""
Podcast Clipping Skill - Short-form Clip Extraction

Identifies engaging moments from podcast conversations and extracts them
as vertical short-form clips with appropriate visual compositions.
"""

import argparse
import json
import sys
import re
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import timedelta

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from PROJECT_CONFIG import load_settings
from PROJECT_CONFIG import load_hosts
from PROJECT_CONFIG import load_editing_preferences


@dataclass
class ClipCandidate:
    id: str
    start: float
    end: float
    duration: float
    topic: str
    speakers: List[str]
    opening_words: str
    closing_words: str
    hook_strength: float
    interesting_content: float
    standalone_context: float
    engagement: float
    clarity: float
    shareability: float
    visual_potential: float
    score: float
    confidence: float
    context_requirements: List[str]
    visual_opportunities: List[str]
    suggested_title: str
    suggested_caption: str
    editorial_risks: List[str]
    style_recommendation: str


@dataclass
class ClipSelection:
    episode_id: str
    candidates: List[ClipCandidate]
    selected: List[str]
    rejected: List[str]


def load_transcript_segments(transcript_dir: Path) -> List[Dict]:
    """Load all transcript segments from all sources."""
    all_segments = []

    for transcript_file in transcript_dir.glob("*.transcript.json"):
        with open(transcript_file) as f:
            transcript = json.load(f)

        for segment in transcript.get("segments", []):
            segment["source_file"] = transcript.get("source_file", "")
            all_segments.append(segment)

    all_segments.sort(key=lambda s: s.get("start", 0))
    return all_segments


def load_words(transcript_dir: Path) -> List[Dict]:
    """Load all words from all sources."""
    all_words = []

    for words_file in transcript_dir.glob("*.words.json"):
        with open(words_file) as f:
            words = json.load(f)
            all_words.extend(words)

    all_words.sort(key=lambda w: w.get("start", 0))
    return all_words


def extract_topics(segments: List[Dict]) -> List[Dict]:
    """Extract topic segments from conversation."""
    # Simple topic detection based on keywords and speaker changes
    topics = []
    current_topic = None
    topic_keywords = []

    for i, segment in enumerate(segments):
        text = segment.get("text", "").lower()
        speaker = segment.get("speaker", "")

        # Detect topic shifts (simplified)
        topic_indicators = [
            "let's talk about", "moving on", "next up", "now let's discuss",
            "speaking of", "by the way", "before we go", "one more thing",
            "what about", "how about", "turning to", "switching gears"
        ]

        is_topic_shift = any(indicator in text for indicator in topic_indicators)

        if is_topic_shift or current_topic is None:
            if current_topic is not None:
                topics.append(current_topic)

            current_topic = {
                "start": segment["start"],
                "end": segment["end"],
                "speakers": [speaker],
                "segments": [segment],
                "keywords": extract_keywords(text)
            }
        else:
            current_topic["end"] = segment["end"]
            current_topic["segments"].append(segment)
            if speaker not in current_topic["speakers"]:
                current_topic["speakers"].append(speaker)
            current_topic["keywords"].extend(extract_keywords(text))

    if current_topic is not None:
        topics.append(current_topic)

    return topics


def extract_keywords(text: str) -> List[str]:
    """Extract meaningful keywords from text."""
    # Simple keyword extraction - remove stop words, keep nouns/verbs
    stop_words = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
                  "of", "with", "by", "from", "as", "is", "was", "are", "were", "been",
                  "be", "have", "has", "had", "do", "does", "did", "will", "would",
                  "could", "should", "may", "might", "can", "must", "shall", "i", "you",
                  "he", "she", "it", "we", "they", "this", "that", "these", "those"}

    words = re.findall(r'\b[a-z]{3,}\b', text.lower())
    keywords = [w for w in words if w not in stop_words]
    return list(set(keywords))[:10]


def score_clip_candidate(
    candidate: Dict,
    segments: List[Dict],
    words: List[Dict],
    weights: Dict
) -> Dict:
    """Score a clip candidate across multiple dimensions."""

    # Hook strength - first 3 seconds
    hook_text = " ".join([w["word"] for w in words if candidate["start"] <= w["start"] < candidate["start"] + 3])
    hook_score = min(len(hook_text.split()) * 2, 20)  # Simple proxy

    # Interesting content - keyword diversity, sentiment, uniqueness
    clip_words = [w["word"] for w in words if candidate["start"] <= w["start"] < candidate["end"]]
    unique_words = set(clip_words)
    content_score = min(len(unique_words) / 2, 20)

    # Standalone context - does it have setup?
    has_question = any("?" in s["text"] for s in segments if candidate["start"] <= s["start"] < candidate["end"])
    has_answer = any(len(s["text"]) > 20 for s in segments if candidate["start"] <= s["start"] < candidate["end"])
    context_score = 20 if (has_question and has_answer) else 10

    # Engagement - speaker switches, emotional language
    speaker_changes = sum(1 for i in range(1, len(segments)) if segments[i]["speaker"] != segments[i-1]["speaker"])
    engagement_score = min(speaker_changes * 3 + 5, 15)

    # Clarity - complete sentences, low filler
    completeness = sum(1 for s in segments if candidate["start"] <= s["start"] < candidate["end"] and s["text"].strip().endswith((".", "!", "?")))
    clarity_score = min(completeness * 3, 10)

    # Shareability - quotable moments, strong opinions
    quotable_indicators = ["never", "always", "best", "worst", "amazing", "terrible", "incredible", "unbelievable"]
    quotable = sum(1 for w in clip_words if w.lower() in quotable_indicators)
    share_score = min(quotable * 3 + 5, 10)

    # Visual potential - multiple speakers, reactions, gestures
    num_speakers = len(set(s["speaker"] for s in segments if candidate["start"] <= s["start"] < candidate["end"]))
    visual_score = min(num_speakers * 2, 5)

    total = (
        hook_score * weights.get("hook_strength", 20) / 20 +
        content_score * weights.get("interesting_content", 20) / 20 +
        context_score * weights.get("standalone_context", 20) / 20 +
        engagement_score * weights.get("engagement", 15) / 15 +
        clarity_score * weights.get("clarity", 10) / 10 +
        share_score * weights.get("shareability", 10) / 10 +
        visual_score * weights.get("visual_potential", 5) / 5
    )

    return {
        "hook_strength": hook_score,
        "interesting_content": content_score,
        "standalone_context": context_score,
        "engagement": engagement_score,
        "clarity": clarity_score,
        "shareability": share_score,
        "visual_potential": visual_score,
        "total": total
    }


def generate_candidates(
    segments: List[Dict],
    words: List[Dict],
    topics: List[Dict],
    target_durations: List[int],
    min_score: float
) -> List[ClipCandidate]:
    """Generate clip candidates from topics and segments."""
    candidates = []

    for topic in topics:
        topic_start = topic["start"]
        topic_end = topic["end"]
        topic_duration = topic_end - topic_start

        # Generate candidates at different durations
        for target_dur in target_durations:
            if topic_duration < target_dur * 0.5:
                continue

            # Slide window across topic
            step = max(target_dur / 4, 10)
            window_start = topic_start

            while window_start + target_dur <= topic_end + 5:
                window_end = min(window_start + target_dur, topic_end)

                # Get segments in window
                window_segments = [s for s in segments if window_start <= s["start"] < window_end]
                if not window_segments:
                    window_start += step
                    continue

                # Ensure natural boundaries (start/end at segment boundaries)
                actual_start = window_segments[0]["start"]
                actual_end = window_segments[-1]["end"]
                actual_duration = actual_end - actual_start

                if actual_duration < 10:  # Too short
                    window_start += step
                    continue

                # Score candidate
                candidate_data = {
                    "start": actual_start,
                    "end": actual_end,
                    "duration": actual_duration
                }

                scores = score_clip_candidate(candidate_data, window_segments, words, {})

                if scores["total"] >= min_score:
                    # Build candidate
                    speakers = list(set(s["speaker"] for s in window_segments))
                    opening = window_segments[0]["text"][:100]
                    closing = window_segments[-1]["text"][-100:]

                    # Determine style recommendation
                    style = recommend_style(window_segments, speakers, scores)

                    candidate = ClipCandidate(
                        id=f"clip_{len(candidates)+1:03d}",
                        start=actual_start,
                        end=actual_end,
                        duration=actual_duration,
                        topic=topic["keywords"][0] if topic["keywords"] else "general",
                        speakers=speakers,
                        opening_words=opening,
                        closing_words=closing,
                        hook_strength=scores["hook_strength"],
                        interesting_content=scores["interesting_content"],
                        standalone_context=scores["standalone_context"],
                        engagement=scores["engagement"],
                        clarity=scores["clarity"],
                        shareability=scores["shareability"],
                        visual_potential=scores["visual_potential"],
                        score=scores["total"],
                        confidence=min(scores["total"] / 100, 1.0),
                        context_requirements=identify_context_needs(window_segments, segments),
                        visual_opportunities=identify_visual_opportunities(window_segments, speakers),
                        suggested_title=generate_title(window_segments, topic),
                        suggested_caption=generate_caption(window_segments, topic),
                        editorial_risks=identify_risks(window_segments, actual_start, actual_end, segments),
                        style_recommendation=style
                    )
                    candidates.append(candidate)

                window_start += step

    # Deduplicate similar candidates
    candidates = deduplicate_candidates(candidates)

    # Sort by score
    candidates.sort(key=lambda c: c.score, reverse=True)

    return candidates


def recommend_style(segments: List[Dict], speakers: List[str], scores: Dict) -> str:
    """Recommend visual style for clip."""
    num_speakers = len(speakers)
    engagement = scores.get("engagement", 0)
    visual = scores.get("visual_potential", 0)

    if num_speakers >= 2 and engagement > 10:
        return "two_host_debate"
    elif num_speakers >= 2:
        return "clean_professional"
    elif scores.get("interesting_content", 0) > 15:
        return "educational"
    elif engagement > 12:
        return "high_energy"
    else:
        return "minimalist"


def identify_context_needs(window_segments: List[Dict], all_segments: List[Dict]) -> List[str]:
    """Identify what context is needed for clip to stand alone."""
    needs = []

    # Check if starts mid-sentence
    first = window_segments[0]
    if not first["text"].strip()[0].isupper():
        needs.append("Missing sentence start")

    # Check if references previous topic
    ref_words = ["that", "this", "it", "he", "she", "they", "we", "as i said", "like i mentioned"]
    first_text = first["text"].lower()
    if any(ref in first_text for ref in ref_words):
        needs.append("References previous context")

    # Check if question without setup
    if "?" in first["text"] and len(window_segments) == 1:
        needs.append("Question without setup")

    return needs


def identify_visual_opportunities(window_segments: List[Dict], speakers: List[str]) -> List[str]:
    """Identify visual opportunities in clip."""
    opportunities = []

    if len(speakers) >= 2:
        opportunities.append("Split-screen conversation")
        opportunities.append("Reaction shots")

    # Check for laughter
    for s in window_segments:
        if "haha" in s["text"].lower() or "lol" in s["text"].lower() or "😂" in s["text"]:
            opportunities.append("Genuine laughter moment")
            break

    # Check for emphasis
    for s in window_segments:
        if any(word in s["text"].lower() for word in ["never", "always", "absolutely", "definitely", "incredible"]):
            opportunities.append("Strong emphasis moment")
            break

    return opportunities


def generate_title(segments: List[Dict], topic: Dict) -> str:
    """Generate suggested clip title."""
    # Use first impactful statement
    for s in segments:
        text = s["text"].strip()
        if len(text) > 20 and len(text) < 80:
            # Clean up
            text = text.rstrip(".!?")
            return text[:70]

    # Fallback to topic
    keywords = topic.get("keywords", [])
    if keywords:
        return f"{keywords[0].title()} Discussion"

    return "Podcast Clip"


def generate_caption(segments: List[Dict], topic: Dict) -> str:
    """Generate suggested social media caption."""
    title = generate_title(segments, topic)
    speakers = list(set(s["speaker"] for s in segments))
    speaker_names = ", ".join([s.replace("host_", "Host ").title() for s in speakers])

    return f"{speaker_names} discuss {topic.get('keywords', ['this topic'])[0]}. {title[:50]}..."


def identify_risks(window_segments: List[Dict], start: float, end: float, all_segments: List[Dict]) -> List[str]:
    """Identify editorial risks."""
    risks = []

    # Check if truncated
    if window_segments[0]["start"] > start + 1:
        risks.append("May cut into previous speaker's thought")

    if window_segments[-1]["end"] < end - 1:
        risks.append("May cut off speaker's conclusion")

    # Check for controversial content taken out of context
    text = " ".join(s["text"] for s in window_segments).lower()
    controversial = ["hate", "stupid", "idiot", "worst", "terrible", "never works"]
    if any(word in text for word in controversial):
        risks.append("Strong language may seem harsh out of context")

    return risks


def deduplicate_candidates(candidates: List[ClipCandidate]) -> List[ClipCandidate]:
    """Remove candidates that overlap significantly with higher-scored ones."""
    if not candidates:
        return []

    unique = [candidates[0]]

    for candidate in candidates[1:]:
        is_duplicate = False
        for existing in unique:
            # Check overlap
            overlap_start = max(candidate.start, existing.start)
            overlap_end = min(candidate.end, existing.end)
            overlap = max(0, overlap_end - overlap_start)

            candidate_dur = candidate.end - candidate.start
            existing_dur = existing.end - existing.start

            if overlap > 0.5 * min(candidate_dur, existing_dur):
                is_duplicate = True
                break

        if not is_duplicate:
            unique.append(candidate)

    return unique


def main():
    parser = argparse.ArgumentParser(description="Extract short-form clips from podcast")
    parser.add_argument("--project", required=True, help="Project/episode ID")
    parser.add_argument("--transcript-dir", help="Transcript directory")
    parser.add_argument("--output", help="Output clip selection JSON")
    parser.add_argument("--min-score", type=float, default=60, help="Minimum score threshold")
    parser.add_argument("--max-candidates", type=int, default=20, help="Maximum candidates to generate")
    parser.add_argument("--target-durations", nargs="+", type=int, default=[15, 30, 45, 60, 90])
    args = parser.parse_args()

    settings = load_settings()
    editing_prefs = load_editing_preferences()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / args.project

    if args.transcript_dir:
        transcript_dir = Path(args.transcript_dir)
    else:
        transcript_dir = project_path / "03_transcripts"

    # Load data
    print("Loading transcripts...")
    segments = load_transcript_segments(transcript_dir)
    words = load_words(transcript_dir)

    print(f"Loaded {len(segments)} segments, {len(words)} words")

    # Extract topics
    print("Extracting topics...")
    topics = extract_topics(segments)
    print(f"Found {len(topics)} topic segments")

    # Generate candidates
    print("Generating clip candidates...")
    candidates = generate_candidates(
        segments, words, topics,
        args.target_durations,
        args.min_score
    )

    print(f"Generated {len(candidates)} candidates above score {args.min_score}")

    # Limit candidates
    candidates = candidates[:args.max_candidates]

    # Create selection
    selection = ClipSelection(
        episode_id=args.project,
        candidates=candidates,
        selected=[],
        rejected=[]
    )

    # Save
    output_dir = project_path / "06_clips"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = Path(args.output) if args.output else output_dir / "clip_candidates.json"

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
        json.dump(serialize(selection), f, indent=2)

    print(f"\nClip candidates saved to: {output_path}")

    # Print summary
    print("\n=== TOP CLIP CANDIDATES ===")
    for i, candidate in enumerate(candidates[:10], 1):
        print(f"\n{i}. {candidate.id} (Score: {candidate.score:.1f})")
        print(f"   Time: {candidate.start:.1f}s - {candidate.end:.1f}s ({candidate.duration:.1f}s)")
        print(f"   Topic: {candidate.topic}")
        print(f"   Speakers: {', '.join(candidate.speakers)}")
        print(f"   Hook: \"{candidate.opening_words[:80]}...\"")
        print(f"   Style: {candidate.style_recommendation}")
        print(f"   Risks: {candidate.editorial_risks}")

    # Also save human-readable report
    report_path = output_dir / "clip_report.md"
    with open(report_path, "w") as f:
        f.write(f"# Clip Candidates Report - {args.project}\n\n")
        f.write(f"Generated: {len(candidates)} candidates\n\n")

        for candidate in candidates:
            f.write(f"## {candidate.id} - Score: {candidate.score:.1f}/100\n\n")
            f.write(f"- **Duration**: {candidate.duration:.1f}s ({candidate.start:.1f}s - {candidate.end:.1f}s)\n")
            f.write(f"- **Topic**: {candidate.topic}\n")
            f.write(f"- **Speakers**: {', '.join(candidate.speakers)}\n")
            f.write(f"- **Opening**: \"{candidate.opening_words}\"\n")
            f.write(f"- **Closing**: \"{candidate.closing_words}\"\n")
            f.write(f"- **Style**: {candidate.style_recommendation}\n")
            f.write(f"- **Visual Opportunities**: {', '.join(candidate.visual_opportunities) or 'None'}\n")
            f.write(f"- **Context Needs**: {', '.join(candidate.context_requirements) or 'None'}\n")
            f.write(f"- **Risks**: {', '.join(candidate.editorial_risks) or 'None'}\n")
            f.write(f"- **Suggested Title**: {candidate.suggested_title}\n")
            f.write(f"- **Suggested Caption**: {candidate.suggested_caption}\n\n")
            f.write("---\n\n")

    print(f"Human-readable report saved to: {report_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())