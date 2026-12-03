# PRODUCT.md - Podcast Studio

## Purpose

Transform long-form podcast recordings into polished full-length videos and engaging short-form clips with minimal repetitive manual work. The system serves podcasters, content creators, and production teams who need professional-quality video editing without extensive manual effort.

## First Useful Result

A complete podcast episode processed through the pipeline produces:
1. A full-length edited video (YouTube-optimized)
2. Multiple short-form vertical clips (Shorts/Reels/TikTok)
3. Accurate subtitles (SRT/VTT)
4. A speaker timeline and camera mapping
5. An edit decision list
6. A quality assurance report

Acceptance criteria: The system can take a 1-hour podcast recording and produce all deliverables in under 4 hours on CPU-only hardware, with human approval at 2 critical gates.

## Non-Goals

### Not Now
- Real-time editing or live streaming
- Cloud rendering infrastructure
- Advanced motion graphics (complex animations)
- B-roll research and sourcing
- Multi-language support (beyond English)
- Social media publishing integration
- Advanced color grading
- Frame-accurate manual timeline editing

### Outside This Project's Purpose
- Audio restoration (beyond basic noise reduction)
- Music composition or licensing
- Thumbnail generation
- Podcast RSS feed management
- Analytics and performance tracking
- Team collaboration features

## Decisions

### Technology Stack
- **Language**: Python 3.10+ for all processing
- **Transcription**: OpenAI Whisper (large-v3 model)
- **Video**: FFmpeg with libx264
- **Audio**: FFmpeg filters (loudnorm, etc.)
- **Configuration**: JSON files
- **Review**: Static HTML interface

**Reason**: CPU-optimized, no GPU required, proven tools, easy deployment.

### Architecture
- **Modular skills**: Each stage independent and composable
- **Pipeline orchestration**: Sequential with caching
- **Human-in-the-loop**: Approval gates at critical points
- **Non-destructive**: Originals never modified

**Reason**: Flexibility, resumability, quality control.

### Processing Model
- **CPU-only**: Designed for environments without GPU
- **Sequential**: Avoid memory exhaustion on limited RAM
- **Cache-friendly**: Expensive operations cached

**Reason**: Works on standard hardware, predictable resource usage.

### Quality Approach
- **Automated checks**: FFprobe, loudness, black frames, etc.
- **Human review**: Clip selection, cut approval
- **Confidence scores**: AI suggestions ranked by confidence

**Reason**: Balance automation with editorial judgment.

## Current State

### Completed
- ✓ Full project structure and configuration
- ✓ 9 functional skills (analyze, transcribe, speaker-detection, edit, visual-edit, clipping, captions, export, quality-check)
- ✓ Project management scripts
- ✓ Review interface template
- ✓ Test fixtures and validation
- ✓ Documentation (environment audit, skills compatibility, architecture)

### In Progress
- Real-world testing with actual podcast episode
- Performance optimization
- Face detection integration

### Next Steps
1. Test with real 1-hour podcast episode
2. Add OpenCV face detection for better zooms
3. Create motion graphics templates
4. Optimize FFmpeg settings for speed
5. Add batch processing support

## Technical Constraints

### Hardware
- 2 CPU cores, 8GB RAM, 15GB disk
- No GPU
- Linux (Debian 13)

### Software
- FFmpeg 7.1.5 with libass, libfreetype, libx264
- Python 3.13
- Node.js 24
- Whisper (via pipx)

### Performance Targets
- Transcription: 1-2x real-time (CPU)
- Rendering: 0.5-1x real-time (720p), 0.3-0.5x (1080p)
- Total pipeline: 3-4 hours for 1-hour source

## Success Metrics

1. **Quality**: Professional broadcast-standard output
2. **Speed**: Full pipeline in <4 hours for 1-hour source
3. **Reliability**: <5% failure rate, resumable
4. **Usability**: Single command to process episode
5. **Flexibility**: Configurable for different shows/formats

## Open Questions

1. **Face detection**: OpenCV vs. MediaPipe vs. cloud API?
2. **Graphics**: HTML templates vs. FFmpeg drawtext vs. external tool?
3. **Diarization**: Heuristic vs. pyannote.audio vs. cloud service?
4. **Storage**: Local vs. cloud for large projects?
5. **Distribution**: How to package for end users?

## Assumptions

1. Users have basic technical knowledge (command line)
2. Source recordings are in common formats (MP4, MOV, WAV, MP3)
3. Podcasts are primarily English (for now)
4. Users can provide approval at gates
5. Hardware is similar to test environment (2 cores, 8GB RAM)

## Risks

1. **Performance**: May be too slow for some users (mitigation: smaller models, cloud option)
2. **Quality**: CPU-only may limit quality (mitigation: clear documentation, cloud option)
3. **Complexity**: Many skills to maintain (mitigation: modular design, good docs)
4. **Dependencies**: FFmpeg, Whisper versions (mitigation: pinned versions, containers)

## Timeline

- **Week 1**: Core pipeline (transcribe, edit, export) ✓
- **Week 2**: Visual enhancements (zoom, graphics) - In progress
- **Week 3**: Audio polish (loudness, EQ) - Pending
- **Week 4**: Testing and optimization - Pending
- **Week 5**: Documentation and packaging - Pending