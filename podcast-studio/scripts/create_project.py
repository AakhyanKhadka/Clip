#!/usr/bin/env python3
"""
Create a new podcast episode project.
"""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from PROJECT_CONFIG.settings import load_settings


def create_project(name: str, title: str, description: str = "", output_dir: str = "projects"):
    """Create a new podcast episode project structure."""
    settings = load_settings()

    project_root = Path(settings["default_paths"]["projects_root"])
    project_path = project_root / name

    if project_path.exists():
        print(f"Error: Project already exists: {project_path}")
        return 1

    # Create directory structure
    dirs = [
        "01_raw",
        "02_audio",
        "03_transcripts",
        "04_analysis",
        "05_edit_decisions",
        "06_clips",
        "07_graphics",
        "08_broll",
        "09_exports",
        "10_reviews",
        "11_project_files"
    ]

    for dir_name in dirs:
        (project_path / dir_name).mkdir(parents=True, exist_ok=True)

    # Create project metadata
    project_meta = {
        "name": name,
        "title": title,
        "description": description,
        "created": datetime.now().isoformat(),
        "status": "initialized",
        "stages": {
            "input_analysis": "pending",
            "transcription": "pending",
            "speaker_detection": "pending",
            "rough_cut": "pending",
            "visual_edit": "pending",
            "captions": "pending",
            "export": "pending",
            "quality_check": "pending"
        }
    }

    with open(project_path / "project.json", "w") as f:
        json.dump(project_meta, f, indent=2)

    # Create README
    readme = f"""# {title}

**Episode ID**: {name}
**Created**: {datetime.now().strftime("%Y-%m-%d")}
**Status**: {project_meta["status"]}

## Description

{description or "No description provided."}

## Pipeline Stages

1. **Input Analysis** - Analyze source recordings
2. **Transcription** - Generate transcripts with speaker diarization
3. **Speaker Detection** - Map speakers to cameras and audio tracks
4. **Rough Cut** - Generate edit proposals
5. **Visual Edit** - Create camera compositions
6. **Captions** - Generate subtitles
7. **Export** - Render final deliverables
8. **Quality Check** - Validate output

## Quick Start

```bash
# Place recordings in 01_raw/
# Then run the pipeline:
python3 scripts/run_pipeline.py --project {name}
```

## Directory Structure

- `01_raw/` - Original source recordings (never modified)
- `02_audio/` - Processed audio files
- `03_transcripts/` - Transcripts and subtitles
- `04_analysis/` - Content analysis and speaker timeline
- `05_edit_decisions/` - Edit plans and decisions
- `06_clips/` - Clip candidates and exports
- `07_graphics/` - Generated graphics
- `08_broll/` - B-roll assets
- `09_exports/` - Final deliverables
- `10_reviews/` - Review materials and QA reports
- `11_project_files/` - Editable project files (XML, etc.)
"""

    with open(project_path / "README.md", "w") as f:
        f.write(readme)

    print(f"Created project: {project_path}")
    print(f"Title: {title}")
    print(f"Status: {project_meta['status']}")
    print(f"\nNext steps:")
    print(f"  1. Place source recordings in: {project_path}/01_raw/")
    print(f"  2. Run analysis: python3 skills/podcast-analyze/main.py --project {name}")
    print(f"  3. Run transcription: python3 skills/podcast-transcribe/main.py --project {name}")
    print(f"  4. Run speaker detection: python3 skills/podcast-speaker-detection/main.py --project {name}")
    print(f"  5. Generate rough cut: python3 skills/podcast-edit/main.py --project {name} --stage rough")
    print(f"  6. Build visual edits: python3 skills/podcast-visual-edit/main.py --project {name}")
    print(f"  7. Generate captions: python3 skills/podcast-captions/main.py --project {name} --format srt")
    print(f"  8. Render export: python3 skills/podcast-export/main.py --project {name} --platform youtube")
    print(f"  9. Run QA: python3 skills/podcast-quality-check/main.py --project {name}")

    return 0


def main():
    parser = argparse.ArgumentParser(description="Create a new podcast episode project")
    parser.add_argument("--name", required=True, help="Project name/ID (e.g., episode-001)")
    parser.add_argument("--title", required=True, help="Episode title")
    parser.add_argument("--description", default="", help="Episode description")
    parser.add_argument("--output-dir", default="projects", help="Output directory for projects")
    args = parser.parse_args()

    return create_project(args.name, args.title, args.description, args.output_dir)


if __name__ == "__main__":
    sys.exit(main())