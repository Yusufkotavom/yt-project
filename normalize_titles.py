import os
import json
import shutil

base_path = "/home/kotacom/yt-project/result/render"
mappings = {
    "🔥 MERGE-20260415-172537 VOL 1 - Tipe-X, Ungu": "🔥 LAGU INDONESIA TAHUN 2000AN TERBAIK VOL 10 - Tipe-X, Ungu",
    "🔥 MERGE-20260415-172537 VOL 2 - T2, Hijau Daun": "🔥 LAGU INDONESIA TAHUN 2000AN TERBAIK VOL 11 - T2, Hijau Daun",
    "🔥 MERGE-20260415-172537 VOL 3 - SAMSONS, Armada": "🔥 LAGU INDONESIA TAHUN 2000AN TERBAIK VOL 12 - SAMSONS, Armada",
    "🔥 MERGE-20260415-172537 VOL 4 - The Rock, Kotak": "🔥 LAGU INDONESIA TAHUN 2000AN TERBAIK VOL 13 - The Rock, Kotak"
}

for old_dir_name, new_dir_name in mappings.items():
    old_dir_path = os.path.join(base_path, old_dir_name)
    new_dir_path = os.path.join(base_path, new_dir_name)
    
    if os.path.exists(old_dir_path):
        # 1. Rename files inside
        for filename in os.listdir(old_dir_path):
            if old_dir_name in filename:
                new_filename = filename.replace(old_dir_name, new_dir_name)
                os.rename(os.path.join(old_dir_path, filename), os.path.join(old_dir_path, new_filename))
        
        # 2. Update JSON content
        json_file = os.path.join(old_dir_path, new_dir_name + ".json")
        if os.path.exists(json_file):
            with open(json_file, 'r') as f:
                data = json.load(f)
            
            data['title'] = new_dir_name
            data['alternatives'] = [
                f"🎧 {new_dir_name.replace('🔥', 'Playlist Full')}",
                f"🔥 {new_dir_name.replace('🔥', 'Lagu Pilihan')}",
                f"🎵 {new_dir_name.replace('🔥', 'Full Mix')}"
            ]
            
            with open(json_file, 'w') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        
        # 3. Rename Directory
        os.rename(old_dir_path, new_dir_path)
        print(f"Normalized: {old_dir_name} -> {new_dir_name}")
