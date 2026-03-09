"""Tests for the code processor module."""

from ai_pr_reviewer.code_processor import CodeProcessor
from ai_pr_reviewer.models import PRFile


def _make_file(filename: str, patch: str, status: str = "modified") -> PRFile:
    return PRFile(
        filename=filename,
        status=status,
        additions=1,
        deletions=0,
        changes=1,
        patch=patch,
    )


SAMPLE_PATCH = """\
@@ -10,6 +10,8 @@ class UserService:
     def get_user(self, user_id):
-        return self.db.query(user_id)
+        user = self.cache.get(user_id)
+        if not user:
+            user = self.db.query(user_id)
+            self.cache.set(user_id, user)
+        return user
"""


class TestCodeProcessor:
    def test_process_files_produces_chunks(self):
        processor = CodeProcessor()
        files = [_make_file("src/service.py", SAMPLE_PATCH)]
        chunks = processor.process_files(files)
        assert len(chunks) >= 1
        assert chunks[0].filename == "src/service.py"
        assert chunks[0].language == "python"

    def test_skips_files_without_patch(self):
        processor = CodeProcessor()
        files = [PRFile(filename="binary.png", status="added", patch=None)]
        chunks = processor.process_files(files)
        assert len(chunks) == 0

    def test_language_detection(self):
        processor = CodeProcessor()
        assert processor._detect_language("app.py") == "python"
        assert processor._detect_language("index.ts") == "typescript"
        assert processor._detect_language("Main.java") == "java"
        assert processor._detect_language("styles.css") == "css"
        assert processor._detect_language("README.md") == "markdown"
        assert processor._detect_language("unknownfile.xyz") == "unknown"

    def test_large_patch_is_split(self):
        processor = CodeProcessor(chunk_size=50, chunk_overlap=10)
        large_patch = "@@ -1,100 +1,100 @@\n" + "x = 1\n" * 200
        files = [_make_file("big.py", large_patch)]
        chunks = processor.process_files(files)
        assert len(chunks) > 1

    def test_extract_line_number(self):
        processor = CodeProcessor()
        assert processor._extract_line_number("@@ -10,6 +15,8 @@ def foo") == 15
        assert processor._extract_line_number("invalid") is None

    def test_multiple_hunks(self):
        processor = CodeProcessor()
        patch = (
            "@@ -1,3 +1,4 @@\n"
            "+import os\n"
            " import sys\n"
            "@@ -20,3 +21,5 @@\n"
            "+def new_func():\n"
            "+    pass\n"
        )
        files = [_make_file("multi.py", patch)]
        chunks = processor.process_files(files)
        assert len(chunks) == 2
