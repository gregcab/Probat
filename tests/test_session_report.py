from pathlib import Path

from docx import Document
from PIL import Image

from probat.report_docx import export_docx
from probat.session import TestSession, safe_name, status_label


def _img(color=(200, 30, 30), size=(320, 200)):
    return Image.new("RGB", size, color)


def test_add_save_reload(tmp_path: Path):
    s = TestSession(project="CRM", test_case_id="TC-42", test_title="Login / logout", tester="QA")
    s1 = s.add_capture(_img(), tmp_path, mode="window", window_title="CRM - Login")
    s2 = s.add_capture(_img((0, 0, 255)), tmp_path, mode="area")
    s1.status, s2.status = "Pass", "Fail"
    s2.comment = "Expected welcome page, got error 500"
    s.save()

    assert s.folder.name.endswith("TC-42_Login_logout")
    assert (s.folder / "session.json").exists()
    assert s1.caption == "CRM - Login"  # defaults to the window title

    loaded = TestSession.load(s.folder / "session.json")
    assert loaded.test_case_id == "TC-42"
    assert [st.status for st in loaded.steps] == ["Pass", "Fail"]
    assert loaded.steps[1].comment.startswith("Expected")
    assert loaded.overall_status == "Fail"
    assert loaded.image_path(loaded.steps[0]).exists()


def test_move_remove_and_status(tmp_path: Path):
    s = TestSession(test_case_id="T1")
    a = s.add_capture(_img(), tmp_path)
    b = s.add_capture(_img(), tmp_path)
    assert s.overall_status == "Info"
    s.move_step(b, -1)
    assert s.steps == [b, a]
    s.move_step(b, -5)  # clamped
    assert s.steps == [b, a]
    path = s.image_path(a)
    s.remove_step(a)
    assert not path.exists() and s.steps == [b]
    b.status = "Pass"
    assert s.overall_status == "Pass"
    assert TestSession().overall_status == "Not run"


def test_second_session_same_name_gets_new_folder(tmp_path: Path):
    a = TestSession(test_case_id="X", created="2026-01-01T10:00:00")
    a.add_capture(_img(), tmp_path)
    b = TestSession(test_case_id="X", created="2026-01-01T11:00:00")
    b.add_capture(_img(), tmp_path)
    assert a.folder != b.folder


def test_replace_image_keep_original(tmp_path: Path):
    s = TestSession()
    st = s.add_capture(_img(), tmp_path)
    s.replace_image(st, _img((0, 255, 0)), keep_original=True)
    assert st.original and (s.folder / st.original).exists()
    assert Image.open(s.image_path(st)).getpixel((1, 1)) == (0, 255, 0)
    st2 = s.add_capture(_img(), tmp_path)
    s.replace_image(st2, _img((0, 255, 0)), keep_original=False)
    assert st2.original == ""
    assert len(list(s.folder.glob("*.orig.png"))) == 1


def test_old_english_session_still_loads_and_shows_french(tmp_path: Path):
    """Statuses are stored as English keys; sessions from the first version keep working."""
    s = TestSession(test_case_id="OLD")
    st = s.add_capture(_img(), tmp_path)
    st.status = "Blocked"
    s.save()
    loaded = TestSession.load(s.folder)
    assert loaded.steps[0].status == "Blocked"
    assert status_label(loaded.steps[0].status) == "Bloqué"
    assert status_label(loaded.overall_status) == "Bloqué"
    assert status_label("Not run") == "Non exécuté"
    assert status_label("unknown") == "unknown"


def test_safe_name():
    assert safe_name('a/b:c*?"<>|') == "a_b_c"
    assert safe_name("   ") == "session"


def test_export_docx(tmp_path: Path):
    s = TestSession(project="CRM", test_case_id="TC-1", test_title="Create customer",
                    tester="Alice", environment="UAT", version="2.3.1",
                    description="Create a customer and check it appears in the list.")
    for i, status in enumerate(["Pass", "Pass", "Fail"]):
        st = s.add_capture(_img(size=(1600 + i * 100, 900)), tmp_path, window_title=f"Win {i}")
        st.status = status
        st.caption = f"Step caption {i}"
    s.steps[2].comment = "Button stays greyed out"
    out = export_docx(s)
    assert out.exists() and out.suffix == ".docx"

    doc = Document(str(out))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Preuve de test – Create customer" in text
    assert "Étape 3 – Step caption 2" in text
    assert "Statut : Échec" in text
    assert "Button stays greyed out" in text
    assert len(doc.inline_shapes) == 3
    # every image fits within the page width
    sec = doc.sections[0]
    usable = sec.page_width - sec.left_margin - sec.right_margin
    assert all(shape.width <= usable for shape in doc.inline_shapes)
    cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
    assert "Échec" in cells and "Réussi" in cells and "TC-1" in cells and "UAT" in cells
    assert "Résultat global" in cells and "ID du cas de test" in cells
    assert out.name.startswith("Preuve_TC-1")


def test_export_empty_session(tmp_path: Path):
    s = TestSession(test_title="Nothing")
    s.ensure_folder(tmp_path)
    out = export_docx(s, tmp_path / "x.docx")
    assert Document(str(out)).paragraphs
