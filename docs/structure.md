# Project Structure — yt-project

## Klasifikasi: Script vs Asset

### 📜 Script (kode) — di-track git

```
yt-project/
├── pyproject.toml              # Konfigurasi package & dependencies
├── README.md                   # Dokumentasi utama
├── normalize_titles.py         # Utility rename hasil render
│
├── src/yt_project/             # ★ Package utama (25 modul)
│   ├── cli.py                  #   CLI entry point
│   ├── __main__.py             #   python -m yt_project
│   ├── __init__.py
│   ├── account_manager.py      #   Manajemen akun YouTube
│   ├── accounts_ui.py          #   UI daftar akun
│   ├── bulk.py                 #   Bulk download logic
│   ├── chart_scraper.py        #   Scrape chart trending
│   ├── composer.py             #   Komposisi video
│   ├── config.py               #   Konfigurasi
│   ├── discord_notify.py       #   Notifikasi Discord
│   ├── download_jobs.py        #   Job management download
│   ├── download_ui.py          #   UI download
│   ├── downloader.py           #   Core downloader
│   ├── env.py                  #   Environment loader
│   ├── ffmpeg_tools.py         #   ffmpeg wrapper
│   ├── footage.py              #   Manajemen footage
│   ├── input_parser.py         #   Parse input links
│   ├── interactive.py          #   Mode interaktif
│   ├── metadata.py             #   Metadata editor
│   ├── organizer.py            #   Organize hasil
│   ├── paths.py                #   Path helpers
│   ├── progress.py             #   Progress bar
│   ├── sources.py              #   Source detection
│   └── utils.py                #   Utilities
│
├── yt_project/                 # Bootstrap shim → redirect ke src/yt_project/
│   ├── __init__.py
│   └── __main__.py
│
├── scripts/                    # CLI entry scripts
│   ├── _bootstrap.py
│   ├── yt_bulk.py
│   ├── yt_chart_bulk.py
│   ├── yt_config_show.py
│   ├── yt_download.py
│   ├── yt_footage.py
│   ├── yt_footage_add.py
│   ├── yt_footage_list.py
│   ├── yt_menu.py
│   ├── yt_merge.py
│   └── yt_scrape.py
│
├── tests/                      # Test suite (pytest)
│   ├── test_account_manager.py
│   ├── test_chart_bulk_cli.py
│   ├── test_chart_scraper.py
│   ├── test_cli_accounts_ui.py
│   ├── test_composer.py
│   ├── test_download_jobs.py
│   ├── test_download_ui.py
│   ├── test_downloader.py
│   ├── test_env.py
│   ├── test_input_parser.py
│   ├── test_interactive.py
│   ├── test_job_builders.py
│   ├── test_long_upload_guard.py
│   ├── test_metadata.py
│   ├── test_organizer.py
│   ├── test_paths.py
│   ├── test_sources.py
│   └── test_thumbnail.py
│
├── brainwave-rain/             # Scraping utilities (partial)
│   ├── download_epidemic.py
│   ├── scrape_playwright.py
│   ├── scraper_test.py
│   └── PLAN.md
│
└── docs/                       # Dokumentasi
    ├── structure.md            # ← file ini
    ├── structure.txt           # Tree dump
    └── plans/
```

### 🗃️ Asset (besar/binary) — di-ignore git

```
assets/                         # ~1.9 GB
├── audio/                      #   File audio sumber
├── footage/                    #   Video footage sumber
├── imports/                    #   File import
├── temp/                       #   Temp processing
├── thumbnail/                  #   Thumbnail images
└── video/                      #   Video sources

result/                         # ~16 GB
├── audio/                      #   Hasil download MP3
├── video/                      #   Hasil download MP4
├── render/                     #   Hasil merge/render
├── merged/                     #   File merge sementara
├── download-jobs/              #   Log job download
└── logs/                       #   Log render

input/                          # Daftar link (data, bukan kode)
*.mp4 / *.mkv / *.webm         # File media di root
```

### 🧹 Lainnya (ignored)

| Path | Alasan |
|------|--------|
| `.venv/` | Virtual environment |
| `env/` | Environment variables/secrets |
| `__pycache__/` | Python cache |
| `logs/` | Runtime logs |
| `bulk.log` | Log file |
| `.hermes/` | Agent konfigurasi |
| `hermes_conversation_*.json` | Riwayat obrolan |
| `https:/` | Folder sisa error |
| `.codex` | Agent state |
