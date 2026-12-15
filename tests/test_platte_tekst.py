from synoptikon.md import platte_tekst


def test_markdown_wordt_platte_tekst():
    assert platte_tekst("**AG München, Urt. v. 1.2.2020**") == "AG München, Urt. v. 1.2.2020"
    assert platte_tekst("Wat zegt *§ 346* BGB?") == "Wat zegt § 346 BGB?"


def test_html_en_leeg():
    assert platte_tekst("<b>Rücktritt</b> und Wertersatz") == "Rücktritt und Wertersatz"
    assert platte_tekst(None) == ""
    assert platte_tekst("a < b") == "a < b"
