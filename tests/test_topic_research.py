import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import topic_research


class TestURLNormalization(unittest.TestCase):

    def test_accepts_https_url(self):
        result = topic_research._normalize_url(
            "https://example.com/article"
        )
        self.assertEqual(result, "https://example.com/article")

    def test_accepts_http_url(self):
        result = topic_research._normalize_url(
            "http://example.com/article"
        )
        self.assertEqual(result, "http://example.com/article")

    def test_converts_protocol_relative_url(self):
        result = topic_research._normalize_url(
            "//example.com/article"
        )
        self.assertEqual(result, "https://example.com/article")

    def test_rejects_invalid_scheme(self):
        result = topic_research._normalize_url(
            "javascript:alert(1)"
        )
        self.assertEqual(result, "")

    def test_rejects_empty_url(self):
        self.assertEqual(topic_research._normalize_url(""), "")

    def test_unwraps_duckduckgo_redirect(self):
        result = topic_research._normalize_url(
            "https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Farticle"
        )
        self.assertEqual(result, "https://example.com/article")


class TestSourceValidation(unittest.TestCase):

    def test_creates_valid_source(self):
        result = topic_research._make_result(
            title="Example Research",
            url="https://www.example.com/article",
            snippet="Research summary",
            provider="test",
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "Example Research")
        self.assertEqual(result["domain"], "example.com")
        self.assertEqual(result["search_provider"], "test")
        self.assertEqual(result["evidence_status"], "unverified")

    def test_rejects_missing_title(self):
        result = topic_research._make_result(
            title="",
            url="https://example.com/article",
        )
        self.assertIsNone(result)

    def test_rejects_invalid_url(self):
        result = topic_research._make_result(
            title="Example Research",
            url="javascript:alert(1)",
        )
        self.assertIsNone(result)

    def test_normalizes_whitespace(self):
        result = topic_research._make_result(
            title="  Example   Research  ",
            url="https://example.com/article",
            snippet="  Some   useful   information  ",
        )

        self.assertEqual(result["title"], "Example Research")
        self.assertEqual(result["snippet"], "Some useful information")

    def test_long_title_is_limited(self):
        result = topic_research._make_result(
            title="A" * 220,
            url="https://example.com/article",
        )

        self.assertIsNotNone(result)
        self.assertLessEqual(len(result["title"]), 180)
        self.assertTrue(result["title"].endswith("..."))


class TestExtractionMetadata(unittest.TestCase):

    def test_preserves_source_metadata(self):
        source = {
            "title": "Example Research",
            "url": "https://example.com/article",
            "domain": "example.com",
            "snippet": "Research summary",
            "search_provider": "test",
            "evidence_status": "unverified",
            "published_date": "2026-01-01",
        }

        result = topic_research.extract_topic_source(
            source,
            request_fn=lambda url: None,
        )

        self.assertEqual(result["source_title"], "Example Research")
        self.assertEqual(result["source_url"], "https://example.com/article")
        self.assertEqual(result["source_domain"], "example.com")
        self.assertEqual(result["source_snippet"], "Research summary")
        self.assertEqual(result["search_provider"], "test")
        self.assertEqual(result["published_date"], "2026-01-01")
        self.assertEqual(result["fetch_status"], "request_failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)

class TestHTMLExtraction(unittest.TestCase):

    def make_response(self, html):
        from types import SimpleNamespace
        return SimpleNamespace(
            headers={"Content-Type": "text/html; charset=utf-8"},
            content=html.encode("utf-8"),
            text=html,
        )

    def test_extracts_article_content_and_metadata(self):
        paragraph = (
            "Artificial intelligence research continues to develop rapidly. "
            "Researchers examine its effects on education, employment, "
            "healthcare, and other important areas of society. These findings also help policymakers, educators, and business leaders understand the opportunities and challenges associated with the responsible adoption of emerging technologies."
        )
        html = f"""
        <html>
          <head>
            <meta property="og:title" content="AI Research Report">
            <meta property="article:published_time"
                  content="2026-05-10">
          </head>
          <body>
            <nav>Navigation menu</nav>
            <article>
              <h1>Research Findings</h1>
              <p>{paragraph}</p>
              <p>{paragraph}</p>
              <p>Download the report and subscribe to our newsletter.</p>
            </article>
            <script>Ignore this script</script>
          </body>
        </html>
        """

        result = topic_research.extract_topic_source(
            {
                "title": "Original Search Title",
                "url": "https://example.com/report",
                "domain": "example.com",
            },
            request_fn=lambda url: self.make_response(html),
        )

        self.assertEqual(result["page_title"], "AI Research Report")
        self.assertEqual(result["published_date"], "2026-05-10")
        self.assertEqual(result["fetch_status"], "content_extracted")
        self.assertIn("Artificial intelligence research", result["extracted_text"])
        self.assertNotIn("Navigation menu", result["extracted_text"])
        self.assertNotIn("Ignore this script", result["extracted_text"])
        self.assertNotIn("Download the report", result["extracted_text"])
        self.assertEqual(result["extracted_text"].count(paragraph), 1)
        self.assertEqual(
            result["content_length"],
            len(result["extracted_text"]),
        )

    def test_extracts_publication_date_from_time_tag(self):
        paragraph = (
            "This article explains important developments in technology "
            "and describes how those developments affect people and businesses. It also considers practical applications, possible risks, and the long-term consequences of technological change across different industries."
        )
        html = f"""
        <html>
          <body>
            <time datetime="2026-04-15">April 15, 2026</time>
            <main><p>{paragraph}</p></main>
          </body>
        </html>
        """

        result = topic_research.extract_topic_source(
            {
                "title": "Technology Article",
                "url": "https://example.com/technology",
            },
            request_fn=lambda url: self.make_response(html),
        )

        self.assertEqual(result["published_date"], "2026-04-15")
        self.assertEqual(result["fetch_status"], "content_extracted")

    def test_short_page_is_marked_insufficient(self):
        html = """
        <html><body>
          <article><p>Short content only.</p></article>
        </body></html>
        """

        result = topic_research.extract_topic_source(
            {
                "title": "Short Article",
                "url": "https://example.com/short",
            },
            request_fn=lambda url: self.make_response(html),
        )

        self.assertEqual(result["fetch_status"], "insufficient_content")

    def test_request_exception_is_handled(self):
        def failed_request(url):
            raise RuntimeError("Simulated network failure")

        result = topic_research.extract_topic_source(
            {
                "title": "Unavailable Article",
                "url": "https://example.com/unavailable",
            },
            request_fn=failed_request,
        )

        self.assertEqual(result["fetch_status"], "extraction_error")
        self.assertEqual(result["extracted_text"], "")


class TestPDFExtraction(unittest.TestCase):

    def make_pdf_response(self, content, content_type="application/pdf"):
        from types import SimpleNamespace
        return SimpleNamespace(
            headers={"Content-Type": content_type},
            content=content,
            text="",
        )

    def make_blank_pdf(self):
        from io import BytesIO
        from pypdf import PdfWriter

        output = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=300, height=300)
        writer.write(output)
        return output.getvalue()

    def test_detects_pdf_using_content_type(self):
        pdf_data = self.make_blank_pdf()
        response = self.make_pdf_response(pdf_data)

        result = topic_research.extract_topic_source(
            {
                "title": "PDF Research Report",
                "url": "https://example.com/research",
                "domain": "example.com",
            },
            request_fn=lambda url: response,
        )

        self.assertEqual(result["page_title"], "PDF Research Report")
        self.assertEqual(result["fetch_status"], "insufficient_content")
        self.assertEqual(result["content_length"], 0)
        self.assertEqual(result["extracted_text"], "")

    def test_detects_pdf_using_file_extension(self):
        pdf_data = self.make_blank_pdf()
        response = self.make_pdf_response(
            pdf_data,
            content_type="application/octet-stream",
        )

        result = topic_research.extract_topic_source(
            {
                "title": "Annual Research PDF",
                "url": "https://example.com/report.pdf",
            },
            request_fn=lambda url: response,
        )

        self.assertEqual(result["page_title"], "Annual Research PDF")
        self.assertEqual(result["fetch_status"], "insufficient_content")

    def test_handles_malformed_pdf(self):
        response = self.make_pdf_response(
            b"This is not a valid PDF document."
        )

        result = topic_research.extract_topic_source(
            {
                "title": "Broken PDF",
                "url": "https://example.com/broken.pdf",
            },
            request_fn=lambda url: response,
        )

        self.assertEqual(result["fetch_status"], "extraction_error")
        self.assertEqual(result["extracted_text"], "")

    def test_extracts_actual_pdf_text(self):
        from io import BytesIO

        text = (
            "This is a genuine PDF text extraction test. "
            "The research pipeline should read this sentence "
            "from the PDF document and return the extracted content."
        )

        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 40 250 Td ({escaped}) Tj ET".encode("latin-1")

        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        ]

        pdf = BytesIO()
        pdf.write(b"%PDF-1.4\n")
        offsets = [0]

        for index, obj in enumerate(objects, start=1):
            offsets.append(pdf.tell())
            pdf.write(f"{index} 0 obj\n".encode())
            pdf.write(obj)
            pdf.write(b"\nendobj\n")

        xref_position = pdf.tell()
        pdf.write(f"xref\n0 {len(objects) + 1}\n".encode())
        pdf.write(b"0000000000 65535 f \n")

        for offset in offsets[1:]:
            pdf.write(f"{offset:010d} 00000 n \n".encode())

        pdf.write(
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_position}\n%%EOF".encode()
        )

        response = self.make_pdf_response(pdf.getvalue())

        result = topic_research.extract_topic_source(
            {
                "title": "PDF Text Test",
                "url": "https://example.com/text-report.pdf",
            },
            request_fn=lambda url: response,
        )

        self.assertEqual(result["fetch_status"], "insufficient_content")
        self.assertIn("genuine PDF text extraction test", result["extracted_text"])
        self.assertGreater(result["content_length"], 0)

# Search-provider regression tests (fully mocked; no network access)
from unittest.mock import patch
import topic_research as research_module


class TestDDGSSearch(unittest.TestCase):
    @patch("topic_research.DDGS")
    def test_ddgs_normalizes_and_deduplicates_results(self, mock_ddgs):
        mock_ddgs.return_value.text.return_value = [
            {"title": "  First   source ", "href": "https://www.example.com/a", "body": " First snippet "},
            {"title": "Duplicate", "href": "https://www.example.com/a", "body": "Duplicate snippet"},
            {"title": "Second source", "href": "https://other.com/b", "body": "Second snippet"},
            {"title": "", "href": "https://invalid.com/c", "body": "No title"},
            {"title": "Bad URL", "href": "javascript:alert(1)", "body": "Invalid"},
        ]

        results = research_module._search_ddgs("AI research", 5)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["title"], "First source")
        self.assertEqual(results[0]["domain"], "example.com")
        self.assertEqual(results[0]["snippet"], "First snippet")
        self.assertEqual(results[0]["search_provider"], "ddgs")
        self.assertEqual(results[1]["url"], "https://other.com/b")
        mock_ddgs.assert_called_once_with(timeout=10)
        mock_ddgs.return_value.text.assert_called_once_with(
            "AI research facts research latest",
            region="us-en",
            max_results=5,
        )


class TestHTMLSearch(unittest.TestCase):
    def test_html_search_extracts_and_deduplicates_results(self):
        html = """
        <html><body>
          <div>Web results are present</div>
          <div class="result">
            <a class="result__a" href="https://example.com/one">First result</a>
            <div class="result__snippet">First useful snippet</div>
          </div>
          <div class="result">
            <a class="result__a" href="https://example.com/one">Duplicate result</a>
          </div>
          <div class="result">
            <a class="result__a" href="https://another.com/two">Second result</a>
            <div class="result__snippet">Second useful snippet</div>
          </div>
        </body></html>
        """
        response = unittest.mock.Mock()
        response.text = html
        request_fn = unittest.mock.Mock(return_value=response)

        results = research_module._search_html("AI research", request_fn, 5)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["title"], "First result")
        self.assertEqual(results[0]["snippet"], "First useful snippet")
        self.assertEqual(results[0]["search_provider"], "duckduckgo_html")
        self.assertEqual(results[1]["url"], "https://another.com/two")
        request_fn.assert_called_once_with(
            research_module.SEARCH_URL,
            params={
                "q": "AI research facts research latest",
                "kl": "us-en",
            },
        )

    def test_html_search_returns_empty_when_response_is_none(self):
        request_fn = unittest.mock.Mock(return_value=None)
        self.assertEqual(
            research_module._search_html("AI", request_fn, 5),
            [],
        )

    def test_html_search_rejects_page_without_results_marker(self):
        response = unittest.mock.Mock()
        response.text = "<html><body>No search results here</body></html>"
        request_fn = unittest.mock.Mock(return_value=response)

        self.assertEqual(
            research_module._search_html("AI", request_fn, 5),
            [],
        )

    def test_html_search_respects_result_limit(self):
        entries = "".join(
            f'<div class="result"><a class="result__a" href="https://site{i}.com/page">Result {i}</a></div>'
            for i in range(4)
        )
        response = unittest.mock.Mock()
        response.text = "<div>Web results are present</div>" + entries

        results = research_module._search_html(
            "AI",
            lambda *args, **kwargs: response,
            2,
        )
        self.assertEqual(len(results), 2)


class TestCombinedSearch(unittest.TestCase):
    def _source(self, title, url, domain=None, provider="test"):
        return {
            "title": title,
            "url": url,
            "domain": domain or url.split("/")[2].removeprefix("www."),
            "snippet": "Test snippet",
            "search_provider": provider,
        }

    @patch("topic_research._search_html")
    @patch("topic_research._search_ddgs")
    def test_combines_providers_and_removes_duplicate_urls(
        self, mock_ddgs, mock_html
    ):
        mock_ddgs.return_value = [
            self._source("First", "https://one.com/a"),
            self._source("Second", "https://two.com/b"),
        ]
        mock_html.return_value = [
            self._source("Duplicate", "https://one.com/a"),
            self._source("Third", "https://three.com/c"),
        ]

        results = research_module.search_topic_sources(
            "  AI research  ",
            lambda *args, **kwargs: None,
            5,
        )

        self.assertEqual(
            [item["url"] for item in results],
            [
                "https://one.com/a",
                "https://two.com/b",
                "https://three.com/c",
            ],
        )
        mock_ddgs.assert_called_once_with("AI research", 5)
        mock_html.assert_called_once()

    @patch("topic_research._search_html")
    @patch("topic_research._search_ddgs")
    def test_limits_sources_to_two_per_domain(self, mock_ddgs, mock_html):
        mock_ddgs.return_value = [
            self._source("A", "https://same.com/a"),
            self._source("B", "https://same.com/b"),
            self._source("C", "https://same.com/c"),
            self._source("D", "https://other.com/d"),
        ]
        mock_html.return_value = []

        results = research_module.search_topic_sources(
            "AI", lambda *args, **kwargs: None, 5
        )

        self.assertEqual(len(results), 3)
        self.assertEqual(
            sum(item["domain"] == "same.com" for item in results),
            2,
        )

    @patch("topic_research._search_html")
    @patch("topic_research._search_ddgs")
    def test_clamps_max_results_to_ten(self, mock_ddgs, mock_html):
        mock_ddgs.return_value = [
            self._source(f"Source {i}", f"https://site{i}.com/page")
            for i in range(12)
        ]
        mock_html.return_value = []

        results = research_module.search_topic_sources(
            "AI", lambda *args, **kwargs: None, 50
        )

        self.assertEqual(len(results), 10)
        mock_ddgs.assert_called_once_with("AI", 10)
        mock_html.assert_called_once()
        self.assertEqual(mock_html.call_args.args[2], 10)

    @patch("topic_research._search_html")
    @patch("topic_research._search_ddgs")
    def test_blank_topic_skips_both_providers(self, mock_ddgs, mock_html):
        results = research_module.search_topic_sources(
            "   ", lambda *args, **kwargs: None, 5
        )

        self.assertEqual(results, [])
        mock_ddgs.assert_not_called()
        mock_html.assert_not_called()

    @patch("topic_research._search_html")
    @patch("topic_research._search_ddgs")
    def test_html_results_survive_ddgs_failure(self, mock_ddgs, mock_html):
        mock_ddgs.side_effect = RuntimeError("simulated DDGS failure")
        mock_html.return_value = [
            self._source("HTML source", "https://html.example/page")
        ]

        results = research_module.search_topic_sources(
            "AI", lambda *args, **kwargs: None, 5
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["search_provider"], "test")

    @patch("topic_research._search_html")
    @patch("topic_research._search_ddgs")
    def test_ddgs_results_survive_html_failure(self, mock_ddgs, mock_html):
        mock_ddgs.return_value = [
            self._source("DDGS source", "https://ddgs.example/page")
        ]
        mock_html.side_effect = RuntimeError("simulated HTML failure")

        results = research_module.search_topic_sources(
            "AI", lambda *args, **kwargs: None, 5
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "DDGS source")

import tempfile
from unittest.mock import Mock
import pipeline


class TestPipelineResearchIntegration(unittest.TestCase):

    def make_pipeline(self, temp_dir, title="AI in Everyday Life"):
        instance = pipeline.Pipeline.__new__(pipeline.Pipeline)
        instance.title = title
        instance.niche = "technology"
        instance.hook_type = "POV"
        instance.ai_provider = None
        instance.results = {}
        instance.scripts_dir = Path(temp_dir) / "scripts"
        return instance

    def test_matching_research_passes_only_extracted_sources(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            instance = self.make_pipeline(temp_dir)

            valid_source = {
                "fetch_status": "content_extracted",
                "extracted_text": "Verified article content.",
                "source_title": "Technology research",
            }
            failed_source = {
                "fetch_status": "extraction_error",
                "extracted_text": "",
            }

            instance.results["research"] = {
                "topic_research": [{
                    "topic": "ai in everyday life",
                    "sources": [valid_source, failed_source],
                }]
            }

            with patch.object(
                pipeline, "search_topic_sources"
            ) as search_mock, patch.object(
                pipeline, "write_script",
                return_value={
                    "hook": "Test hook",
                    "word_count": 100,
                    "editing_cues": [],
                }
            ) as writer_mock:

                instance.step_script()

                search_mock.assert_not_called()
                writer_mock.assert_called_once()

                passed_sources = writer_mock.call_args.kwargs[
                    "research_context"
                ]

                self.assertEqual(passed_sources, [valid_source])
                self.assertEqual(len(passed_sources), 1)

    def test_missing_match_searches_selected_title(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            instance = self.make_pipeline(temp_dir)

            instance.results["research"] = {
                "topic_research": [{
                    "topic": "Unrelated topic",
                    "sources": [],
                }]
            }

            discovered = [{
                "title": "Selected topic source",
                "url": "https://example.com/article",
            }]

            extracted = {
                "fetch_status": "content_extracted",
                "extracted_text": "Relevant extracted research.",
                "source_title": "Selected topic source",
            }

            with patch.object(
                pipeline,
                "search_topic_sources",
                return_value=discovered,
            ) as search_mock, patch.object(
                pipeline,
                "extract_topic_source",
                return_value=extracted,
            ) as extract_mock, patch.object(
                pipeline,
                "write_script",
                return_value={
                    "hook": "Test hook",
                    "word_count": 100,
                    "editing_cues": [],
                }
            ) as writer_mock:

                instance.step_script()

                search_mock.assert_called_once()
                self.assertEqual(
                    search_mock.call_args.args[0],
                    instance.title,
                )

                extract_mock.assert_called_once()

                passed_sources = writer_mock.call_args.kwargs[
                    "research_context"
                ]

                self.assertEqual(passed_sources, [extracted])

                saved_research = instance.results["research"][
                    "topic_research"
                ]

                self.assertTrue(
                    any(item["topic"] == instance.title
                        for item in saved_research)
                )

    def test_search_failure_continues_without_research(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            instance = self.make_pipeline(temp_dir)

            instance.results["research"] = {
                "topic_research": []
            }

            with patch.object(
                pipeline,
                "search_topic_sources",
                side_effect=RuntimeError("Simulated search failure"),
            ), patch.object(
                pipeline,
                "write_script",
                return_value={
                    "hook": "Test hook",
                    "word_count": 100,
                    "editing_cues": [],
                }
            ) as writer_mock:

                result = instance.step_script()

                writer_mock.assert_called_once()

                passed_sources = writer_mock.call_args.kwargs[
                    "research_context"
                ]

                self.assertEqual(passed_sources, [])
                self.assertEqual(result["hook"], "Test hook")



    def test_matching_research_ignores_malformed_and_unusable_sources(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            instance = self.make_pipeline(temp_dir)

            valid_source = {
                "fetch_status": "content_extracted",
                "extracted_text": "Usable evidence.",
                "source_title": "Valid source",
            }
            unusable_sources = [
                None,
                "not a source dictionary",
                {"fetch_status": "request_failed",
                 "extracted_text": "This must not be used."},
                {"fetch_status": "content_extracted",
                 "extracted_text": "   "},
                {"extracted_text": "Missing fetch status."},
            ]

            instance.results["research"] = {
                "topic_research": [{
                    "topic": instance.title,
                    "sources": unusable_sources + [valid_source],
                }]
            }

            with patch.object(
                pipeline, "search_topic_sources"
            ) as search_mock, patch.object(
                pipeline, "write_script",
                return_value={
                    "hook": "Test hook",
                    "word_count": 100,
                    "editing_cues": [],
                }
            ) as writer_mock:

                instance.step_script()

                search_mock.assert_not_called()
                passed_sources = writer_mock.call_args.kwargs[
                    "research_context"
                ]
                self.assertEqual(passed_sources, [valid_source])

    def test_fallback_keeps_successful_source_when_another_extraction_fails(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            instance = self.make_pipeline(temp_dir)
            instance.results["research"] = {"topic_research": []}

            discovered = [
                {"title": "Source that fails",
                 "url": "https://example.com/fails"},
                {"title": "Source that succeeds",
                 "url": "https://example.org/succeeds"},
            ]
            extracted = {
                "fetch_status": "content_extracted",
                "extracted_text": "Successfully extracted evidence.",
                "source_title": "Source that succeeds",
            }

            with patch.object(
                pipeline,
                "search_topic_sources",
                return_value=discovered,
            ) as search_mock, patch.object(
                pipeline,
                "extract_topic_source",
                side_effect=[
                    RuntimeError("Simulated extraction failure"),
                    extracted,
                ],
            ) as extract_mock, patch.object(
                pipeline,
                "write_script",
                return_value={
                    "hook": "Test hook",
                    "word_count": 100,
                    "editing_cues": [],
                }
            ) as writer_mock:

                instance.step_script()

                search_mock.assert_called_once()
                self.assertEqual(
                    search_mock.call_args.args[0],
                    instance.title,
                )
                self.assertEqual(
                    search_mock.call_args.kwargs.get("max_results"),
                    3,
                )
                self.assertEqual(extract_mock.call_count, 2)

                passed_sources = writer_mock.call_args.kwargs[
                    "research_context"
                ]
                self.assertEqual(passed_sources, [extracted])

                saved_topics = instance.results["research"]["topic_research"]
                selected_topic = next(
                    item for item in saved_topics
                    if item["topic"] == instance.title
                )
                self.assertEqual(selected_topic["sources"], [extracted])

class TestStepResearchIntegration(unittest.TestCase):
    def _make_pipeline(self, temp_dir):
        import pipeline as pipeline_module
        from pathlib import Path
        from unittest.mock import Mock

        obj = pipeline_module.Pipeline.__new__(pipeline_module.Pipeline)
        obj.niche = "technology"
        obj.hook_type = "POV"
        obj.exports_dir = Path(temp_dir) / "exports"
        obj.exports_dir.mkdir(parents=True, exist_ok=True)
        obj.config = Mock()
        obj.config.get_hook_config.return_value = {"type": "POV"}
        obj.config.get_benchmarks.return_value = {"retention": 60}
        return obj

    def test_researches_maximum_three_topics_and_exports_json(self):
        import json
        import tempfile
        import pipeline as pipeline_module

        research_data = {
            "recommended_topics": [
                {"topic": "Topic One"},
                {"topic": "Topic Two"},
                {"topic": "Topic Three"},
                {"topic": "Topic Four"},
            ],
            "top_hooks": ["Hook One"],
        }

        def fake_search(topic, request_fn=None, max_results=3):
            return [
                {"title": topic + " Source A", "url": "https://example.com/a"},
                {"title": topic + " Source B", "url": "https://example.org/b"},
            ]

        def fake_extract(source, request_fn=None, max_chars=8000):
            return {
                **source,
                "text": "Extracted evidence for " + source["title"],
                "extraction_status": "success",
            }

        with tempfile.TemporaryDirectory() as temp_dir:
            obj = self._make_pipeline(temp_dir)

            with patch.object(
                pipeline_module, "run_trend_research",
                return_value=research_data
            ) as trend_mock, patch.object(
                pipeline_module, "search_topic_sources",
                side_effect=fake_search
            ) as search_mock, patch.object(
                pipeline_module, "extract_topic_source",
                side_effect=fake_extract
            ) as extract_mock:
                result = obj.step_research()

            self.assertEqual(trend_mock.call_count, 1)
            self.assertEqual(search_mock.call_count, 3)
            self.assertEqual(extract_mock.call_count, 6)
            self.assertEqual(
                [item["topic"] for item in result["topic_research"]],
                ["Topic One", "Topic Two", "Topic Three"],
            )
            self.assertEqual(
                len(result["topic_research"][0]["sources"]), 2
            )
            self.assertEqual(result["topic_research"][0]["evidence_status"], "unverified")
            self.assertIn("hook_config", result)
            self.assertIn("benchmarks", result)

            exported_files = list(obj.exports_dir.glob("research_*.json"))
            self.assertEqual(len(exported_files), 1)

            with exported_files[0].open("r", encoding="utf-8") as file:
                exported = json.load(file)

            self.assertEqual(len(exported["topic_research"]), 3)
            self.assertEqual(
                exported["topic_research"][0]["sources"][0]["extraction_status"],
                "success",
            )

    def test_topic_search_failure_does_not_stop_other_topics(self):
        import tempfile
        import pipeline as pipeline_module

        research_data = {
            "recommended_topics": [
                {"topic": "Broken Topic"},
                {"topic": "Working Topic"},
            ]
        }

        def fake_search(topic, request_fn=None, max_results=3):
            if topic == "Broken Topic":
                raise RuntimeError("simulated search failure")
            return [{"title": "Working Source", "url": "https://example.com"}]

        def fake_extract(source, request_fn=None, max_chars=8000):
            return {**source, "text": "Valid extracted text"}

        with tempfile.TemporaryDirectory() as temp_dir:
            obj = self._make_pipeline(temp_dir)

            with patch.object(
                pipeline_module, "run_trend_research",
                return_value=research_data
            ), patch.object(
                pipeline_module, "search_topic_sources",
                side_effect=fake_search
            ), patch.object(
                pipeline_module, "extract_topic_source",
                side_effect=fake_extract
            ):
                result = obj.step_research()

            self.assertEqual(len(result["topic_research"]), 2)
            self.assertEqual(result["topic_research"][0]["sources"], [])
            self.assertEqual(
                result["topic_research"][1]["sources"][0]["text"],
                "Valid extracted text",
            )

    def test_source_extraction_failure_does_not_stop_remaining_sources(self):
        import tempfile
        import pipeline as pipeline_module

        research_data = {
            "recommended_topics": [{"topic": "Test Topic"}]
        }

        sources = [
            {"title": "Bad Source", "url": "https://bad.example"},
            {"title": "Good Source", "url": "https://good.example"},
        ]

        def fake_extract(source, request_fn=None, max_chars=8000):
            if source["title"] == "Bad Source":
                raise RuntimeError("simulated extraction failure")
            return {**source, "text": "Successfully extracted"}

        with tempfile.TemporaryDirectory() as temp_dir:
            obj = self._make_pipeline(temp_dir)

            with patch.object(
                pipeline_module, "run_trend_research",
                return_value=research_data
            ), patch.object(
                pipeline_module, "search_topic_sources",
                return_value=sources
            ), patch.object(
                pipeline_module, "extract_topic_source",
                side_effect=fake_extract
            ):
                result = obj.step_research()

            extracted = result["topic_research"][0]["sources"]
            self.assertEqual(len(extracted), 1)
            self.assertEqual(extracted[0]["title"], "Good Source")
            self.assertEqual(extracted[0]["text"], "Successfully extracted")