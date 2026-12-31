from itertools import pairwise

import pytest
from pydantic import ValidationError

from real_estate_ai.modules.properties.demo import demo_id, listing
from real_estate_ai.modules.properties.public import PropertyFields


def test_catalogue_covers_and_galleries():
    items = [listing(i)[0] for i in range(188)]
    assert {n for item in items for n in item.photos} == set(range(10, 74))
    for item in items:
        cover, second, third = item.photos
        assert len(set(item.photos)) == 3
        if item.kind == "house":
            assert cover in (range(50, 55) if item.floors == 1 else range(55, 60))
            assert not set(item.photos) & set(range(60, 70))
        else:
            assert 60 <= third <= 69
            assert 10 <= second <= 43
            if item.kind == "room":
                assert 44 <= cover <= 49
            else:
                assert 10 <= cover <= 43
                vacant = {14, 15, 26, 27, 38, 39}
                if item.furnished is not None:
                    assert bool(vacant.intersection(item.photos)) == (not item.furnished)

    covers = [x.photos[0] for x in items]
    for i, cover in enumerate(covers):
        assert cover not in covers[max(0, i - 5) : i]
    for key in (lambda p: p.price, lambda p: -p.price, lambda p: -p.area):
        order = sorted(range(len(items)), key=lambda i: (key(items[i]), demo_id(i)))
        assert all(covers[a] != covers[b] for a, b in pairwise(order))


def test_media_ids_are_independent_of_gallery_length():
    fields = listing(0)[0].model_dump()
    PropertyFields.model_validate(fields | {"photos": [1, 10, 73]})
    for invalid in ([74], [0], [10, 10], list(range(10, 20))):
        with pytest.raises(ValidationError):
            PropertyFields.model_validate(fields | {"photos": invalid})
