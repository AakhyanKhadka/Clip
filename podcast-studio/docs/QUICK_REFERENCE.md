# Podcast Studio - Quick Reference

## Installation

The system is already installed and configured in `/workspace/app/podcast-studio/`.

### Verify Installation

```bash
cd /workspace/app/podcast-studio

# Check dependencies
python3 --version  # Should be 3.13+
ffmpeg -version    # Should be 7.1+
whisper --help     # Should show Whisper help
```

## Creating a New Episode

```bash
# Create project
python3 scripts/create_project.py \
  --name "episode-001" \
  --title "The Future of AI" \
  --description "A discussion about artificial intelligence"

# Place recordings in projects/episode-001/01_raw/
# Supported formats: MP4, MOV, MKV, WAV, MP3, M4A, etc.
```

## Running the Pipeline

### Option 1: Full Pipeline (Automated)

```bash
python3 scripts/run_pipeline.py --project episode-001
```

This runs all stages automatically. You'll need to approve at 2 gates:
- Gate 1: After rough cut generation
- Gate 2: After clip candidate generation

### Option 2: Step-by-Step (Manual Control)

```bash
# 1. Analyze inputs
python3 skills/podcast-analyze/main.py --project episode-001

# 2. Transcribe audio
python3 skills/podcast-transcribe/main.py --project episode-001

# 3. Detect speakers and map cameras
python3 skills/podcast-speaker-detection/main.py --project episode-001

# 4. Generate rough cut
python3 skills/podcast-edit/main.py --project episode-001 --stage rough

# [GATE 1: Review projects/episode-001/edit_work/cut_list.md]
# Approve cuts by editing projects/episode-001/edit_work/edit_plan.json

# 5. Build final edit
python3 skills/podcast-edit/main.py --project episode-001 --stage build

# 6. Generate visual compositions
python3 skills/podcast-visual-edit/main.py --project episode-001

# 7. Generate captions
python3 skills/podcast-captions/main.py --project episode-001 --format srt

# 8. Extract clips
python3 skills/podcast-clipping/main.py --project episode-001

# [GATE 2: Review projects/episode-001/06_clips/clip_candidates.json]
# Select clips to export

# 9. Render exports
python3 skills/podcast-export/main.py --project episode-001 --platform youtube

# 10. Run quality checks
python3 skills/podcast-quality-check/main.py --project episode-001
```

## Configuration

### Global Settings
Edit `PROJECT_CONFIG/settings.json`:
- Whisper model: `"base"`, `"small"`, `"medium"`, `"large-v3"`
- Video resolution: `"1920x1080"`, `"1280x720"`
- Audio targets: LUFS, true peak

### Host Configuration
Edit `PROJECT_CONFIG/hosts.json`:
- Host names and roles
- Camera assignments
- Audio track mappings

### Editing Preferences
Edit `PROJECT_CONFIG/editing_preferences.json`:
- Camera switching sensitivity
- Minimum shot duration
- Zoom effects
- Caption styles

## Output Locations

All outputs are in `projects/<episode-name>/`:

- `01_raw/` - Original recordings (never modified)
- `03_transcripts/` - Transcripts and subtitles (SRT, VTT, JSON)
- `04_analysis/` - Recording inventory, speaker timeline
- `05_edit_decisions/` - Edit plans, visual compositions
- `06_clips/` - Clip candidates and reports
- `09_exports/` - Final videos (YouTube, Shorts, etc.)
- `10_reviews/` - QA reports, review materials
- `11_project_files/` - Editable project files (FCP7 XML)

## Review Interface

Open the review interface in a browser:

```bash
# For a specific episode
python3 -m http.server 8000
# Then open: http://localhost:8000/templates/review.html?project=episode-001
```

## Common Tasks

### Re-run a Single Stage
```bash
python3 skills/podcast-transcribe/main.py --project episode-001
```

### Change Whisper Model
```bash
python3 skills/podcast-transcribe/main.py --project episode-001 --model small
```

### Export for Different Platform
```bash
python3 skills/podcast-export/main.py --project episode-001 --platform shorts
python3 skills/podcast-export/main.py --project episode-001 --platform podcast
```

### Generate Different Caption Format
```bash
python3 skills/podcast-captions/main.py --project episode-001 --format vtt
python3 skills/podcast-captions/main.py --project episode-001 --format ass
```

## Performance Tips

1. **Use smaller Whisper model** for faster transcription:
   ```bash
   --model base  # 2x faster than large-v3
   ```

2. **Render at 720p** for faster exports:
   ```bash
   # Edit settings.json: "resolution": "1280x720"
   ```

3. **Clean intermediates** after export:
   ```bash
   rm -rf projects/episode-001/edit_work/
   ```

4. **Process one episode at a time** (limited RAM)

## Troubleshooting

### Whisper not found
```bash
export PATH="$HOME/.local/bin:$PATH"
```

### FFmpeg error
Check FFmpeg installation:
```bash
ffmpeg -version
```

### Out of memory
- Use smaller Whisper model (`base` or `small`)
- Close other applications
- Process shorter segments

### Slow processing
- Reduce video resolution
- Use faster FFmpeg preset
- Consider cloud GPU for large projects

## Support

- Documentation: `docs/`
- Environment audit: `docs/ENVIRONMENT_AUDIT.md`
- Skills compatibility: `docs/SKILLS_COMPATIBILITY.md`
- Final report: `docs/FINAL_REPORT.md`

## Testing

Run the test suite:
```bash
cd /workspace/app/podcast-studio
python3 tests/generate_test_fixtures.py projects/test-episode
python3 scripts/run_pipeline.py --project test-episode --dry-run
```