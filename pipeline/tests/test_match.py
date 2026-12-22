from oc3d.discover import Matcher
M = Matcher([dict(id="a", name="Rouen Cathedral", sitelinks=60), dict(id="b", name="St. Peter's Cathedral", sitelinks=5), dict(id="c", name="St Peter's Cathedral", sitelinks=4),
             dict(id="d", name="Zagreb Cathedral", sitelinks=40), dict(id="e", name="Zagreb Orthodox Cathedral", sitelinks=9), dict(id="f", name="Holy Trinity Cathedral of Tbilisi", sitelinks=50)])
def test_named_place(): assert M.match("Cathedral Notre-Dame at Rouen")[0] == "a"
def test_generic_name_matches_nothing(): assert M.match("St Peter's Cathedral")[0] is None
def test_more_specific_needs_all_words(): assert M.match("Zagreb Cathedral facade, Croatia")[0] == "d"
def test_trinity_tbilisi(): assert M.match("Holy Trinity Cathedral of Tbilisi (LQ)")[0] == "f"
def test_invented(): assert M.match("Gothic fantasy cathedral")[0] is None
def test_dedications_are_not_places():
    m = Matcher([dict(id="x", name="Basílica de la Inmaculada Concepción", sitelinks=9), dict(id="y", name="Cathedral of Ciudad Real", sitelinks=9)])
    assert m.match("Catedral Basílica de la Inmaculada Concepción, Mazatlán")[0] is None and m.match("capellan Real de la ciudad, Cathedral")[0] is None
