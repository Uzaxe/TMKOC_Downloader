import json
import time
import zipfile
from pathlib import Path
from typing import Any

import yt_dlp
from yt_dlp.utils import DownloadError

# --- Configuration ---
ZIP_PATH = Path("data.zip")
JSON_INSIDE_ZIP = "data/episodes.json"
STANDALONE_JSON = Path("episodes.json")

OUTPUT_DIR = Path("tmkoc_episodes")
PROGRESS_FILE = Path("downloaded_episodes.json")
FAILED_FILE = Path("failed_episodes.json")

MIN_EPISODE = 1
MAX_EPISODE = 2300
MAX_HEIGHT = 720        # Change to 1080 or 480 as preferred
DELAY_SECONDS = 3       # Short pause between downloads to reduce throttling


def load_episodes() -> list[dict[str, Any]]:
    """Load episodes from episodes.json, data/episodes.json, or directly inside data.zip."""
    if STANDALONE_JSON.exists():
        with STANDALONE_JSON.open("r", encoding="utf-8") as f:
            raw = json.load(f)
    elif Path(JSON_INSIDE_ZIP).exists():
        with Path(JSON_INSIDE_ZIP).open("r", encoding="utf-8") as f:
            raw = json.load(f)
    elif ZIP_PATH.exists():
        with zipfile.ZipFile(ZIP_PATH, "r") as zf:
            with zf.open(JSON_INSIDE_ZIP) as f:
                raw = json.loads(f.read().decode("utf-8"))
    else:
        raise FileNotFoundError(
            "Could not find 'episodes.json', 'data/episodes.json', or 'data.zip'."
        )

    episodes = []
    for key, ep in raw.items():
        if not isinstance(ep, dict):
            continue
        ep_num = int(ep.get("epNumber", key))
        if MIN_EPISODE <= ep_num <= MAX_EPISODE:
            episodes.append(ep)

    episodes.sort(key=lambda x: int(x["epNumber"]))
    return episodes


def build_candidate_ids(ep: dict[str, Any]) -> list[str]:
    """Return yt_main first, followed by any yt_backups (deduplicated)."""
    candidates = []
    main_id = ep.get("yt_main")
    if isinstance(main_id, str) and main_id.strip():
        candidates.append(main_id.strip())

    for backup_id in ep.get("yt_backups") or []:
        if isinstance(backup_id, str) and backup_id.strip():
            bid = backup_id.strip()
            if bid not in candidates:
                candidates.append(bid)

    return candidates


def load_progress() -> set[int]:
    if PROGRESS_FILE.exists():
        with PROGRESS_FILE.open("r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_progress(done: set[int]) -> None:
    with PROGRESS_FILE.open("w", encoding="utf-8") as f:
        json.dump(sorted(done), f, indent=2)


def save_failed(failed: list[dict[str, Any]]) -> None:
    with FAILED_FILE.open("w", encoding="utf-8") as f:
        json.dump(failed, f, indent=2)


def download_video(ep_num: int, title: str, video_id: str) -> bool:
    url = f"https://www.youtube.com/watch?v={video_id}"
    # Sanitize title slightly for clean filenames while keeping yt-dlp restrictions
    safe_title = "".join(c for c in title if c.isalnum() or c in " -_").strip()
    output_template = str(OUTPUT_DIR / f"EP{ep_num:04d} - {safe_title}.%(ext)s")

    ydl_opts = {
        "format": f"bestvideo[height<={MAX_HEIGHT}]+bestaudio/best[height<={MAX_HEIGHT}]/best",
        "merge_output_format": "mp4",
        "outtmpl": output_template,
        "noplaylist": True,
        "ignoreerrors": False,
        "retries": 5,
        "fragment_retries": 5,
        "quiet": False,
        "no_warnings": False,
        "restrictfilenames": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        return True
    except DownloadError as e:
        print(f"  [WARN] Failed video ID {video_id}: {e}")
        return False
    except Exception as e:
        print(f"  [WARN] Unexpected error on {video_id}: {e}")
        return False


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    episodes = load_episodes()
    done = load_progress()
    failed: list[dict[str, Any]] = []

    print(f"Loaded {len(episodes)} episodes (range {MIN_EPISODE}–{MAX_EPISODE}).")
    print(f"Already downloaded: {len(done)}. Starting sequential download...\n")

    for ep in episodes:
        ep_num = int(ep["epNumber"])
        title = ep.get("title", f"Episode {ep_num}")
        status = ep.get("status", "")

        if ep_num in done:
            print(f"[SKIP] EP{ep_num:04d} already downloaded.")
            continue

        candidates = build_candidate_ids(ep)
        if not candidates or status.lower() not in ("found", ""):
            print(f"[MISSING] EP{ep_num:04d} has no usable YouTube link (status={status!r}).")
            failed.append({"epNumber": ep_num, "title": title, "reason": "No link"})
            save_failed(failed)
            continue

        print(f"\n[DOWNLOADING] EP{ep_num:04d}: {title}")
        downloaded = False

        for idx, vid in enumerate(candidates):
            label = "main" if idx == 0 else f"backup #{idx}"
            print(f"  Trying {label} ({vid})...")
            if download_video(ep_num, title, vid):
                done.add(ep_num)
                save_progress(done)
                print(f"[DONE] EP{ep_num:04d} via {label} ({vid})")
                downloaded = True
                break

        if not downloaded:
            print(f"[FAILED] EP{ep_num:04d} — all {len(candidates)} link(s) failed.")
            failed.append({
                "epNumber": ep_num,
                "title": title,
                "tried_ids": candidates,
                "reason": "All links failed",
            })
            save_failed(failed)

        time.sleep(DELAY_SECONDS)

    print(f"\nFinished! Total downloaded: {len(done)} | Failed/missing: {len(failed)}")
    if failed:
        print(f"See '{FAILED_FILE}' for episodes that need manual review.")


if __name__ == "__main__":
    main()