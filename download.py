#!/usr/bin/env python3
"""Batch YouTube downloader configurable via .env and CLI flags."""

import argparse
import logging
import os
import shutil
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yt_dlp

logger = logging.getLogger("ytdnld")
_progress_lock = threading.Lock()


def setup_logging(log_file: Path, level_name: str) -> None:
    """Configure console and file logging."""
    level = getattr(logging, level_name.upper(), logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    logger.setLevel(level)
    logger.handlers.clear()

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)


def load_env(env_path: Path = Path(".env")) -> None:
    """Load key=value pairs from a .env file into os.environ if not already set."""
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def env_int(key: str, default: int) -> int:
    val = os.getenv(key, "").strip()
    return int(val) if val.isdigit() else default


def env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key, "").strip().lower()
    if val in {"1", "true", "yes", "on"}:
        return True
    if val in {"0", "false", "no", "off"}:
        return False
    return default


def load_urls(file_path: Path) -> list[str]:
    """Load non-empty, non-comment URLs from a text file."""
    if not file_path.exists():
        logger.error("URL file not found: %s", file_path)
        sys.exit(1)

    urls: list[str] = []
    for line in file_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            urls.append(stripped)
    return urls


def get_format_selector(quality: int, fmt: str, codec: str) -> str:
    """Build yt-dlp format selector based on quality, container format, codec, and ffmpeg."""
    has_ffmpeg = shutil.which("ffmpeg") is not None
    if has_ffmpeg:
        codec_filter = f"[vcodec^={codec}]" if codec and codec != "any" else ""
        audio_filter = "[ext=m4a]" if fmt == "mp4" else ""
        return (
            f"bestvideo[height<={quality}]{codec_filter}+bestaudio{audio_filter}/"
            f"bestvideo[height<={quality}][ext={fmt}]+bestaudio{audio_filter}/"
            f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best"
        )
    return f"best[height<={quality}][ext={fmt}]/best[ext={fmt}]/best"


def build_outtmpl(output_dir: Path, organize_playlists: bool) -> str:
    """Build yt-dlp output template, optionally placing playlists in subfolders."""
    if organize_playlists:
        return str(output_dir / "%(playlist_title|.)s" / "%(title)s [%(id)s].%(ext)s")
    return str(output_dir / "%(title)s [%(id)s].%(ext)s")


def render_bar(completed: int, total: int, width: int = 25) -> str:
    """Render an ASCII progress bar for overall batch progress."""
    ratio = completed / total if total else 1.0
    filled = int(width * ratio)
    bar = "█" * filled + "░" * (width - filled)
    return f"[{bar}] {ratio * 100:5.1f}% ({completed}/{total})"


def make_progress_hook(
    index: int, total: int, completed_ref: list[int]
):
    """Create a thread-safe yt-dlp progress hook for live terminal progress."""
    def hook(d: dict) -> None:
        status = d.get("status")
        if status == "downloading":
            pct = d.get("_percent_str", "?%").strip()
            speed = d.get("_speed_str", "?").strip()
            eta = d.get("_eta_str", "?").strip()
            with _progress_lock:
                overall = render_bar(completed_ref[0], total)
                sys.stdout.write(
                    f"\r{overall} | Item {index}/{total}: {pct} | {speed} | ETA {eta}   "
                )
                sys.stdout.flush()
        elif status == "finished":
            with _progress_lock:
                sys.stdout.write("\r" + " " * 100 + "\r")
                sys.stdout.flush()

    return hook


def download_one(
    url: str,
    index: int,
    total: int,
    output_dir: Path,
    archive_file: Path,
    format_str: str,
    merge_format: str,
    retries: int,
    rate_limit: str,
    subtitles: bool,
    audio_only: bool,
    audio_format: str,
    organize_playlists: bool,
    completed_ref: list[int],
) -> tuple[str, bool, str]:
    """Download a single video or playlist URL. Returns (url, success, error_msg)."""
    ydl_opts: dict = {
        "format": "bestaudio/best" if audio_only else format_str,
        "outtmpl": build_outtmpl(output_dir, organize_playlists),
        "download_archive": str(archive_file),
        "ignoreerrors": True,
        "no_warnings": True,
        "quiet": True,
        "noprogress": True,
        "retries": retries,
        "fragment_retries": retries,
        "progress_hooks": [make_progress_hook(index, total, completed_ref)],
    }
    if audio_only:
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_format,
                "preferredquality": "192",
            }
        ]
    else:
        ydl_opts["merge_output_format"] = merge_format

    if rate_limit:
        ydl_opts["ratelimit"] = rate_limit
    if subtitles:
        ydl_opts["writesubtitles"] = True
        ydl_opts["writeautomaticsub"] = True

    logger.info("[%d/%d] Starting: %s", index, total, url)
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ret = ydl.download([url])
        if ret != 0:
            logger.error("[%d/%d] Failed: %s (yt-dlp exit code %d)", index, total, url, ret)
            return url, False, f"yt-dlp exited with code {ret}"
        logger.info("[%d/%d] Success: %s", index, total, url)
        return url, True, ""
    except Exception as exc:
        logger.error("[%d/%d] Failed: %s (%s)", index, total, url, exc)
        return url, False, str(exc)


def main() -> None:
    load_env()
    log_file = Path(os.getenv("LOG_FILE", "download.log"))
    log_level = os.getenv("LOG_LEVEL", "INFO")
    setup_logging(log_file, log_level)

    parser = argparse.ArgumentParser(
        description="Download YouTube videos from a URL list (configured via .env or CLI)."
    )
    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        default=Path(os.getenv("URLS_FILE", "urls.txt")),
        help="Path to text file with one YouTube URL per line",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path(os.getenv("OUTPUT_DIR", "downloads")),
        help="Output directory for downloaded videos",
    )
    parser.add_argument(
        "-q",
        "--quality",
        type=int,
        default=env_int("VIDEO_QUALITY", 480),
        help="Max video height in pixels (e.g. 360, 480, 720)",
    )
    parser.add_argument(
        "--format",
        dest="video_format",
        default=os.getenv("VIDEO_FORMAT", "mp4"),
        help="Output container format (mp4, webm, mkv)",
    )
    parser.add_argument(
        "--codec",
        default=os.getenv("VIDEO_CODEC", "avc1"),
        help="Preferred video codec (avc1, vp9, av01, or any)",
    )
    parser.add_argument(
        "-w",
        "--workers",
        type=int,
        default=env_int("WORKERS", 3),
        help="Number of concurrent downloads",
    )
    parser.add_argument(
        "--archive",
        type=Path,
        default=Path(os.getenv("ARCHIVE_FILE", "downloaded.txt")),
        help="Archive file to skip already-downloaded videos",
    )
    parser.add_argument(
        "--audio-only",
        action="store_true",
        default=env_bool("AUDIO_ONLY", False),
        help="Download audio only (mp3/m4a)",
    )
    parser.add_argument(
        "--audio-format",
        default=os.getenv("AUDIO_FORMAT", "mp3"),
        help="Audio format when --audio-only is enabled (mp3, m4a)",
    )
    args = parser.parse_args()

    urls = load_urls(args.file)
    if not urls:
        logger.warning("No URLs found in %s. Add one URL per line and try again.", args.file)
        sys.exit(0)

    args.output.mkdir(parents=True, exist_ok=True)
    format_str = get_format_selector(args.quality, args.video_format, args.codec)
    retries = env_int("RETRIES", 3)
    rate_limit = os.getenv("RATE_LIMIT", "").strip()
    subtitles = env_bool("SUBTITLES", False)
    organize_playlists = env_bool("ORGANIZE_PLAYLISTS", True)
    failed_file = Path(os.getenv("FAILED_FILE", "failed.txt"))

    if not shutil.which("ffmpeg"):
        logger.warning("ffmpeg not found. Video+audio merging and audio extraction will not work.")

    total = len(urls)
    mode_desc = f"audio-only ({args.audio_format})" if args.audio_only else f"{args.quality}p {args.video_format} (codec={args.codec})"
    logger.info(
        "Starting batch: %d URL(s) | %s | output='%s' | workers=%d | log='%s'",
        total,
        mode_desc,
        args.output,
        args.workers,
        log_file,
    )

    completed_ref = [0]
    succeeded = 0
    failed: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = {
            executor.submit(
                download_one,
                url,
                idx,
                total,
                args.output,
                args.archive,
                format_str,
                args.video_format,
                retries,
                rate_limit,
                subtitles,
                args.audio_only,
                args.audio_format,
                organize_playlists,
                completed_ref,
            ): url
            for idx, url in enumerate(urls, start=1)
        }
        for future in as_completed(futures):
            url, ok, err = future.result()
            with _progress_lock:
                completed_ref[0] += 1
                overall = render_bar(completed_ref[0], total)
                sys.stdout.write(f"\r{overall}\n")
                sys.stdout.flush()
            if ok:
                succeeded += 1
            else:
                failed.append((url, err))

    logger.info(
        "Batch finished: %d/%d succeeded, %d failed.",
        succeeded,
        total,
        len(failed),
    )
    if failed:
        failed_file.write_text(
            "\n".join(f"{url}  # {err}" for url, err in failed) + "\n",
            encoding="utf-8",
        )
        logger.warning("Failed URLs written to %s", failed_file)


if __name__ == "__main__":
    main()
