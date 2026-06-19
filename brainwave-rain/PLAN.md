# Asset Plan: Brainwave Rain

Project for creating relaxing videos combining brainwave frequencies with rain sounds and high-quality footage.

## 1. Audio Assets (Epidemic Sound)

| Type | Target Keywords | Purpose |
|------|-----------------|---------|
| **Brainwave** | "Binaural Beats", "Alpha Waves", "Theta Waves", "Delta Waves", "Isochronic Tones" | Cognitive enhancement, relaxation, or deep sleep induction. |
| **Rain Sound** | "Heavy Rain", "Rain on Window", "Thunderstorm", "Soft Rain", "Tropical Rain" | Ambient background noise to blend with brainwaves. |
| **Footage Sound**| "Nature Ambience", "Wind in Trees", "River Flow" | Additional layers to match the visual footage. |

## 2. Visual Assets (Footage)

| Category | Description | Source |
|----------|-------------|--------|
| **Rainy Scenery** | Close-ups of raindrops, rain on leaves, street in rain. | assets/footage |
| **Nature** | Misty forests, calm lakes, flowing rivers. | assets/footage |
| **Abstract** | Slow-moving particles, fluid simulations, soft bokeh. | assets/footage |

## 3. Implementation Steps

1. **API Setup**: Ensure Epidemic Sound API key is configured in `env/yt-project.env`.
2. **Download**: Use the (to be implemented) Epidemic downloader or manual import to `assets/audio/brainwave-rain/`.
3. **Merge**: Combine tracks using `scripts/yt_merge.py` or similar tool.
4. **Final Render**: Produce 1080p video with the combined audio and selected footage.

## Note on API Key
Epidemic Sound API key is required for automated downloads.
Currently, this project uses `yt-dlp` for YouTube. Epidemic Sound integration needs to be added to `src/yt_project/downloader.py`.
