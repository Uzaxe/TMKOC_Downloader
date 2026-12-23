import json
import re
import time
from pathlib import Path
from typing import Any

import yt_dlp
from yt_dlp.utils import DownloadError

# --- Configuration ---
FAILED_FILE = Path("failed_episodes.json")
OUTPUT_DIR = Path("tmkoc_episodes")
PROGRESS_FILE = Path("downloaded_episodes.json")
STILL_FAILED_FILE = Path("still_failed_episodes.json")

MAX_EPISODE = 1757
MAX_HEIGHT = 720
DELAY_SECONDS = 5            # Slightly slower to avoid HTTP 429 rate-limits
MIN_DURATION_SEC = 600       # Ignore Shorts/clips shorter than 10 minutes
# Set to "chrome", "edge", "firefox", or "brave" if YouTube asks to sign in / bot check
COOKIES_BROWSER: str | None = None

# Player clients to cycle through for stubborn/restricted videos
PLAYER_CLIENT_PROFILES = [
    None,                    # yt-dlp default
    ["android"],
    ["ios"],
    ["tv_embedded"],
    ["web_safari"],
]


def load_json(path: Path, default: Any) -> Any:
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path: Path, data: Any) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def make_base_opts(output_template: str, player_clients: list[str] | None = None) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "format": (
            f"bestvideo[height<={MAX_HEIGHT}]+bestaudio/"
            f"best[height<={MAX_HEIGHT}]/best"
        ),
        "merge_output_format": "mp4",
        "outtmpl": output_template,
        "noplaylist": True,
        "ignoreerrors": False,
        "retries": 5,
        "fragment_retries": 5,
        "sleep_interval": 2,
        "max_sleep_interval": 5,
        "restrictfilenames": True,
        "quiet": True,
        "no_warnings": True,
    }
    if COOKIES_BROWSER:
        opts["cookiesfrombrowser"] = (COOKIES_BROWSER,)
    if player_clients:
        opts["extractor_args"] = {"youtube": {"player_client": player_clients}}
    return opts


def try_download_id(ep_num: int, title: str, video_id: str) -> tuple[bool, str]:
    url = f"https://www.youtube.com/watch?v={video_id}"
    safe_title = "".join(c for c in title if c.isalnum() or c in " -_").strip()
    out_tmpl = str(OUTPUT_DIR / f"EP{ep_num:04d} - {safe_title}.%(ext)s")

    last_err = ""
    for clients in PLAYER_CLIENT_PROFILES:
        opts = make_base_opts(out_tmpl, clients)
        label = ",".join(clients) if clients else "default"
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            return True, f"client={label}"
        except DownloadError as e:
            last_err = str(e).splitlines()[0][:180]
            # Stop cycling clients immediately if the video is genuinely gone
            lower = last_err.lower()
            if any(msg in lower for msg in ("video unavailable", "private video", "removed", "deleted", "account associated")):
                break
        except Exception as e:
            last_err = str(e)[:180]

    return False, last_err


def search_fallback_ids(ep_num: int, title: str) -> list[str]:
    """Search YouTube for a full-length re-upload of the episode."""
    queries = [
        f"Taarak Mehta Ka Ooltah Chashmah Episode {ep_num} full",
        f"TMKOC Episode {ep_num} {title}",
    ]
    found: list[str] = []
    ep_pattern = re.compile(rf"\b(?:ep(?:isode)?\.?\s*){ep_num}\b", re.IGNORECASE)

    search_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
    }
    if COOKIES_BROWSER:
        search_opts["cookiesfrombrowser"] = (COOKIES_BROWSER,)

    with yt_dlp.YoutubeDL(search_opts) as ydl:
        for q in queries:
            try:
                info = ydl.extract_info(f"ytsearch5:{q}", download=False)
                for entry in (info or {}).get("entries") or []:
                    if not entry:
                        continue
                    vid = entry.get("id")
                    etitle = entry.get("title") or ""
                    duration = entry.get("duration") or 0
                    if (
                        vid
                        and vid not in found
                        and duration >= MIN_DURATION_SEC
                        and ep_pattern.search(etitle)
                    ):
                        found.append(vid)
            except Exception:
                continue

    return found


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    failed_items: list[dict[str, Any]] = load_json(FAILED_FILE, [])
    done: set[int] = set(load_json(PROGRESS_FILE, []))
    still_failed: list[dict[str, Any]] = []

    targets = [item for item in failed_items if int(item["epNumber"]) <= MAX_EPISODE]
    print(f"Found {len(targets)} failed episodes <= {MAX_EPISODE} to retry.\n")

    for item in targets:
        ep_num = int(item["epNumber"])
        title = item.get("title", f"Episode {ep_num}")
        tried_ids = list(dict.fromkeys(item.get("tried_ids") or []))

        if ep_num in done:
            print(f"[SKIP] EP{ep_num:04d} already in progress log.")
            continue

        print(f"[RETRY] EP{ep_num:04d}: {title}")
        success = False
        errors: dict[str, str] = {}

        # Stage 1: Retry original IDs across multiple player clients
        for vid in tried_ids:
            print(f"  Trying original ID {vid}...")
            ok, detail = try_download_id(ep_num, title, vid)
            if ok:
                print(f"  [DONE] EP{ep_num:04d} via original {vid} ({detail})")
                done.add(ep_num)
                save_json(PROGRESS_FILE, sorted(done))
                success = True
                break
            errors[vid] = detail

        # Stage 2: Search YouTube for alternative full-length uploads
        if not success:
            print(f"  Original ID(s) failed. Searching YouTube for EP{ep_num}...")
            alt_ids = [v for v in search_fallback_ids(ep_num, title) if v not in tried_ids]
            for vid in alt_ids:
                print(f"  Trying search result {vid}...")
                ok, detail = try_download_id(ep_num, title, vid)
                if ok:
                    print(f"  [DONE] EP{ep_num:04d} via search hit {vid} ({detail})")
                    done.add(ep_num)
                    save_json(PROGRESS_FILE, sorted(done))
                    success = True
                    break
                errors[vid] = detail

        if not success:
            print(f"  [STILL FAILED] EP{ep_num:04d}")
            still_failed.append({
                "epNumber": ep_num,
                "title": title,
                "errors": errors,
            })
            save_json(STILL_FAILED_FILE, still_failed)

        time.sleep(DELAY_SECONDS)

    print(
        f"\nFinished! Total downloaded now: {len(done)} | "
        f"Still failed (<= {MAX_EPISODE}): {len(still_failed)}"
    )
    if still_failed:
        print(f"Check '{STILL_FAILED_FILE}' for exact failure reasons.")


if __name__ == "__main__":
    main()