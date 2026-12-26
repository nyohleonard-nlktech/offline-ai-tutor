import unittest
from document_builder import markdown_to_pdf, safe_filename


class TestDocumentBuilder(unittest.TestCase):
    def test_filename_is_safe_and_pdf_extension_is_added(self):
        self.assertEqual(safe_filename("../../My study: notes"), "My-study-notes.pdf")
        self.assertEqual(safe_filename(""), "nyoh-document.pdf")

    def test_markdown_renders_to_valid_pdf_bytes(self):
        result = markdown_to_pdf(
            "Test lesson",
            "# Overview\nA short paragraph with **bold** text.\n- First point\n- Second point",
        )
        data = result.getvalue()
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertGreater(len(data), 500)


if __name__ == "__main__":
    unittest.main()
