# Sync Offset Calc Skill

Calculates A/V sync offset between video and audio tracks using cross-correlation.
Outputs frame-accurate offset for remuxing.

## CLI Usage

```bash
python -m engine.skills.sync_offset_calc.cli --help
python -m engine.skills.sync_offset_calc.cli --video render.mp4 --audio master.wav --output offset.json
```

The command compares the audio in the video with the reference track.
A positive `offsetSeconds` means the video's audio arrives later
(`audio_late`). A negative value gives `video_late`, and zero gives
`aligned`. `offsetFrames` assumes 60 fps.

Use `--max-offset 0.1` to accept drift up to 100 ms in either direction
(default 2 seconds). If the strongest match is outside the limit, the
command reports the measured drift on stderr and exits with status 1
without writing an offset. Empty or silent tracks also fail cleanly.