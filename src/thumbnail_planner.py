"""
Thumbnail Planner - Visual Strategy for YouTube Viral Bot
Generates thumbnail concepts, color palettes, text overlays, and editing instructions
using free tools (Canva, GIMP, Photopea).
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
EXPORTS_DIR = PROJECT_ROOT / "exports"
THUMBNAILS_DIR = PROJECT_ROOT / "thumbnails"


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------

@dataclass
class TextOverlay:
    """A text overlay option for a thumbnail."""
    text: str
    font: str
    color: str
    position: str
    style: str  # e.g. "all_caps", "title_case", "bold_outline"


@dataclass
class ThumbnailConcept:
    """Complete thumbnail concept with all planning details."""
    topic: str
    niche: str
    mood: str
    composition_description: str
    subject_description: str
    background_treatment: str
    color_palette: Dict[str, Dict[str, str]]  # {"primary": {"hex": "#FF4444", "name": "Red"}, ...}
    text_options: List[TextOverlay]
    accent_elements: List[str]
    step_by_step_instructions: str
    ab_variations: List[Dict[str, str]]


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MOOD_PALETTES = {
    "excitement": {
        "primary": {"hex": "#FF4444", "name": "Vibrant Red"},
        "secondary": {"hex": "#FFD700", "name": "Gold"},
        "accent": {"hex": "#FFFFFF", "name": "White"},
    },
    "shock": {
        "primary": {"hex": "#000000", "name": "Black"},
        "secondary": {"hex": "#FF0000", "name": "Pure Red"},
        "accent": {"hex": "#FFFF00", "name": "Yellow"},
    },
    "curiosity": {
        "primary": {"hex": "#4169E1", "name": "Royal Blue"},
        "secondary": {"hex": "#FFD700", "name": "Gold"},
        "accent": {"hex": "#FFFFFF", "name": "White"},
    },
    "calm": {
        "primary": {"hex": "#2E8B57", "name": "Sea Green"},
        "secondary": {"hex": "#87CEEB", "name": "Sky Blue"},
        "accent": {"hex": "#FFFFFF", "name": "White"},
    },
    "luxury": {
        "primary": {"hex": "#000000", "name": "Black"},
        "secondary": {"hex": "#FFD700", "name": "Gold"},
        "accent": {"hex": "#C0C0C0", "name": "Silver"},
    },
}

NICHE_COMPOSITIONS = {
    "gaming": {
        "layout": "Split screen or centered reaction face with game screenshot background",
        "subject": "Gamer with exaggerated reaction face (shock, excitement, concentration)",
        "background": "Game screenshot or gameplay footage, slightly blurred behind subject",
        "accents": ["Rank/level number overlay", "Arrow pointing to key element", "Controller icon"],
    },
    "tech": {
        "layout": "Product centered with comparison arrows left and right",
        "subject": "Tech product (phone, laptop, gadget) at slight angle, lit dramatically",
        "background": "Clean gradient (dark to primary color) or desk setup blur",
        "accents": ["Spec numbers overlay", "Checkmark/X comparison", "Price tag highlight"],
    },
    "finance": {
        "layout": "Person on left third, chart/graph on right third",
        "subject": "Confident person with money or pointing at upward graph",
        "background": "Dark background with green (profit) or red (loss) accent lighting",
        "accents": ["Dollar amount overlay", "Upward arrow", "Graph going up"],
    },
    "lifestyle": {
        "layout": "Person in center or left third in aspirational setting",
        "subject": "Person in action (cooking, exercising, traveling) with clear emotion",
        "background": "Natural setting or aspirational environment, slightly desaturated",
        "accents": ["Location text", "Time overlay", "Lifestyle icon"],
    },
    "education": {
        "layout": "Diagram or visual on left, question mark or number on right",
        "subject": "Teacher/presenter with whiteboard or visual explanation",
        "background": "Clean white or light gradient background",
        "accents": ["Numbered list preview", "Question mark", "Lightbulb icon", "Circled key term"],
    },
}

HOOK_MOOD_MAP = {
    "POV": "curiosity",
    "WAIT": "curiosity",
    "STOP": "shock",
    "LIST": "excitement",
    "TRANSFORMATION": "excitement",
    "QUESTION": "curiosity",
    "CONTROVERSY": "shock",
}

FONT_RECOMMENDATIONS = ["Impact", "Montserrat Black", "Bebas Neue", "Oswald Bold", "Anton"]


# ---------------------------------------------------------------------------
# ThumbnailPlanner
# ---------------------------------------------------------------------------

class ThumbnailPlanner:
    """Plans thumbnail concepts and visual strategy for YouTube videos."""

    NICHES = ["gaming", "tech", "finance", "lifestyle", "education"]

    def __init__(self, ai_client=None, ai_provider=None):
        self._ai = ai_client or ai_provider

    def _get_ai(self):
        if self._ai is None:
            try:
                from ai_integration import get_ai_client
                ai = get_ai_client()
                if ai.available:
                    self._ai = ai
            except ImportError:
                pass
        return self._ai

    def plan_thumbnail(
        self,
        topic: str,
        niche: str = "lifestyle",
        title: str = "",
        hook_type: str = "POV",
    ) -> ThumbnailConcept:
        """Generate a complete thumbnail concept."""

        # Try AI generation first
        ai = self._get_ai()
        if ai:
            from ai_integration import PromptTemplates
            prompt = PromptTemplates.thumbnail_prompt(title or topic, topic, niche)
            ai_concept = ai.generate(prompt, system=PromptTemplates.THUMBNAIL_SYSTEM)
            if ai_concept:
                logger.info("AI thumbnail concept generated (%d chars)", len(ai_concept))
                return self._parse_ai_thumbnail(ai_concept, topic, niche, title, hook_type)

        # Fallback: template-based generation
        mood = self._determine_mood(niche, hook_type)
        palette = self._generate_color_palette(mood)
        composition = self._generate_composition(niche, hook_type)
        niche_info = NICHE_COMPOSITIONS.get(niche, NICHE_COMPOSITIONS["lifestyle"])
        text_options = self._generate_text_options(topic, title)
        instructions = self._generate_editing_instructions(niche, mood, palette)
        variations = self._generate_ab_variations(niche, mood, topic, title)

        return ThumbnailConcept(
            topic=topic,
            niche=niche,
            mood=mood,
            composition_description=composition,
            subject_description=niche_info["subject"],
            background_treatment=niche_info["background"],
            color_palette=palette,
            text_options=text_options,
            accent_elements=niche_info["accents"],
            step_by_step_instructions=instructions,
            ab_variations=variations,
        )

    def _determine_mood(self, niche: str, hook_type: str) -> str:
        """Determine thumbnail mood from niche and hook type."""
        return HOOK_MOOD_MAP.get(hook_type, "curiosity")

    def _generate_color_palette(self, mood: str) -> Dict[str, Dict[str, str]]:
        """Get color palette for the given mood."""
        return MOOD_PALETTES.get(mood, MOOD_PALETTES["curiosity"])

    def _generate_composition(self, niche: str, hook_type: str) -> str:
        """Generate composition description."""
        info = NICHE_COMPOSITIONS.get(niche, NICHE_COMPOSITIONS["lifestyle"])
        return (
            f"Layout: {info['layout']}\n"
            f"Rule of thirds: Subject in left or center third.\n"
            f"Eyes aligned with top third line.\n"
            f"Maximum 3 elements total (subject + text + accent).\n"
            f"High contrast between foreground subject and background."
        )

    def _generate_text_options(self, topic: str, title: str) -> List[TextOverlay]:
        """Generate 3 text overlay options (2-4 words each, all caps)."""
        # Extract key words from topic/title
        words = (topic + " " + title).split()
        key_words = [w for w in words if len(w) > 3][:4]

        options = [
            TextOverlay(
                text="THIS CHANGES EVERYTHING",
                font="Montserrat Black",
                color="#FFFFFF",
                position="bottom-left third",
                style="all_caps_with_black_outline",
            ),
            TextOverlay(
                text="YOU NEED THIS",
                font="Impact",
                color="#FFD700",
                position="top-right third",
                style="all_caps_bold",
            ),
            TextOverlay(
                text="WATCH NOW" if not key_words else " ".join(key_words[:3]).upper(),
                font="Bebas Neue",
                color="#FFFFFF",
                position="center-bottom",
                style="all_caps_with_drop_shadow",
            ),
        ]
        return options

    def _generate_editing_instructions(
        self, niche: str, mood: str, palette: Dict[str, Dict[str, str]]
    ) -> str:
        """Generate step-by-step instructions for free tools."""
        primary = palette["primary"]
        secondary = palette["secondary"]
        accent = palette["accent"]

        return f"""=== CANVA (Free) ===
1. Go to canva.com > Create Design > Custom Size: 1280 x 720 px
2. Set background to {primary['name']} ({primary['hex']})
3. Upload or find a stock image for your subject
4. Place subject on left third of canvas
5. Add text: Select Text > Add Heading > Type in CAPS
   - Font: Montserrat Black or Impact
   - Color: {accent['name']} ({accent['hex']})
   - Size: 80-120pt
   - Add stroke/outline: {secondary['name']} ({secondary['hex']}), 3-4px
6. Position text in bottom-left or top-right third
7. Add accent elements (arrows, circles) from Elements > Shapes
   - Color: {secondary['name']} ({secondary['hex']})
8. Export as PNG, quality 100%

=== GIMP (Free) ===
1. File > New > Width: 1280, Height: 720, Resolution: 72
2. Bucket Fill background with {primary['hex']}
3. File > Open as Layers > select your subject image
4. Scale subject (Layer > Scale Layer) to fit left third
5. Text Tool (T):
   - Font: Sans Bold or Impact
   - Size: 80-120px
   - Color: {accent['hex']}
   - Filters > Light and Shadow > Drop Shadow for outline effect
6. Position text using Move Tool (M) in bottom-left area
7. Ellipse Select Tool for circle accents, fill with {secondary['hex']}
8. File > Export As > thumbnail.png

=== PHOTOPEA (Free, Browser) ===
1. Go to photopea.com > New Project > 1280 x 720 px
2. Paint Bucket (G) > fill background with {primary['hex']}
3. File > Open & Place > select subject image
4. Resize/position subject on left third
5. Type Tool (T):
   - Font: Impact or Montserrat
   - Size: 80-120px
   - Color: {accent['hex']}
   - Add Layer Style > Stroke > Color: {secondary['hex']}, Size: 3px
6. Position text in safe zone (not bottom-right)
7. Use Shape Tool for arrows/circles in {secondary['hex']}
8. File > Export As > PNG
"""

    def _parse_ai_thumbnail(self, ai_text: str, topic: str, niche: str, title: str, hook_type: str) -> ThumbnailConcept:
        """Parse AI-generated thumbnail concept into ThumbnailConcept."""
        import re as _re

        mood = self._determine_mood(niche, hook_type)
        palette = self._generate_color_palette(mood)

        # Extract text overlay suggestions
        text_options = []
        text_matches = _re.findall(r"(?:text|overlay)[:\s]+[\"']?([A-Z][A-Z\s]{2,30})[\"']?", ai_text, _re.IGNORECASE)
        if not text_matches:
            text_matches = [title.upper()[:30] if title else topic.upper()[:20]]

        for i, txt in enumerate(text_matches[:3]):
            colors = ["#FFFFFF", "#FFD700", "#FF4444"]
            fonts = ["Montserrat Black", "Impact", "Bebas Neue"]
            positions = ["bottom-left third", "top-right third", "center-bottom"]
            text_options.append(TextOverlay(
                text=txt.strip().upper(),
                font=fonts[i % len(fonts)],
                color=colors[i % len(colors)],
                position=positions[i % len(positions)],
                style="all_caps_with_black_outline",
            ))

        # Extract composition
        comp_match = _re.search(r"(?:composition|layout)[:\s]*(.+?)(?:\n\d+\.|\n\*\*|\n#{1,3}|\nColor|\nText)", ai_text, _re.DOTALL | _re.IGNORECASE)
        composition = comp_match.group(1).strip() if comp_match else f"Subject centered with {mood} energy, text on opposite side"

        # Extract step-by-step instructions
        instr_match = _re.search(r"(?:step[- ]by[- ]step|instructions?)[:\s]*(.+?)(?:\n#{1,3}|\n\*\*[A-Z]|\Z)", ai_text, _re.DOTALL | _re.IGNORECASE)
        instructions = instr_match.group(1).strip() if instr_match else self._generate_editing_instructions(niche, mood, palette)

        # Extract A/B variations
        variations = []
        ab_match = _re.findall(r"(?:variation|variant|version)\s*[AB\d]?[:\s]*(.+?)(?:\n|$)", ai_text, _re.IGNORECASE)
        for var in ab_match[:2]:
            variations.append({"concept": var.strip(), "rationale": "AI-suggested variation"})
        if not variations:
            variations = [
                {"concept": f"Close-up reaction face + {topic} text", "rationale": "Emotion-focused"},
                {"concept": f"Split screen before/after with {topic}", "rationale": "Transformation hook"},
            ]

        niche_info = NICHE_COMPOSITIONS.get(niche, NICHE_COMPOSITIONS["lifestyle"])

        return ThumbnailConcept(
            topic=topic,
            niche=niche,
            mood=mood,
            composition_description=composition,
            subject_description=niche_info["subject"],
            background_treatment=niche_info["background"],
            color_palette=palette,
            text_options=text_options,
            accent_elements=niche_info["accents"],
            step_by_step_instructions=instructions,
            ab_variations=variations,
        )

    def _generate_ab_variations(
        self, niche: str, mood: str, topic: str, title: str
    ) -> List[Dict[str, str]]:
        """Generate 2 A/B test variations."""
        return [
            {
                "variation": "A",
                "description": (
                    f"Primary concept: Subject on left, text overlay in {mood} mood. "
                    f"Bold {MOOD_PALETTES[mood]['primary']['name']} background, "
                    f"white text with colored outline."
                ),
                "text": "THIS CHANGES EVERYTHING",
                "background_color": MOOD_PALETTES[mood]["primary"]["hex"],
            },
            {
                "variation": "B",
                "description": (
                    f"Alternative: Close-up face/reaction centered, minimal text. "
                    f"High contrast, {MOOD_PALETTES[mood]['secondary']['name']} accent on subject. "
                    f"Text in top-right corner only."
                ),
                "text": "YOU WON'T BELIEVE THIS",
                "background_color": MOOD_PALETTES[mood]["secondary"]["hex"],
            },
        ]

    def export_thumbnail_plan(self, concept: ThumbnailConcept) -> str:
        """Export formatted thumbnail plan to file and return the text."""
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = EXPORTS_DIR / f"thumbnail_{timestamp}.txt"

        lines = []
        lines.append("=" * 60)
        lines.append("THUMBNAIL PLAN")
        lines.append("=" * 60)
        lines.append(f"Topic: {concept.topic}")
        lines.append(f"Niche: {concept.niche}")
        lines.append(f"Mood: {concept.mood}")
        lines.append("")

        lines.append("=== COMPOSITION ===")
        lines.append(concept.composition_description)
        lines.append("")

        lines.append("=== SUBJECT ===")
        lines.append(concept.subject_description)
        lines.append("")

        lines.append("=== BACKGROUND ===")
        lines.append(concept.background_treatment)
        lines.append("")

        lines.append("=== COLOR PALETTE ===")
        for role, info in concept.color_palette.items():
            lines.append(f"  {role.title()}: {info['hex']} ({info['name']})")
        lines.append("")

        lines.append("=== TEXT OVERLAY OPTIONS ===")
        for i, opt in enumerate(concept.text_options, 1):
            lines.append(f"  {i}. \"{opt.text}\"")
            lines.append(f"     Font: {opt.font} | Color: {opt.color}")
            lines.append(f"     Position: {opt.position} | Style: {opt.style}")
        lines.append("")

        lines.append("=== ACCENT ELEMENTS ===")
        for elem in concept.accent_elements:
            lines.append(f"  - {elem}")
        lines.append("")

        lines.append("=== STEP-BY-STEP INSTRUCTIONS ===")
        lines.append(concept.step_by_step_instructions)

        lines.append("=== A/B TEST VARIATIONS ===")
        for var in concept.ab_variations:
            lines.append(f"  Variation {var['variation']}: {var['description']}")
            lines.append(f"    Text: \"{var['text']}\"")
            lines.append(f"    Background: {var['background_color']}")
            lines.append("")

        content = "\n".join(lines)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"Thumbnail plan saved to: {filepath}")
        return content


# ---------------------------------------------------------------------------
# Module-level integration function
# ---------------------------------------------------------------------------

def plan_thumbnail(
    topic: str,
    niche: str = "lifestyle",
    title: str = "",
    hook_type: str = "POV",
    ai_provider=None,
) -> Dict[str, Any]:
    """
    Generate a thumbnail plan. Returns a dict for pipeline integration.

    Args:
        topic: Video topic
        niche: Content niche (gaming, tech, finance, lifestyle, education)
        title: Video title (for text overlay ideas)
        hook_type: Hook type (POV, WAIT, STOP, LIST, etc.)
        ai_provider: Optional AI provider for generation

    Returns:
        Dict with concept details, color palette, text options, instructions, variations.
    """
    planner = ThumbnailPlanner(ai_client=ai_provider)
    concept = planner.plan_thumbnail(topic, niche, title, hook_type)
    plan_text = planner.export_thumbnail_plan(concept)

    return {
        "topic": concept.topic,
        "niche": concept.niche,
        "mood": concept.mood,
        "composition": concept.composition_description,
        "subject": concept.subject_description,
        "background": concept.background_treatment,
        "color_palette": concept.color_palette,
        "text_options": [asdict(t) for t in concept.text_options],
        "accent_elements": concept.accent_elements,
        "instructions": concept.step_by_step_instructions,
        "variations": concept.ab_variations,
        "plan_text": plan_text,
    }


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Thumbnail Planner for YouTube Viral Bot")
    parser.add_argument("--topic", type=str, required=True, help="Video topic")
    parser.add_argument("--niche", type=str, default="lifestyle", help="Content niche")
    parser.add_argument("--title", type=str, default="", help="Video title")
    parser.add_argument("--hook", type=str, default="POV", help="Hook type")
    args = parser.parse_args()

    result = plan_thumbnail(args.topic, args.niche, args.title, args.hook)
    print(result["plan_text"])
