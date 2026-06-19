import subprocess
import sys
from pathlib import Path
import os

def download_epidemic(url: str, output_dir: str = "assets/audio/epidemic/default"):
    """
    Downloads an Epidemic Sound track using yt-dlp.
    Requires yt-dlp installed in the project virtual environment.
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    
    # Locate yt-dlp in the .venv
    yt_dlp_path = Path(".venv/bin/yt-dlp")
    if not yt_dlp_path.exists():
        yt_dlp_path = "yt-dlp" # Fallback to global
    
    cmd = [
        str(yt_dlp_path),
        "-x",
        "--audio-format", "mp3",
        "--cookies", "env/www.epidemicsound.com_cookies.txt",
        url,
        "-o", f"{output_dir}/%(title)s.%(ext)s"
    ]
    
    print(f"Downloading: {url} ...")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"Success! Saved to {output_dir}")
        else:
            print(f"Error: {result.stderr}")
    except Exception as e:
        print(f"Failed to run download command: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python download_epidemic.py <URL or FILE>")
        # Example URL from user
        url = "https://www.epidemicsound.com/sound-effects/tracks/baebc7f5-c9bd-40a5-aab9-263194d0d307/"
        download_epidemic(url)
    else:
        target = sys.argv[1]
        if os.path.isfile(target):
            with open(target, 'r') as f:
                urls = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            print(f"Found {len(urls)} URLs in {target}. Starting bulk download...")
            for url in urls:
                download_epidemic(url)
            print("Bulk download finished.")
        else:
            download_epidemic(target)
