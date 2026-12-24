"""The credit line each publisher asks for is the one shown (rule 7, licence register)."""

from app.data.credits import CREDITS, DERIVED_NOTE, credit_for


def test_imf_credit_names_the_database_and_links_the_portal():
    line, url = credit_for("International Monetary Fund", "International Monetary Fund (x)", "IFS")
    assert line == "Source: IMF, IFS."
    assert url == "https://data.imf.org"


def test_world_bank_is_credited_as_the_world_bank_group_and_names_its_dataset():
    line, url = credit_for("World Bank", "World Bank (from national sources)", "anything")
    assert line == "Source: World Bank, World Development Indicators."
    assert url == "https://data.worldbank.org"


def test_statistics_canada_credit_carries_the_licence_wording():
    line, _ = credit_for("Statistics Canada", "Statistics Canada", "Retail trade")
    assert line.startswith("Source: StatCan, Retail trade.")
    assert "'as is' basis with the permission of Statistics Canada" in line


def test_an_unknown_publisher_is_still_named_and_has_no_link():
    assert credit_for("Some Agency", None, "Index") == ("Source: Some Agency, Index.", None)
    assert credit_for(None, "Fallback Name") == ("Source: Fallback Name.", None)


def test_every_credit_has_a_name_and_the_derived_note_says_qufin_calculates():
    assert all(c.name for c in CREDITS.values())
    assert "calculated by QuFin" in DERIVED_NOTE


def test_long_publisher_names_are_shortened():
    from app.data.credits import short_name

    assert short_name("Bank for International Settlements") == "BIS"
    assert short_name("Board of Governors of the Federal Reserve System") == "Federal Reserve"
    assert short_name("Some Agency") == "Some Agency"


def test_joint_sources_are_shortened_part_by_part_and_never_end_in_two_periods():
    from app.data.credits import short_name

    assert short_name("U.S. Census Bureau; U.S. Department of Housing and Urban Development") == (
        "Census; HUD"
    )
    line, _ = credit_for("Lewis, Daniel J.; Mertens, Karel; Stock, James H.", None)
    assert line == "Source: Lewis, Mertens and Stock."
    assert credit_for("JP. Cabinet Office", None)[0] == "Source: Japan Cabinet Office."


def test_brazil_and_singapore_follow_the_terms_read_on_24_december():
    from app.data.licences import COMMERCIAL_CONDITIONS, licence_reason

    bcb, sg = "Banco Central do Brasil", "Singapore Department of Statistics"
    assert "IBGE" in (licence_reason("BCB_24369", bcb, None) or "")
    assert licence_reason("BCB_22707", bcb, None) is None
    assert licence_reason("SINGSTAT_UNE", sg, None) is None
    assert "https://data.gov.sg/open-data-licence" in credit_for(sg, None)[0]
    assert "before they buy" in COMMERCIAL_CONDITIONS["BoC"]


def test_every_commercial_condition_belongs_to_a_publisher_the_page_names():
    from app.data.credits import SHORT_NAMES
    from app.data.licences import COMMERCIAL_CONDITIONS

    names = {c.name for c in CREDITS.values()} | set(SHORT_NAMES.values())
    assert set(COMMERCIAL_CONDITIONS) <= names


def test_pending_publishers_are_tagged_and_cleared_ones_are_not():
    from app.data.licences import licence_reason

    assert licence_reason("IMF_RES_BRN", "International Monetary Fund", None)
    assert licence_reason("X", "Swiss National Bank", None)
    assert licence_reason("CSD_CPI", "Census and Statistics Department (C&SD)", None)
    assert licence_reason("HKMA_HIBOR_3M", "Hong Kong Monetary Authority (HKMA)", None) is None
    assert licence_reason("ABS_X", "Australian Bureau of Statistics", None) is None
    assert licence_reason("X", "World Bank", None) is None
