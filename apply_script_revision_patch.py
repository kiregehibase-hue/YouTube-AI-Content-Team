from pathlib import Path

path = Path("src/pipeline.py")
source = path.read_text(encoding="utf-8")

def replace_once(old, new, description):
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"STOP: Expected exactly one match for {description}; found {count}. No file saved."
        )
    source = source.replace(old, new, 1)
    print(f"Prepared: {description}")

replace_once(
    "from script_analyst import ScriptAnalyst\n",
    "from script_analyst import ScriptAnalyst\nfrom script_reviser import ScriptReviser\n",
    "ScriptReviser import"
)

replace_once(
    "    'script_analysis',\n    'seo',",
    "    'script_analysis',\n    'script_revision',\n    'script_reanalysis',\n    'seo',",
    "pipeline step order"
)

replace_once(
    "    'script_analysis': 'Analyze Script (Quality & Fact Checks)',\n",
    "    'script_analysis': 'Analyze Script (Quality & Fact Checks)',\n"
    "    'script_revision': 'Revise Script (One Controlled Pass)',\n"
    "    'script_reanalysis': 'Re-check Revised Script',\n",
    "step labels"
)

replace_once(
    "        self.script_analysis_dir = self.scripts_dir / 'analysis'\n",
    "        self.script_analysis_dir = self.scripts_dir / 'analysis'\n"
    "        self.script_revisions_dir = self.scripts_dir / 'revisions'\n",
    "revision output directory"
)

replace_once(
    "          self.scripts_dir, self.seo_dir, self.script_analysis_dir]:",
    "          self.scripts_dir, self.seo_dir, self.script_analysis_dir,\n"
    "          self.script_revisions_dir]:",
    "revision directory creation"
)

methods = '''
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
                f"Source: {str(item.get('title', 'Untitled'))[:300]}\\\\n"
                f"URL: {str(item.get('url', ''))[:1000]}\\\\n"
                f"Extracted text:\\\\n{extracted[:5000]}"
            )
            blocks.append(block)

        context = "\\\\n\\\\n".join(blocks)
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

'''

replace_once(
    "    def step_seo(self) -> Dict[str, Any]:\n",
    methods + "    def step_seo(self) -> Dict[str, Any]:\n",
    "revision and re-analysis methods"
)

replace_once(
    "            'script_analysis': self.step_script_analysis,\n",
    "            'script_analysis': self.step_script_analysis,\n"
    "            'script_revision': self.step_script_revision,\n"
    "            'script_reanalysis': self.step_script_reanalysis,\n",
    "step function mapping"
)

replace_once(
    "            max_retries = self.config.get('pipeline.max_retries', 3)\n",
    "            max_retries = (\n"
    "                1 if step_name in ('script_revision', 'script_reanalysis')\n"
    "                else self.config.get('pipeline.max_retries', 3)\n"
    "            )\n",
    "single-attempt revision safeguards"
)

path.write_text(source, encoding="utf-8")
print("\\nSUCCESS: pipeline.py updated.")
