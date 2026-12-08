import logging
from pathlib import Path

import yt_dlp

from organon.errors import MediaDownloadFailed

MEDIA_FORMAT = "bestaudio[ext=m4a]/bestaudio/best"
OUTPUT_NAME = "media.%(ext)s"
OUTPUT_PATTERN = "media.*"
PARTIAL_SUFFIXES = (".part", ".ytdl")

LOGGER = logging.getLogger(__name__)


def fetch_media_page(url: str, dest_dir: Path) -> Path:
    options = {"format": MEDIA_FORMAT, "outtmpl": str(dest_dir / OUTPUT_NAME), "noplaylist": True, "quiet": True}
    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            downloader.download([url])
    except yt_dlp.utils.YoutubeDLError as error:
        LOGGER.warning("media download failed", extra={"url": url})
        raise MediaDownloadFailed(str(error)) from error
    found = [path for path in dest_dir.glob(OUTPUT_PATTERN) if path.suffix not in PARTIAL_SUFFIXES]
    if not found:
        raise MediaDownloadFailed(f"yt-dlp gave no file for {url}")
    return found[0]
