# Podcast Studio - AI-Assisted Podcast Editing & Clipping System

A professional, reusable system for transforming long-form podcast recordings into polished full-length videos and engaging short-form clips with minimal manual work.

## Overview

This system implements a complete podcast production pipeline:

1. **Input Analysis** - Discover and analyze source recordings
2. **Transcription** - Accurate speech-to-text with speaker diarization
3. **Speaker Identification** - Map speakers to cameras and audio tracks
4. **Rough Cut** - Intelligent editing decisions for long-form content
5. **Multicamera Editing** - Speaker-aware visual compositions
6. **Clipping Engine** - Discover and extract engaging short-form moments
7. **Visual Enhancement** - Captions, graphics, zooms, B-roll
8. **Audio Post-Production** - Professional audio processing
9. **Export** - Platform-optimized deliverables
10. **Quality Control** - Automated validation at every stage

## Project Structure

```
podcast-studio/
├── PROJECT_CONFIG/           # Configuration files
│   ├── settings.json         # Global settings
│   ├── hosts.json            # Host definitions
│   ├── branding.json         # Visual branding
│   └── editing_preferences.json # Editing behavior
├── skills/                   # Processing skills (pipeline stages)
│   ├── podcast-analyze/      # Input discovery & analysis
│   ├── podcast-transcribe/   # Transcription & diarization
│   ├── podcast-speaker-detection/ # Speaker identification
│   ├── podcast-edit/         # Long-form editing
│   ├── podcast-clipping/     # Short-form clip extraction
│   ├── podcast-captions/     # Subtitle generation
│   ├── podcast-visual-edit/  # Multicamera compositions
│   ├── podcast-export/       # Render & deliver
│   └── podcast-quality-check/ # Validation
├── projects/                 # Episode projects (gitignored)
│   └── episode-XXX/
│       ├── 01_raw/           # Original recordings (never modified)
│       ├── 02_audio/         # Processed audio
│       ├── 03_transcripts/   # Transcripts & diarization
│       ├── 04_analysis/      # Content analysis
│       ├── 05_edit_decisions/# Edit plans & decisions
│       ├── 06_clips/         # Clip projects
│       ├── 07_graphics/      # Generated graphics
│       ├── 08_broll/         # B-roll assets
│       ├── 09_exports/       # Final deliverables
│       ├── 10_reviews/       # Review artifacts
│       └── 11_project_files/ # Editable project files
├── tools/                    # Reusable utilities
├── scripts/                  # CLI entry points
├── templates/                # HTML/asset templates
├── tests/                    # Test fixtures & validation
└── docs/                     # Documentation
```

## Quick Start

```bash
# 1. Create a new episode project
python3 scripts/create_project.py --name "episode-001" --title "My Episode Title"

# 2. Place recordings in projects/episode-001/01_raw/

# 3. Analyze inputs
python3 skills/podcast-analyze/main.py --project episode-001

# 4. Transcribe
python3 skills/podcast-transcribe/main.py --project episode-001

# 5. Identify speakers & map cameras
python3 skills/podcast-speaker-detection/main.py --project episode-001

# 6. Generate rough cut
python3 skills/podcast-edit/main.py --project episode-001 --stage rough

# 7. Review and approve cut (opens review interface)

# 8. Build full video
python3 skills/podcast-edit/main.py --project episode-001 --stage build

# 9. Extract clips
python3 skills/podcast-clipping/main.py --project episode-001

# 10. Review and approve clips

# 11. Render exports
python3 skills/podcast-export/main.py --project episode-001
```

## Configuration

All behavior is controlled through JSON configuration files in `PROJECT_CONFIG/`:

- **settings.json** - Global processing defaults
- **hosts.json** - Host definitions, camera/audio mapping
- **branding.json** - Visual identity, colors, templates
- **editing_preferences.json** - Detailed editing behavior

## Requirements

- Python 3.10+
- FFmpeg 6.0+ (with libass, libfreetype)
- Whisper (openai-whisper)
- yt-dlp (for YouTube source fetching)
- Node.js 18+ (for HTML-based graphics rendering)
- 8GB+ RAM recommended
- 20GB+ free disk space

## Architecture Principles

1. **Non-destructive** - Original recordings are never modified
2. **Reproducible** - Every decision is recorded and can be replayed
3. **Cache-friendly** - Expensive operations are cached; changes only reprocess affected parts
4. **Human-in-the-loop** - Critical decisions require approval at gates
5. **Platform-aware** - Exports optimized for each destination
6. **Extensible** - Skills are independent and composable

## License

MIT License - See LICENSE file for details.