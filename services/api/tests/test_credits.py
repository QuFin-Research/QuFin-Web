"""The credit line each publisher asks for is the one shown (rule 7, licence register)."""

from app.data.credits import CREDITS, DERIVED_NOTE, credit_for


def test_imf_credit_names_the_database_and_links_the_portal():
    line, url = credit_for("International Monetary Fund", "International Monetary Fund (x)", "IFS")
    assert line == "Source: International Monetary Fund, IFS."
    assert url == "https://data.imf.org"


def test_world_bank_is_credited_as_the_world_bank_group_and_names_its_dataset():
    line, url = credit_for("World Bank", "World Bank (from national sources)", "anything")
    assert line == "Source: The World Bank Group, World Development Indicators."
    assert url == "https://data.worldbank.org"


def test_statistics_canada_credit_carries_the_licence_wording():
    line, _ = credit_for("Statistics Canada", "Statistics Canada", "Retail trade")
    assert line.startswith("Source: Statistics Canada, Retail trade.")
    assert "'as is' basis with the permission of Statistics Canada" in line


def test_an_unknown_publisher_is_still_named_and_has_no_link():
    assert credit_for("Some Agency", None, "Index") == ("Source: Some Agency, Index.", None)
    assert credit_for(None, "Fallback Name") == ("Source: Fallback Name.", None)


def test_every_credit_has_a_name_and_the_derived_note_says_qufin_calculates():
    assert all(c.name for c in CREDITS.values())
    assert "calculated by QuFin" in DERIVED_NOTE
