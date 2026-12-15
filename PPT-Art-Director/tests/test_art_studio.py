"""Regression coverage for target selection and isolated shared workbench intake."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image

import app
import art_studio as studio
from scripts.studio_draft import sections


class StudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.root = root
        for attr, path in (
            ("DATA", root),
            ("PROJECTS", root / "projects"),
            ("LIBRARY", root / "library"),
            ("STYLES", root / "styles"),
        ):
            ctx = patch.object(app, attr, path)
            ctx.start()
            self.addCleanup(ctx.stop)

    def make(self, **kwargs):
        defaults = dict(
            title="测试", text="第一节\n内容一\n---\n第二节\n内容二", method="quick", output_format="pptx"
        )
        with patch.object(studio, "start") as start:
            result = studio.create({**defaults, **kwargs})
            folder = studio.job(result["id"])
            start.assert_called_once_with(folder, "prepare")
        return folder, studio.load(folder / "record.json")

    def test_explicit_format_and_original_api(self):
        with self.assertRaises(ValueError):
            studio.create({"title": "缺少目标"})
        with self.assertRaises(ValueError):
            studio.create(
                dict(output_format="pptx", method="quick", title="应用", source={"name": "test.pptx"})
            )
        with patch.object(app, "upload_project", return_value={"id": "classic"}) as upload:
            raw = {"data": "YWJj", "name": "a.pptx", "style": "s"}
            self.assertEqual(app.Handler.action(None, "/api/project", raw)["id"], "classic")
            with self.assertRaises(ValueError):
                app.Handler.action(None, "/api/project", {**raw, "output_format": "html"})
            upload.assert_called_once_with("a.pptx", b"abc", "s", "native", False)

    def test_draft_round_trip_and_idempotent_import(self):
        folder, rec = self.make(source=None)
        studio.prepare(folder, rec)
        studio.accept(folder, rec)
        self.assertEqual(studio.listing()[0]["pages"], 2)
        self.assertFalse(app.PROJECTS.exists())
        pages = sections(folder / "input.pptx", "标题", "", folder / "pictures")
        self.assertEqual([p[0] for p in pages], ["第一节", "第二节"])
        self.assertEqual(pages[0][1], ["内容一"])

        def upload(name, data, style):
            self.assertEqual(style, "s")
            target = app.PROJECTS / "classic"
            target.mkdir(parents=True)
            (target / "project.json").write_text("{}")
            return {"id": "classic"}

        with patch.object(app, "upload_project", side_effect=upload) as importer:
            for _ in range(2):
                result = studio.post("/api/studio/import-pptx", dict(id=rec["id"], style="s"))
                self.assertEqual(result["project"], "classic")
            importer.assert_called_once()

    def test_docx_paragraphs_and_heading_split(self):
        path = self.root / "source.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(
                "word/document.xml",
                '<w:doc xmlns:w="test"><w:p><w:r><w:t>标题</w:t></w:r></w:p><w:p><w:t>正文</w:t></w:p></w:doc>',
            )
        self.assertEqual(sections(path, "word", "", self.root), [("标题", ["正文"], [])])
        self.assertEqual(len(sections(None, "m", "# 一\n甲\n## 二\n乙", self.root)), 2)

    def test_only_publishable_files_visible(self):
        base = self.root / "decks" / "演示"
        names = (
            "index.html",
            "assets/图.png",
            "runtime/script.js",
            "assets/.temp/test.png",
            "verify/test.png",
            "original.pptx",
            "work/task.md",
            "deck.json",
            "assets/secret.py",
        )
        for name in names:
            path = base / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"test")
        rec = studio.listing()[0]
        self.assertEqual(rec["output_format"], "html")
        self.assertEqual(studio.deck_dir(rec["id"]), base)
        self.assertCountEqual([k for k, _ in studio.files(base)], names[:3])
        for bad in ("../index.html", "runtime/../record.json", "/source.docx", "assets/.env"):
            self.assertFalse(studio.deliverable(bad))
        with self.assertRaises(ValueError):
            studio.job("../projects")

    def test_only_accept_selected_concept_and_frozen_proof(self):
        with patch.object(studio, "DECK", self.root):
            (self.root / "scripts").mkdir()
            (self.root / "scripts/verify_deck.py").touch()
            folder, rec = self.make(output_format="html", method="chat", covers=3)
            work = folder / "work"
            with self.assertRaises(ValueError):
                studio.accept(folder, rec)
            (work / "plan.md").write_text("方案", "utf8")
            for i in range(1, 4):
                Image.new("RGB", (800, 450), (10 * i, 20, 30)).save(work / f"cover-{i}.png")
            studio.accept(folder, rec)
            (work / "plan.md").write_text("改动", "utf8")
            (work / "cover-2.png").write_bytes(b"other")
            with patch.object(studio, "start") as start:
                with self.assertRaises(ValueError):
                    studio.post("/api/studio/choose", dict(id=rec["id"], cover=4))
                studio.post("/api/studio/choose", dict(id=rec["id"], cover=2))
                start.assert_called_once_with(folder, "run")
                with self.assertRaises(ValueError):
                    studio.post("/api/studio/choose", dict(id=rec["id"], cover=1))
            self.assertEqual((work / "plan.md").read_text("utf8"), "方案")
            self.assertEqual((work / "cover-2.png").read_bytes(), (folder / "proof/cover-2.png").read_bytes())
            self.assertIn("cover-2.png", (work / "task.md").read_text("utf8"))
            with self.assertRaises(ValueError):
                studio.deck_dir(rec["id"])
            with self.assertRaises(ValueError):
                studio.post("/api/studio/import-pptx", dict(id=rec["id"]))

    def test_external_projects_never_change_original_records(self):
        record = app.PROJECTS / "old/project.json"
        record.parent.mkdir(parents=True)
        old = b'{"status":"ready","id":"old"}'
        record.write_bytes(old)
        folder, _ = self.make()
        studio.update(folder, status="running")
        self.assertEqual(studio.listing()[0]["status"], "interrupted")
        self.assertEqual(record.read_bytes(), old)
        self.assertNotIn("text", studio.listing()[0])

    def test_task_instructions_cover_both_antigravity_and_codex_hosts(self):
        with patch.object(studio, "DECK", self.root):
            (self.root / "scripts").mkdir()
            (self.root / "scripts/verify_deck.py").touch()
            html_folder, html_rec = self.make(output_format="html", method="chat", covers=1)
            studio.task(html_folder, html_rec)
            html_task = (html_folder / "work/task.md").read_text("utf8")
            self.assertIn("image-generator", html_task)
            self.assertIn("editions", html_task)
            self.assertIn("antigravity", html_task)
            self.assertIn("skills", html_task)

            pptx_folder, pptx_rec = self.make(output_format="pptx", method="chat")
            studio.task(pptx_folder, pptx_rec)
            pptx_task = (pptx_folder / "work/task.md").read_text("utf8")
            self.assertIn("draft.pptx", pptx_task)
            self.assertIn("ppt-art-director/skills/ppt-master", pptx_task)
            self.assertIn("image-generator", pptx_task)
