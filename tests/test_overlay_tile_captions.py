"""File names under the thumbnails: how wide they may run."""
from __future__ import annotations

import pytest

from Imervue.gpu_image_view.overlay_tiles import caption_span


@pytest.mark.parametrize(("x0", "x1", "box", "span"), [
    (0, 128, 128, (0, 128)),
    (32, 96, 128, (0, 128)),        # a narrow portrait photo has the whole square for its name
    (10, 410, 128, (10, 400)),      # a photo wider than the square keeps its own width
])
def test_a_name_may_use_the_whole_square(x0, x1, box, span):
    assert caption_span(x0, x1, box) == pytest.approx(span)
