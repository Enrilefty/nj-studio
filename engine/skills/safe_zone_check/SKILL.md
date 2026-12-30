# Safe Zone Check Skill

Validates that all critical content (headlines, hooks, CTAs, captions) falls within platform safe zones:
- 9:16 (Reels/Shorts/TikTok): y=180–1640 (hard), y=200–1620 (recommended)
- 16:9 (YouTube): y=90–990 (hard)
- 4:5 (LinkedIn): y=180–1260 (hard)
- 1:1 (Ads): y=270–810 (hard)

For 1080×1920 regions with `x`, `y`, `width` and `height`, the checker compares the box edges to the vertical limits above. It also reserves the last 151 columns for the icons shown by `SafeZoneOverlay`. A box ending at `x + width = 929` fits because its last pixel is 928. The built-in sampler currently supplies only a vertical estimate, so those samples still use the vertical center and cannot detect right-edge overlap.

## CLI Usage

```bash
python -m engine.skills.safe_zone_check.cli --help
python -m engine.skills.safe_zone_check.cli --input render.mp4 --aspect 9:16 --check-captions --output report.json
```