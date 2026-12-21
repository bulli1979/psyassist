from prom_api.surveys.addiction_match import match_free_text


def test_gaming_synonym_match():
    result = match_free_text("Hauptsächlich Fortnite und Playstation zocken")
    ids = {m["id"] for m in result["matches"]}
    assert "gaming" in ids
    assert result["low_risk_only"] is False


def test_casino_gambling():
    result = match_free_text("Am Wochenende ins Casino und an Spielautomaten")
    ids = {m["id"] for m in result["matches"]}
    assert "gambling" in ids


def test_sport_everyday_no_risk_match():
    result = match_free_text("Joggen und Laufen, zweimal pro Woche Sport im Verein")
    assert result["matches"] == []
    assert result["low_risk_only"] is False


def test_shopping_match():
    result = match_free_text("Viel Online Shopping bei Amazon")
    ids = {m["id"] for m in result["matches"]}
    assert "shopping" in ids


def test_empty_text():
    result = match_free_text("   ")
    assert result["matches"] == []