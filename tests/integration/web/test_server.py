from procday.presentation.web.server import FRONTENDS_DIR, frontend_dir


def test_a_name_selects_that_frontends_build():
    assert frontend_dir("default") == FRONTENDS_DIR / "default" / "dist"
    assert frontend_dir("dark") == FRONTENDS_DIR / "dark" / "dist"


def test_a_path_is_used_directly_or_through_its_dist(tmp_path):
    assert frontend_dir(str(tmp_path)) == tmp_path
    (tmp_path / "dist").mkdir()
    assert frontend_dir(str(tmp_path)) == tmp_path / "dist"
