# -*- coding: utf-8 -*-
"""
Tests for the weak-connection cleanup, `Segmenter._remove_connecting_fragments`.
細い接続の除去 `Segmenter._remove_connecting_fragments` のテスト。

No golden of the regression suite runs this step, because `apply_no_connecting`
is off by default, so these tests pin what it does: it cuts a one-pixel bridge,
removes a component that erodes to `area_min_connecting` pixels or fewer, and
does not erode a component from the image border.
`apply_no_connecting` は既定で無効のため、回帰テストの基準データはこの処理を
通らない。そこで本テストが、1 画素幅の橋を切ること、収縮後に
`area_min_connecting` 画素以下になる成分を除くこと、画像の縁から成分を削らない
ことを固定する。
"""

import warnings

import numpy as np
import pytest
from scipy.ndimage import label

from afm_nanofiber_analyzer.segmenter import Segmenter


def _clean(mask: np.ndarray, area_min_connecting: int = 3) -> np.ndarray:
    seg = Segmenter(area_min_connecting=area_min_connecting)
    return seg._remove_connecting_fragments(mask.copy())


@pytest.mark.parametrize("turns", [0, 1, 2, 3])
def test_band_along_the_image_border_is_kept(turns):
    """A two-pixel band on any border survives: outside the image counts as fiber."""
    band = np.zeros((20, 40), dtype=bool)
    band[0:2, :] = True
    band = np.rot90(band, turns)
    assert np.array_equal(_clean(band), band)


def test_one_pixel_bridge_is_cut():
    """Two blocks joined by a one-pixel bridge come out as two components."""
    mask = np.zeros((20, 40), dtype=bool)
    mask[5:12, 5:12] = True
    mask[5:12, 20:27] = True
    mask[8, 12:20] = True
    out = _clean(mask)
    assert label(out)[1] == 2
    assert not out[8, 13:19].any()


@pytest.mark.parametrize("side, kept", [(3, False), (5, True)])
def test_component_left_small_by_the_erosion_is_removed(side, kept):
    """A 3x3 block erodes to 1 pixel and is removed; a 5x5 block erodes to 9 and stays."""
    mask = np.zeros((20, 20), dtype=bool)
    mask[8:8 + side, 8:8 + side] = True
    out = _clean(mask)
    assert out.any() == kept
    assert not (out & ~mask).any()


def test_runs_without_deprecation_warnings():
    """The morphology calls are not ones scikit-image has deprecated."""
    mask = np.zeros((20, 40), dtype=bool)
    mask[5:12, 5:30] = True
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        warnings.simplefilter("error", FutureWarning)
        _clean(mask)
