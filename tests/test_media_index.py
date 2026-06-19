"""MediaIndex store — register/get/list/delete/stats (shared media pool core)."""
import pytest

from media_index.store import MediaIndex


def _item(iid="hoshimi", **over):
    base = {
        "id": iid, "kind": "epub_pair",
        "title_jp": "星見高校の屋上で", "title_en": "On the Rooftop of Hoshimi High",
        "series": "Hoshimi", "cover_ref": "covers/hoshimi.jpg",
        "source_paths": {"jp_epub": "/lib/hoshimi.jp.epub",
                         "en_epub": "/lib/hoshimi.en.epub"},
        "has_audio": True, "langs": ["ja", "en"],
        "origin_app": "parallel-reader", "checksum": "abc123",
        "meta": {"volume": 1},
    }
    base.update(over)
    return base


def test_register_and_get_roundtrip(tmp_path):
    mi = MediaIndex(tmp_path / "m.sqlite")
    out = mi.register(_item())
    assert out["id"] == "hoshimi"
    got = mi.get("hoshimi")
    assert got["title_jp"] == "星見高校の屋上で"
    assert got["source_paths"]["jp_epub"].endswith("hoshimi.jp.epub")
    assert got["has_audio"] is True and got["langs"] == ["ja", "en"]
    assert got["meta"] == {"volume": 1}
    mi.close()


def test_upsert_preserves_added_at_bumps_updated(tmp_path):
    mi = MediaIndex(tmp_path / "m.sqlite")
    first = mi.register(_item())
    again = mi.register(_item(title_en="On the Roof of Hoshimi High"))
    assert again["added_at"] == first["added_at"]      # preserved
    assert again["updated_at"] >= first["updated_at"]
    assert mi.get("hoshimi")["title_en"] == "On the Roof of Hoshimi High"
    assert len(mi.list()) == 1                          # upsert, not duplicate
    mi.close()


def test_cross_app_visibility_and_filters(tmp_path):
    mi = MediaIndex(tmp_path / "m.sqlite")
    # Parallel Reader registers an EPUB pair...
    mi.register(_item("hoshimi", origin_app="parallel-reader"))
    # ...the audiobook generator registers an audiobook for the same story...
    mi.register(_item("hoshimi-audio", kind="audiobook", has_audio=True,
                      origin_app="audiobook-gen",
                      source_paths={"audiobook": "/lib/hoshimi.m4b"}))
    # ...the AV reader registers a character image.
    mi.register(_item("hoshimi-char-haruka", kind="image_character",
                      has_audio=False, origin_app="av-reader",
                      source_paths={"image": "/lib/haruka.png"}))
    # All apps see all items regardless of who registered them.
    assert len(mi.list()) == 3
    assert {i["id"] for i in mi.list(kind="audiobook")} == {"hoshimi-audio"}
    assert {i["id"] for i in mi.list(origin="av-reader")} == {"hoshimi-char-haruka"}
    assert len(mi.list(has_audio=True)) == 2
    assert {i["id"] for i in mi.list(q="haruka")} == {"hoshimi-char-haruka"}
    mi.close()


def test_soft_delete_and_checksum_dedupe(tmp_path):
    mi = MediaIndex(tmp_path / "m.sqlite")
    mi.register(_item("a", checksum="dup"))
    mi.register(_item("b", checksum="dup"))
    assert {i["id"] for i in mi.find_by_checksum("dup")} == {"a", "b"}
    assert mi.delete("a") is True
    assert mi.get("a") is None
    assert mi.get("a", include_deleted=True)["deleted"] is True
    assert {i["id"] for i in mi.find_by_checksum("dup")} == {"b"}
    mi.close()


def test_stats_and_validation(tmp_path):
    mi = MediaIndex(tmp_path / "m.sqlite")
    mi.register(_item("a", kind="epub_pair"))
    mi.register(_item("b", kind="audiobook"))
    s = mi.stats()
    assert s["total"] == 2 and s["by_kind"]["epub_pair"] == 1
    with pytest.raises(ValueError):
        mi.register({"id": "x", "kind": "nonsense"})
    with pytest.raises(ValueError):
        mi.register({"kind": "epub"})          # missing id
    mi.close()
