# TMKOC Sequential YouTube Downloader

A custom Python tool built with `yt-dlp` to sequentially download *Taarak Mehta Ka Ooltah Chashmah* (TMKOC) episodes from YouTube using structured metadata (`episodes.json` / `data.zip`), complete with automatic backup-link fallback, resume tracking, and a multi-stage retry script for stubborn or rate-limited episodes.

---

## Why Stop at Episode 2300?

By default, this downloader is capped at **Episode 2300** because it marks the end of the classic era—right before **Daya (Disha Vakani) went on her maternity break** and exited the show. Stopping here captures the complete original Gada household dynamic and peak ensemble chemistry without the later cast changes and tonal shift.

---

## Features

- **Sequential Episode Downloading:** Downloads episodes in order with zero-padded filenames (`EP0001 - Title.mp4`) so they stay properly sorted in any file manager.
- **Direct Metadata Mapping:** Reads `epNumber`, `title`, `yt_main`, `yt_backups`, and `status` directly from `episodes.json` or inside `data.zip`.
- **Automatic Backup Fallback:** If `yt_main` is unavailable or removed, automatically tries every ID listed in `yt_backups` before marking the episode as failed.
- **Auto-Resume & Progress Tracking:** Tracks completed episodes in `downloaded_episodes.json` so you can stop (`Ctrl+C`) and resume anytime without re-downloading.
- **Failure Logging & Recovery:** Logs failed episodes to `failed_episodes.json`. The companion `retry_failed.py` script recovers missed episodes by cycling YouTube player clients, supporting browser cookies, and falling back to full-length YouTube search.

---

## Prerequisites

- **Python 3.11+**
- **FFmpeg** (installed and available in your system `PATH`, required to merge video and audio streams)
- **yt-dlp** with default extras:

```bash
pip install -U "yt-dlp[default]"
```

---

## Project Structure

```text
.
├── episodes.json               # Standalone episode metadata (optional if using data.zip)
├── tmkoc_downloader.py         # Main sequential downloader
├── retry_failed.py             # Multi-stage retry & search fallback script
├── downloaded_episodes.json    # Auto-generated progress log
├── failed_episodes.json        # Auto-generated log of failed downloads
└── tmkoc_episodes/             # Output folder for downloaded MP4 files
```

---

## Configuration

Open `tmkoc_downloader.py` and adjust the constants at the top as needed:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `MIN_EPISODE` | `1` | Starting episode number |
| `MAX_EPISODE` | `2300` | Ending episode number (e.g., `1499`, `1757`, or `2300`) |
| `MAX_HEIGHT` | `720` | Maximum video resolution (`480`, `720`, `1080`) |
| `DELAY_SECONDS` | `3` | Pause between downloads to reduce rate-limiting |

---

## Usage

### 1. Run the Main Downloader
Place `downloaded.zip` (or `episodes.json`) in the project directory and run:

```bash
python tmkoc_downloader.py
```

### 2. Retry Failed Episodes
If any episodes fail due to rate-limiting (HTTP 429), player restrictions, or removed links, run:

```bash
python retry_failed.py
```

> **Tip:** If YouTube prompts with a bot-check or sign-in error, set `COOKIES_BROWSER = "chrome"` (or `"edge"` / `"firefox"`) in `retry_failed.py` and increase `DELAY_SECONDS` to `10`–`15`.

### 3. Download a Specific Episode Manually
If a specific episode requires a manual YouTube URL:

```bash
yt-dlp -f "bestvideo[height<=720]+bestaudio/best[height<=720]/best" \
  --merge-output-format mp4 \
  --restrict-filenames \
  -o "tmkoc_episodes/EP1490 - Finding A Solution.%(ext)s" \
  "https://www.youtube.com/watch?v=<VIDEO_ID>"
```

---

## Estimated Storage Requirements

At roughly **19–21 minutes per episode**, typical storage totals are:

| Cutoff | @ ~155 MB/ep (VP9/AV1 / SD) | @ 480p (H.264) | @ 720p (H.264) |
| :--- | :--- | :--- | :--- |
| **1–1,499** | ~180 – 232 GB | ~135 – 195 GB | ~270 – 390 GB |
| **1–1,757** | ~211 – 272 GB | ~158 – 228 GB | ~316 – 457 GB |
| **1–2,300** | ~275 – 356 GB | ~210 – 300 GB | ~415 – 600 GB |

*(Actual totals vary depending on YouTube's codec and bitrate for each upload.)*

---

## Credits

* **Episode Data & Links:** [Daily-Dose-of-TMOCK](https://github.com/CodeMasterAbhishek/Daily-Dose-of-TMOCK) by [@CodeMasterAbhishek](https://github.com/CodeMasterAbhishek) — source of the `episodes.json` metadata and YouTube links used by this downloader.
* **Original Author:** *Taarak Mehta Ka Ooltah Chashmah* is based on the Gujarati weekly column ***Duniya Ne Undha Chasma*** by the late **Tarak Janubhai Mehta** (1929–2017).
* **Show Rights:** *Taarak Mehta Ka Ooltah Chashmah* is produced by Neela Film Productions Private Limited and aired on Sony SAB / Sony LIV.
* **Tools:** Built with [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [FFmpeg](https://ffmpeg.org/).

---

## Disclaimer

This repository is intended for personal archival and educational purposes only. No copyrighted video files are hosted in this repository. Please respect YouTube's Terms of Service and the rights of the content owners.
