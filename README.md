# YouTube Batch Downloader

A configurable Python batch downloader using `yt-dlp` and `ffmpeg` to download YouTube videos or audio from a URL list.

## Features

- **480p MP4 (H.264 + AAC)** by default for universal playback compatibility
- **`.env` Configuration** for quality, format, codec, paths, workers, rate limits, and more
- **Audio-Only Mode** (`mp3` / `m4a`) via `.env` or `--audio-only`
- **Playlist Subfolders** (`downloads/<Playlist Title>/...`)
- **Live Progress Bar** showing overall batch progress (`X/N`) plus per-item percentage, speed, and ETA
- **Resume Support** via `downloaded.txt` so interrupted batches skip already-downloaded videos
- **Logging** to both console and `download.log`, with failed URLs saved to `failed.txt`

## Requirements

- Python 3.12+ with `yt-dlp` (already installed in `venv/`)
- `ffmpeg` (`sudo apt install -y ffmpeg`) for merging video+audio streams and extracting audio

## Usage

1. Paste your YouTube video or playlist URLs into `urls.txt` (one URL per line).
2. Adjust settings in `.env` if needed.
3. Run:

```bash
./venv/bin/python download.py
```

### Configuration (`.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `VIDEO_QUALITY` | `480` | Max video height in pixels (`360`, `480`, `720`, `1080`) |
| `VIDEO_FORMAT` | `mp4` | Output container (`mp4`, `webm`, `mkv`) |
| `VIDEO_CODEC` | `avc1` | Preferred video codec (`avc1` for H.264, or `any`) |
| `OUTPUT_DIR` | `downloads` | Output folder |
| `URLS_FILE` | `urls.txt` | Input file with one URL per line |
| `ARCHIVE_FILE` | `downloaded.txt` | Tracks completed video IDs |
| `FAILED_FILE` | `failed.txt` | Logs failed URLs |
| `WORKERS` | `3` | Concurrent downloads |
| `RETRIES` | `3` | Retries per video/fragment |
| `RATE_LIMIT` | *(empty)* | Optional speed limit (e.g., `2M`, `500K`) |
| `SUBTITLES` | `false` | Download subtitles if available |
| `AUDIO_ONLY` | `false` | Extract audio only |
| `AUDIO_FORMAT` | `mp3` | Audio format when `AUDIO_ONLY=true` (`mp3`, `m4a`) |
| `ORGANIZE_PLAYLISTS` | `true` | Save playlist items into `<Playlist Title>/` subfolders |
| `LOG_FILE` | `download.log` | Log file path |
| `LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

### CLI Overrides

Any `.env` setting can be overridden on the command line:

```bash
./venv/bin/python download.py -q 720 -w 5
./venv/bin/python download.py --audio-only --audio-format mp3
```
