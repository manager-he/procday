from procday.presentation.web.server import FRONTENDS_DIR, frontend_dir


def test_a_name_selects_that_frontends_build():
    assert frontend_dir("default") == FRONTENDS_DIR / "default" / "dist"


def test_a_frontend_without_a_build_step_is_served_as_it_is(tmp_path):
    (tmp_path / "plain").mkdir()
    assert frontend_dir(str(tmp_path / "plain")) == tmp_path / "plain"
    assert frontend_dir("anime") == FRONTENDS_DIR / "anime"


def test_an_unbuilt_frontend_with_a_build_step_is_not_served_from_its_sources(tmp_path):
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "index.html").write_text("<script src='/src/main.tsx'></script>")
    assert frontend_dir(str(tmp_path)) == tmp_path / "dist"


def test_a_path_is_used_directly_or_through_its_dist(tmp_path):
    assert frontend_dir(str(tmp_path)) == tmp_path
    (tmp_path / "dist").mkdir()
    assert frontend_dir(str(tmp_path)) == tmp_path / "dist"
