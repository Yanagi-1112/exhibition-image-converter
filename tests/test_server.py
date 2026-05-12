from app.server import _unique_archive_name


def test_unique_archive_name_adds_suffix_for_duplicates():
    used_names: dict[str, int] = {}

    assert _unique_archive_name("sample_instagram.jpg", used_names) == "sample_instagram.jpg"
    assert _unique_archive_name("sample_instagram.jpg", used_names) == "sample_instagram_2.jpg"
    assert _unique_archive_name("sample_instagram.jpg", used_names) == "sample_instagram_3.jpg"

