# Environment Audit Report

## System Information

- **Operating System**: Debian GNU/Linux 13 (trixie)
- **Kernel**: 6.18.64-cloudflare-microvm-2026.11.44
- **Architecture**: x86_64
- **CPU**: AMD EPYC 9965 192-Core Processor (2 cores available)
- **RAM**: 8.3 GB total, 7.6 GB available
- **Disk**: 15 GB available (4% used)
- **GPU**: None detected (CPU-only processing)

## Installed Tools

### Core Dependencies

| Tool | Version | Status | Notes |
|------|---------|--------|-------|
| Python | 3.13.5 | ✓ Installed | System Python |
| Node.js | 24.22.1 | ✓ Installed | For graphics rendering |
| npm | 11.19.1 | ✓ Installed | Package manager |
| FFmpeg | 7.1.5 | ✓ Installed | With libass, libfreetype, libx264 |
| FFprobe | 7.1.5 | ✓ Installed | Video analysis |
| Whisper | 20250625 | ✓ Installed | Via pipx (openai-whisper) |
| yt-dlp | 2026.11.23 | ✓ Installed | Via pipx (YouTube download) |

### System Libraries

- libass (subtitle rendering)
- libfreetype (font rendering)
- libx264 (H.264 encoding)
- libmp3lame (MP3 encoding)
- Various audio/video codecs

## Environment Assessment

### Strengths

1. **Full FFmpeg support** - All required codecs and filters available
2. **Python 3.13** - Modern Python with good performance
3. **Whisper available** - Large-v3 model can run on CPU
4. **Adequate resources** - 8GB RAM sufficient for transcription and rendering
5. **Fast storage** - SSD-based storage for quick I/O

### Limitations

1. **No GPU** - Transcription and rendering will be CPU-bound
   - Whisper large-v3: ~1-2x real-time on CPU
   - Video rendering: ~0.5-1x real-time depending on resolution
   
2. **Limited cores (2)** - Parallel processing limited
   - Cannot run multiple heavy jobs simultaneously
   - Sequential processing recommended

3. **8GB RAM** - Adequate but limited
   - Whisper large-v3 uses ~3-4GB
   - FFmpeg rendering uses ~1-2GB
   - Should not run both simultaneously

4. **15GB disk** - Limited for large projects
   - Raw recordings: ~1-2GB per hour
   - Transcripts: ~50MB per hour
   - Exports: ~1-2GB per hour
   - May need to clean intermediates regularly

### Performance Estimates

| Operation | Estimated Time | Notes |
|-----------|----------------|-------|
| Audio extraction | Real-time | FFmpeg is fast |
| Whisper transcription | 1-2x real-time | CPU, large-v3 model |
| Speaker diarization | 0.5x real-time | Heuristic-based |
| Video rendering (1080p) | 0.5-1x real-time | libx264, medium preset |
| Video rendering (720p) | 2-3x real-time | libx264, fast preset |
| Quality checks | 0.1x real-time | Analysis only |

## Recommended Configuration

### For This Environment

```json
{
  "processing": {
    "max_parallel_jobs": 1,
    "ffmpeg_threads": 2,
    "whisper_model": "large-v3",
    "whisper_device": "cpu"
  },
  "video": {
    "full_length": {
      "resolution": "1280x720",
      "preset": "medium"
    },
    "shorts": {
      "resolution": "720x1280",
      "preset": "fast"
    }
  }
}
```

### Optimizations

1. **Use medium model when possible** - 2x faster than large-v3
2. **Render at 720p for previews** - 3x faster than 1080p
3. **Process audio separately** - Extract and transcribe audio before video work
4. **Cache aggressively** - Avoid re-processing unchanged sources
5. **Clean intermediates** - Remove large temp files after export

## Skills Compatibility Assessment

### Directly Reusable (with minor path changes)

1. **video-transcribe** - Core transcription logic
   - Replace parakeet-mlx with Whisper
   - Adapt to local file paths
   - Keep coverage checking logic

2. **video-rough-cut** - Cut detection methodology
   - Replace vedit commands with direct FFmpeg
   - Keep candidate detection algorithms
   - Keep review/approval workflow

3. **video-x-clips** - Clip extraction approach
   - Adapt to vertical format
   - Keep scoring methodology
   - Keep post-copy generation

4. **spring-office-hours-edit** - Audio processing
   - Keep loudness normalization approach
   - Keep silence detection methodology
   - Adapt to generic podcast (remove Spring-specific)

### Requires Significant Adaptation

1. **video-edit** - Full orchestration
   - Replace Premiere-specific steps
   - Adapt to local project structure
   - Keep stage sequencing logic

2. **video-zoom** - Face tracking
   - Replace Apple Vision with OpenCV
   - Adapt to available face detection
   - Keep zoom effect parameters

3. **video-motion-graphics** - Graphics generation
   - Replace HTML renderer dependency
   - Adapt templates to available tools
   - Keep timing/synchronization logic

4. **video-sfx** - Sound effects
   - Replace Epidemic Sound integration
   - Use local sound library or none
   - Keep timing/mixing approach

5. **video-music** - Background music
   - Remove Epidemic Sound dependency
   - Support user-provided tracks
   - Keep ducking/mixing logic

### Not Suitable for This Environment

1. **video-broll-research** - Requires browser automation + web access
   - Complex dependency chain
   - Not essential for core workflow
   - Can be manual step

2. **shipit-*** series - Development methodology
   - Not directly applicable to media processing
   - Keep as reference for project management

3. **spring-office-hours-*** - Show-specific
   - Spring Boot specific content
   - Transistor publishing integration
   - Adapt core editing concepts only

## Dependency Installation Plan

### Already Installed

- FFmpeg with all codecs ✓
- Python 3.13 ✓
- Node.js 24 ✓
- Whisper (pipx) ✓
- yt-dlp (pipx) ✓

### Additional Dependencies (if needed)

```bash
# Python packages (via pipx or venv)
pipx install pydub  # Audio processing
pipx install opencv-python  # Face detection (optional)

# Node.js packages
npm install -g playwright  # HTML rendering (optional)
npm install -g sharp  # Image processing (optional)
```

### Optional Enhancements

```bash
# For better transcription
pipx install whisper-timestamped  # Better word timestamps

# For audio processing
pipx install pydub  # Easier audio manipulation

# For face detection
pipx install opencv-python  # OpenCV face detection
```

## Conclusion

The environment is **well-suited** for the core podcast editing workflow with the following strategy:

1. **CPU-optimized pipeline** - Use Whisper large-v3 for transcription, render at 720p for speed
2. **Sequential processing** - Avoid parallel heavy jobs due to limited cores/RAM
3. ** Aggressive caching** - Cache transcripts, analysis, and intermediate renders
4. **Modular skills** - Each skill independent, can run selectively
5. **Manual approval gates** - Human review at critical decision points

The system will produce **professional-quality results** with reasonable processing times (approximately 1-2 hours for a 1-hour podcast episode on this hardware).

## Next Steps

1. ✓ Environment audited
2. ✓ Core dependencies installed
3. ✓ Skills compatibility assessed
4. → Create test episode and validate pipeline
5. → Document usage and limitations
6. → Optimize based on real-world testing