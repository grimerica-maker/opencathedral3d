import pytest
from oc3d.rights import assess, classify_licence

@pytest.mark.parametrize("raw,want", [
    ("cc-by-4.0", "cc_by"), ("CC BY 4.0", "cc_by"), ("CC Attribution", "cc_by"), ("by", "cc_by"),
    ("https://creativecommons.org/licenses/by/4.0/", "cc_by"),
    ("cc-by-sa-2.5", "cc_by_sa"), ("CC BY-SA 4.0", "cc_by_sa"), ("CC Attribution-ShareAlike", "cc_by_sa"),
    ("cc-zero", "cc0"), ("CC0", "cc0"), ("https://creativecommons.org/publicdomain/zero/1.0/", "cc0"), ("CC0-1.0", "cc0"),
    ("Public domain", "public_domain"), ("http://creativecommons.org/publicdomain/mark/1.0/", "public_domain"),
    ("cc-by-nc-sa-4.0", "restricted"), ("CC BY-NC 4.0", "restricted"), ("CC Attribution-NonCommercial", "restricted"),
    ("cc-by-nd-4.0", "restricted"), ("CC Attribution-NoDerivs", "restricted"), ("https://creativecommons.org/licenses/by-nc/4.0/", "restricted"),
    ("Free Standard", "restricted"), ("Editorial", "restricted"),
    ("", "unknown"), (None, "unknown"), ("NOASSERTION", "unknown"), ("MIT-ish", "unknown"),
])
def test_classes(raw, want):
    assert classify_licence(raw)[0] == want

def test_google_earth_copy_is_restricted_even_when_marked_cc_by():
    v = assess({"sketchfab": "CC Attribution"}, "by blender & google earth")
    assert v.rights == "restricted" and not v.publishable

def test_a_maps_link_is_not_a_map_copy():
    assert assess({"sketchfab": "CC Attribution"}, "located here https://www.google.com/maps/place/x").publishable

def test_changed_licence_blocks_publication():  # Amiens nave: Zenodo says CC BY, the original page no longer does
    v = assess({"zenodo": "cc-by-4.0", "sketchfab": "Free Standard"})
    assert v.rights == "unknown" and "licence_conflict" in v.flags

def test_agreeing_sources_pass():
    assert assess({"zenodo": "cc-by-4.0", "sketchfab": "CC Attribution"}, "573 images, Sony A6400").publishable

def test_third_party_video_is_held():
    v = assess({"zenodo": "cc-by-4.0"}, "extracted frames from drone videos from Youtube")
    assert v.rights == "cc_by" and not v.publishable

def test_silence_is_not_permission():
    assert not assess({}).publishable
