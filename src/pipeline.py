"""
Pipeline Module
End-to-end automated workflow for viral video content creation.
Handles the full flow from research through upload, with state persistence
for resume support and error recovery.
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

from config_loader import ConfigLoader, get_config
from davinci_instructions import generate_instructions, DavinciInstructions
from cross_post_generator import generate_cross_post_content, CrossPostGenerator
from video_editor import VideoEditor
from music_employee import MusicEmployee
from reflection import run_reflection_cycle
from trend_research import run_trend_research, _safe_request
from topic_research import search_topic_sources, extract_topic_source
from script_writer import write_script
from script_analyst import ScriptAnalyst
from script_reviser import ScriptReviser
from seo_optimizer import SEOOptimizer
from thumbnail_planner import plan_thumbnail
from ai_integration import get_ai_client, reset_ai_client

# Pipeline step definitions
PIPELINE_STEPS = [
    'research',
    'script',
    'script_analysis',
    'script_revision',
    'script_reanalysis',
    'seo',
    'analyze',
    'condense',
    'remotion_edit',
    'remotion_shorts',
    'music',
    'edit',
    'thumbnail',
    'crosspost',
    'upload'
]

STEP_LABELS = {
    'research': 'Research Trends',
    'script': 'Generate Script',
    'script_analysis': 'Analyze Script (Quality & Fact Checks)',
    'script_revision': 'Revise Script (One Controlled Pass)',
    'script_reanalysis': 'Re-check Revised Script',
    'seo': 'Generate SEO (Titles, Descriptions, Tags)',
    'analyze': 'Analyze Video (Detect Highlights)',
    'condense': 'Condense Video (Trim to Best Segments)',
    'remotion_edit': 'Compose Long-Form Edit (Remotion)',
    'remotion_shorts': 'Create Shorts (Remotion)',
    'music': 'Generate and Mix Background Music',
    'edit': 'Auto-Edit or DaVinci Instructions',
    'thumbnail': 'Generate Thumbnail Plan',
    'crosspost': 'Generate Cross-Post Content',
    'upload': 'Upload to YouTube'
}


class Pipeline:
    """
    End-to-end automated content creation pipeline.

    Executes 7 steps in sequence, saving state after each step so the
    pipeline can be resumed if interrupted.

    Steps:
        1. Research trends
        2. Generate script
        3. Generate SEO (titles, descriptions, tags)
        4. Auto-edit or generate DaVinci instructions
        5. Generate thumbnail plan
        6. Generate cross-post content
        7. Upload (if enabled)

    Usage:
        pipeline = Pipeline(
            niche="lifestyle",
            title="My Viral Video",
            hook_type="POV",
            auto_edit=False,
            upload=False
        )
        results = pipeline.run()
    """

    def __init__(
        self,
        niche: Optional[str] = None,
        title: Optional[str] = None,
        hook_type: str = "POV",
        auto_edit: bool = False,
        upload: bool = False,
        config: Optional[ConfigLoader] = None
    ):
        self.config = config or get_config()
        self.niche = niche or self.config.niche
        self.title = title or f"Viral {self.niche.title()} Content - {datetime.now().strftime('%Y-%m-%d')}"
        self.hook_type = hook_type
        self.auto_edit = auto_edit
        self.upload = upload

        # Initialize AI provider (Grok or other)
        self.ai_provider = get_ai_client()
        if self.ai_provider and self.ai_provider.available:
            logger.info(f"AI provider active: {self.ai_provider.config.provider_name}")
        else:
            self.ai_provider = None
            logger.info("AI provider not available, using template-based generation")

        # Directories
        dirs = self.config.get_directories()
        self.exports_dir = dirs.get('exports', PROJECT_ROOT / 'exports')
        self.memory_dir = dirs.get('memory', PROJECT_ROOT / 'memory')
        self.thumbnails_dir = dirs.get('thumbnails', PROJECT_ROOT / 'thumbnails')
        self.scripts_dir = dirs.get('scripts', PROJECT_ROOT / 'scripts')
        self.seo_dir = dirs.get('seo_output', PROJECT_ROOT / 'seo')
        self.script_analysis_dir = self.scripts_dir / 'analysis'
        self.script_revisions_dir = self.scripts_dir / 'revisions'

        # Ensure all directories exist
        for d in [self.exports_dir, self.memory_dir, self.thumbnails_dir,
          self.scripts_dir, self.seo_dir, self.script_analysis_dir,
          self.script_revisions_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # State file
        self.state_file = self.config.state_file
        self.state_file.parent.mkdir(parents=True, exist_ok=True)

        # Results accumulator
        self.results: Dict[str, Any] = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'niche': self.niche,
            'title': self.title,
            'hook_type': self.hook_type,
            'auto_edit': self.auto_edit,
            'steps_completed': [],
            'steps_failed': [],
            'steps_skipped': [],
        }

    def _load_state(self) -> Dict[str, Any]:
        """Load workflow state from disk."""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Could not load state file: {e}")
        return {}

    def _save_state(self, step: str, step_result: Dict[str, Any]) -> None:
        """Save current workflow state to disk after completing a step."""
        state = self._load_state()

        # Update state
        if 'runs' not in state:
            state['runs'] = []

        # Find or create current run
        current_run = None
        for run in state.get('runs', []):
            if run.get('timestamp') == self.results['timestamp']:
                current_run = run
                break

        if current_run is None:
            current_run = {
                'timestamp': self.results['timestamp'],
                'niche': self.niche,
                'title': self.title,
                'hook_type': self.hook_type,
                'steps': {}
            }
            state['runs'].append(current_run)

        current_run['steps'][step] = {
            'status': 'completed',
            'completed_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'result_keys': list(step_result.keys()) if step_result else []
        }

        state['last_run'] = self.results['timestamp']
        state['last_step'] = step

        # Write state
        try:
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=2, default=str)
            logger.debug(f"State saved after step: {step}")
        except IOError as e:
            logger.error(f"Failed to save state: {e}")

    def _get_completed_steps(self) -> List[str]:
        """Get list of steps already completed for this run."""
        state = self._load_state()
        for run in state.get('runs', []):
            if run.get('timestamp') == self.results['timestamp']:
                return [
                    step for step, info in run.get('steps', {}).items()
                    if info.get('status') == 'completed'
                ]
        return []

    def _print_step(self, step_index: int, step_name: str, message: str) -> None:
        """Print a step progress indicator."""
        total = len(PIPELINE_STEPS)
        label = STEP_LABELS.get(step_name, step_name)
        logger.info(f"[{step_index}/{total}] {label}: {message}")
        print(f"\n[{step_index}/{total}] {label}")
        print(f"  {message}")

    def _handle_step_error(self, step: str, error: Exception) -> None:
        """Handle a step failure with logging and state update."""
        logger.error(f"Step '{step}' failed: {error}")
        self.results['steps_failed'].append({
            'step': step,
            'error': str(error),
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })

    def _frame_check(self) -> None:
        """Viral scaling quality gate: Frame Check (after research)."""
        print("\n  --- FRAME CHECK (Viral Scaling) ---")
        research = self.results.get('research', {})
        hooks = research.get('top_hooks', research.get('trending_hooks', []))

        if not hooks:
            print("    WARNING: No hooks found in research. Consider choosing a different topic.")
            return

        # Check if any hooks look viral-grade (non-generic)
        generic_patterns = ['learn about', 'tips and tricks', 'everything about']
        viral_hooks = [
            h for h in hooks
            if not any(g in str(h).lower() for g in generic_patterns)
        ]

        if viral_hooks:
            print(f"    PASS: {len(viral_hooks)}/{len(hooks)} hooks look viral-grade")
            top = viral_hooks[0]
            if isinstance(top, dict):
                print(f"    Top hook: {top.get('hook', top.get('title', str(top)))}")
            else:
                print(f"    Top hook: {top}")
        else:
            print("    WARNING: No viral-grade hooks found. All hooks look generic.")
            print("    Consider choosing a more specific/emotional topic angle.")

    def _viral_floor_check(self) -> None:
        """Viral scaling quality gate: Floor Check (after SEO)."""
        print("\n  --- FLOOR CHECK (Viral Scaling) ---")
        seo = self.results.get('seo', {})
        scores = seo.get('scores', {})

        # Title CTR check
        ctr_score = scores.get('best_title_ctr_score', 0)
        if ctr_score >= 80:
            print(f"    PASS: Title CTR score {ctr_score} >= 80")
        elif ctr_score > 0:
            print(f"    WARNING: Title CTR score {ctr_score} is below viral floor (80). Rewrite recommended.")
        else:
            print(f"    SKIP: No CTR score available")

        # Tag count check
        tags_data = seo.get('tags_data', {})
        tag_count = tags_data.get('tag_count', len(seo.get('tags', [])))
        if tag_count >= 15:
            print(f"    PASS: Tag count {tag_count} >= 15")
        else:
            print(f"    WARNING: Tag count {tag_count} is below recommended minimum (15)")

    def _focus_check(self) -> None:
        """Viral scaling quality gate: Focus Check (before thumbnail)."""
        print("\n  --- FOCUS CHECK (Viral Scaling) ---")
        print(f"    Niche: {self.niche}")
        print(f"    Hook type: {self.hook_type}")
        print(f"    Title: {self.title}")
        print(f"    Is this the ONE format you're mastering? (Y/N decision point)")

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # STEP IMPLEMENTATIONS
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def step_research(self) -> Dict[str, Any]:
        """Step 1: Research current trends and viral formats."""
        logger.info("=" * 60)
        logger.info("STEP 1: TREND RESEARCH")
        logger.info("=" * 60)

        research = run_trend_research(niche=self.niche)
        # STEP 1B: TOPIC SOURCE RESEARCH
        topic_research_results = []
        recommended_for_sources = research.get('recommended_topics', [])

        for item in recommended_for_sources[:3]:
            topic_name = item.get('topic', '') if isinstance(item, dict) else str(item)

            if not topic_name.strip():
                continue

            topic_result = {
                'topic': topic_name,
                'sources': [],
                'evidence_status': 'unverified'
            }

            try:
                sources = search_topic_sources(topic_name, request_fn=_safe_request, max_results=3)

                for source in sources:
                    try:
                        extracted = extract_topic_source(
                            source,
                            request_fn=_safe_request,
                            max_chars=8000
                        )
                        topic_result['sources'].append(extracted)

                    except Exception as source_error:
                        logger.warning(
                            'Source extraction failed: {}',
                            source_error
                        )

            except Exception as topic_error:
                logger.warning(
                    'Topic research failed for {}: {}',
                    topic_name,
                    topic_error
                )

            topic_research_results.append(topic_result)

        research['topic_research'] = topic_research_results

        logger.info(
            'Topic research completed for {} topics',
            len(topic_research_results)
        )

        # Ensure backward-compatible keys for downstream steps
        if 'trending_hooks' not in research and 'top_hooks' in research:
            research['trending_hooks'] = research['top_hooks']
        research.setdefault('hook_config', self.config.get_hook_config(self.hook_type))
        research.setdefault('benchmarks', self.config.get_benchmarks())

        # Save research to file
        research_file = self.exports_dir / f"research_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(research_file, 'w', encoding='utf-8') as f:
            json.dump(research, f, indent=2, default=str)

        # Print key findings
        top_hooks = research.get('top_hooks', research.get('trending_hooks', []))
        print("\n  TRENDING HOOKS:")
        for i, hook in enumerate(top_hooks[:5], 1):
            if isinstance(hook, dict):
                print(f"    {i}. {hook.get('hook', hook.get('title', str(hook)))}")
            else:
                print(f"    {i}. {hook}")

        recommended = research.get('recommended_topics', [])
        print(f"\n  RECOMMENDED TOPICS: {len(recommended)}")
        for topic in recommended[:3]:
            if isinstance(topic, dict):
                print(f"    - {topic.get('topic', str(topic))}")

        return research

    def step_script(self) -> Dict[str, Any]:
        """Step 2: Generate a video script."""
        logger.info("STEP 2: GENERATE SCRIPT")

        # Retrieve research produced by the previous pipeline step.
        research_result = self.results.get("research", {})
        if not isinstance(research_result, dict):
            research_result = {}

        topic_research = research_result.get("topic_research", [])
        if not isinstance(topic_research, list):
            topic_research = []

        # Match only the exact selected topic; never attach unrelated research.
        matching_research = next(
            (
                item for item in topic_research
                if isinstance(item, dict)
                and str(item.get("topic", "")).strip().casefold()
                == str(self.title).strip().casefold()
            ),
            None
        )

        research_sources = (
            matching_research.get("sources", [])
            if matching_research else []
        )

        # Only successfully extracted source text can be used by the writer.
        usable_sources = [
            item for item in research_sources
            if isinstance(item, dict)
            and item.get("fetch_status") == "content_extracted"
            and str(item.get("extracted_text") or "").strip()
        ] if isinstance(research_sources, list) else []

        # If no usable exact-match research exists, search for the selected title.
        if not usable_sources:
            logger.info(
                "Searching directly for selected video topic: {}",
                self.title
            )

            fallback_result = {
                "topic": self.title,
                "sources": [],
                "evidence_status": "unverified",
            }

            try:
                discovered_sources = search_topic_sources(
                    self.title,
                    request_fn=_safe_request,
                    max_results=3,
                )

                for source in discovered_sources[:3]:
                    try:
                        extracted = extract_topic_source(
                            source,
                            request_fn=_safe_request,
                            max_chars=8000,
                        )
                        if isinstance(extracted, dict):
                            fallback_result["sources"].append(extracted)
                    except Exception as source_error:
                        logger.warning(
                            "Could not extract a research source for '{}': {}",
                            self.title,
                            source_error,
                        )

            except Exception as research_error:
                logger.warning(
                    "Direct topic research failed for '{}': {}",
                    self.title,
                    research_error,
                )

            usable_sources = [
                item for item in fallback_result["sources"]
                if item.get("fetch_status") == "content_extracted"
                and str(item.get("extracted_text") or "").strip()
            ]

            # Keep fallback research in pipeline state for traceability.
            if matching_research:
                matching_research["sources"] = fallback_result["sources"]
            else:
                topic_research.append(fallback_result)

            research_result["topic_research"] = topic_research
            self.results["research"] = research_result

        research_sources = usable_sources

        if research_sources:
            logger.info(
                "Passing {} extracted research sources to Script Writer for: {}",
                len(research_sources),
                self.title
            )
        else:
            logger.warning(
                "No usable research found for '{}'. "
                "Continuing script generation without research.",
                self.title
            )

        script = write_script(
            topic=self.title,
            niche=self.niche,
            duration_min=10,
            hook_type=self.hook_type,
            ai_provider=self.ai_provider,
            research_context=research_sources,
        )

        # Save script to file
        script_file = self.scripts_dir / f"script_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        script_file.parent.mkdir(parents=True, exist_ok=True)
        with open(script_file, 'w', encoding='utf-8') as f:
            json.dump(script, f, indent=2, default=str)

        print(f"  Hook: {script.get('hook', 'N/A')}")
        print(f"  Word count: {script.get('word_count', 0)}")
        print(f"  Editing cues: {len(script.get('editing_cues', []))}")
        print(f"  Saved to: {script_file}")

        return script
    
    def step_script_analysis(self) -> Dict[str, Any]:
        """Analyze the generated script for quality, retention, and factual risks."""
        logger.info("STEP 3: SCRIPT ANALYSIS")

        script_result = self.results.get('script')

        if not isinstance(script_result, dict):
            raise RuntimeError("Script analysis failed: no generated script found.")

        script_text = script_result.get('script_text', '')

        if not isinstance(script_text, str) or not script_text.strip():
            raise RuntimeError("Script analysis failed: script_text is missing or empty.")

        # Build context only from research for the exact selected topic.
        research_context = ""
        research_result = self.results.get('research', {})
        research_topics = (
            research_result.get('topic_research', [])
            if isinstance(research_result, dict) else []
        )

        matching_topic = next(
            (
                item for item in research_topics
                if isinstance(item, dict)
                and str(item.get('topic', '')).casefold() == self.title.casefold()
            ),
            None
        )

        if matching_topic:
            source_blocks = []
            total_chars = 0

            for source in matching_topic.get('sources', []):
                if not isinstance(source, dict):
                    continue

                if source.get('fetch_status') != 'content_extracted':
                    continue

                extracted_text = source.get('extracted_text', '')
                if not isinstance(extracted_text, str) or not extracted_text.strip():
                    continue

                remaining = 12000 - total_chars
                if remaining <= 0:
                    break

                source_title = source.get('title', 'Untitled source')
                source_url = source.get('url', '')

                block = (
                    f"Source: {source_title}\n"
                    f"URL: {source_url}\n"
                    f"Extracted text:\n{extracted_text[:min(5000, remaining)]}"
                )

                source_blocks.append(block)
                total_chars += len(block)

            research_context = "\n\n".join(source_blocks)

        analyst = ScriptAnalyst(ai_client=self.ai_provider)
        report = analyst.analyze(
            script=script_text,
            research_context=research_context or None
        )

        if not isinstance(report, dict) or report.get('error'):
            raise RuntimeError(
                f"Script analysis failed: {report.get('error', 'Invalid report') if isinstance(report, dict) else 'Invalid report'}"
            )

        if report.get('verdict') not in ('PASS', 'NEEDS_REVISION'):
            raise RuntimeError("Script analysis failed: invalid verdict.")

        if not isinstance(report.get('overall_score'), (int, float)):
            raise RuntimeError("Script analysis failed: missing overall score.")

        report['topic'] = self.title
        report['niche'] = self.niche
        report['research_context_used'] = bool(research_context)

        report_file = (
            self.script_analysis_dir
            / f"analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )

        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        logger.info(
            "Script analysis completed: score={}, verdict={}",
            report['overall_score'],
            report['verdict']
        )
        logger.info("Analysis report saved: {}", report_file)

        return report


    def _build_script_research_context(self) -> Optional[str]:
        """Build a bounded research context for the exact selected topic."""
        research_result = self.results.get("research", {})
        topics = (
            research_result.get("topic_research", [])
            if isinstance(research_result, dict) else []
        )

        matching = next(
            (
                item for item in topics
                if isinstance(item, dict)
                and str(item.get("topic", "")).casefold()
                == self.title.casefold()
            ),
            None
        )

        if not matching:
            return None

        blocks = []
        for item in matching.get("sources", []):
            if not isinstance(item, dict):
                continue
            if item.get("fetch_status") != "content_extracted":
                continue

            extracted = item.get("extracted_text", "")
            if not isinstance(extracted, str) or not extracted.strip():
                continue

            block = (
                f"Source: {str(item.get('title', 'Untitled'))[:300]}\\n"
                f"URL: {str(item.get('url', ''))[:1000]}\\n"
                f"Extracted text:\\n{extracted[:5000]}"
            )
            blocks.append(block)

        context = "\\n\\n".join(blocks)
        return context[:12000] or None

    def step_script_revision(self) -> Dict[str, Any]:
        """Perform at most one revision when the first analysis requests it."""
        report = self.results.get("script_analysis")
        script_result = self.results.get("script")

        if not isinstance(script_result, dict):
            raise RuntimeError("Script revision failed: generated script is missing.")

        original = script_result.get("script_text")
        if not isinstance(original, str) or not original.strip():
            raise RuntimeError("Script revision failed: original script is empty.")

        if not isinstance(report, dict):
            raise RuntimeError("Script revision failed: initial analysis is missing.")

        verdict = report.get("verdict")
        if verdict == "PASS":
            logger.info("Initial script passed. Revision is not required.")
            return {
                "status": "skipped",
                "reason": "initial_analysis_passed"
            }

        if verdict != "NEEDS_REVISION":
            raise RuntimeError("Script revision failed: invalid initial verdict.")

        reviser = ScriptReviser(ai_client=self.ai_provider)
        candidate = reviser.revise(
            script=original,
            analysis=report,
            research_context=self._build_script_research_context()
        )

        if not isinstance(candidate, str) or not candidate.strip():
            raise RuntimeError("Script revision failed: reviser returned empty text.")

        self.script_revisions_dir.mkdir(parents=True, exist_ok=True)
        candidate_file = (
            self.script_revisions_dir
            / f"revision_candidate_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.txt"
        )
        candidate_file.write_text(candidate, encoding="utf-8")

        logger.info("Revision candidate saved: {}", candidate_file)

        return {
            "status": "candidate_ready",
            "candidate_script": candidate,
            "candidate_file": str(candidate_file),
            "original_word_count": len(original.split()),
            "candidate_word_count": len(candidate.split())
        }

    def step_script_reanalysis(self) -> Dict[str, Any]:
        """Re-analyze the single candidate and promote it only if it passes."""
        revision = self.results.get("script_revision")

        if not isinstance(revision, dict):
            raise RuntimeError("Re-analysis failed: revision step result is missing.")

        if revision.get("status") == "skipped":
            return {
                "status": "skipped",
                "verdict": "PASS",
                "reason": "initial_script_already_passed",
                "revision_accepted": False
            }

        candidate = revision.get("candidate_script")
        if not isinstance(candidate, str) or not candidate.strip():
            raise RuntimeError("Re-analysis failed: revised candidate is missing.")

        analyst = ScriptAnalyst(ai_client=self.ai_provider)
        report = analyst.analyze(
            script=candidate,
            research_context=self._build_script_research_context()
        )

        if not isinstance(report, dict) or report.get("error"):
            message = report.get("error", "Invalid report") if isinstance(report, dict) else "Invalid report"
            raise RuntimeError(f"Re-analysis failed: {message}")

        if report.get("verdict") not in ("PASS", "NEEDS_REVISION"):
            raise RuntimeError("Re-analysis failed: invalid verdict.")

        if not isinstance(report.get("overall_score"), (int, float)):
            raise RuntimeError("Re-analysis failed: missing overall score.")

        accepted = report["verdict"] == "PASS"
        report["topic"] = self.title
        report["niche"] = self.niche
        report["revision_accepted"] = accepted
        report["candidate_file"] = revision.get("candidate_file")

        report_file = (
            self.script_analysis_dir
            / f"reanalysis_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        )
        with open(report_file, "w", encoding="utf-8") as file:
            json.dump(report, file, indent=2, ensure_ascii=False)

        if accepted:
            script_result = self.results["script"]
            script_result["script_text"] = candidate
            script_result["word_count"] = len(candidate.split())
            script_result["revision_accepted"] = True

            final_file = (
                self.script_revisions_dir
                / f"approved_script_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
            )
            final_data = dict(script_result)
            with open(final_file, "w", encoding="utf-8") as file:
                json.dump(final_data, file, indent=2, ensure_ascii=False, default=str)

            logger.info("Revised script passed and was promoted to production.")
            report["approved_script_file"] = str(final_file)
        else:
            # Keep the original production script unchanged.
            self.results["script"]["revision_accepted"] = False
            logger.warning(
                "Revised candidate did not pass re-analysis. Original script retained."
            )

        report["report_file"] = str(report_file)
        return report

    def step_seo(self) -> Dict[str, Any]:
        """Step 4: Generate SEO assets (titles, descriptions, tags)."""
        logger.info("STEP 4: GENERATE SEO")
        optimizer = SEOOptimizer(ai_provider=self.ai_provider)
        seo = optimizer.optimize_seo(
            topic=self.title,
            niche=self.niche,
            export=False,
        )

        # Backward-compatible keys for step_upload() and _print_summary()
        seo['primary_title'] = seo.get('best_title', self.title)
        tags = seo.get('tags', [])
        seo['hashtag_block'] = ' '.join([f'#{tag.replace(" ", "")}' for tag in tags[:10]])

        # Save SEO to file
        seo_file = self.seo_dir / f"seo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        seo_file.parent.mkdir(parents=True, exist_ok=True)
        with open(seo_file, 'w', encoding='utf-8') as f:
            json.dump(seo, f, indent=2, default=str)

        titles = seo.get('titles', seo.get('ranked_titles', []))
        print(f"  Best title: {seo.get('best_title', 'N/A')}")
        print(f"  Generated {len(titles)} title variations")
        print(f"  Generated {len(tags)} tags")
        print(f"  Saved to: {seo_file}")

        return seo

    def step_edit(self) -> Dict[str, Any]:
        """Step 4: Auto-edit video or generate DaVinci Resolve instructions."""
        if self.auto_edit:
            return self._step_auto_edit()
        else:
            return self._step_davinci_instructions()

    def _step_auto_edit(self) -> Dict[str, Any]:
        """Step 4a: Auto-edit with FFmpeg."""
        logger.info("STEP 4a: AUTO-EDIT WITH FFMPEG")

        # Look for raw footage
        raw_footage_dir = self.config.get_path('directories.raw_footage')
        video_extensions = ['.mp4', '.mov', '.avi', '.mkv', '.webm']
        footage_path = None

        for ext in video_extensions:
            videos = list(raw_footage_dir.glob(f'*{ext}'))
            if videos:
                footage_path = str(max(videos, key=lambda x: x.stat().st_mtime))
                break

        result = {
            'method': 'auto_edit',
            'footage_found': footage_path is not None,
            'footage_path': footage_path
        }

        if footage_path:
            logger.info(f"Found footage: {footage_path}")
            editor = VideoEditor(output_dir=self.exports_dir)

            hook_config = self.config.get_hook_config(self.hook_type)
            hook_text = hook_config.get('template', 'WAIT FOR THIS...').format(
                topic=self.niche,
                scenario=self.niche,
                mistake='this',
                number='5',
                result='success'
            )

            short_path = editor.create_viral_short(
                input_path=footage_path,
                niche=self.niche,
                hook_text=hook_text
            )

            result['edited_video'] = short_path
            result['success'] = short_path is not None

            if short_path:
                print(f"  Edited video: {short_path}")
            else:
                print("  Auto-edit failed, falling back to instructions")
                result['fallback'] = True
                instructions_result = self._step_davinci_instructions()
                result['instructions'] = instructions_result
        else:
            logger.warning("No footage found in raw_footage/, generating instructions instead")
            print("  No footage found - generating DaVinci instructions")
            result['fallback'] = True
            instructions_result = self._step_davinci_instructions()
            result['instructions'] = instructions_result

        return result

    def _step_davinci_instructions(self) -> Dict[str, Any]:
        """Step 4b: Generate DaVinci Resolve instructions."""
        logger.info("STEP 4b: GENERATE DAVINCI INSTRUCTIONS")

        instructions = generate_instructions(
            video_title=self.title,
            niche=self.niche,
            hook_type=self.hook_type,
            target_duration=10
        )

        # Save instructions to file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        instructions_file = self.exports_dir / f"instructions_{timestamp}.txt"

        with open(instructions_file, 'w', encoding='utf-8') as f:
            f.write(instructions['main_video']['instructions'])
            f.write("\n\n" + "=" * 60 + "\n\n")
            f.write(instructions['short']['instructions'])
            f.write("\n\n" + "=" * 60 + "\n\n")
            f.write(instructions['thumbnail']['instructions'])

        result = {
            'method': 'davinci_instructions',
            'instructions_file': str(instructions_file),
            'main_video_output': instructions['main_video'].get('output_file', ''),
            'short_output': instructions['short'].get('output_file', ''),
            'thumbnail_output': instructions['thumbnail'].get('output_file', ''),
            'warning': instructions.get('warning', '')
        }

        print(f"  Instructions saved to: {instructions_file}")
        print(f"  WARNING: Do NOT use Studio-only features!")

        return result

    def step_analyze(self, video_path: str = None) -> Dict[str, Any]:
        """Step 4a: Analyze video for high-energy highlight moments."""
        from auto_shorts import AutoShortsEngine

        if video_path is None:
            footage_dir = PROJECT_ROOT / 'raw_footage'
            videos = list(footage_dir.glob('*.mp4')) + list(footage_dir.glob('*.mkv'))
            if not videos:
                return {'highlights': [], 'error': 'No video files found in raw_footage/'}
            video_path = str(max(videos, key=lambda p: p.stat().st_mtime))

        engine = AutoShortsEngine()
        highlights = engine.detect_highlights(video_path, num_highlights=20)

        return {
            'video_path': video_path,
            'highlights': [
                {
                    'start_time': h.start_time,
                    'end_time': h.end_time,
                    'peak_time': h.peak_time,
                    'score': h.score,
                    'label': h.label,
                    'duration': h.duration,
                }
                for h in highlights
            ],
            'total_highlights': len(highlights),
        }

    def step_condense(self) -> Dict[str, Any]:
        """Step 4b: Condense video to ~25 min using top-scoring segments."""
        analyze_result = self.results.get('analyze', {})
        video_path = analyze_result.get('video_path')
        highlights = analyze_result.get('highlights', [])

        if not video_path or not highlights:
            return {'error': 'No analysis results. Run analyze step first.'}

        # Sort by score descending, pick segments totaling ~25 min
        sorted_highlights = sorted(highlights, key=lambda h: h['score'], reverse=True)
        target_duration = 25 * 60  # 25 minutes in seconds
        padding = 4.0  # 4 seconds padding

        selected_segments = []
        total_duration = 0.0

        for h in sorted_highlights:
            seg_start = max(0, h['start_time'] - padding)
            seg_end = h['end_time'] + padding
            seg_duration = seg_end - seg_start

            # Check for overlap with already selected segments
            overlaps = False
            for sel in selected_segments:
                if seg_start < sel['end'] and seg_end > sel['start']:
                    overlaps = True
                    break

            if overlaps:
                continue

            selected_segments.append({'start': seg_start, 'end': seg_end})
            total_duration += seg_duration

            if total_duration >= target_duration:
                break

        # Sort by chronological order
        selected_segments.sort(key=lambda s: s['start'])

        editor = VideoEditor(output_dir=self.exports_dir)
        result = editor.condense_video(
            input_path=video_path,
            segments=selected_segments,
            output_path=str(self.exports_dir / 'reanimal_part2_condensed.mp4'),
            audio_output=str(self.exports_dir / 'reanimal_part2_audio.wav'),
        )

        return {
            'condensed_video': result['video'],
            'audio': result['audio'],
            'segments': selected_segments,
            'total_duration_sec': total_duration,
            'num_segments': len(selected_segments),
        }

    def step_remotion_edit(self) -> Dict[str, Any]:
        """Step 4c: Render long-form edit via Remotion."""
        from remotion_bridge import RemotionBridge

        condense_result = self.results.get('condense', {})
        analyze_result = self.results.get('analyze', {})

        original_video = analyze_result.get('video_path')
        segments = condense_result.get('segments', [])

        if not original_video:
            return {'error': 'No source video. Run analyze step first.'}

        # REMOTION_PREFLIGHT_EDIT: validate before cutting video or extracting audio.
        bridge = RemotionBridge()
        valid, message = bridge.validate_project()
        if not valid:
            return {
                'status': 'unavailable',
                'error': f'Remotion unavailable: {message}',
            }
        if not bridge.check_npm_installed():
            return {
                'status': 'dependencies_missing',
                'error': 'Remotion project exists, but node_modules is missing. '
                         'Dependency installation requires explicit approval.',
            }

        editor = VideoEditor(output_dir=self.exports_dir)
        fps = 60

        # Cut each segment into its own small clip via FFmpeg.
        # Remotion handles small clips much better than seeking into a 57-min file.
        clips_dir = self.exports_dir / '_segments'
        clips_dir.mkdir(parents=True, exist_ok=True)

        remotion_segments = []
        for i, seg in enumerate(segments):
            duration_sec = seg['end'] - seg['start']
            clip_path = clips_dir / f'seg_{i:03d}.mp4'

            # Cut segment from original video with re-encode for clean cuts
            editor.run_ffmpeg([
                '-ss', str(seg['start']),
                '-i', original_video,
                '-t', str(duration_sec),
                '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
                '-c:a', 'aac', '-b:a', '128k',
                '-r', str(fps),
                '-y',
                str(clip_path)
            ])

            if clip_path.exists():
                remotion_segments.append({
                    'src': str(clip_path.relative_to(self.exports_dir.parent)),
                    'startFrame': 0,  # each clip starts at 0
                    'durationInFrames': int(duration_sec * fps),
                    'label': 'gameplay',
                })

        if not remotion_segments:
            return {'error': 'No segments were cut. Check FFmpeg.'}

        total_frames = sum(s['durationInFrames'] for s in remotion_segments)
        total_duration_min = total_frames / fps / 60

        # Extract audio from condensed video (the concat of all segments)
        # This ensures audio stays in sync with the segment order
        audio_wav = str(self.exports_dir / 'reanimal_part2_audio_sync.wav')
        condensed = condense_result.get('condensed_video')
        if condensed and Path(condensed).exists():
            editor.run_ffmpeg([
                '-i', condensed,
                '-vn', '-acodec', 'pcm_s16le', '-ar', '16000', '-ac', '1',
                '-y', audio_wav
            ])
        else:
            # Fallback: concat audio from segment clips
            concat_file = str(clips_dir / '_audio_concat.txt')
            with open(concat_file, 'w') as f:
                for seg in remotion_segments:
                    src_path = self.exports_dir.parent / seg['src']
                    f.write(f"file '{src_path}'\n")
            editor.run_ffmpeg([
                '-f', 'concat', '-safe', '0', '-i', concat_file,
                '-vn', '-acodec', 'pcm_s16le', '-ar', '16000', '-ac', '1',
                '-y', audio_wav
            ])

        props = {
            'videoSrc': remotion_segments[0]['src'],  # unused but required
            'audioSrc': audio_wav,
            'captions': [],
            'segments': remotion_segments,
            'bRollOverlays': [],
            'memeOverlays': [],
            'textPopups': [],
            'aiVisuals': [],
            'totalDurationInFrames': total_frames,
        }

        print(f"  Cut {len(remotion_segments)} segments, total {total_duration_min:.1f} min")
        print(f"  Rendering in Remotion...")

        output_path = bridge.render_longform(
            props=props,
            output_name='reanimal_part2_longform.mp4',
        )

        return {
            'longform_video': output_path,
            'total_frames': total_frames,
            'num_segments': len(remotion_segments),
        }

    def step_remotion_shorts(self) -> Dict[str, Any]:
        """Step 4d: Render top engaging clips as Shorts via Remotion."""
        from remotion_bridge import RemotionBridge

        analyze_result = self.results.get('analyze', {})
        video_path = analyze_result.get('video_path')
        highlights = analyze_result.get('highlights', [])

        if not highlights:
            return {'error': 'No highlights. Run analyze step first.'}

        # REMOTION_PREFLIGHT_SHORTS: stop before preparing Shorts if unavailable.
        bridge = RemotionBridge()
        valid, message = bridge.validate_project()
        if not valid:
            return {
                'status': 'unavailable',
                'error': f'Remotion unavailable: {message}',
            }
        if not bridge.check_npm_installed():
            return {
                'status': 'dependencies_missing',
                'error': 'Remotion project exists, but node_modules is missing. '
                         'Dependency installation requires explicit approval.',
            }

        # Select top 3-5 non-overlapping highlights (min 30s apart)
        sorted_highlights = sorted(highlights, key=lambda h: h['score'], reverse=True)
        selected = []
        for h in sorted_highlights:
            too_close = False
            for sel in selected:
                if abs(h['peak_time'] - sel['peak_time']) < 30:
                    too_close = True
                    break
            if not too_close:
                selected.append(h)
            if len(selected) >= 5:
                break

        # Limit each clip to 60s max
        fps = 30
        shorts_props = []
        hook_texts = [
            "WAIT FOR THIS...",
            "THIS IS INSANE",
            "NO WAY...",
            "WATCH THIS",
            "IT GETS WORSE",
        ]

        for i, h in enumerate(selected):
            clip_start = max(0, h['start_time'] - 1)
            clip_end = min(h['end_time'] + 2, clip_start + 60)
            clip_duration = clip_end - clip_start

            shorts_props.append({
                'videoSrc': video_path,
                'startMs': int(clip_start * 1000),
                'endMs': int(clip_end * 1000),
                'captions': [],
                'hookText': hook_texts[i % len(hook_texts)],
                'totalDurationInFrames': int(clip_duration * fps) + 165,
            })

        output_paths = bridge.render_all_shorts(shorts_props)

        return {
            'shorts': output_paths,
            'shorts_count': len(output_paths),
            'short_failures': getattr(bridge, 'short_failures', []),
            'shorts_manifest': [
                {
                    'file': path,
                    'hook_text': shorts_props[i]['hookText'],
                    'start_ms': shorts_props[i]['startMs'],
                    'end_ms': shorts_props[i]['endMs'],
                }
                for i, path in enumerate(output_paths)
            ],
        }

    def step_music(self) -> Dict[str, Any]:
        """Generate one reusable instrumental and mix it into Remotion outputs."""
        remotion = self.results.get('remotion_edit', {})
        shorts_result = self.results.get('remotion_shorts', {})
        longform_path = remotion.get('longform_video')
        shorts_paths = shorts_result.get('shorts', [])

        source_paths = []
        if longform_path and Path(longform_path).is_file():
            source_paths.append(('longform', Path(longform_path)))

        for index, short_path in enumerate(shorts_paths, 1):
            if short_path and Path(short_path).is_file():
                source_paths.append((f'short_{index}', Path(short_path)))

        if not source_paths:
            return {
                'status': 'skipped',
                'reason': 'No existing Remotion videos were available for music mixing.',
            }

        editor = VideoEditor(output_dir=self.exports_dir)
        duration_info = editor.get_video_info(str(source_paths[0][1]))
        duration = duration_info.get('duration', 90)
        duration_seconds = max(30, min(600, int(duration) + 1))

        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        music_result = MusicEmployee().generate_instrumental(
            output_name=f'youtube_background_music_{stamp}',
            duration_seconds=duration_seconds,
            bpm=100,
            key='D',
            mood='energetic',
            seed=42,
        )

        mixed_outputs = {}
        failures = []

        for label, source_path in source_paths:
            output_path = self.exports_dir / (
                f'{source_path.stem}_with_music_{stamp}.mp4'
            )
            try:
                mixed = editor.mix_background_music(
                    input_path=str(source_path),
                    music_path=music_result['wav'],
                    output_path=str(output_path),
                )
                if mixed:
                    mixed_outputs[label] = mixed
                else:
                    failures.append({
                        'source': str(source_path),
                        'reason': 'VideoEditor returned no output.',
                    })
            except Exception as exc:
                logger.exception(f'Background music mixing failed for {source_path}')
                failures.append({
                    'source': str(source_path),
                    'reason': str(exc),
                })

        if not mixed_outputs:
            raise RuntimeError(
                f"Background music mixing failed for all {len(source_paths)} video(s): "
                f"{failures}"
            )

        return {
            'status': 'completed',
            'music': music_result,
            'mixed_outputs': mixed_outputs,
            'failures': failures,
        }
    def step_thumbnail(self) -> Dict[str, Any]:
        """Step 8: Generate a thumbnail plan."""
        logger.info("STEP 5: GENERATE THUMBNAIL PLAN")

        thumbnail_plan = plan_thumbnail(
            topic=self.title,
            niche=self.niche,
            title=self.title,
            hook_type=self.hook_type,
            ai_provider=self.ai_provider,
        )

        # Save thumbnail plan
        plan_file = self.thumbnails_dir / f"thumbnail_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(plan_file, 'w', encoding='utf-8') as f:
            json.dump(thumbnail_plan, f, indent=2, default=str)

        text_opts = thumbnail_plan.get('text_options', [])
        primary = text_opts[0].get('text', self.title) if text_opts else self.title
        print(f"  Mood: {thumbnail_plan.get('mood', 'N/A')}")
        print(f"  Primary text: {primary}")
        print(f"  Text options: {len(text_opts)}")
        print(f"  Plan saved to: {plan_file}")

        return thumbnail_plan

    def step_crosspost(self) -> Dict[str, Any]:
        """Step 9: Generate cross-post content for all platforms."""
        logger.info("STEP 6: GENERATE CROSS-POST CONTENT")

        main_idea = (
            f"Learn the best {self.niche} tips, tricks, and strategies "
            f"that actually work in {datetime.now().year}."
        )
        youtube_url = "https://youtube.com/@yourchannel"  # Placeholder

        posts = generate_cross_post_content(
            video_title=self.title,
            main_idea=main_idea,
            youtube_url=youtube_url,
            niche=self.niche
        )

        # Save cross-post content
        generator = CrossPostGenerator(self.niche)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        crosspost_file = self.exports_dir / f"crosspost_{timestamp}.txt"

        with open(crosspost_file, 'w', encoding='utf-8') as f:
            f.write(generator.generate_metricool_import(posts))
            f.write("\n\n" + "=" * 60 + "\n\n")
            f.write(generator.generate_buffer_import(posts))

        # Print summary
        generator.print_post_summary(posts)

        result = {
            'platforms': list(posts.keys()),
            'crosspost_file': str(crosspost_file),
            'posts': {
                platform: {
                    'caption': post.caption[:100] + '...' if len(post.caption) > 100 else post.caption,
                    'hashtags': post.hashtags,
                    'scheduled_time': post.scheduled_time
                }
                for platform, post in posts.items()
            }
        }

        print(f"  Generated content for {len(posts)} platforms")
        print(f"  Saved to: {crosspost_file}")

        return result

    def step_upload(self) -> Dict[str, Any]:
        """Step 10: Upload video to YouTube (if enabled)."""
        logger.info("STEP 7: UPLOAD")

        if not self.upload:
            logger.info("Upload disabled (use --upload to enable)")
            print("  Upload skipped (use --upload to enable)")
            return {'uploaded': False, 'reason': 'disabled'}

        # Try to authenticate
        try:
            from youtube_auth import YouTubeAuth
            oauth_paths = self.config.get_oauth_paths()
            auth = YouTubeAuth(
                client_secrets=oauth_paths['client_secrets'],
                token_file=oauth_paths['token_file']
            )

            if not auth.authenticate():
                logger.warning("YouTube authentication failed")
                print("  Authentication failed - run 'python main.py setup' first")
                return {'uploaded': False, 'reason': 'auth_failed'}

            # Find the edited video or footage
            video_path = self.results.get('edit', {}).get('edited_video')
            if not video_path:
                # Look in exports for recent video
                video_files = sorted(self.exports_dir.glob('*.mp4'), key=lambda x: x.stat().st_mtime, reverse=True)
                if video_files:
                    video_path = str(video_files[0])

            if not video_path or not Path(video_path).exists():
                logger.warning("No video file found for upload")
                print("  No video file found - edit or place video in exports/")
                return {'uploaded': False, 'reason': 'no_video'}

            # Get SEO data for upload
            seo_data = self.results.get('seo', {})
            title = seo_data.get('primary_title', self.title)
            description = seo_data.get('description', f"Check out this {self.niche} content!")
            tags = seo_data.get('tags', [self.niche, 'viral', 'shorts'])

            privacy = self.config.get('platforms.upload.privacy', 'private')
            category_id = self.config.get('platforms.upload.category_id', '22')

            video_id = auth.upload_video(
                video_path=Path(video_path),
                title=title,
                description=description,
                tags=tags,
                category_id=category_id,
                privacy_status=privacy
            )

            if video_id:
                url = f"https://youtube.com/watch?v={video_id}"
                logger.info(f"Uploaded: {url}")
                print(f"  Uploaded: {url}")
                return {'uploaded': True, 'video_id': video_id, 'url': url}
            else:
                return {'uploaded': False, 'reason': 'upload_failed'}

        except ImportError:
            logger.error("YouTube auth module not available")
            print("  YouTube auth module not available")
            return {'uploaded': False, 'reason': 'module_missing'}
        except Exception as e:
            logger.error(f"Upload failed: {e}")
            print(f"  Upload failed: {e}")
            return {'uploaded': False, 'reason': str(e)}

    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # MAIN RUNNER
    # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def run(self, resume: bool = False, skip_crosspost: bool = False) -> Dict[str, Any]:
        """
        Execute the full pipeline.

        Args:
            resume: If True, skip already completed steps from a previous run.

        Returns:
            Dict with results from all completed steps.
        """
        logger.info("=" * 60)
        logger.info("YOUTUBE VIRAL BOT - PIPELINE START")
        logger.info("=" * 60)
        logger.info(f"Niche: {self.niche}")
        logger.info(f"Title: {self.title}")
        logger.info(f"Hook: {self.hook_type}")
        logger.info(f"Auto-edit: {self.auto_edit}")
        logger.info(f"Upload: {self.upload}")
        print(f"\n{'=' * 60}")
        print(f"  YOUTUBE VIRAL BOT - PIPELINE")
        print(f"  Niche: {self.niche}")
        print(f"  Title: {self.title}")
        print(f"  Hook: {self.hook_type}")
        print(f"{'=' * 60}")

        # Determine which steps to skip
        completed_steps = self._get_completed_steps() if resume else []
        if completed_steps:
            logger.info(f"Resuming - skipping completed steps: {completed_steps}")
            print(f"\n  Resuming - skipping: {', '.join(completed_steps)}")

        # Step functions mapped by name
        step_functions = {
            'research': self.step_research,
            'script': self.step_script,
            'script_analysis': self.step_script_analysis,
            'script_revision': self.step_script_revision,
            'script_reanalysis': self.step_script_reanalysis,
            'seo': self.step_seo,
            'analyze': self.step_analyze,
            'condense': self.step_condense,
            'remotion_edit': self.step_remotion_edit,
            'remotion_shorts': self.step_remotion_shorts,
            'music': self.step_music,
            'edit': self.step_edit,
            'thumbnail': self.step_thumbnail,
            'crosspost': self.step_crosspost,
            'upload': self.step_upload
        }

        # Execute each step
        for i, step_name in enumerate(PIPELINE_STEPS, 1):
            if step_name == 'crosspost' and skip_crosspost:
                self.results['steps_skipped'].append(step_name)
                self._print_step(i, step_name, 'SKIPPED (disabled by caller)')
                continue

            # Skip if already completed (resume mode)
            if step_name in completed_steps:
                self._print_step(i, step_name, "SKIPPED (already completed)")
                self.results['steps_completed'].append(step_name)
                continue

            self._print_step(i, step_name, "Starting...")

            step_func = step_functions.get(step_name)
            if not step_func:
                logger.error(f"Unknown step: {step_name}")
                continue

            max_retries = (
                1 if step_name in ('script_revision', 'script_reanalysis')
                else self.config.get('pipeline.max_retries', 3)
            )
            step_result = None

            for attempt in range(1, max_retries + 1):
                try:
                    step_result = step_func()
                    self.results[step_name] = step_result
                    self.results['steps_completed'].append(step_name)
                    self._save_state(step_name, step_result)
                    self._print_step(i, step_name, "COMPLETED")
                    break
                except Exception as e:
                    if attempt < max_retries:
                        logger.warning(f"Step '{step_name}' attempt {attempt} failed: {e}. Retrying...")
                        self._print_step(i, step_name, f"Retry {attempt}/{max_retries}...")
                    else:
                        self._handle_step_error(step_name, e)
                        self._print_step(i, step_name, f"FAILED: {e}")

                        if not self.config.get('pipeline.resume_on_failure', True):
                            logger.error("Pipeline stopped due to failure (resume_on_failure=false)")
                            print(f"\n  Pipeline stopped. Use --resume to continue from this point.")
                            return self.results

        # Viral scaling quality gates
        if 'research' in self.results:
            self._frame_check()
        if 'seo' in self.results:
            self._viral_floor_check()
        if 'thumbnail' in self.results:
            self._focus_check()

        # Print final summary
        self._print_summary()

        return self.results

    def _print_summary(self) -> None:
        """Print pipeline execution summary."""
        completed = len(self.results['steps_completed'])
        failed = len(self.results['steps_failed'])
        total = len(PIPELINE_STEPS)

        print(f"\n{'=' * 60}")
        print(f"  PIPELINE COMPLETE")
        print(f"{'=' * 60}")
        print(f"  Steps completed: {completed}/{total}")
        if failed:
            print(f"  Steps failed: {failed}")
        print(f"  Niche: {self.niche}")
        print(f"  Title: {self.title}")

        # Key outputs
        if 'seo' in self.results:
            print(f"\n  SEO: {len(self.results['seo'].get('titles', []))} title variations")
        if 'crosspost' in self.results:
            platforms = self.results['crosspost'].get('platforms', [])
            print(f"  Cross-posts: {', '.join(platforms)}")
        if 'edit' in self.results:
            edit = self.results['edit']
            if edit.get('edited_video'):
                print(f"  Video: {edit['edited_video']}")
            elif edit.get('instructions_file'):
                print(f"  Instructions: {edit['instructions_file']}")

        if self.results['steps_failed']:
            print(f"\n  FAILED STEPS:")
            for f_info in self.results['steps_failed']:
                print(f"    - {f_info['step']}: {f_info['error']}")

        print(f"\n  State saved to: {self.state_file}")
        print(f"  Use --resume to continue from where you left off.")
        print(f"{'=' * 60}\n")


def run_pipeline(
    niche: Optional[str] = None,
    title: Optional[str] = None,
    hook_type: str = "POV",
    auto_edit: bool = False,
    upload: bool = False,
    resume: bool = False,
    skip_crosspost: bool = False
) -> Dict[str, Any]:
    """Factory function to create and run a pipeline."""
    pipeline = Pipeline(
        niche=niche,
        title=title,
        hook_type=hook_type,
        auto_edit=auto_edit,
        upload=upload
    )
    return pipeline.run(resume=resume, skip_crosspost=skip_crosspost)






