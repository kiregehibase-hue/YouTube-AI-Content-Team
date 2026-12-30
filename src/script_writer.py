"""
Script Writer Module
Generates high-retention YouTube scripts with structured hooks, pattern interrupts,
CTA placements, and editing cues. Supports both long-form (8-15 min) and short-form
(30-60 sec) scripts.

Usage:
    from script_writer import ScriptWriter

    writer = ScriptWriter()
    result = writer.write_script("budgeting tips", "finance", duration_min=10, hook_type="POV")
    writer.export_script(result)
"""

import logging
import random
import re
import textwrap
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
EXPORTS_DIR = PROJECT_ROOT / "exports"
WORDS_PER_MINUTE = 150


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class ScriptSection:
    name: str
    start_seconds: int
    end_seconds: int
    content: str
    editing_cues: List[str] = field(default_factory=list)


@dataclass
class CTAPlacement:
    label: str
    percent_mark: float
    timestamp_seconds: int
    text: str
    cta_type: str  # "soft", "mid", "hard"


@dataclass
class ScriptResult:
    script_text: str
    hook: str
    word_count: int
    target_word_count: int
    editing_cues: List[str]
    metadata: Dict[str, Any]
    cta_placements: List[CTAPlacement]
    sections: List[ScriptSection]


# ---------------------------------------------------------------------------
# Hook templates
# ---------------------------------------------------------------------------

HOOK_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "POV": {
        "label": "POV (immersion)",
        "patterns": [
            "POV: {scenario}",
            "POV: you just discovered {scenario}",
            "POV: you finally understand {scenario}",
        ],
        "scenarios": {
            "gaming": "you find a game-breaking exploit nobody's talking about",
            "tech": "you realize your phone has a feature you've been ignoring for years",
            "finance": "you see your bank account actually growing for the first time",
            "lifestyle": "your morning routine actually makes you excited to wake up",
            "education": "everything you thought you knew about {topic} was wrong",
        },
    },
    "WAIT": {
        "label": "Wait (curiosity gap)",
        "patterns": [
            "Wait for it... just wait until you see what happens next.",
            "Wait until you see this... I still can't believe it.",
            "Wait... watch this all the way through. Trust me.",
        ],
    },
    "STOP": {
        "label": "Stop scrolling (urgency)",
        "patterns": [
            "Stop scrolling! You need to see this before it's too late.",
            "Stop! Put everything down and watch this right now.",
            "Stop scrolling this second. What I'm about to show you could change everything.",
        ],
    },
    "LIST": {
        "label": "List (value promise)",
        "patterns": [
            "{count} things that will completely change how you think about {topic}.",
            "{count} things about {topic} that nobody is telling you.",
            "Here are {count} things I wish I knew about {topic} years ago.",
        ],
    },
    "TRANSFORMATION": {
        "label": "Transformation (aspiration)",
        "patterns": [
            "I went from {bad_state} to {good_state} in just {timeframe}, and here's exactly how.",
            "{timeframe} ago I was {bad_state}. Now? {good_state}. This is what changed.",
            "In just {timeframe}, I went from {bad_state} to {good_state}. And it was simpler than you think.",
        ],
        "states": {
            "gaming": {"bad": "being stuck in bronze", "good": "hitting diamond rank", "time": "3 months"},
            "tech": {"bad": "overwhelmed by tech", "good": "running a full smart home", "time": "2 weeks"},
            "finance": {"bad": "living paycheck to paycheck", "good": "saving 40% of my income", "time": "6 months"},
            "lifestyle": {"bad": "burned out and exhausted", "good": "waking up with real energy", "time": "30 days"},
            "education": {"bad": "failing exams", "good": "acing every test", "time": "one semester"},
        },
    },
    "QUESTION": {
        "label": "Question (engagement)",
        "patterns": [
            "Did you know that {fact}?",
            "What if I told you {fact}?",
            "Have you ever wondered why {fact}?",
        ],
    },
    "CONTROVERSY": {
        "label": "Controversy (debate trigger)",
        "patterns": [
            "Unpopular opinion: {claim}",
            "Hot take: {claim}. And I can prove it.",
            "I don't care who disagrees. {claim}.",
        ],
    },
}


# ---------------------------------------------------------------------------
# Niche-specific templates
# ---------------------------------------------------------------------------

NICHE_HOOKS: Dict[str, List[str]] = {
    "gaming": [
        "This {topic} trick is INSANE and barely anyone knows about it.",
        "Nobody is talking about this {topic} strategy and it's broken.",
        "I found the most overpowered {topic} setup and it's not even close.",
        "The {topic} meta just shifted and here's why you should care.",
        "99% of players don't know this {topic} secret.",
    ],
    "tech": [
        "This {topic} just changed everything and most people missed it.",
        "I tested {topic} so you don't have to. Here's what happened.",
        "The {topic} feature nobody is using but everyone needs.",
        "Stop buying {topic} until you watch this.",
        "I replaced my entire setup with {topic} and here's the honest truth.",
    ],
    "finance": [
        "The rich don't want you to know about {topic}. Here it is.",
        "I made ${{amount}} doing {topic}. Here's the step-by-step.",
        "{topic} is the easiest passive income nobody talks about.",
        "How I use {topic} to build wealth while most people stay broke.",
        "The {topic} strategy that turned my finances around in 90 days.",
    ],
    "lifestyle": [
        "Day in my life as a {topic} enthusiast. It's not what you expect.",
        "My morning routine that changed everything about {topic}.",
        "I tried {topic} for 30 days. Here's the honest result.",
        "The {topic} habit that gave me my life back.",
        "Why I completely changed how I approach {topic}.",
    ],
    "education": [
        "Everything you learned about {topic} is wrong. Let me explain.",
        "The {topic} concept explained in 5 minutes that most people never learn.",
        "Your teacher never told you this about {topic}.",
        "The real reason {topic} matters more than you think.",
        "Here's the {topic} lesson that should be taught in every school.",
    ],
}


# ---------------------------------------------------------------------------
# Pattern interrupts
# ---------------------------------------------------------------------------

PATTERN_INTERRUPTS: List[str] = [
    "But here's the thing nobody talks about...",
    "Now, before I continue, real quick -- if this is already blowing your mind, smash that subscribe button.",
    "And this is where it gets really interesting.",
    "Okay, pay attention to this next part because this is the game-changer.",
    "But wait, it gets even crazier.",
    "Here's a quick question for you -- drop your answer in the comments.",
    "Now some people are going to disagree with this, but hear me out.",
    "This next tip alone is worth watching the whole video for.",
    "Pause for a second and think about that.",
    "And honestly? This changed my entire perspective.",
    "Quick sidebar -- if you're enjoying this, you're going to love what comes next.",
    "Now here's where most people get it completely wrong.",
    "Stay to the end because the last tip is the most important one.",
    "Let that sink in for a second.",
    "Okay, this is the part I'm most excited about.",
]


# ---------------------------------------------------------------------------
# CTA templates
# ---------------------------------------------------------------------------

CTA_TEMPLATES: Dict[str, List[str]] = {
    "soft": [
        "If you're finding this helpful so far, do me a quick favor -- just tap that like button. It helps more than you know.",
        "Before we get into the next part, if this is making sense so far, drop a like. It really helps the channel.",
        "Quick shoutout to everyone watching. If you're vibing with this, hit that like button.",
    ],
    "mid": [
        "Drop a comment below if you agree with this. I want to hear your take.",
        "Comment your experience with this. Have you tried it? Did it work? Let me know.",
        "I'm genuinely curious -- tell me in the comments what you think about this.",
    ],
    "hard": [
        "If you've made it this far, you're clearly getting value. Subscribe and hit the bell so you don't miss the next one.",
        "Alright, real talk -- if you're not subscribed yet, now's the time. Hit that subscribe button and turn on notifications.",
        "We're almost at the end and I don't want you to miss what's next. Subscribe, hit the bell, and let's keep building.",
    ],
}


# ---------------------------------------------------------------------------
# ScriptWriter
# ---------------------------------------------------------------------------

class ScriptWriter:
    """Generates high-retention YouTube scripts with structured hooks,
    pattern interrupts, CTA placements, and editing cues."""

    def __init__(self, export_dir: Optional[Path] = None, ai_client=None, ai_provider=None):
        self.export_dir = export_dir or EXPORTS_DIR
        self.export_dir.mkdir(parents=True, exist_ok=True)
        self._ai = ai_client or ai_provider

    def _get_ai(self):
        """Lazy-load AI client if not provided."""
        if self._ai is None:
            try:
                from ai_integration import get_ai_client
                ai = get_ai_client()
                if ai.available:
                    self._ai = ai
            except ImportError:
                pass
        return self._ai

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def write_script(
        self,
        topic: str,
        niche: str,
        duration_min: int = 10,
        hook_type: str = "POV",
        research_context: Optional[List[Dict[str, Any]]] = None,
    ) -> ScriptResult:
        """Generate a full long-form script and return a ScriptResult dict.

        Parameters
        ----------
        topic : str
            The video topic, e.g. "budgeting tips".
        niche : str
            Content niche -- one of gaming, tech, finance, lifestyle, education.
        duration_min : int
            Target video length in minutes. Clamped to [3, 30].
        hook_type : str
            One of POV, WAIT, STOP, LIST, TRANSFORMATION, QUESTION, CONTROVERSY.
        """
        duration_min = self._clamp_duration(duration_min)
        topic = topic.strip()
        niche = niche.strip().lower()
        hook_type = hook_type.strip().upper()

        usable_research_sources = [
            item for item in (research_context or [])
            if isinstance(item, dict)
            and item.get("fetch_status") == "content_extracted"
            and str(item.get("extracted_text") or "").strip()
        ]

        research_metadata = {
            "research_provided": bool(usable_research_sources),
            "research_source_count": len(usable_research_sources),
            "research_evidence_status": (
                "extracted_unverified"
                if usable_research_sources else "not_provided"
            ),
            "research_sources": [
                {
                    "title": item.get("page_title") or item.get("source_title") or "Untitled source",
                    "url": item.get("source_url") or item.get("url") or "",
                    "published_date": item.get("published_date"),
                    "fetch_status": item.get("fetch_status"),
                    "evidence_status": item.get("evidence_status", "unverified"),
                }
                for item in usable_research_sources[:3]
            ],
        }

        target_words = self.calculate_word_count(duration_min)
        # Try AI generation first
        ai = self._get_ai()
        if ai:
            from ai_integration import PromptTemplates

            prompt = PromptTemplates.script_prompt(
                topic, niche, duration_min, hook_type,
                research_context=research_context
            )

            ai_script = ai.generate(
                prompt,
                system=PromptTemplates.SCRIPT_SYSTEM
            )

            if ai_script:
                actual_words = len(ai_script.split())
                minimum_words = int(target_words * 0.90)

                # One controlled expansion attempt if the script is too short
                expansion_attempted = False
                if actual_words < minimum_words:
                    logger.warning(
                        "AI script too short: %d/%d words. Requesting expansion.",
                        actual_words,
                        target_words
                    )

                    expansion_prompt = f"""
Improve and expand the following YouTube script.

TOPIC: {topic}
NICHE: {niche}
{PromptTemplates.format_research_context(research_context)}
TARGET DURATION: {duration_min} minutes
TARGET WORD COUNT: approximately {target_words}
MINIMUM WORD COUNT: {minimum_words}

CURRENT SCRIPT:
{ai_script}

INSTRUCTIONS:
- Preserve the strongest ideas and the original hook.
- Expand explanations, storytelling, examples, and useful details.
- Add meaningful content instead of filler or repetition.
- Keep the existing section structure where possible.
- Include no more than one mid-video CTA and one closing CTA.
- Complete every section and the conclusion.
- Do not invent facts, statistics, or research.
- Return the entire improved script, not just the additional paragraphs.
- Aim for at least {minimum_words} spoken words.

Return only the complete improved script.
"""

                    expansion_attempted = True
                    expanded_script = ai.generate(
                        expansion_prompt,
                        system=PromptTemplates.SCRIPT_SYSTEM
                    )

                    if expanded_script and len(expanded_script.split()) > actual_words:
                        ai_script = expanded_script
                        actual_words = len(ai_script.split())
                # Report the final word count
                if actual_words < minimum_words:
                    expansion_attempted = True
                    logger.warning(
                        "Script remains below target after expansion: %d/%d words.",
                        actual_words,
                        target_words
                    )
                else:
                    logger.info(
                        "Script length accepted: %d/%d target words.",
                        actual_words,
                        target_words
                    )

                # Parse the final AI output
                sections, cues = self._parse_ai_script(
                    ai_script, duration_min
                )

                script_text = ai_script

                # Do not inject extra CTAs into AI-generated scripts.
                # The AI prompt already controls CTA placement.
                cta_sequence = self.generate_cta_sequence(duration_min)

                metadata = {
                    "topic": topic,
                    "niche": niche,
                    "hook_type": hook_type,
                    "hook_label": HOOK_TEMPLATES.get(
                        hook_type, {}
                    ).get("label", hook_type),
                    "duration_min": duration_min,
                    "target_word_count": target_words,
                    "actual_word_count": actual_words,
                    "generated_at": datetime.now().isoformat(),
                    **research_metadata,
                    "ai_generated": True,
                    "expansion_attempted": expansion_attempted,
                    "meets_minimum_word_count": actual_words >= minimum_words,
                }

                hook = sections[0].content if sections else ""

                result = ScriptResult(
                    script_text=script_text,
                    hook=hook,
                    word_count=actual_words,
                    target_word_count=target_words,
                    editing_cues=cues,
                    metadata=metadata,
                    cta_placements=cta_sequence,
                    sections=sections,
                )

                self.export_script(result)
                return result

        # Fallback: template-based generation

        hook = self.generate_hook(topic, hook_type, niche)
        context = self._generate_context(topic, niche)
        body_segments = self._generate_body(topic, niche, duration_min, target_words)
        cta_sequence = self.generate_cta_sequence(duration_min)
        end_screen = self._generate_end_screen(topic, niche)

        # Assemble full script text
        sections: List[ScriptSection] = []
        all_cues: List[str] = []

        # --- Hook section ---
        hook_section = ScriptSection(
            name="Hook",
            start_seconds=0,
            end_seconds=15,
            content=hook,
            editing_cues=["[ZOOM] Slow zoom-in on face", "[MUSIC] Dramatic intro sting"],
        )
        sections.append(hook_section)

        # --- Context section ---
        context_section = ScriptSection(
            name="Context Setup",
            start_seconds=15,
            end_seconds=45,
            content=context,
            editing_cues=["[TEXT] Topic title card", "[CUT] Wide to medium shot"],
        )
        sections.append(context_section)

        # --- Main body ---
        body_section = ScriptSection(
            name="Main Content",
            start_seconds=45,
            end_seconds=duration_min * 60 - 60,
            content=body_segments,
            editing_cues=["[CUT] Multiple angle switches", "[TEXT] Key points overlay"],
        )
        sections.append(body_section)

        # --- End screen ---
        end_section = ScriptSection(
            name="End Screen",
            start_seconds=duration_min * 60 - 30,
            end_seconds=duration_min * 60,
            content=end_screen,
            editing_cues=[
                "[MUSIC] Outro music fade in",
                "[TEXT] Subscribe + next video cards",
                "[CUT] End screen template",
            ],
        )
        sections.append(end_section)

        # Build full script
        script_parts = [hook, "", context, "", body_segments, "", end_screen]
        script_text = "\n\n".join(p for p in script_parts if p)

        # Insert CTAs into script text at natural positions
        script_text = self._inject_ctas(script_text, cta_sequence)

        # Collect all editing cues
        for s in sections:
            all_cues.extend(s.editing_cues)

        word_count = len(script_text.split())

        metadata = {
            "topic": topic,
            "niche": niche,
            "hook_type": hook_type,
            "hook_label": HOOK_TEMPLATES.get(hook_type, {}).get("label", hook_type),
            "duration_min": duration_min,
            "target_word_count": target_words,
            "actual_word_count": word_count,
            "generated_at": datetime.now().isoformat(),
            **research_metadata,
        }

        result = ScriptResult(
            script_text=script_text,
            hook=hook,
            word_count=word_count,
            target_word_count=target_words,
            editing_cues=all_cues,
            metadata=metadata,
            cta_placements=cta_sequence,
            sections=sections,
        )

        self.export_script(result)
        return result

    def generate_short_script(
        self,
        topic: str,
        niche: str,
        hook_type: str = "STOP",
    ) -> ScriptResult:
        """Generate a 30-60 second short-form script with a loop point.

        Returns a ScriptResult with duration_min set to 1.
        """
        topic = topic.strip()
        niche = niche.strip().lower()
        hook_type = hook_type.strip().upper()

        # Shorts: 75-150 words for 30-60 seconds at 150 wpm
        target_words = random.randint(75, 130)

        hook = self.generate_hook(topic, hook_type, niche)

        # Ultra-condensed body
        body_lines = [
            f"[ZOOM] Quick zoom on {topic}.",
            f"Here's what you need to know about {topic} -- and nobody's saying this.",
            f"[TEXT] Key stat about {topic}",
            f"[CUT] B-roll of {topic}",
            f"Most people get {topic} completely wrong. The truth is simpler than you think.",
            f"[TEXT] The real answer",
            f"Try this one trick with {topic} and you'll see results fast.",
            f"[CUT] Back to face",
            f"But here's the real secret nobody mentions...",
        ]
        random.shuffle(body_lines)
        body = "\n".join(body_lines[: random.randint(4, 6)])

        # Loop point: the end teases back to the hook
        loop_point = (
            f"And that's just the beginning. "
            f"Watch from the start -- you'll catch something you missed the first time."
        )

        script_text = f"{hook}\n\n{body}\n\n{loop_point}"

        # Trim to target word count
        words = script_text.split()
        if len(words) > target_words:
            script_text = " ".join(words[:target_words])
            # Add loop
            script_text += f"\n\n{loop_point}"

        word_count = len(script_text.split())

        sections = [
            ScriptSection("Hook", 0, 2, hook, ["[ZOOM] Rapid zoom", "[MUSIC] Trending audio"]),
            ScriptSection("Body", 2, 50, body, ["[CUT] Fast cuts", "[TEXT] Text overlays"]),
            ScriptSection("Loop Point", 50, 60, loop_point, ["[CUT] Seamless loop"]),
        ]

        metadata = {
            "topic": topic,
            "niche": niche,
            "hook_type": hook_type,
            "hook_label": HOOK_TEMPLATES.get(hook_type, {}).get("label", hook_type),
            "duration_min": 1,
            "target_word_count": target_words,
            "actual_word_count": word_count,
            "generated_at": datetime.now().isoformat(),
            "format": "short",
        }

        all_cues = [cue for s in sections for cue in s.editing_cues]

        result = ScriptResult(
            script_text=script_text,
            hook=hook,
            word_count=word_count,
            target_word_count=target_words,
            editing_cues=all_cues,
            metadata=metadata,
            cta_placements=[],
            sections=sections,
        )

        self.export_script(result)
        return result

    def generate_hook(self, topic: str, hook_type: str, niche: str = "") -> str:
        """Generate just the hook text for a given topic and hook type."""
        hook_type = hook_type.upper()
        template = HOOK_TEMPLATES.get(hook_type)
        if not template:
            logger.warning("Unknown hook type '%s', falling back to QUESTION", hook_type)
            template = HOOK_TEMPLATES["QUESTION"]

        pattern = random.choice(template["patterns"])

        # Fill in placeholders based on hook type
        if hook_type == "POV":
            scenarios = template.get("scenarios", {})
            scenario = scenarios.get(niche, scenarios.get("education", "")).replace("{topic}", topic)
            return pattern.format(scenario=scenario)

        if hook_type == "LIST":
            count = random.choice([3, 5, 7, 10])
            return pattern.format(count=count, topic=topic)

        if hook_type == "TRANSFORMATION":
            states = template.get("states", {})
            state = states.get(niche, states.get("education", {"bad": "confused", "good": "confident", "time": "30 days"}))
            return pattern.format(
                bad_state=state["bad"],
                good_state=state["good"],
                timeframe=state["time"],
            )

        if hook_type == "QUESTION":
            facts = [
                f"{topic} can save you hundreds of hours a year",
                f"90% of people are doing {topic} wrong",
                f"the way you approach {topic} is probably backwards",
                f"{topic} is the skill that separates winners from everyone else",
            ]
            return pattern.format(fact=random.choice(facts))

        if hook_type == "CONTROVERSY":
            claims = [
                f"{topic} is overrated and here's why",
                f"You don't need to be an expert to master {topic}",
                f"Everyone doing {topic} is overcomplicating it",
                f"Traditional advice about {topic} is dead wrong",
            ]
            return pattern.format(claim=random.choice(claims))

        # WAIT, STOP, or generic fallback
        return pattern

    def generate_cta_sequence(self, duration_min: int = 10) -> List[CTAPlacement]:
        """Return a list of CTA placements with timing for a given duration."""
        duration_sec = duration_min * 60
        placements = []

        # Soft CTA at ~30%
        soft_sec = int(duration_sec * 0.30)
        placements.append(CTAPlacement(
            label="Soft CTA (like)",
            percent_mark=0.30,
            timestamp_seconds=soft_sec,
            text=random.choice(CTA_TEMPLATES["soft"]),
            cta_type="soft",
        ))

        # Mid CTA at ~50%
        mid_sec = int(duration_sec * 0.50)
        placements.append(CTAPlacement(
            label="Mid CTA (comment)",
            percent_mark=0.50,
            timestamp_seconds=mid_sec,
            text=random.choice(CTA_TEMPLATES["mid"]),
            cta_type="mid",
        ))

        # Hard CTA at ~80%
        hard_sec = int(duration_sec * 0.80)
        placements.append(CTAPlacement(
            label="Hard CTA (subscribe)",
            percent_mark=0.80,
            timestamp_seconds=hard_sec,
            text=random.choice(CTA_TEMPLATES["hard"]),
            cta_type="hard",
        ))

        return placements

    def format_script_with_cues(self, script: str) -> str:
        """Return a version of the script text with editing cues on separate lines."""
        lines = script.split("\n")
        formatted: List[str] = []
        for line in lines:
            stripped = line.strip()
            # Detect bracket cues and push them onto their own indented line
            cues = re.findall(r"\[[A-Z]+\][^\[\n]*", stripped)
            if cues:
                # Remove cues from the spoken line
                spoken = stripped
                for c in cues:
                    spoken = spoken.replace(c, "").strip()
                if spoken:
                    formatted.append(spoken)
                for c in cues:
                    formatted.append(f"    >>> {c}")
            else:
                formatted.append(line)
        return "\n".join(formatted)

    def calculate_word_count(self, duration_min: int) -> int:
        """Return target word count for a given duration at ~150 words/min."""
        duration_min = self._clamp_duration(duration_min)
        return duration_min * WORDS_PER_MINUTE

    def export_script(self, result: ScriptResult) -> Path:
        """Write the script to exports/scripts_YYYYMMDD_HHMMSS.txt and return the path."""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.export_dir / f"scripts_{ts}.txt"

        lines: List[str] = []
        lines.append("=" * 70)
        lines.append("  YOUTUBE SCRIPT")
        lines.append("=" * 70)
        lines.append("")

        # Metadata header
        lines.append("META:")
        for key, val in result.metadata.items():
            lines.append(f"  {key}: {val}")
        lines.append("")
        lines.append("-" * 70)

        # CTA schedule
        lines.append("")
        lines.append("CTA PLACEMENTS:")
        for cta in result.cta_placements:
            ts_str = f"{cta.timestamp_seconds // 60}:{cta.timestamp_seconds % 60:02d}"
            lines.append(f"  [{ts_str}] ({cta.cta_type.upper()}) {cta.text}")
        lines.append("")
        lines.append("-" * 70)

        # Sections
        for section in result.sections:
            lines.append("")
            start = f"{section.start_seconds // 60}:{section.start_seconds % 60:02d}"
            end = f"{section.end_seconds // 60}:{section.end_seconds % 60:02d}"
            lines.append(f"### {section.name}  [{start} - {end}]")
            lines.append("")
            lines.append(section.content)
            if section.editing_cues:
                lines.append("")
                lines.append("    EDITING NOTES:")
                for cue in section.editing_cues:
                    lines.append(f"      {cue}")
            lines.append("")

        lines.append("-" * 70)
        lines.append("")
        lines.append(f"WORD COUNT: {result.word_count} / {result.target_word_count} target")
        lines.append("")
        lines.append("=" * 70)

        path.write_text("\n".join(lines), encoding="utf-8")
        logger.info("Script exported to %s", path)
        return path

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _clamp_duration(duration_min: int) -> int:
        return max(3, min(30, duration_min))

    def _parse_ai_script(self, ai_text: str, duration_min: int) -> Tuple[List[ScriptSection], List[str]]:
        """Parse AI-generated script into structured sections."""
        sections: List[ScriptSection] = []
        all_cues: List[str] = []
        duration_sec = duration_min * 60

        # Split by ## headers
        import re as _re
        parts = _re.split(r"^##\s+", ai_text, flags=_re.MULTILINE)

        if len(parts) <= 1:
            # No section headers found, treat as single block
            sections.append(ScriptSection(
                name="Full Script",
                start_seconds=0,
                end_seconds=duration_sec,
                content=ai_text,
                editing_cues=["[CUT] Follow natural break points"],
            ))
            return sections, ["[CUT] Follow natural break points"]

        header_times = {
            "hook": (0, 15),
            "intro": (15, 45),
            "context": (15, 45),
            "main": (45, duration_sec - 60),
            "body": (45, duration_sec - 60),
            "outro": (duration_sec - 30, duration_sec),
            "cta": (duration_sec - 30, duration_sec),
            "end": (duration_sec - 30, duration_sec),
        }

        for part in parts:
            part = part.strip()
            if not part:
                continue
            lines = part.split("\n", 1)
            header = lines[0].strip().lower()
            content = lines[1].strip() if len(lines) > 1 else lines[0]

            # Determine timing
            start, end = 0, duration_sec
            for key, (s, e) in header_times.items():
                if key in header:
                    start, end = s, e
                    break

            # Extract editing cues from content
            cues = _re.findall(r"\[([A-Z]+)\]", content)
            formatted_cues = [f"[{c}] {header}" for c in cues[:3]]

            sections.append(ScriptSection(
                name=header.title(),
                start_seconds=start,
                end_seconds=end,
                content=content,
                editing_cues=formatted_cues,
            ))
            all_cues.extend(formatted_cues)

        return sections, all_cues

    def _generate_context(self, topic: str, niche: str) -> str:
        """Build the 15-45 second context setup paragraph."""
        intros = [
            f"So {topic}. You've probably seen a hundred videos about it. But stick with me because what I'm about to share is different.",
            f"Let's talk about {topic}. Not the surface-level stuff you hear everywhere. I mean the real, actionable things that actually work.",
            f"Today we're breaking down {topic}. And I promise you -- by the end of this video, you'll see it in a completely different way.",
            f"Here's the truth about {topic} that nobody wants to admit. And once you hear it, you can't un-hear it.",
        ]
        return f"[TEXT] Today's topic: {topic}\n\n{random.choice(intros)}"

    def _generate_body(self, topic: str, niche: str, duration_min: int, target_words: int) -> str:
        """Build the main content body with pattern interrupts and segment structure."""
        # Number of segments scales with duration
        num_segments = max(3, min(8, duration_min - 2))
        words_for_body = int(target_words * 0.85)  # body is ~60% of script
        words_per_segment = words_for_body // num_segments

        # Niche-specific talking points
        talking_points = self._get_talking_points(topic, niche)

        segments: List[str] = []
        interrupt_interval = max(1, num_segments // 3)

        for i in range(num_segments):
            point = talking_points[i % len(talking_points)]

            # Build a natural-sounding segment
            opener = self._segment_openers(i)
            detail = point
            closer = self._segment_closers(i, topic)

            segment_text = f"{opener} {detail} {closer}"

                        # Trim / pad to approximate word target
            words = segment_text.split()

            if len(words) < words_per_segment:
                while len(words) < words_per_segment:
                    segment_text += " " + self._generate_filler(topic, niche)
                    words = segment_text.split()

                # Keep the segment within its word target
                if len(words) > words_per_segment:
                    segment_text = " ".join(words[:words_per_segment])

            elif len(words) > words_per_segment:
                segment_text = " ".join(words[:words_per_segment])
            words = segment_text.split()
            if len(words) < words_per_segment:
                filler = self._generate_filler(topic, niche)
                segment_text = segment_text + " " + filler
            elif len(words) > words_per_segment:
                segment_text = " ".join(words[:words_per_segment])

            # Add editing cue
            cues = []
            if i % 2 == 0:
                cues.append("[CUT] Switch angle")
            if i % 3 == 0:
                cues.append(f"[TEXT] Point #{i + 1}")
            if cues:
                segment_text = segment_text + "\n" + "\n".join(cues)

            segments.append(segment_text)

            # Pattern interrupt every ~30-45 seconds (roughly every 2 segments)
            if (i + 1) % interrupt_interval == 0 and i < num_segments - 1:
                interrupt = random.choice(PATTERN_INTERRUPTS)
                if "{stat_placeholder}" in interrupt or "{source_placeholder}" in interrupt:
                    interrupt = (
                        "Here's something important to consider: "
                        "the details behind this topic matter more than a catchy number."
                    )
                segments.append(f"\n{interrupt}\n")

        return "\n\n".join(segments)

    def _generate_end_screen(self, topic: str, niche: str) -> str:
        """Build the last 30 seconds: recap + strong CTA."""
        recaps = [
            f"So there you have it. Everything you need to know about {topic} in one video.",
            f"Let's do a quick recap of what we covered about {topic}.",
            f"Alright, that's the full breakdown of {topic}. Let's wrap this up.",
        ]
        hard_cta = random.choice(CTA_TEMPLATES["hard"])

        outro_lines = [
            "If this video helped you, share it with someone who needs to hear it.",
            "Drop your biggest takeaway in the comments -- I read every single one.",
            "Check out this video right here for the next step in your journey.",
        ]

        return (
            f"{random.choice(recaps)}\n\n"
            f"{hard_cta}\n\n"
            f"{random.choice(outro_lines)}\n\n"
            f"[MUSIC] Outro music\n"
            f"[TEXT] End screen -- subscribe + next video\n"
            f"[CUT] End screen template with cards"
        )

    def _inject_ctas(self, script: str, ctas: List[CTAPlacement]) -> str:
        """Inject CTA text into the script at approximate positions."""
        paragraphs = script.split("\n\n")
        total = len(paragraphs)
        if total < 4:
            return script

        for cta in sorted(ctas, key=lambda c: c.percent_mark, reverse=True):
            idx = int(total * cta.percent_mark)
            idx = max(1, min(total - 2, idx))
            paragraphs.insert(idx, f"[CTA - {cta.label}]\n{cta.text}")

        return "\n\n".join(paragraphs)

    def _get_talking_points(self, topic: str, niche: str) -> List[str]:
        """Return niche-specific talking points for the body."""
        generic_points = [
            f"First, let's talk about the fundamentals of {topic}. The foundation matters more than people think.",
            f"Next up -- the common mistakes people make with {topic}. And honestly, I made all of these myself.",
            f"Here's the strategy that actually moves the needle with {topic}. I wish someone told me this sooner.",
            f"Let's talk about the tools and resources that make {topic} way easier.",
            f"Now, the advanced stuff. This is where you separate yourself from everyone else.",
            f"The mindset shift that changes everything about how you approach {topic}.",
            f"Here's what the experts aren't telling you about {topic}.",
            f"Let me walk you through the step-by-step process for mastering {topic}.",
        ]
        return generic_points

    def _segment_openers(self, index: int) -> str:
        """Return a natural transition phrase to open a body segment."""
        if index == 0:
            return "Alright, let's jump in."
        openers = [
            "Now, here's where it gets interesting.",
            "Moving on to something important.",
            "Here's the next thing you need to know.",
            "Okay, this one's a big deal.",
            "Let me share something that blew my mind.",
            "This next point changed my approach completely.",
            "Here's something most people overlook.",
            "Now this -- this is the one I was most excited to share.",
        ]
        return openers[index % len(openers)]

    def _segment_closers(self, index: int, topic: str) -> str:
        """Return a natural closing phrase for a body segment."""
        closers = [
            f"Keep that in mind as we move forward.",
            f"Pretty wild, right?",
            f"And that's just scratching the surface of {topic}.",
            f"Think about how that applies to your situation.",
            f"Let that one marinate for a second.",
            f"See how this connects to everything else we've talked about?",
            f"That alone could change your results with {topic}.",
            f"If that doesn't get you excited, I don't know what will.",
        ]
        return closers[index % len(closers)]

    def _generate_filler(self, topic: str, niche: str) -> str:
        """Generate varied, topic-aware lines to pad a segment."""
        fillers = [
            f"Think about one real situation where {topic} could make a difference.",
            f"The useful part of {topic} is how you apply it, not just what you know.",
            f"Before moving on, consider what this would look like in your own routine.",
            f"A small change here can be easier to maintain than a complete overhaul.",
            f"The key is to start with one practical step and build from there.",
            f"Notice how this connects to the bigger picture of {topic}.",
            f"Try applying this idea once, then pay attention to what works for you.",
            f"Keep this principle in mind when you make your next decision about {topic}.",
            f"Rather than changing everything at once, focus on the part you can control.",
            f"This is worth revisiting because consistency matters more than a perfect start.",
            f"Ask yourself what usually gets in the way, and plan for that obstacle.",
            f"That gives you a practical way to turn the idea into an action.",
        ]
        
        """Generate natural filler to pad a segment to target length."""
        fillers = [
            f"Seriously, once you understand this about {topic}, everything clicks.",
            f"I can't stress this enough. This is the piece of the puzzle most people are missing.",
            f"Let me put it this way -- if you only take one thing from this video, let it be this.",
            f"I've seen so many people struggle with {topic} because they skip this step.",
            f"Real talk -- I learned this the hard way so you don't have to.",
            f"And here's the kicker -- it's simpler than you think.",
        ]
        return random.choice(fillers)


# ---------------------------------------------------------------------------
# Convenience / integration functions
# ---------------------------------------------------------------------------

def write_script(
    topic: str,
    niche: str,
    duration_min: int = 10,
    hook_type: str = "POV",
    ai_provider=None,
    research_context: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Top-level convenience function. Generates a script and returns a plain dict.

    Returns
    -------
    dict with keys: script_text, hook, word_count, editing_cues, metadata
    """
    writer = ScriptWriter(ai_provider=ai_provider)
    result = writer.write_script(
        topic, niche, duration_min, hook_type,
        research_context=research_context
    )
    return {
        "script_text": result.script_text,
        "hook": result.hook,
        "word_count": result.word_count,
        "editing_cues": result.editing_cues,
        "metadata": result.metadata,
    }


# ---------------------------------------------------------------------------
# CLI entry point for quick testing
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate a YouTube script")
    parser.add_argument("--topic", type=str, default="budgeting tips", help="Video topic")
    parser.add_argument("--niche", type=str, default="finance", choices=list(NICHE_HOOKS.keys()))
    parser.add_argument("--duration", type=int, default=10, help="Duration in minutes")
    parser.add_argument("--hook", type=str, default="POV", choices=list(HOOK_TEMPLATES.keys()))
    parser.add_argument("--short", action="store_true", help="Generate a short (30-60s) script")
    args = parser.parse_args()

    # Configure console logging
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    writer = ScriptWriter()
    if args.short:
        result = writer.generate_short_script(args.topic, args.niche, args.hook)
    else:
        result = writer.write_script(args.topic, args.niche, args.duration, args.hook)

    print(f"\n{'=' * 50}")
    print(f"Generated {result.word_count} words (target: {result.target_word_count})")
    print(f"Hook: {result.hook}")
    print(f"{'=' * 50}\n")
    print(result.script_text)
