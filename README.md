# YouTube 480p Batch Downloader

A simple Python script using `yt-dlp` to download a list of YouTube videos in 480p.

## Setup

The virtual environment is already set up in `venv/` with `yt-dlp` installed.

## Usage

1. Paste your 200 YouTube URLs into `urls.txt` (one URL per line).
2. Run the downloader:

```bash
./venv/bin/python download.py
```

### Options

- `-f`, `--file`: Path to URL list (default: `urls.txt`)
- `-o`, `--output`: Output folder (default: `downloads`)
- `-w`, `--workers`: Concurrent downloads (default: `3`)
- `--archive`: File tracking completed video IDs so interrupted runs can resume (default: `downloaded.txt`)

If any downloads fail, they are logged to `failed.txt` without stopping the rest of the batch.
# YTDNLD
