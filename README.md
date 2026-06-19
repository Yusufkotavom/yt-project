# yt-project

CLI Python untuk:
- download YouTube MP3/MP4 single atau bulk
- input dari `input/link-yt.txt` atau langsung dari command line
- mode hybrid: interaktif kalau mau, flag kalau cepat
- menata hasil ke folder terstruktur
- menambahkan footage manual/scripted
- membuat video 1080p dari audio + footage

## Struktur folder

```text
input/
  link-yt.txt
assets/
  audio/
  footage/
  imports/
  temp/
result/
  audio/
  video/
  render/
```

Catatan output MP3 bulk:
- hasil masuk ke `result/audio/<nama-job>/`
- file MP3 ada langsung di folder job itu, bukan di subfolder per-item
- penomoran tetap rapi: `01 - ...`, `02 - ...`

## Jalankan

Dari repo root:

```bash
python3 -m yt_project
```

Atau setelah install editable:

```bash
python3 -m pip install -e .
yt
```

## Mode pakai

### Interaktif

```bash
python3 -m yt_project
# atau
yt interactive
```

Lalu pilih menu:
- download single
- bulk download
- add footage
- merge audio + footage
- show config

### Hybrid / cepat

```bash
yt download "keyword atau url" --format mp3
yt bulk --file input/link-yt.txt --format mp3
yt scrape https://kworb.net/youtube/trending.html --output input/link-yt.txt
yt scrape https://kworb.net/spotify/country/global_daily.html https://tophit.com/chart/top/spotify/hits/global/decade --output input/link-yt-scraped.txt
yt footage add /path/to/footage/*.mp4
yt video merge --audio-folder assets/audio --footage-folder assets/footage --output result/render/final.mp4
```

Kalau mau progres bulk dikirim ke Discord, set env atau isi `env/yt-project.env`:
- `DISCORD_BOT_TOKEN`
- `DISCORD_CHANNEL_ID`

Atau alias lama:
- `HERMES_DISCORD_BOT_TOKEN`
- `HERMES_DISCORD_CHANNEL_ID`

Loader juga akan membaca `~/.hermes/.env` kalau ada.

## Catatan workflow

- MP3 bulk akan masuk ke folder batch dengan penomoran `01`, `02`, dst.
- MP4/video dipisah per batch/source type.
- `input/link-yt.txt` mendukung URL, playlist, channel, atau keyword per baris.
- Output final selalu ditaruh di `result/`.
- Folder kerja utama disarankan tetap di disk lokal, bukan rclone mount, agar file kecil banyak tetap cepat.
