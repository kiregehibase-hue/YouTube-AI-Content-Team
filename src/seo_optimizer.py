"""
YouTube SEO Optimizer
Generates optimized titles, descriptions, tags, and keyword research
for YouTube videos. Includes A/B testing framework and export functionality.

Usage:
    from seo_optimizer import SEOOptimizer
    optimizer = SEOOptimizer()
    result = optimizer.optimize_seo(topic="gaming", niche="gaming")
"""

import os
import re
import random
import string
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

PROJECT_ROOT = Path(__file__).parent.parent
EXPORTS_DIR = PROJECT_ROOT / 'exports'


class SEOOptimizer:
    """SEO optimization engine for YouTube video metadata."""

    def __init__(self, ai_client=None, ai_provider=None):
        self._ai = ai_client or ai_provider
        self._provider = self._ai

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

    # === POWER WORDS LIST ===
    # Words that trigger emotional responses and increase click-through rates
    POWER_WORDS: List[str] = [
        # Urgency / Scarcity
        'now', 'today', 'instantly', 'immediately', 'limited', 'hurry',
        'fast', 'quick', 'deadline', 'urgent', 'breaking',
        # Exclusivity
        'secret', 'hidden', 'exclusive', 'revealed', 'insider',
        'private', 'confidential', 'unknown', 'forbidden', 'classified',
        # Superlatives
        'amazing', 'incredible', 'insane', 'unbelievable', 'mind-blowing',
        'ultimate', 'perfect', 'best', 'worst', 'extreme', 'extraordinary',
        'legendary', 'massive', 'enormous', 'brilliant',
        # Emotion
        'shocking', 'terrifying', 'heartbreaking', 'hilarious', 'stunning',
        'devastating', 'outrageous', 'controversial', 'jaw-dropping',
        'breathtaking', 'shocking', 'disturbing',
        # Achievement
        'proven', 'guaranteed', 'powerful', 'dominant', 'unstoppable',
        'genius', 'master', 'expert', 'top', 'elite', 'champion',
        # Curiosity
        'surprising', 'unexpected', 'strange', 'weird', 'bizarre',
        'mysterious', 'unusual', 'unbelievable', 'crazy', 'wild',
        # Transformation
        'transform', 'breakthrough', 'revolutionary', 'game-changing',
        'life-changing', 'upgrade', 'unlock', 'discover', 'unleash',
    ]

    # === EMOTIONAL TRIGGER WORDS ===
    # Words that specifically trigger emotional engagement
    EMOTIONAL_TRIGGERS: List[str] = [
        'love', 'hate', 'fear', 'dream', 'hope', 'trust',
        'desire', 'regret', 'pain', 'struggle', 'success', 'failure',
        'mistake', 'warning', 'danger', 'risk', 'reward',
        'free', 'money', 'rich', 'poor', 'save', 'lose',
        'win', 'beat', 'crush', 'destroy', 'dominate',
        'never', 'always', 'everyone', 'nobody', 'only',
    ]

    # === TITLE TEMPLATES ===
    # Each template has a structure and scoring heuristic
    TITLE_TEMPLATES: List[Dict[str, Any]] = [
        {
            'name': 'experience_reveal',
            'pattern': 'I {action} for {time} - Here\'s What Happened',
            'example': 'I coded for 100 hours straight - Here\'s What Happened',
            'base_curiosity': 8,
            'base_specificity': 7,
        },
        {
            'name': 'number_secrets',
            'pattern': 'The {number} {things} About {topic} Nobody Tells You',
            'example': 'The 7 Secrets About Python Nobody Tells You',
            'base_curiosity': 9,
            'base_specificity': 8,
        },
        {
            'name': 'year_guide',
            'pattern': '{topic} in {year}: Everything You Need to Know',
            'example': 'Machine Learning in 2026: Everything You Need to Know',
            'base_curiosity': 6,
            'base_specificity': 9,
        },
        {
            'name': 'step_by_step',
            'pattern': 'How I {result} Using {method} (Step by Step)',
            'example': 'How I Learned Guitar Using Only YouTube (Step by Step)',
            'base_curiosity': 7,
            'base_specificity': 9,
        },
        {
            'name': 'myth_buster',
            'pattern': 'Why {common_thing} is {surprising_fact}',
            'example': 'Why Morning Routines are Killing Your Productivity',
            'base_curiosity': 9,
            'base_specificity': 8,
        },
        {
            'name': 'warning',
            'pattern': 'Don\'t {do_thing} Until You Watch This',
            'example': 'Don\'t Start a YouTube Channel Until You Watch This',
            'base_curiosity': 10,
            'base_specificity': 6,
        },
        {
            'name': 'list_benefit',
            'pattern': '{number} {items} That Will {benefit}',
            'example': '5 AI Tools That Will Replace Your Job',
            'base_curiosity': 7,
            'base_specificity': 8,
        },
    ]

    # Number words for title generation
    NUMBER_WORDS: List[str] = [
        '3', '5', '7', '10', '15', '20',
    ]

    # Generic filler for template placeholders
    ACTION_WORDS: List[str] = [
        'coded', 'trained', 'studied', 'worked', 'practiced',
        'experimented', 'tested', 'built', 'created', 'hacked',
    ]
    TIME_FRAMES: List[str] = [
        '24 hours', '7 days', '30 days', '100 hours', 'a week',
        'a month', 'a year', 'one year', '6 months', '90 days',
    ]
    THINGS_WORDS: List[str] = [
        'Mistakes', 'Secrets', 'Things', 'Rules', 'Tricks',
        'Hacks', 'Tips', 'Lessons', 'Truths', 'Facts',
    ]
    BENEFIT_PHRASES: List[str] = [
        'Change Your Life', 'Save You Hours', 'Make You Rich',
        'Blow Your Mind', 'Transform Your Skills', 'Level Up Your Game',
        'Boost Your Productivity', 'Save You Money',
    ]

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._power_words_lower = [w.lower() for w in self.POWER_WORDS]
        self._emotional_triggers_lower = [w.lower() for w in self.EMOTIONAL_TRIGGERS]

    # =====================================================================
    # 1. TITLE GENERATOR
    # =====================================================================

    def generate_titles(
        self,
        topic: str,
        niche: str = '',
        keywords: Optional[List[str]] = None,
        count: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Generate title options for a video topic, each scored on five axes.

        Returns a list of dicts sorted by total_score descending:
        {
            'title': str,
            'template': str,
            'scores': {
                'emotional': int (0-10),
                'curiosity': int (0-10),
                'number': int (0-5),
                'length': int (0-5),
                'specificity': int (0-10),
                'total': int (out of 40),
            }
        }
        """
        topic = self._clean_input(topic)
        candidates: List[Dict[str, Any]] = []

        for template in self.TITLE_TEMPLATES:
            title = self._fill_template(template, topic, keywords)
            if title:
                scores = self._score_title(title, template)
                candidates.append({
                    'title': title,
                    'template': template['name'],
                    'scores': scores,
                })

        # Also generate a few random variations for diversity
        for _ in range(3):
            template = random.choice(self.TITLE_TEMPLATES)
            title = self._fill_template(template, topic, keywords)
            if title:
                scores = self._score_title(title, template)
                candidates.append({
                    'title': title,
                    'template': template['name'],
                    'scores': scores,
                })

        # Deduplicate by title text
        seen = set()
        unique: List[Dict[str, Any]] = []
        for c in candidates:
            key = c['title'].lower().strip()
            if key not in seen:
                seen.add(key)
                unique.append(c)

        # Sort by total score descending, take top `count`
        unique.sort(key=lambda x: x['scores']['total'], reverse=True)
        return unique[:count]

    def _fill_template(
        self,
        template: Dict[str, Any],
        topic: str,
        keywords: Optional[List[str]] = None,
    ) -> Optional[str]:
        """Fill a template pattern with topic-specific data."""
        pattern = template['pattern']
        topic_cap = self._title_case(topic)

        try:
            filled = pattern.format(
                action=random.choice(self.ACTION_WORDS),
                time=random.choice(self.TIME_FRAMES),
                number=random.choice(self.NUMBER_WORDS),
                things=random.choice(self.THINGS_WORDS),
                topic=topic_cap,
                year=str(datetime.now().year),
                result=self._generate_result(topic),
                method=self._generate_method(topic, keywords),
                common_thing=f"{topic_cap} videos",
                surprising_fact=random.choice([
                    'a waste of time',
                    'ruining your progress',
                    'the wrong approach',
                    'not what you think',
                    'holding you back',
                ]),
                do_thing=f"start {topic}",
                items=f"{topic_cap} tools",
                benefit=random.choice(self.BENEFIT_PHRASES),
            )
            return filled
        except (KeyError, IndexError):
            return None

    def _generate_result(self, topic: str) -> str:
        """Generate a result phrase for step_by_step template."""
        results = [
            f"mastered {topic}",
            f"got 100x better at {topic}",
            f"went viral with {topic}",
            f"learned {topic} from scratch",
            f"became a pro at {topic}",
        ]
        return random.choice(results)

    def _generate_method(
        self,
        topic: str,
        keywords: Optional[List[str]] = None,
    ) -> str:
        """Generate a method phrase."""
        methods = [
            f"only {topic} shorts",
            f"one simple trick",
            f"free resources",
            f"this one technique",
            f"a beginner's approach",
        ]
        if keywords:
            methods.append(random.choice(keywords))
        return random.choice(methods)

    def _score_title(
        self,
        title: str,
        template: Dict[str, Any],
    ) -> Dict[str, int]:
        """Score a title on five axes (0-10, 0-10, 0-5, 0-5, 0-10)."""
        title_lower = title.lower()

        # --- Emotional Power Score (0-10) ---
        power_count = sum(
            1 for word in self._power_words_lower
            if word in title_lower
        )
        emotional_trigger_count = sum(
            1 for word in self._emotional_triggers_lower
            if word in title_lower
        )
        emotional = min(10, (power_count * 3) + (emotional_trigger_count * 2))

        # --- Curiosity Gap Score (0-10) ---
        # Base from template + bonuses for curiosity patterns
        curiosity = template['base_curiosity']
        if 'nobody tells' in title_lower or 'nobody knows' in title_lower:
            curiosity += 1
        if 'don\'t' in title_lower or 'never' in title_lower:
            curiosity += 1
        if '?' in title:
            curiosity += 1
        if 'here\'s what' in title_lower:
            curiosity += 1
        if 'secret' in title_lower or 'hidden' in title_lower:
            curiosity += 1
        curiosity = min(10, curiosity)

        # --- Number Score (0-5) ---
        has_digit = bool(re.search(r'\d+', title))
        number_score = 5 if has_digit else 0

        # --- Length Score (0-5) ---
        # Optimal YouTube title length: 50-60 characters
        length = len(title)
        if 50 <= length <= 60:
            length_score = 5
        elif 45 <= length < 50 or 60 < length <= 65:
            length_score = 4
        elif 40 <= length < 45 or 65 < length <= 70:
            length_score = 3
        elif 35 <= length < 40 or 70 < length <= 80:
            length_score = 2
        elif 30 <= length < 35:
            length_score = 1
        else:
            length_score = 0

        # --- Specificity Score (0-10) ---
        specificity = template['base_specificity']
        # Bonus for concrete numbers
        if re.search(r'\d+', title):
            specificity += 1
        # Bonus for parentheses (e.g., "(Step by Step)")
        if '(' in title and ')' in title:
            specificity += 1
        # Penalty for being too generic (very short or no topic mention)
        if len(title) < 30:
            specificity -= 2
        specificity = max(0, min(10, specificity))

        total = emotional + curiosity + number_score + length_score + specificity

        return {
            'emotional': emotional,
            'curiosity': curiosity,
            'number': number_score,
            'length': length_score,
            'specificity': specificity,
            'total': total,
        }

    # =====================================================================
    # 2. DESCRIPTION GENERATOR
    # =====================================================================

    def generate_description(
        self,
        title: str,
        topic: str,
        niche: str = '',
        script_sections: Optional[List[Dict[str, str]]] = None,
        video_url: Optional[str] = None,
        related_links: Optional[List[Dict[str, str]]] = None,
        social_links: Optional[Dict[str, str]] = None,
        hashtags: Optional[List[str]] = None,
    ) -> str:
        """
        Generate an optimized YouTube description.

        Structure:
        - Line 1-2: Hook (visible before "Show More")
        - Line 3-4: What this video covers
        - Blank line
        - Timestamps/Chapters
        - Blank line
        - Related links
        - Blank line
        - Social media links
        - Blank line
        - Hashtags (3-5)
        """
        topic_clean = self._clean_input(topic)
        parts: List[str] = []

        # --- HOOK (first 150 characters are critical for search) ---
        hook = self._generate_hook(title, topic_clean, niche)
        parts.append(hook)
        parts.append('')

        # --- WHAT THIS VIDEO COVERS ---
        cover_text = self._generate_cover_text(title, topic_clean, niche)
        parts.append(cover_text)
        parts.append('')

        # --- TIMESTAMPS / CHAPTERS ---
        if script_sections:
            timestamps = self._format_timestamps(script_sections)
            parts.append(timestamps)
            parts.append('')

        # --- RELATED LINKS ---
        if related_links:
            parts.append('--- RELATED LINKS ---')
            for link in related_links:
                parts.append(f"{link.get('label', 'Link')}: {link['url']}")
            parts.append('')

        # --- SOCIAL MEDIA LINKS ---
        if social_links:
            parts.append('--- CONNECT WITH US ---')
            for platform, url in social_links.items():
                parts.append(f"{platform.title()}: {url}")
            parts.append('')

        # --- HASHTAGS ---
        tag_list = hashtags or self._generate_hashtags(topic_clean, niche)
        parts.append(' '.join(f'#{tag}' for tag in tag_list[:5]))

        return '\n'.join(parts)

    def _generate_hook(self, title: str, topic: str, niche: str) -> str:
        """
        Generate the opening 1-2 lines of the description.
        Must include the primary keyword naturally and be compelling
        since this is what shows before "Show More" and in search results.
        """
        hooks = [
            f"{title}\n\nIn this video, I break down everything you need to know about {topic}. Whether you're just getting started or looking to level up, this guide covers it all.",
            f"{title}\n\nDiscover the truth about {topic} that most people miss. This is the only guide you'll need in {datetime.now().year}.",
            f"{title}\n\nStruggling with {topic}? Watch this video to learn the exact strategies that actually work. No fluff, just results.",
            f"{title}\n\nThis {topic} guide is everything I wish I knew when I started. Save yourself hours of trial and error.",
        ]
        return random.choice(hooks)

    def _generate_cover_text(self, title: str, topic: str, niche: str) -> str:
        """Generate 2-3 sentences describing video content."""
        niche_part = f" in the {niche} space" if niche else ""
        return (
            f"This video covers the most important aspects of {topic}{niche_part}. "
            f"I walk through practical tips, common mistakes to avoid, and the strategies "
            f"that separate beginners from experts. If you found this helpful, consider "
            f"subscribing for more content like this every week."
        )

    def _format_timestamps(self, sections: List[Dict[str, str]]) -> str:
        """
        Format script sections into YouTube chapter timestamps.

        Each section dict should have: {'time': '0:00', 'title': 'Intro'}
        """
        lines = ['--- CHAPTERS ---']
        for section in sections:
            time = section.get('time', '0:00')
            title = section.get('title', 'Section')
            lines.append(f"{time} - {title}")
        return '\n'.join(lines)

    def _generate_hashtags(self, topic: str, niche: str) -> List[str]:
        """Generate 3-5 relevant hashtags."""
        tags = [topic.replace(' ', '')]
        if niche:
            tags.append(niche.replace(' ', ''))
        tags.extend(['tutorial', 'howto', 'guide'])
        # Remove duplicates while preserving order
        seen = set()
        unique = []
        for t in tags:
            low = t.lower()
            if low not in seen:
                seen.add(low)
                unique.append(t)
        return unique[:5]

    # =====================================================================
    # 3. TAG GENERATOR
    # =====================================================================

    def generate_tags(
        self,
        topic: str,
        niche: str = '',
        keywords: Optional[List[str]] = None,
        competitor_names: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Generate 15-20 YouTube tags mixing broad, long-tail, trending,
        misspelling variations, and optional competitor tags.

        Returns:
        {
            'tags': [str, ...],           # Final ordered tag list
            'total_chars': int,           # Total character count (YouTube limit: 500)
            'categories': {               # Breakdown by category
                'broad': [str, ...],
                'long_tail': [str, ...],
                'trending': [str, ...],
                'misspellings': [str, ...],
                'competitor': [str, ...],
            }
        }
        """
        topic_clean = self._clean_input(topic)
        niche_clean = self._clean_input(niche) if niche else ''
        year = str(datetime.now().year)

        categories: Dict[str, List[str]] = {}

        # --- Broad high-volume terms (3-5) ---
        broad_tags = [
            topic_clean,
        ]
        if niche_clean and niche_clean != topic_clean:
            broad_tags.append(niche_clean)
        broad_tags.extend([
            f"{topic_clean} tutorial",
            f"{topic_clean} guide",
            f"how to {topic_clean}",
        ])
        categories['broad'] = broad_tags[:5]

        # --- Specific long-tail keywords (5-8) ---
        long_tail_tags = [
            f"how to {topic_clean} for beginners",
            f"{topic_clean} tips and tricks {year}",
            f"best way to learn {topic_clean}",
            f"{topic_clean} step by step guide",
            f"learn {topic_clean} fast {year}",
            f"{topic_clean} mistakes to avoid",
            f"advanced {topic_clean} techniques",
            f"{topic_clean} explained simply",
        ]
        if keywords:
            long_tail_tags.extend(keywords[:3])
        categories['long_tail'] = long_tail_tags[:8]

        # --- Trending / viral terms (3-5) ---
        trending_tags = [
            f"{topic_clean} {year}",
            'viral',
            'trending',
            f"best {topic_clean}",
            f"{topic_clean} shorts",
        ]
        categories['trending'] = trending_tags[:5]

        # --- Misspellings / variations (2-3) ---
        misspellings = self._generate_misspellings(topic_clean)
        categories['misspellings'] = misspellings[:3]

        # --- Competitor / channel name tags (optional, 1-2) ---
        competitor_tags = []
        if competitor_names:
            competitor_tags = competitor_names[:2]
        categories['competitor'] = competitor_tags

        # --- Combine and enforce limits ---
        all_tags: List[str] = []
        seen: set = set()

        for tag_list in categories.values():
            for tag in tag_list:
                tag_clean = tag.strip().lower()
                if tag_clean and tag_clean not in seen:
                    seen.add(tag_clean)
                    all_tags.append(tag.strip())

        # Enforce 500-character limit
        total_chars = 0
        final_tags: List[str] = []
        for tag in all_tags:
            # +2 for ", " separator in YouTube tag input
            tag_len = len(tag) + (2 if final_tags else 0)
            if total_chars + tag_len <= 500:
                final_tags.append(tag)
                total_chars += tag_len
            else:
                break

        return {
            'tags': final_tags,
            'total_chars': total_chars,
            'categories': categories,
        }

    def _generate_misspellings(self, topic: str) -> List[str]:
        """Generate common misspelling variations of the main keyword."""
        words = topic.split()
        variations: List[str] = []

        if not words:
            return variations

        # Common letter swaps and misspellings
        first_word = words[0]
        if len(first_word) > 3:
            # Double a letter
            mid = len(first_word) // 2
            doubled = first_word[:mid] + first_word[mid] + first_word[mid:]
            variations.append(' '.join([doubled] + words[1:]))

            # Swap two adjacent letters
            if len(first_word) > 4:
                swapped = list(first_word)
                swapped[1], swapped[2] = swapped[2], swapped[1]
                variations.append(' '.join([''.join(swapped)] + words[1:]))

        # Singular/plural variation
        if topic.endswith('s'):
            variations.append(topic[:-1])
        elif not topic.endswith('ss'):
            variations.append(topic + 's')

        # Shortened version (common abbreviation)
        if len(words) >= 2:
            abbrev = ' '.join(w[0].upper() for w in words)
            if len(abbrev) >= 2:
                variations.append(f"{abbrev} {words[-1]}")

        return variations

    # =====================================================================
    # 4. A/B TESTING FRAMEWORK
    # =====================================================================

    def rank_titles_for_ctr(
        self,
        titles: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Rank title options by predicted CTR and provide rationale.

        Returns titles sorted by predicted CTR (highest first) with:
        - predicted_ctr_rank: int (1 = best)
        - ctr_rationale: str explaining the ranking
        - recommendation: 'primary' | 'test' | 'alternate'
        """
        if not titles:
            return []

        # Score each title for CTR prediction based on weighted factors
        scored: List[Dict[str, Any]] = []
        for entry in titles:
            scores = entry['scores']
            # Weighted CTR prediction score
            # Curiosity and emotional are the strongest CTR predictors
            ctr_score = (
                scores['curiosity'] * 0.30 +
                scores['emotional'] * 0.25 +
                scores['number'] * 0.15 +
                scores['length'] * 0.15 +
                scores['specificity'] * 0.15
            )
            scored.append({**entry, 'ctr_score': round(ctr_score, 2)})

        # Sort by CTR score descending
        scored.sort(key=lambda x: x['ctr_score'], reverse=True)

        # Assign ranks and recommendations
        ranked: List[Dict[str, Any]] = []
        for i, entry in enumerate(scored):
            rank = i + 1
            rationale = self._build_ctr_rationale(entry)
            if rank == 1:
                recommendation = 'primary'
            elif rank == 2:
                recommendation = 'test'
            else:
                recommendation = 'alternate'

            ranked.append({
                **entry,
                'predicted_ctr_rank': rank,
                'ctr_rationale': rationale,
                'recommendation': recommendation,
            })

        return ranked

    def _build_ctr_rationale(self, entry: Dict[str, Any]) -> str:
        """Build a human-readable rationale for a title's CTR ranking."""
        scores = entry['scores']
        reasons: List[str] = []

        if scores['curiosity'] >= 9:
            reasons.append('very strong curiosity gap')
        elif scores['curiosity'] >= 7:
            reasons.append('good curiosity hook')

        if scores['emotional'] >= 7:
            reasons.append('powerful emotional triggers')
        elif scores['emotional'] >= 4:
            reasons.append('moderate emotional appeal')

        if scores['number'] >= 5:
            reasons.append('includes a number for scannability')

        if scores['length'] >= 5:
            reasons.append('optimal title length (50-60 chars)')
        elif scores['length'] <= 2:
            reasons.append('title length is suboptimal')

        if scores['specificity'] >= 8:
            reasons.append('highly specific and targeted')
        elif scores['specificity'] >= 6:
            reasons.append('decent specificity')

        if not reasons:
            reasons.append('average across all scoring dimensions')

        return '; '.join(reasons)

    # =====================================================================
    # 5. KEYWORD RESEARCH (BASIC)
    # =====================================================================

    def research_keywords(
        self,
        topic: str,
        niche: str = '',
    ) -> List[Dict[str, str]]:
        """
        Generate related keyword ideas for a topic using common
        question patterns and modifier expansions.

        Returns list of dicts: {'keyword': str, 'volume': 'high'|'medium'|'low'}

        Note: This is rule-based keyword expansion, not live API data.
        For real search volume, integrate with YouTube Data API or
        third-party tools (Ahrefs, TubeBuddy, VidIQ).
        """
        topic_clean = self._clean_input(topic)
        year = str(datetime.now().year)
        keywords: List[Dict[str, str]] = []

        # --- Question-based keywords ---
        question_prefixes = ['how to', 'how do', 'why does', 'why is',
                             'what is', 'what are', 'when should',
                             'where to', 'can you']
        for prefix in question_prefixes:
            kw = f"{prefix} {topic_clean}"
            keywords.append({
                'keyword': kw,
                'volume': self._estimate_volume(kw, topic_clean),
            })

        # --- Modifier-based keywords ---
        modifiers = [
            (f"best {topic_clean}", 'high'),
            (f"{topic_clean} for beginners", 'high'),
            (f"advanced {topic_clean}", 'medium'),
            (f"{topic_clean} tips", 'medium'),
            (f"{topic_clean} {year}", 'high'),
            (f"learn {topic_clean}", 'medium'),
            (f"{topic_clean} tutorial", 'high'),
            (f"{topic_clean} mistakes", 'medium'),
            (f"{topic_clean} challenge", 'low'),
            (f"{topic_clean} vs", 'medium'),
            (f"{topic_clean} review", 'medium'),
            (f"cheap {topic_clean}", 'low'),
            (f"{topic_clean} course", 'medium'),
            (f"free {topic_clean}", 'medium'),
        ]
        for kw, vol in modifiers:
            keywords.append({'keyword': kw, 'volume': vol})

        # --- Niche-specific expansions ---
        if niche and niche != topic_clean:
            niche_modifiers = [
                f"{topic_clean} {niche}",
                f"{niche} {topic_clean} tips",
                f"best {niche} {topic_clean}",
            ]
            for kw in niche_modifiers:
                keywords.append({
                    'keyword': kw,
                    'volume': self._estimate_volume(kw, topic_clean),
                })

        # Deduplicate
        seen = set()
        unique: List[Dict[str, str]] = []
        for kw in keywords:
            key = kw['keyword'].lower().strip()
            if key not in seen:
                seen.add(key)
                unique.append(kw)

        # Sort: high first, then alphabetically
        vol_order = {'high': 0, 'medium': 1, 'low': 2}
        unique.sort(key=lambda x: (vol_order.get(x['volume'], 3), x['keyword']))

        return unique

    def _estimate_volume(self, keyword: str, base_topic: str) -> str:
        """
        Rough heuristic for estimating search volume tier.
        Short, broad keywords tend to have higher volume.
        """
        words = keyword.split()
        if len(words) <= 2:
            return 'high'
        elif len(words) <= 4:
            return 'medium'
        else:
            return 'low'

    # =====================================================================
    # 6. EXPORT / OUTPUT
    # =====================================================================

    def export_seo_report(
        self,
        titles: List[Dict[str, Any]],
        description: str,
        tags_data: Dict[str, Any],
        keywords: List[Dict[str, str]],
        output_dir: Optional[Path] = None,
    ) -> Path:
        """
        Save SEO report to exports/seo_[YYYYMMDD_HHMMSS].txt
        with the specified format.
        """
        export_dir = output_dir or EXPORTS_DIR
        export_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filepath = export_dir / f"seo_{timestamp}.txt"

        lines: List[str] = []

        # === TITLE OPTIONS (Ranked) ===
        ranked = self.rank_titles_for_ctr(titles)
        lines.append('=== TITLE OPTIONS (Ranked) ===')
        for entry in ranked:
            s = entry['scores']
            rec = entry.get('recommendation', '')
            rec_tag = f' [{rec.upper()}]' if rec else ''
            lines.append(
                f"{entry['predicted_ctr_rank']}. {entry['title']} "
                f"(Score: {s['total']}/40){rec_tag}"
            )
            lines.append(
                f"   - Emotional: {s['emotional']}/10, "
                f"Curiosity: {s['curiosity']}/10, "
                f"Number: {s['number']}/5, "
                f"Length: {s['length']}/5, "
                f"Specificity: {s['specificity']}/10"
            )
            if entry.get('ctr_rationale'):
                lines.append(f"   Rationale: {entry['ctr_rationale']}")
        lines.append('')

        # === OPTIMIZED DESCRIPTION ===
        lines.append('=== OPTIMIZED DESCRIPTION ===')
        lines.append(description)
        lines.append('')

        # === TAGS ===
        lines.append('=== TAGS ===')
        tags_list = tags_data['tags']
        lines.append(', '.join(tags_list))
        lines.append(f"Total characters: {tags_data['total_chars']}/500")
        lines.append('')

        # === KEYWORD IDEAS ===
        lines.append('=== KEYWORD IDEAS ===')
        for kw in keywords:
            lines.append(f"  {kw['keyword']}  [{kw['volume']}]")

        # Write to file
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))

        return filepath

    # =====================================================================
    # 7. INTEGRATION FUNCTION
    # =====================================================================

    def _parse_ai_seo(self, ai_text: str, topic: str, niche: str, export: bool) -> Dict[str, Any]:
        """Parse AI-generated SEO text into structured output."""
        import re as _re

        titles = []
        description = ""
        tags = []

        # Extract titles (numbered lines with scores)
        title_pattern = _re.compile(r"(?:^|\n)\s*\d+[\.\)]\s*(.+?)(?:\s*\(?(?:CTR|Score|rating)[:\s]*(\d+)(?:/10)?\)?)?", _re.IGNORECASE)
        for m in title_pattern.finditer(ai_text):
            title_text = m.group(1).strip().strip('"').strip("'")
            score = int(m.group(2)) if m.group(2) else 7
            if title_text and len(title_text) > 5:
                titles.append({
                    "title": title_text,
                    "ctr_score": score,
                    "scores": {"emotional": score, "curiosity": score, "length": 8},
                })

        # Extract description
        desc_match = _re.search(r"(?:description|Description)[:\s]*\n(.+?)(?:\n#{1,3}|\n\d+\.|\n\*\*|$)", ai_text, _re.DOTALL)
        if desc_match:
            description = desc_match.group(1).strip()
        else:
            # Fallback: grab lines between Description and Tags
            lines = ai_text.split("\n")
            in_desc = False
            desc_lines = []
            for line in lines:
                if "description" in line.lower() and ":" in line:
                    in_desc = True
                    continue
                if in_desc:
                    if any(k in line.lower() for k in ["tag", "hashtag", "keyword", "##", "thumbnail"]):
                        break
                    desc_lines.append(line)
            description = "\n".join(desc_lines).strip()

        # Extract tags
        tag_section = _re.search(r"(?:tags?|keywords?)[:\s]*\n(.+?)(?:\n#{1,3}|\n\*\*|$)", ai_text, _re.IGNORECASE | _re.DOTALL)
        if tag_section:
            raw_tags = _re.findall(r"[\#\*\-]?\s*([a-zA-Z0-9\s'#]+?)(?:,|\n|$)", tag_section.group(1))
            tags = [t.strip().strip("#").strip() for t in raw_tags if len(t.strip()) > 2][:20]

        if not titles:
            titles = [{"title": topic, "ctr_score": 7, "scores": {}}]
        if not description:
            description = f"Learn everything about {topic} in this video about {niche}."
        if not tags:
            tags = [topic, niche, f"{niche} tips", "youtube shorts", "viral", "2026"]

        best_title = titles[0]["title"] if titles else topic

        # Export if requested
        export_path = None
        if export:
            export_dir = PROJECT_ROOT / "seo"
            export_dir.mkdir(parents=True, exist_ok=True)
            export_path = export_dir / f"seo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            with open(export_path, "w", encoding="utf-8") as f:
                f.write(f"# AI-Generated SEO for: {topic}\n\n")
                f.write("## Titles\n")
                for t in titles:
                    f.write(f"  - {t['title']} (CTR: {t['ctr_score']})\n")
                f.write(f"\n## Description\n{description}\n")
                f.write(f"\n## Tags\n{', '.join(tags)}\n")

        return {
            "titles": titles,
            "best_title": best_title,
            "ranked_titles": titles,
            "description": description,
            "tags": tags,
            "tags_data": {"tags": tags, "total_chars": sum(len(t) for t in tags)},
            "keywords": [],
            "scores": {"best_title_ctr_score": titles[0].get("ctr_score", 0), "tag_count": len(tags)},
            "export_path": str(export_path) if export_path else None,
            "ai_generated": True,
        }

    def optimize_seo(
        self,
        topic: str,
        niche: str = '',
        script_sections: Optional[List[Dict[str, str]]] = None,
        related_links: Optional[List[Dict[str, str]]] = None,
        social_links: Optional[Dict[str, str]] = None,
        hashtags: Optional[List[str]] = None,
        competitor_names: Optional[List[str]] = None,
        export: bool = True,
    ) -> Dict[str, Any]:
        """
        Main integration function. Generate complete SEO package for a video.

        Args:
            topic: The main video topic/keyword
            niche: Content niche (gaming, tech, finance, lifestyle, etc.)
            script_sections: Optional list of {'time': '0:00', 'title': 'Intro'}
            related_links: Optional list of {'label': 'Blog Post', 'url': '...'}
            social_links: Optional dict of {'twitter': '...', 'instagram': '...'}
            hashtags: Optional list of custom hashtags
            competitor_names: Optional competitor channel names for tags
            export: Whether to save the report to file (default True)

        Returns:
            {
                'titles': [...],
                'best_title': str,
                'ranked_titles': [...],
                'description': str,
                'tags': [...],
                'tags_data': {...},
                'keywords': [...],
                'scores': {...},
            }
        """
        # Try AI generation first
        ai = self._get_ai()
        if ai:
            from ai_integration import PromptTemplates
            # Use a preliminary title for the prompt
            prompt_title = topic
            prompt = PromptTemplates.seo_prompt(prompt_title, topic, niche)
            ai_seo = ai.generate(prompt, system=PromptTemplates.SEO_SYSTEM)
            if ai_seo:
                logger.info("AI SEO generated (%d chars)", len(ai_seo))
                return self._parse_ai_seo(ai_seo, topic, niche, export)

        # Fallback: template-based generation
        # 1. Research keywords
        keywords = self.research_keywords(topic, niche)

        # 2. Generate titles
        titles = self.generate_titles(topic, niche, keywords=[k['keyword'] for k in keywords])

        # 3. Rank titles for CTR
        ranked_titles = self.rank_titles_for_ctr(titles)
        best_title = ranked_titles[0]['title'] if ranked_titles else topic

        # 4. Generate description
        description = self.generate_description(
            title=best_title,
            topic=topic,
            niche=niche,
            script_sections=script_sections,
            related_links=related_links,
            social_links=social_links,
            hashtags=hashtags,
        )

        # 5. Generate tags
        tags_data = self.generate_tags(
            topic=topic,
            niche=niche,
            keywords=[k['keyword'] for k in keywords],
            competitor_names=competitor_names,
        )

        # 6. Export report
        if export:
            export_path = self.export_seo_report(
                titles=ranked_titles,
                description=description,
                tags_data=tags_data,
                keywords=keywords,
            )
        else:
            export_path = None

        # Build scores summary
        scores_summary = {
            'best_title_score': ranked_titles[0]['scores'] if ranked_titles else {},
            'best_title_ctr_score': ranked_titles[0].get('ctr_score', 0) if ranked_titles else 0,
            'tag_count': len(tags_data['tags']),
            'tag_chars': tags_data['total_chars'],
            'keyword_count': len(keywords),
        }

        return {
            'titles': ranked_titles,
            'best_title': best_title,
            'ranked_titles': ranked_titles,
            'description': description,
            'tags': tags_data['tags'],
            'tags_data': tags_data,
            'keywords': keywords,
            'scores': scores_summary,
            'export_path': str(export_path) if export_path else None,
        }

    # =====================================================================
    # HELPERS
    # =====================================================================

    @staticmethod
    def _clean_input(text: str) -> str:
        """Clean and normalize input text."""
        if not text:
            return ''
        # Strip whitespace, collapse internal spaces
        cleaned = re.sub(r'\s+', ' ', text.strip())
        # Remove characters that break title/description formatting
        cleaned = re.sub(r'[<>{}]', '', cleaned)
        return cleaned

    @staticmethod
    def _title_case(text: str) -> str:
        """Title-case while preserving small words at appropriate positions."""
        small_words = {'a', 'an', 'the', 'and', 'but', 'or', 'for', 'nor',
                       'on', 'at', 'to', 'from', 'by', 'in', 'of', 'with'}
        words = text.split()
        if not words:
            return text.title()
        result = [words[0].capitalize()]
        for word in words[1:]:
            if word.lower() in small_words:
                result.append(word.lower())
            else:
                result.append(word.capitalize())
        return ' '.join(result)


# =====================================================================
# CLI ENTRY POINT
# =====================================================================

def main():
    """Quick CLI for testing SEO optimization."""
    import argparse

    parser = argparse.ArgumentParser(
        description='YouTube SEO Optimizer',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python src/seo_optimizer.py --topic "gaming tips" --niche gaming
  python src/seo_optimizer.py --topic "python programming" --niche tech
  python src/seo_optimizer.py --topic "morning routine" --niche lifestyle
        """,
    )
    parser.add_argument('--topic', type=str, required=True, help='Video topic/keyword')
    parser.add_argument('--niche', type=str, default='', help='Content niche')
    parser.add_argument('--no-export', action='store_true', help='Skip file export')

    args = parser.parse_args()

    optimizer = SEOOptimizer()
    result = optimizer.optimize_seo(
        topic=args.topic,
        niche=args.niche,
        export=not args.no_export,
    )

    # Print summary to console
    print('\n' + '=' * 60)
    print('SEO OPTIMIZATION COMPLETE')
    print('=' * 60)
    print(f"\nBest Title: {result['best_title']}")
    print(f"Title Score: {result['scores']['best_title_score'].get('total', 0)}/40")
    print(f"Tags: {result['scores']['tag_count']} ({result['scores']['tag_chars']}/500 chars)")
    print(f"Keywords: {result['scores']['keyword_count']} ideas generated")
    if result.get('export_path'):
        print(f"\nReport saved to: {result['export_path']}")
    print('=' * 60)


if __name__ == '__main__':
    main()
