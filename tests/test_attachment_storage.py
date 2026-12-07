"""Testes de validação e armazenamento local de anexos."""

from pathlib import Path
import tempfile
import unittest

from attachment_storage import (
    AttachmentValidationError,
    read_attachment,
    sanitize_original_filename,
    store_attachment,
    validate_attachment,
)


class AttachmentStorageTests(unittest.TestCase):
    def test_accepts_pdf_and_calculates_hash(self):
        payload = b"%PDF-1.7\nexample"
        result = validate_attachment("documento.pdf", payload)
        self.assertEqual(result["content_type"], "application/pdf")
        self.assertEqual(result["size_bytes"], len(payload))
        self.assertEqual(len(result["sha256"]), 64)

    def test_accepts_jpeg_and_png_signatures(self):
        jpeg = validate_attachment("foto.jpg", b"\xff\xd8\xffsample")
        png = validate_attachment("foto.png", b"\x89PNG\r\n\x1a\nsample")
        self.assertEqual(jpeg["content_type"], "image/jpeg")
        self.assertEqual(png["content_type"], "image/png")

    def test_rejects_unsupported_extension(self):
        with self.assertRaises(AttachmentValidationError):
            validate_attachment("programa.exe", b"MZsample")

    def test_rejects_mismatched_extension_and_content(self):
        with self.assertRaises(AttachmentValidationError):
            validate_attachment("arquivo.pdf", b"not a pdf")

    def test_rejects_empty_file(self):
        with self.assertRaises(AttachmentValidationError):
            validate_attachment("vazio.pdf", b"")

    def test_rejects_files_over_configured_size(self):
        with self.assertRaises(AttachmentValidationError):
            validate_attachment("arquivo.pdf", b"%PDF-" + b"x" * (1024 * 1024), max_upload_mb=1)

    def test_sanitizes_client_side_path(self):
        self.assertEqual(sanitize_original_filename(r"C:\\fakepath\\documento.pdf"), "documento.pdf")

    def test_stores_with_random_name_and_reads_back(self):
        payload = b"%PDF-1.4\nstored content"
        with tempfile.TemporaryDirectory() as temp_dir:
            result = store_attachment("documento.pdf", payload, base_dir=temp_dir)
            stored = Path(temp_dir) / result["storage_path"]
            self.assertTrue(stored.is_file())
            self.assertNotEqual(stored.name, "documento.pdf")
            self.assertEqual(read_attachment(result["storage_path"], base_dir=temp_dir), payload)

    def test_rejects_path_traversal_on_read(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaises(AttachmentValidationError):
                read_attachment("../outside.pdf", base_dir=temp_dir)


if __name__ == "__main__":
    unittest.main()
