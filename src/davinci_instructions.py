"""
DaVinci Resolve Instructions Generator
Generates step-by-step instructions using ONLY free DaVinci Resolve 19 features.
WARNING: Avoids all Studio-only features (Super Scale, Magic Mask, Neural Engine, etc.)
"""

import os
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent

# Free DaVinci Resolve 19 features (verified safe)
FREE_FEATURES = {
    'editing': ['Blade Edit (B)', 'Ripple Delete', 'Trim Mode', 'Slip', 'Slide', 'Rolling Edit'],
    'text': ['Text+ (basic)', 'Text+ Animations: Pop, Slide, Fade', 'Text Templates'],
    'color': ['Color Wheels', 'Curves', 'HSL Qualifiers', 'Scopes (Waveform, Vectorscope)', 'LUTs (built-in)'],
    'effects': ['Cross Dissolve', 'Dip to Color', 'Zoom In/Out', 'Pan & Scan', 'Crop', 'Basic Blur'],
    'audio': ['EQ', 'Compressor', 'Noise Reduction (basic)', 'Audio Ducking', 'Music Library (free)'],
    'exports': ['MP4 H.264', 'H.265/HEVC', 'ProRes (free)', 'Frame-by-frame export']
}

# Studio-only features to AVOID
PROHIBITED_FEATURES = [
    'Super Scale',
    'Magic Mask',
    'Neural Engine',
    'Face Recognition',
    'Grain',
    'Advanced Noise Reduction',
    'Fairlight FX',
    '8K Timeline Support',
    'Color Transform (ACES)'
]


class DavinciInstructions:
    """Generates viral video editing instructions using free DaVinci Resolve features."""

    def __init__(
        self,
        raw_footage_dir: Path = None,
        exports_dir: Path = None,
        thumbnails_dir: Path = None
    ):
        self.raw_footage_dir = raw_footage_dir or (PROJECT_ROOT / 'raw_footage')
        self.exports_dir = exports_dir or (PROJECT_ROOT / 'exports')
        self.thumbnails_dir = thumbnails_dir or (PROJECT_ROOT / 'thumbnails')
        self.instructions: List[str] = []

    def generate_main_video_instructions(
        self,
        video_title: str,
        niche: str,
        hook_type: str = "POV",
        target_duration_min: int = 10
    ) -> Dict[str, Any]:
        """
        Generate step-by-step instructions for main 8-15min YouTube video.
        Returns dict with instructions and metadata.
        """
        instructions = []
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        instructions.append(f"# VIRAL VIDEO EDIT - {video_title}")
        instructions.append(f"# Generated: {timestamp}")
        instructions.append(f"# Target Duration: {target_duration_min} minutes")
        instructions.append(f"# Niche: {niche}")
        instructions.append("")

        # === PRE-PROCESSING ===
        instructions.append("## STEP 1: PROJECT SETUP (Free Features)")
        instructions.append("1. Open DaVinci Resolve 19 (Free version)")
        instructions.append("2. Create NEW Project > Name: `viral_{timestamp}`")
        instructions.append("3. Set Timeline Resolution: 1920x1080 (HD)")
        instructions.append("4. Set Frame Rate: 30fps (or match source footage)")
        instructions.append("")

        # === IMPORT ===
        instructions.append("## STEP 2: IMPORT RAW FOOTAGE (Free Features)")
        instructions.append(f"1. Media Pool > Import Media > Select files from: {self.raw_footage_dir}")
        instructions.append("2. Right-click > `Sort Clips` > By Name or Date")
        instructions.append("3. Select all clips > `Create Timeline from Selected`")
        instructions.append("")

        # === HOOK (First 3 Seconds) ===
        instructions.append("## STEP 3: CREATE HOOK - FIRST 3 SECONDS (CRITICAL)")
        instructions.append(f"Hook Type: {hook_type}")
        instructions.append("1. Select first clip in timeline")
        instructions.append("2. Play and identify best visual moment (frame with emotion/reaction)")
        instructions.append("3. Position playhead at that frame")
        instructions.append("4. FREEZE FRAME: Playhead > Video > Freeze Frame > Insert")
        instructions.append("5. ADD ZOOM: Select frozen frame > Inspector > Transform > Scale: 120% > Add Keyframe")
        instructions.append("   - Keyframe at 0s: Scale 100%")
        instructions.append("   - Keyframe at 2.5s: Scale 120% (ease-in)")
        instructions.append("6. ADD TEXT+: Toolbox > Text+ > Type: HOOK TEXT IN CAPS")
        instructions.append("   - Font: Bold sans-serif (e.g., Montserrat Bold)")
        instructions.append("   - Size: 60-80pt")
        instructions.append("   - Animation: Text+ > Animator > Add > Pop")
        instructions.append("   - Position: Center, upper third (safe zone)")
        instructions.append("7. COLOR GRADE: Color Page > Selection + Luma Key > Lift/Gamma/Gain > Boost contrast")
        instructions.append("")

        # === CUTS EVERY 3-5 SECONDS ===
        instructions.append("## STEP 4: CUTS EVERY 3-5 SECONDS (Attention Span Rule)")
        instructions.append("1. Enable `Snap` in timeline (magnetic snapping)")
        instructions.append("2. Select Blade Edit tool (keyboard: B)")
        instructions.append("3. Cut every 3-5 seconds throughout timeline:")
        instructions.append("   - Cut on action beats (subject movement)")
        instructions.append("   - Cut on dialogue pauses")
        instructions.append("   - Cut before speaker finishes sentence")
        instructions.append("4. DELETE BORING PARTS: Select gap > Right-click > Ripple Delete")
        instructions.append("5. ADD TRANSITIONS: Between cuts > Right-click > Transition > Cross Dissolve (0.3-0.5s)")
        instructions.append("")

        # === TEXT OVERLAYS ===
        instructions.append("## STEP 5: TEXT+ OVERLAYS ON EVERY CUT (Engagement)")
        instructions.append("For each cut, add contextual text:")
        instructions.append("1. Toolbox > Text+ > Type caption/reaction")
        instructions.append("2. Style:")
        instructions.append("   - Font: Bold (Impact, Montserrat Black)")
        instructions.append("   - Color: White with black stroke (outlined)")
        instructions.append("   - Background: Semi-transparent black box")
        instructions.append("   - Animation: Pop, Slide, or Fade (Text+ > Animator)")
        instructions.append("3. Position: Safe zones - avoid bottom 15% (UI conflict)")
        instructions.append("4. Timing: Text appears 0.2s AFTER cut, stays 2-3s")
        instructions.append("")

        # === MUSIC & AUDIO ===
        instructions.append("## STEP 6: MUSIC SYNC (Free DaVinci Music Library)")
        instructions.append("1. Fairlight Page > Audio Library > Browse (Free Music)")
        instructions.append("2. Drag track to timeline > Position at start")
        instructions.append("3. MATCH BEATS:")
        instructions.append("   - Listen for beat drops/claps")
        instructions.append("   - Use Blade tool to trim music to land on beats")
        instructions.append("   - Cut video ON the beat")
        instructions.append("4. AUDIO MIX:")
        instructions.append("   - Lower music to -20dB (don't overpower voice)")
        instructions.append("   - EQ: Low-cut music at 200Hz")
        instructions.append("   - Compressor: Gentle 3:1 ratio if needed")
        instructions.append("5. VOICE CLARITY: EQ > Boost 2-4kHz for presence")
        instructions.append("")

        # === COLOR GRADE ===
        instructions.append("## STEP 7: COLOR GRADING (Free Tools)")
        instructions.append("1. Color Page > Select all clips (Ctrl+A)")
        instructions.append("2. APPLY PRESET: `Teal & Orange` or `Cinematic`")
        instructions.append("   - Click LUT icon > Browse > Resolve > Film > TealOrange")
        instructions.append("3. ADJUST:")
        instructions.append("   - Wheels: Lift shadows slightly blue, highlights warm")
        instructions.append("   - Curves: S-curve for contrast")
        instructions.append("   - Saturation: +10 to +20")
        instructions.append("4. SCOPES: Enable Waveform and Vectorscope")
        instructions.append("   - Keep skin tones on skin line")
        instructions.append("   - Exposure: Waveform avg ~50-70 IRE")
        instructions.append("")

        # === SPEED RAMPS ===
        instructions.append("## STEP 8: SPEED RAMPS (Free Speed Warp)")
        instructions.append("1. Identify climactic moment (best visual)")
        instructions.append("2. Select clip segment")
        instructions.append("3. Right-click > Change Speed > Speed Warp")
        instructions.append("4. Slow-mo: 50% speed for dramatic moments")
        instructions.append("5. Speed up: 150-200% for action sequences")
        instructions.append("6. Add fade-in/out on speed change points")
        instructions.append("")

        # === END SCREEN / CTA ===
        instructions.append("## STEP 9: END SCREEN & CTA")
        instructions.append("1. Last 10 seconds:")
        instructions.append("   - Text+: `LIKE & Subscribe for more!`")
        instructions.append("   - Animation: Pop effect")
        instructions.append("2. End card (manual, free):")
        instructions.append("   - Create title: `Watch Next`")
        instructions.append("   - Add thumbnail of next video")
        instructions.append("   - Link in YouTube Studio after upload")
        instructions.append("")

        # === EXPORT ===
        instructions.append("## STEP 10: EXPORT MAIN VIDEO (Free Export)")
        instructions.append("1. Deliver Page")
        instructions.append("2. Settings:")
        instructions.append("   - Format: MP4")
        instructions.append("   - Codec: H.264")
        instructions.append("   - Resolution: 1920x1080")
        instructions.append("   - Frame Rate: Match timeline")
        instructions.append("   - Quality: High (or Auto)")
        instructions.append("3. Output: {exports_dir}/main_video_{timestamp}.mp4".format(
            exports_dir=self.exports_dir, timestamp=timestamp))
        instructions.append("4. Add to Render Queue > Render All")
        instructions.append("")
        instructions.append("=" * 60)
        instructions.append("WARNING: Do NOT use Studio-only features!")
        instructions.append(f"Prohibited: {', '.join(PROHIBITED_FEATURES[:5])}...")
        instructions.append("=" * 60)

        return {
            'video_title': video_title,
            'timestamp': timestamp,
            'target_duration': target_duration_min,
            'hook_type': hook_type,
            'instructions': '\n'.join(instructions),
            'output_file': f"main_video_{timestamp}.mp4"
        }

    def generate_short_instructions(
        self,
        main_video_timestamp: str,
        niche: str,
        short_duration_sec: int = 60
    ) -> Dict[str, Any]:
        """Generate instructions for 9:16 Short from main video."""
        instructions = []

        instructions.append(f"# SHORT VIDEO INSTRUCTIONS")
        instructions.append(f"# Based on main video: {main_video_timestamp}")
        instructions.append(f"# Target: {short_duration_sec}s, 9:16 vertical")
        instructions.append("")

        instructions.append("## STEP 1: CREATE SHORT TIMELINE")
        instructions.append("1. New Timeline > Name: `short_{timestamp}`".format(
            timestamp=main_video_timestamp))
        instructions.append("2. Settings:")
        instructions.append("   - Resolution: 1080x1920 (9:16)")
        instructions.append("   - Frame Rate: 30fps or 60fps (for smooth)")
        instructions.append("")

        instructions.append("## STEP 2: SELECT BEST MOMENTS")
        instructions.append("1. Review main video timeline")
        instructions.append("2. Select 30-60 seconds of highest-energy content")
        instructions.append("3. Copy/paste to Short timeline")
        instructions.append("4. Cut to keep only the most engaging segments")
        instructions.append("")

        instructions.append("## STEP 3: CROP TO 9:16")
        instructions.append("1. Select clip > Inspector > Crop")
        instructions.append("2. Use `Zoom to Fill` to adapt 16:9 to 9:16")
        instructions.append("3. Reposition to keep subject in frame")
        instructions.append("4. Add subtle Ken Burns zoom if needed (free)")
        instructions.append("")

        instructions.append("## STEP 4: SHORT-SPECIFIC HOOK")
        instructions.append("First 1-2 seconds:")
        instructions.append("- HUGE text: `WAIT FOR THIS...` or `POV:...`")
        instructions.append("- Animation: Pop + Scale from 0 to 100%")
        instructions.append("- Background: Blur or high contrast")
        instructions.append("")

        instructions.append("## STEP 5: TEXT FOR SOUND-OFF")
        instructions.append("Since 85% watch on mute:")
        instructions.append("1. Add Text+ on every significant cut")
        instructions.append("2. Captions: Auto-caption via `Subtitle` tool (free)")
        instructions.append("3. Style: White text, black outline, all caps")
        instructions.append("4. Timing sync with dialogue")
        instructions.append("")

        instructions.append("## STEP 6: FAST PACING")
        instructions.append("- Cut every 1-3 seconds")
        instructions.append("- Use jump cuts (remove dead space)")
        instructions.append("- Music: Upbeat, trending audio")
        instructions.append("- Speed: Slightly faster than normal (1.05x)")
        instructions.append("")

        instructions.append("## STEP 7: EXPORT SHORT")
        instructions.append("Deliver Page:")
        instructions.append("- Format: MP4, Codec: H.264")
        instructions.append("- Resolution: 1080x1920")
        instructions.append("- Output: {exports_dir}/short_{timestamp}.mp4".format(
            exports_dir=self.exports_dir, timestamp=main_video_timestamp))
        instructions.append("")

        return {
            'based_on': main_video_timestamp,
            'duration': short_duration_sec,
            'resolution': '1080x1920',
            'instructions': '\n'.join(instructions),
            'output_file': f"short_{main_video_timestamp}.mp4"
        }

    def generate_thumbnail_instructions(
        self,
        video_timestamp: str,
        text: str
    ) -> Dict[str, Any]:
        """Generate instructions for creating clickable thumbnail."""
        instructions = []

        instructions.append("# THUMBNAIL CREATION INSTRUCTIONS")
        instructions.append(f"# Video timestamp: {video_timestamp}")
        instructions.append("")

        instructions.append("## STEP 1: EXTRACT BEST FRAME")
        instructions.append("1. Open main video in Cut page")
        instructions.append("2. Find frame with: strong emotion, clear subject, action")
        instructions.append("3. Playhead on that frame > `Grab Still` (Alt+S)")
        instructions.append("4. Gallery > Right-click still > `New Timeline from Still`")
        instructions.append("")

        instructions.append("## STEP 2: THUMBNAIL EDITING")
        instructions.append("1. Edit Page > Open thumbnail timeline")
        instructions.append("2. Color Grade:")
        instructions.append("   - Lift shadows (make darker)")
        instructions.append("   - Boost saturation +30%")
        instructions.append("   - Add contrast curve")
        instructions.append("3. Crop: 16:9 aspect, tight on subject")
        instructions.append("")

        instructions.append("## STEP 3: TEXT+ OVERLAY")
        instructions.append(f"Text: {text}")
        instructions.append("1. Text+ > Type in CAPS")
        instructions.append("2. Font: BLACK + WHITE stroke (readable)")
        instructions.append("3. Position: Top or bottom third")
        instructions.append("4. Style: Bold Impact font if available")
        instructions.append("5. Add arrow or circle highlight on subject")
        instructions.append("")

        instructions.append("## STEP 4: EXPORT")
        instructions.append("1. Deliver > PNG or JPEG")
        instructions.append("2. Resolution: 1280x720 (YouTube standard)")
        instructions.append("3. Quality: 100%")
        instructions.append("4. Output: {thumbnails_dir}/thumb_{timestamp}.jpg".format(
            thumbnails_dir=self.thumbnails_dir, timestamp=video_timestamp))
        instructions.append("")

        return {
            'timestamp': video_timestamp,
            'text': text,
            'instructions': '\n'.join(instructions),
            'output_file': f"thumb_{video_timestamp}.jpg"
        }

    def get_free_features_summary(self) -> Dict[str, List[str]]:
        """Return summary of verified free features."""
        return FREE_FEATURES

    def warn_prohibited_features(self) -> str:
        """Return warning about prohibited features."""
        warning = "=" * 60 + "\n"
        warning += "⚠️  WARNING: STUDIO-ONLY FEATURES (DO NOT USE)\n"
        warning += "=" * 60 + "\n"
        for feature in PROHIBITED_FEATURES:
            warning += f"❌ {feature}\n"
        warning += "=" * 60 + "\n"
        warning += "Using these features may cause watermark or license issues.\n"
        warning += "Stick to free features listed in FREE_FEATURES.\n"
        return warning


def generate_instructions(
    video_title: str,
    niche: str,
    hook_type: str = "POV",
    target_duration: int = 10
) -> Dict[str, Any]:
    """Factory function to generate all instructions."""
    generator = DavinciInstructions()
    return {
        'main_video': generator.generate_main_video_instructions(
            video_title, niche, hook_type, target_duration
        ),
        'short': generator.generate_short_instructions(
            datetime.now().strftime('%Y%m%d_%H%M%S'), niche
        ),
        'thumbnail': generator.generate_thumbnail_instructions(
            datetime.now().strftime('%Y%m%d_%H%M%S'),
            "TAP TO WATCH"
        ),
        'free_features': generator.get_free_features_summary(),
        'warning': generator.warn_prohibited_features()
    }