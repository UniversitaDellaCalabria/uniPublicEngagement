from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from template.settings import ATTACH_NAME_MAX_LEN, MAX_UPLOAD_SIZE
from template.validators import (
    validate_file_extension,
    validate_file_length,
    validate_file_size,
)


class _FieldFileStub:
    """Simula il FieldFile che i validator ricevono dal modello."""

    def __init__(self, uploaded):
        self.file = uploaded
        self.name = uploaded.name
        self.size = uploaded.size


def _file(name="doc.pdf", content=b"x", content_type="application/pdf"):
    return _FieldFileStub(SimpleUploadedFile(name, content, content_type=content_type))


class ValidatorsTest(SimpleTestCase):
    def test_extension_ok(self):
        validate_file_extension(_file())

    def test_extension_ko(self):
        with self.assertRaises(ValidationError):
            validate_file_extension(_file("a.exe", content_type="application/x-msdownload"))

    def test_size(self):
        f = _file()
        f.size = int(MAX_UPLOAD_SIZE) + 1
        with self.assertRaises(ValidationError):
            validate_file_size(f)
        f.size = int(MAX_UPLOAD_SIZE)
        validate_file_size(f)

    def test_name_length(self):
        validate_file_length(_file("a" * (ATTACH_NAME_MAX_LEN - 4) + ".pdf"))
        with self.assertRaises(ValidationError):
            validate_file_length(_file("a" * ATTACH_NAME_MAX_LEN + ".pdf"))
