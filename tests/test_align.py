import numpy as np

from parallel_reader.align import align_chapter


def _v(*active, dim=32):
    x = np.zeros(dim, dtype=np.float32)
    for a in active:
        x[a] = 1.0
    n = np.linalg.norm(x)
    return x / n if n else x


def test_perfect_1to1():
    jp = np.vstack([_v(0), _v(1), _v(2)])
    en = np.vstack([_v(0), _v(1), _v(2)])
    groups = align_chapter(jp, en)
    assert [g.relation for g in groups] == ["1to1"] * 3
    assert all(g.confidence > 0.99 for g in groups)


def test_merge_detected():
    # jp0+jp1 together match en0; jp2 matches en1
    jp = np.vstack([_v(0, 1), _v(2, 3), _v(9)])
    en = np.vstack([_v(0, 1, 2, 3), _v(9)])
    groups = align_chapter(jp, en)
    assert groups[0].relation == "merge"
    assert groups[0].jp == [0, 1] and groups[0].en == [0]
    assert groups[1].relation == "1to1"


def test_split_detected():
    jp = np.vstack([_v(0, 1, 2, 3), _v(9)])
    en = np.vstack([_v(0, 1), _v(2, 3), _v(9)])
    groups = align_chapter(jp, en)
    assert groups[0].relation == "split"
    assert groups[0].jp == [0] and groups[0].en == [0, 1]


def test_dropped_paragraph_becomes_jp_only():
    jp = np.vstack([_v(0), _v(7), _v(1)])   # _v(7) has no EN counterpart
    en = np.vstack([_v(0), _v(1)])
    groups = align_chapter(jp, en)
    rels = [g.relation for g in groups]
    assert rels == ["1to1", "jp_only", "1to1"]
    gap = groups[1]
    assert gap.jp == [1] and gap.en == [] and gap.confidence == 0.0


def test_added_paragraph_becomes_en_only():
    jp = np.vstack([_v(0), _v(1)])
    en = np.vstack([_v(0), _v(7), _v(1)])
    groups = align_chapter(jp, en)
    assert [g.relation for g in groups] == ["1to1", "en_only", "1to1"]


def test_adjacent_drop_and_addition_do_not_pair():
    jp = np.vstack([_v(0), _v(7), _v(1)])
    en = np.vstack([_v(0), _v(8), _v(1)])   # 7 and 8 are unrelated
    groups = align_chapter(jp, en)
    rels = sorted(g.relation for g in groups)
    assert rels == ["1to1", "1to1", "en_only", "jp_only"]


def test_low_confidence_surfaces_not_hidden():
    # weak but real pair: confidence should be low-but-nonzero, not a gap
    a = _v(0, 1, 2, 3)
    b = (0.4 * _v(0) + 0.9 * _v(9))
    b = b / np.linalg.norm(b)
    jp = np.vstack([a])
    en = np.vstack([b])
    groups = align_chapter(jp, en)
    assert groups[0].relation == "1to1"
    assert 0.0 < groups[0].confidence < 0.5


def test_empty_inputs():
    z = np.zeros((0, 8), dtype=np.float32)
    assert align_chapter(z, z) == []
    jp = np.vstack([_v(0)])
    groups = align_chapter(jp, z)
    assert [g.relation for g in groups] == ["jp_only"]
