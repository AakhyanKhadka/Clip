# Skills Compatibility Report

## Overview

This report documents the compatibility of Dan Vega's skills with the podcast-studio environment and the adaptations required.

## Video Production Skills

### 1. video-transcribe

**Compatibility**: HIGH - Requires minor adaptation

**What Works**:
- Core transcription methodology
- Word-level timestamp extraction
- Coverage checking approach
- Glossary correction system

**Required Changes**:
- Replace `parakeet-mlx` with `whisper` (openai-whisper)
- Replace `/Users/vega/dev/projects/video-editor/tools/vedit/bin/vedit` with local paths
- Adapt chunk duration settings for Whisper
- Remove Apple Silicon-specific optimizations

**Adaptation Code**:
```python
# Original: parakeet-mlx
# cmd = ["vedit", "transcribe", ...]

# Adapted: Whisper
cmd = [
    "whisper", audio_path,
    "--model", "large-v3",
    "--output_dir", str(output_dir),
    "--output_format", "json"
]
```

**Effort**: LOW (2-3 hours)

---

### 2. video-rough-cut

**Compatibility**: HIGH - Core logic reusable

**What Works**:
- Silence detection algorithm
- Filler word detection
- Candidate generation logic
- Review/approval workflow
- Cut decision format

**Required Changes**:
- Replace `vedit candidates` with custom implementation
- Replace `vedit plan` with custom review generation
- Replace `vedit preview` with FFmpeg direct
- Adapt source file handling for local files

**Adaptation Code**:
```python
# Original: vedit candidates
# subprocess.run(["vedit", "candidates", ...])

# Adapted: Custom detection
cuts = detect_silences(words, min_silence=2.0) + detect_fillers(words)
```

**Effort**: MEDIUM (4-6 hours)

---

### 3. video-zoom

**Compatibility**: MEDIUM - Requires significant adaptation

**What Works**:
- Zoom effect parameters (punch-in scale, push scale)
- Face-centered zoom approach
- Timing constraints (min gap, max per minute)
- Keyframe generation concept

**Required Changes**:
- Replace Apple Vision face detection with OpenCV
- Implement face detection from scratch
- Adapt FFmpeg zoompan filter usage
- Handle different video formats

**Adaptation Code**:
```python
# Original: Apple Vision
# face = detect_face_apple_vision(frame)

# Adapted: OpenCV
import cv2
face_cascade = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')
faces = face_cascade.detectMultiScale(frame)
```

**Effort**: HIGH (8-12 hours)

---

### 4. video-motion-graphics

**Compatibility**: MEDIUM - Template-based approach reusable

**What Works**:
- HTML template structure
- Timing/synchronization logic
- Brand theming approach
- Animation principles

**Required Changes**:
- Replace Playwright/Chrome with available renderer
- Simplify template dependencies
- Adapt to local font availability
- Remove complex animation dependencies

**Alternative Approach**:
Use FFmpeg drawtext filter for simple graphics, or generate PNG overlays with Python PIL.

**Effort**: HIGH (10-15 hours)

---

### 5. video-sfx

**Compatibility**: LOW - External dependency

**What Works**:
- Sound effect timing logic
- Mixing levels approach
- Kit structure concept

**Required Changes**:
- Remove Epidemic Sound dependency
- Use local sound library (or none)
- Implement simple mixing with FFmpeg

**Recommendation**: DEFER - Not essential for core workflow

**Effort**: MEDIUM (4-6 hours) if local library available

---

### 6. video-music

**Compatibility**: LOW - External dependency

**What Works**:
- Ducking/mixing approach
- Volume levels
- Fade in/out timing

**Required Changes**:
- Remove Epidemic Sound integration
- Support user-provided tracks
- Implement ducking with FFmpeg sidechaincompress

**Recommendation**: DEFER - Optional feature

**Effort**: MEDIUM (4-6 hours)

---

### 7. video-broll-research

**Compatibility**: LOW - Complex dependencies

**What Works**:
- Source detection logic
- Review/approval workflow

**Required Changes**:
- Remove browser automation dependency
- Simplify to manual B-roll selection
- Remove web research integration

**Recommendation**: SKIP - Too complex for current environment

**Effort**: HIGH (20+ hours)

---

### 8. video-x-clips

**Compatibility**: HIGH - Core logic reusable

**What Works**:
- Clip scoring methodology
- Topic extraction
- Post copy generation
- Duration constraints

**Required Changes**:
- Adapt to vertical format (9:16)
- Replace vedit commands with custom implementation
- Adapt caption generation

**Adaptation Code**:
```python
# Core scoring logic is reusable
scores = score_clip_candidate(candidate, segments, words, weights)
```

**Effort**: MEDIUM (4-6 hours)

---

### 9. video-project

**Compatibility**: HIGH - Project structure reusable

**What Works**:
- Folder structure concept
- Project metadata approach
- Naming conventions

**Required Changes**:
- Remove Premiere template dependency
- Adapt to local project structure
- Remove Ecamm-specific renaming

**Effort**: LOW (1-2 hours)

---

### 10. video-edit

**Compatibility**: MEDIUM - Orchestration approach reusable

**What Works**:
- Stage sequencing
- Gate/approval concept
- Parallel processing approach

**Required Changes**:
- Replace all vedit commands
- Adapt to local skill structure
- Remove Dan-specific preferences

**Effort**: HIGH (15-20 hours for full adaptation)

---

## Podcast Production Skills

### 11. spring-office-hours-edit

**Compatibility**: HIGH - Core audio editing reusable

**What Works**:
- Silence detection methodology
- Loudness normalization
- Transcript remapping
- Boundary verification approach

**Required Changes**:
- Remove Spring-specific content detection
- Adapt to generic podcast format
- Replace vedit transcribe with Whisper

**Effort**: MEDIUM (4-6 hours)

---

### 12. spring-office-hours-prep

**Compatibility**: LOW - Show-specific orchestration

**Recommendation**: SKIP - Use as reference only

---

### 13. spring-office-hours-show-notes

**Compatibility**: MEDIUM - Link extraction logic reusable

**What Works**:
- Link extraction from transcript
- URL verification approach

**Required Changes**:
- Remove Spring-specific footer
- Adapt to generic show notes
- Remove Transistor integration

**Effort**: LOW (2-3 hours)

---

## Development Skills

### 14. shipit-* Series

**Compatibility**: N/A - Development methodology

**Recommendation**: REFERENCE - Use for project management approach, not direct integration

---

## Summary

### Directly Reusable (Low Effort)

1. **video-transcribe** - Core transcription ✓
2. **video-rough-cut** - Cut detection ✓
3. **video-x-clips** - Clip extraction ✓
4. **video-project** - Project structure ✓
5. **spring-office-hours-edit** - Audio editing ✓

### Requires Adaptation (Medium Effort)

1. **video-zoom** - Face tracking (needs OpenCV)
2. **video-motion-graphics** - Graphics (needs simpler renderer)
3. **video-edit** - Orchestration (needs full rewrite)

### Deferred/Optional (Low Priority)

1. **video-sfx** - Sound effects (needs local library)
2. **video-music** - Background music (needs user tracks)
3. **spring-office-hours-show-notes** - Show notes (needs generic adaptation)

### Not Suitable (Skip)

1. **video-broll-research** - Too complex
2. **spring-office-hours-prep** - Show-specific
3. **shipit-* series** - Development methodology

## Implementation Priority

### Phase 1: Core Pipeline (Week 1)

1. video-transcribe adaptation
2. video-rough-cut adaptation
3. video-project structure
4. Basic orchestration

### Phase 2: Visual Enhancement (Week 2)

1. video-zoom with OpenCV
2. Simple motion graphics
3. video-x-clips adaptation

### Phase 3: Audio Polish (Week 3)

1. spring-office-hours-edit adaptation
2. Loudness normalization
3. Audio processing pipeline

### Phase 4: Optional Features (Week 4+)

1. Sound effects (if library available)
2. Background music (user-provided)
3. Advanced graphics

## Conclusion

The Dan Vega skills provide an **excellent foundation** for the podcast-studio system. Approximately **60% of the core logic is directly reusable** with minor path/API changes, and **30% requires moderate adaptation** for the Linux/CPU environment.

The most valuable skills are:
1. **video-transcribe** - Transcription pipeline
2. **video-rough-cut** - Intelligent cut detection
3. **video-x-clips** - Clip scoring and extraction
4. **spring-office-hours-edit** - Audio processing

With these four skills adapted, the system can deliver **professional-quality podcast editing** with full-length videos, short clips, captions, and multi-track exports.