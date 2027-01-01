"""Indicator concepts: the human-readable name every user sees, shared across countries.

A concept is what an indicator measures, independent of who publishes it: "unemployment_rate"
is the US UNRATE today and the UK's ONS series later, both shown as "Unemployment Rate", so
economies can be compared side by side. Rules (RULEBOOK.md, rules 16-19):

- every catalog series maps to exactly one concept, and a country has at most one series per
  concept: no duplicated indicators;
- indices carry their standard name with the acronym first ("CPI – Consumer Price Index"),
  other indicators a short plain name; the explanation is one sentence for a general visitor; the
  official title and source code stay available to professionals (tooltip);
- a series that can be derived from stored ones is not stored (REDUNDANT below).
"""

from dataclasses import dataclass

from app.data.aliases import ALIASES
from app.data.ar_ids import AR_SERIES
from app.data.au_ids import ABS_SERIES, RBA_SERIES
from app.data.banxico_ids import BANXICO_SERIES
from app.data.bea_ids import BEA_SERIES
from app.data.bis_ids import BIS_COUNTRIES, BIS_SERIES
from app.data.boc_ids import BOC_SERIES
from app.data.boe_ids import BOE_SERIES
from app.data.boj_ids import BOJ_SERIES
from app.data.cb_yield_ids import CB_YIELDS
from app.data.census_ids import CENSUS_SERIES
from app.data.commodity_ids import COMMODITY_COUNTRY, ENERGY_SERIES, PRICE_SERIES
from app.data.ecb_bop_ids import ECB_BOP
from app.data.ecb_country_ids import ECB_COUNTRY_SERIES
from app.data.ecb_reserves_ids import ECB_RESERVES_XGOLD
from app.data.estat_ids import ESTAT_SERIES
from app.data.fso_ids import FSO_SERIES
from app.data.fx_ids import FX_RATES
from app.data.gap_ids import (
    BCB_COUNTRY,
    BCB_SERIES,
    EUROSTAT_SERIES,
    FRED_ADDITIONS,
    OECD_FLOW_SERIES,
    ONS_SERIES,
    SINGSTAT_COUNTRY,
    SINGSTAT_SERIES,
)
from app.data.hk_ids import HK_SERIES
from app.data.imf_flow_ids import IMF_FLOW_SERIES
from app.data.inegi_ids import INEGI_SERIES
from app.data.macro_catalog import BY_ID, OECD_SERIES
from app.data.macro_ids import IMF_CPI, OECD_MACRO
from app.data.mlit_ids import MLIT_SERIES
from app.data.mof_ids import MOF_SERIES
from app.data.my_ids import MY_SERIES
from app.data.national_cpi_ids import NATIONAL_CPI
from app.data.nbs_ids import NBS_COUNTRY, NBS_SERIES
from app.data.nz_ids import NZ_SERIES
from app.data.reserves_ids import RESERVES
from app.data.se_ids import SE_SERIES
from app.data.sg_ids import SG_SERIES
from app.data.snb_ids import SNB_SERIES
from app.data.stand_ins import STAND_INS
from app.data.statcan_ids import STATCAN_SERIES
from app.data.trade_volume_ids import TRADE_VOLUMES
from app.data.ua_ids import UA_SERIES
from app.data.worldbank_ids import WB_SERIES
from app.data.wto_ids import WTO_SERIES

# Globally recognised indicator acronyms and the full names they stand for. An indicator is known
# by this name everywhere in QuFin (database, API, charts, comparisons, backtests, docs), whatever
# a country's statistics office calls its own version: the euro area's HICP and the UK's CPI are
# both "CPI". Add an acronym here before using it in a name; tests enforce the format.
ACRONYMS: dict[str, str] = {
    "ECI": "Employment Cost Index",
    "CPI": "Consumer Price Index",
    "Core CPI": "Consumer Price Index ex Food and Energy",
    "Services CPI": "Consumer Price Index, Services",
    "PPI": "Producer Price Index",
    "GDP": "Real Gross Domestic Product",
    "NFP": "Nonfarm Payrolls",
    "PCE": "Real Personal Consumption Expenditures",
    "Core PCE": "PCE Price Index ex Food and Energy",
    "WEI": "Weekly Economic Index",
    "NFCI": "Chicago Fed National Financial Conditions Index",
    "STLFSI": "St. Louis Fed Financial Stress Index",
    "SPR": "Strategic Petroleum Reserve",
    "ULC": "Unit Labor Costs",
    "C&I Loans": "Commercial and Industrial Loans",
    "CLI": "Composite Leading Indicator",
    "BCI": "Business Confidence Index",
    "CCI": "Consumer Confidence Index",
    "NEER": "Nominal Effective Exchange Rate",
    "REER": "Real Effective Exchange Rate",
}

# Local names for an indicator that has a global name. They belong in the official title and
# tooltip only, never in a name, key or label QuFin shows.
LOCAL_ALIASES: dict[str, str] = {
    "HICP": "CPI",  # euro area harmonised index of consumer prices
    "CPIH": "CPI",  # UK CPI including owner occupiers' housing costs
    "Core HICP": "Core CPI",
}


@dataclass(frozen=True)
class Concept:
    name: str
    explanation: str

    @property
    def acronym(self) -> str | None:
        """The global acronym ("CPI") when the name leads with one, else None."""
        head, sep, _ = self.name.partition(" – ")
        return head if sep else None


CONCEPTS: dict[str, Concept] = {
    # --- Labour -------------------------------------------------------------------------------
    "factory_workweek": Concept(
        "Average Weekly Hours, Manufacturing",
        "Average weekly hours of factory workers; employers trim hours before they cut jobs.",
    ),
    "initial_jobless_claims": Concept(
        "Initial Jobless Claims",
        "New claims for unemployment benefits each week; a rise signals layoffs.",
    ),
    "continuing_jobless_claims": Concept(
        "Continuing Jobless Claims",
        "People still receiving unemployment benefits; shows how hard it is to find work.",
    ),
    "temporary_staffing_jobs": Concept(
        "Temporary Help Services Employment",
        "Temporary workers are hired first in upturns and let go first in downturns.",
    ),
    "job_openings": Concept(
        "JOLTS Job Openings",
        "Positions employers are trying to fill; a measure of demand for workers.",
    ),
    "quit_rate": Concept(
        "JOLTS Quits Rate",
        "Share of workers leaving their jobs each month; high when they expect to find better.",
    ),
    "employment_cost_index": Concept(
        "ECI – Employment Cost Index",
        "Employer cost of wages and benefits per hour worked; a key wage-inflation gauge.",
    ),
    "labour_cost_whole_economy": Concept(
        "Labour Cost Index, Whole Economy",
        "Employer cost per hour worked in businesses and public services together.",
    ),
    "yield_10y": Concept(
        "10-Year Government Bond Yield",
        "Government 10-year borrowing cost; the benchmark for long-term interest rates.",
    ),
    "yield_3m": Concept(
        "3-Month Government Bond Yield",
        "Short-term government borrowing cost; it follows the policy rate closely.",
    ),
    "employment": Concept(
        "Employment",
        "Persons in work across the whole economy; the euro area's headline measure of jobs.",
    ),
    "retail_trade_volume": Concept(
        "Retail Trade Volume",
        "Retail sales adjusted for price changes; a monthly read on household demand.",
    ),
    "industrial_producer_prices": Concept(
        "Industrial Producer Prices",
        "Prices that factories receive for the goods they sell at home; an early read on goods "
        "inflation.",
    ),
    "total_producer_prices": Concept(
        "Industrial Producer Prices, Home and Export Sales",
        "Prices that factories receive on all their sales, exports included; a read on pricing "
        "power abroad.",
    ),
    "nonfarm_payrolls": Concept(
        "NFP – Nonfarm Payrolls",
        "Number of jobs outside farming; the headline monthly jobs figure.",
    ),
    "unemployment_rate": Concept(
        "Unemployment Rate",
        "Share of people who want a job and are looking but do not have one.",
    ),
    "unemployment_duration": Concept(
        "Average Duration of Unemployment",
        "Average weeks the unemployed have been out of work; it turns after the economy does.",
    ),
    # --- Growth -------------------------------------------------------------------------------
    "consumer_goods_orders": Concept(
        "Consumer Goods Orders",
        "New orders placed with factories for consumer goods.",
    ),
    "core_capital_goods_orders": Concept(
        "Core Capital Goods Orders",
        "Orders for business equipment, excluding aircraft and defence: investment plans.",
    ),
    "manufacturing_new_orders_survey": Concept(
        "Philadelphia Fed New Orders Index",
        "Share of surveyed factories reporting more orders minus those reporting fewer.",
    ),
    "empire_state_manufacturing": Concept(
        "Empire State Manufacturing Index",
        "New York factories reporting better business minus worse; the month's first factory read.",
    ),
    "dallas_fed_manufacturing": Concept(
        "Dallas Fed Manufacturing Index",
        "Texas factories reporting better business minus worse; sensitive to energy and trade.",
    ),
    "building_permits": Concept(
        "Building Permits",
        "Permits issued for new homes: construction plans before work starts.",
    ),
    "housing_starts": Concept(
        "Housing Starts",
        "New homes on which construction began this month.",
    ),
    "new_home_sales": Concept(
        "New Home Sales",
        "Sales of newly built homes; they react quickly to mortgage rates.",
    ),
    "real_gdp": Concept(
        "GDP – Real Gross Domestic Product",
        "The economy's total output after inflation; the broadest measure of growth.",
    ),
    "weekly_economic_index": Concept(
        "WEI – Weekly Economic Index",
        "Weekly activity index scaled to GDP growth; the earliest read on the economy.",
    ),
    "industrial_production": Concept(
        "Industrial Production",
        "Output of factories, mines and utilities.",
    ),
    "real_consumer_spending": Concept(
        "PCE – Real Personal Consumption Expenditures",
        "Household spending after inflation; the largest part of the economy.",
    ),
    "personal_income": Concept(
        "Personal Income",
        "Total household income before inflation, including government payments.",
    ),
    "real_income_excl_transfers": Concept(
        "Real Personal Income excl. Transfers",
        "Household income after inflation, without government payments: earned income.",
    ),
    "corporate_profits": Concept(
        "Corporate Profits",
        "Companies' after-tax profits, which fund investment and hiring.",
    ),
    "inventories_to_sales": Concept(
        "Inventories-to-Sales Ratio",
        "Months of stock on hand; it rises when sales slow down.",
    ),
    # --- Inflation ----------------------------------------------------------------------------
    "consumer_prices": Concept(
        "CPI – Consumer Price Index",
        "Change in the prices households pay for a typical basket of goods and services.",
    ),
    "core_consumer_prices": Concept(
        "Core CPI – Consumer Price Index ex Food and Energy",
        "Consumer prices excluding volatile food and energy: underlying inflation.",
    ),
    "services_prices": Concept(
        "Services CPI – Consumer Price Index, Services",
        "Prices of services such as rent, healthcare and travel; slow to turn, wage-driven.",
    ),
    "core_pce_prices": Concept(
        "Core PCE – PCE Price Index ex Food and Energy",
        "The central bank's preferred inflation measure, excluding food and energy.",
    ),
    "producer_prices": Concept(
        "PPI – Producer Price Index",
        "Prices businesses receive for their output; they feed through to consumer prices.",
    ),
    "unit_labour_costs": Concept(
        "ULC – Unit Labor Costs",
        "Wage cost to produce one unit of output; rising costs push prices up.",
    ),
    "inflation_expectations_10y": Concept(
        "10-Year Breakeven Inflation Rate",
        "Average inflation bond markets expect over the next ten years.",
    ),
    "gasoline_price": Concept(
        "Retail Gasoline Price",
        "Weekly average pump price; the earliest read on consumer prices.",
    ),
    # --- Monetary policy, rates and credit -----------------------------------------------------
    "policy_rate": Concept(
        "Policy Interest Rate",
        "The central bank's overnight rate, which sets the cost of money.",
    ),
    "nominal_effective_exchange_rate": Concept(
        "NEER – Nominal Effective Exchange Rate",
        "A currency's value against a trade-weighted basket of its partners; higher is stronger.",
    ),
    "real_effective_exchange_rate": Concept(
        "REER – Real Effective Exchange Rate",
        "Trade-weighted currency value adjusted for price gaps; higher means costlier exports.",
    ),
    "credit_to_gdp_ratio": Concept(
        "Credit-to-GDP Ratio",
        "Private-sector debt as a share of the economy; very high levels leave it fragile.",
    ),
    "credit_to_gdp_gap": Concept(
        "Credit-to-GDP Gap",
        "How far private credit runs above its trend; a large gap warns of financial stress.",
    ),
    "yield_2y": Concept(
        "2-Year Government Bond Yield",
        "Government 2-year borrowing cost; tracks where markets expect policy rates to go.",
    ),
    "real_yield_10y": Concept(
        "10-Year Real Yield (TIPS)",
        "10-year yield after expected inflation; a key driver of gold and the currency.",
    ),
    "yield_curve_10y_3m": Concept(
        "Yield Curve (10-Year minus 3-Month)",
        "Long minus short rates; when it turns negative, a recession has often followed.",
    ),
    "long_rate_vs_policy_rate": Concept(
        "10-Year Yield minus Policy Rate",
        "10-year yield minus the policy rate; low or negative means policy is tight.",
    ),
    "central_bank_balance_sheet": Concept(
        "Central Bank Balance Sheet",
        "Assets held by the central bank; growth adds liquidity, shrinking removes it.",
    ),
    "money_supply": Concept(
        "Broad Money Supply (M2, M3)",
        "Cash, deposits and savings (M2 in the US, M3 in the euro area, M4 in the UK); growth "
        "fuels spending.",
    ),
    "business_loans": Concept(
        "C&I Loans – Commercial and Industrial Loans",
        "Bank loans to companies outstanding; they keep growing late into an upturn.",
    ),
    "consumer_credit": Concept(
        "Consumer Credit",
        "Household debt such as cards and car loans outstanding.",
    ),
    # --- Sentiment and financial conditions ----------------------------------------------------
    "leading_index": Concept(
        "CLI – Composite Leading Indicator",
        "OECD index built to turn 6-9 months before the economy; above 100 means above trend.",
    ),
    "business_confidence": Concept(
        "BCI – Business Confidence Index",
        "How firms rate output, orders and stocks in surveys; above 100 means above average.",
    ),
    "consumer_sentiment": Concept(
        "CCI – Consumer Confidence Index",
        "How confident households feel about their finances and the economy.",
    ),
    "financial_conditions": Concept(
        "NFCI – Chicago Fed National Financial Conditions Index",
        "How easy it is to borrow and invest; positive means tighter than average.",
    ),
    "financial_stress": Concept(
        "STLFSI – St. Louis Fed Financial Stress Index",
        "Strain in funding and credit markets; above zero means more stress than usual.",
    ),
    "corporate_credit_spread": Concept(
        "Baa Corporate Bond Spread",
        "Extra yield companies pay over government bonds; it widens when investors worry.",
    ),
    "trade_weighted_currency": Concept(
        "Broad US Dollar Index (Trade-Weighted)",
        "The currency's value against a basket of trading partners' currencies.",
    ),
    # --- External and fiscal -------------------------------------------------------------------
    "merchandise_trade_balance": Concept(
        "Trade Balance, Goods",
        "Exports minus imports of goods only, in the source's currency; a deficit means buying "
        "more abroad.",
    ),
    "household_credit_to_gdp": Concept(
        "Household Debt to GDP",
        "Credit to households as a share of the economy; high levels make spending fragile.",
    ),
    "government_credit_to_gdp": Concept(
        "Government Debt to GDP",
        "Credit to the general government as a share of the economy, at market value.",
    ),
    "debt_service_ratio": Concept(
        "Debt Service Ratio, Private Sector",
        "Share of income the private sector pays in interest and principal; rising means stress.",
    ),
    "household_debt_service_ratio": Concept(
        "Debt Service Ratio, Households",
        "Share of household income paid in interest and principal; rising means stress ahead.",
    ),
    "corporate_debt_service_ratio": Concept(
        "Debt Service Ratio, Companies",
        "Share of company income paid in interest and principal; rising means stress ahead.",
    ),
    "usd_credit_to_non_banks": Concept(
        "US-Dollar Credit to Non-Banks",
        "Dollar loans and bonds owed by borrowers in a country; it swells when dollars are easy.",
    ),
    "international_debt_securities": Concept(
        "International Debt Securities",
        "Bonds and notes a country's issuers have sold on international markets, outstanding.",
    ),
    "government_debt_securities": Concept(
        "Government Bonds Outstanding",
        "Debt securities issued by the general government and still outstanding, in US dollars.",
    ),
    "corporate_debt_securities": Concept(
        "Corporate Bonds Outstanding",
        "Debt securities issued by non-financial companies and still outstanding, in US dollars.",
    ),
    "financial_debt_securities": Concept(
        "Financial-Sector Bonds Outstanding",
        "Debt securities issued by banks and other financial firms, outstanding, in US dollars.",
    ),
    "ca_new_housing_prices": Concept(
        "Canada: New Housing Price Index",
        "What builders charge for new homes, house and land; a weak proxy for new home sales.",
    ),
    "ca_commercial_construction_prices": Concept(
        "Canada: Commercial Construction Prices",
        "What contractors charge to build commercial buildings; a weak proxy for property prices.",
    ),
    "ca_raw_materials_prices": Concept(
        "Canada: Raw Materials Price Index",
        "What producers pay for raw materials; a weak proxy for producer prices.",
    ),
    "ca_monthly_gdp": Concept(
        "Canada: Monthly GDP",
        "Output of every industry after inflation, each month; the earliest full view of growth.",
    ),
    "ca_population_15_and_over": Concept(
        "Canada: Population Aged 15 and Over",
        "People of working age or older; shows whether jobs keep up with the number of people.",
    ),
    "ca_participation_rate": Concept(
        "Canada: Participation Rate",
        "Share of people aged 15 and over who have a job or are looking for one.",
    ),
    "ca_hours_worked": Concept(
        "Canada: Total Hours Worked",
        "Hours actually worked by everyone in a job; they can fall before jobs are cut.",
    ),
    "ca_employment_insurance_claims": Concept(
        "Canada: Employment Insurance Claims",
        "New and renewed claims for unemployment benefits; a rise warns of layoffs, but the jump "
        "of January 2007 is unexplained.",
    ),
    "ca_primary_household_income": Concept(
        "Canada: Primary Household Income",
        "Household income before government payments and tax, not adjusted for inflation.",
    ),
    "ea_economic_sentiment": Concept(
        "Euro area: Economic Sentiment Indicator",
        "The European Commission's mix of business and consumer surveys; 100 is average.",
    ),
    "ea_household_disposable_income": Concept(
        "Euro area: Household Disposable Income",
        "What households have after tax and transfers, not adjusted for inflation.",
    ),
    "ea_operating_surplus": Concept(
        "Euro area: Company Operating Surplus",
        "What non-financial companies earn after pay, before interest, tax and wear.",
    ),
    "ea_long_term_unemployment": Concept(
        "Euro area: Long-term Unemployment Rate",
        "Share of the labour force out of work for a year or more.",
    ),
    "au_real_unit_labour_costs": Concept(
        "Australia: Real Unit Labour Costs",
        "Labour costs per unit of output relative to prices; a weak proxy for unit labour costs.",
    ),
    "au_manufacturing_output": Concept(
        "Australia: Manufacturing Output",
        "Value added by manufacturing; a weak proxy for industrial production.",
    ),
    "au_mining_output": Concept(
        "Australia: Mining Output",
        "Value added by mining; a weak proxy for industrial production.",
    ),
    "au_compensation_of_employees": Concept(
        "Australia: Compensation of Employees",
        "Wages, salaries and employers' contributions paid; a weak proxy for personal income.",
    ),
    "mx_hourly_factory_pay": Concept(
        "Mexico: Hourly Factory Pay",
        "What factory workers earn per hour; it shows pay growth before 2007 too.",
    ),
    "commercial_property_prices": Concept(
        "Commercial Property Prices",
        "Price index of offices, shops or all commercial property; coverage varies by country.",
    ),
    "residential_property_prices": Concept(
        "Residential Property Prices",
        "Nominal home-price index; the base year varies by source, and housing is rate-sensitive.",
    ),
    "current_account_to_gdp": Concept(
        "Current Account Balance (% of GDP)",
        "The current account balance as a share of GDP; a deficit means borrowing from abroad.",
    ),
    "trade_balance": Concept(
        "Trade Balance",
        "Exports minus imports of goods and services; a deficit means buying more abroad.",
    ),
    "fx_reserves": Concept(
        "Foreign Exchange Reserves",
        "Official reserves except gold, in US dollars: a central bank's buffer for its currency.",
    ),
    "current_account": Concept(
        "Current Account Balance",
        "Trade plus income flows with the rest of the world; deficits need foreign funding.",
    ),
    "services_balance": Concept(
        "Balance on Services",
        "Exports minus imports of services such as travel, transport and finance.",
    ),
    "primary_income_balance": Concept(
        "Balance on Primary Income",
        "Investment income and wages earned abroad minus what is paid out; "
        "shows what foreign assets and debts cost.",
    ),
    "secondary_income_balance": Concept(
        "Balance on Secondary Income",
        "Gifts, aid and remittances received minus those sent abroad.",
    ),
    "capital_account_balance": Concept(
        "Balance on Capital Account",
        "Capital transfers and sales of non-produced assets with the world; "
        "small beside the current account.",
    ),
    "goods_exports": Concept(
        "Exports of Goods",
        "Goods sold abroad in the period; it tracks foreign demand.",
    ),
    "goods_imports": Concept(
        "Imports of Goods",
        "Goods bought from abroad in the period; it tracks domestic demand.",
    ),
    "goods_export_volume": Concept(
        "Export Volume",
        "How much is sold abroad once price changes are taken out; it tracks real foreign demand.",
    ),
    "goods_import_volume": Concept(
        "Import Volume",
        "How much is bought from abroad once price changes are taken out; it tracks real demand "
        "at home.",
    ),
    "average_applied_tariff": Concept(
        "Average Tariff Rate",
        "The simple average of the standard import duties a country charges, across all products; "
        "higher means more protection.",
    ),
    "services_exports": Concept(
        "Exports of Services",
        "Services sold abroad in the period: travel, transport, finance and licences.",
    ),
    "services_imports": Concept(
        "Imports of Services",
        "Services bought from abroad in the period: travel, transport, finance and licences.",
    ),
    "net_international_investment_position": Concept(
        "Net International Investment Position",
        "What residents own abroad minus what foreigners own at home; negative means a net debtor.",
    ),
    "external_assets": Concept(
        "External Assets",
        "Everything residents own abroad at quarter end: investments, "
        "securities, loans and reserves.",
    ),
    "external_liabilities": Concept(
        "External Liabilities",
        "Everything foreigners own at home at quarter end: investments, securities and loans.",
    ),
    "retail_food_services_sales": Concept(
        "Retail and Food Services Sales",
        "Retail and restaurant sales in current dollars, advance estimate; the consumer's pulse.",
    ),
    "retail_sales_ex_autos": Concept(
        "Retail Sales Excluding Autos",
        "Retail and restaurant sales without car and parts dealers, which swing with credit.",
    ),
    "auto_dealer_sales": Concept(
        "Motor Vehicle and Parts Dealer Sales",
        "Sales at car and parts dealers, the largest and most rate-sensitive retail group.",
    ),
    "durable_goods_orders": Concept(
        "Durable Goods Orders (Advance)",
        "New orders for long-lasting factory goods, first estimate; a lead on production.",
    ),
    "durable_goods_orders_ex_transport": Concept(
        "Durable Goods Orders Excluding Transportation",
        "Durable orders without aircraft and vehicles, which are lumpy; first estimate.",
    ),
    "factory_orders": Concept(
        "Manufacturers' New Orders",
        "New orders received by US factories in the full report; they lead production.",
    ),
    "factory_shipments": Concept(
        "Manufacturers' Shipments",
        "Value of goods US factories shipped; it tracks factory output in dollars.",
    ),
    "factory_unfilled_orders": Concept(
        "Manufacturers' Unfilled Orders",
        "Orders factories have taken but not yet delivered; a backlog that lags demand.",
    ),
    "factory_inventories": Concept(
        "Manufacturers' Inventories",
        "Goods US factories hold in stock; they build when demand disappoints.",
    ),
    "business_sales": Concept(
        "Business Sales (Manufacturing and Trade)",
        "Total sales of manufacturers, wholesalers and retailers combined.",
    ),
    "wholesale_sales": Concept(
        "Wholesale Sales",
        "Sales of merchant wholesalers, the middle of the supply chain.",
    ),
    "wholesale_inventories": Concept(
        "Wholesale Inventories",
        "Goods held by wholesalers; a rise without sales signals weak demand.",
    ),
    "private_construction_spending": Concept(
        "Private Construction Spending",
        "Value of private building work put in place each month.",
    ),
    "public_construction_spending": Concept(
        "Public Construction Spending",
        "Value of state, local and federal building work put in place each month.",
    ),
    "residential_construction_spending": Concept(
        "Residential Construction Spending",
        "Value of homebuilding and renovation put in place; it reacts early to mortgage rates.",
    ),
    "nonresidential_construction_spending": Concept(
        "Nonresidential Construction Spending",
        "Value of offices, factories and other non-housing building put in place.",
    ),
    "new_home_months_supply": Concept(
        "New Home Months' Supply",
        "Months it would take to sell the new homes for sale at the current sales pace.",
    ),
    "new_home_median_price": Concept(
        "New Home Median Sales Price",
        "Middle price of new houses sold in the month, in dollars.",
    ),
    "new_homes_for_sale": Concept(
        "New Homes for Sale",
        "New houses on the market at month end, in thousands; builders' unsold stock.",
    ),
    "rental_vacancy_rate": Concept(
        "Rental Vacancy Rate",
        "Share of rental homes that are empty and for rent; high means soft rents.",
    ),
    "homeowner_vacancy_rate": Concept(
        "Homeowner Vacancy Rate",
        "Share of owner homes that are empty and for sale; high means a weak housing market.",
    ),
    "homeownership_rate": Concept(
        "Homeownership Rate",
        "Share of households that own their home.",
    ),
    "budget_balance": Concept(
        "Government Budget Balance",
        "Government revenue minus spending in the period; negative is a deficit.",
    ),
    "budget_balance_to_gdp": Concept(
        "Government Budget Balance (% of GDP)",
        "Government revenue minus spending as a share of GDP; negative is a deficit.",
    ),
    "government_debt_to_gdp": Concept(
        "Government Debt (% of GDP)",
        "Total government debt relative to the size of the economy.",
    ),
    "government_debt_outstanding": Concept(
        "Government Debt Outstanding",
        "Total government debt in currency: what the government owes at the end of the period.",
    ),
    "government_debt_average_rate": Concept(
        "Average Interest Rate on Government Debt",
        "Average interest rate the government pays on its tradable debt: its cost of borrowing.",
    ),
    "government_interest_expense": Concept(
        "Interest Expense on Public Debt",
        "Interest the government pays on its debt in the period; a rising burden strains budgets.",
    ),
    # --- Energy (oil supply, demand and stocks) -----------------------------------------------
    "crude_oil_inventories": Concept(
        "Crude Oil Inventories",
        "Commercial crude oil in storage; builds tend to weigh on prices, draws support them.",
    ),
    "cushing_crude_stocks": Concept(
        "Cushing Crude Oil Stocks",
        "Crude stored at Cushing, the WTI delivery hub; very low levels can squeeze prices.",
    ),
    "strategic_petroleum_reserve": Concept(
        "SPR – Strategic Petroleum Reserve",
        "Government emergency crude stocks; releases add supply to the market.",
    ),
    "crude_oil_production": Concept(
        "Crude Oil Production",
        "Barrels of crude oil produced per day.",
    ),
    "refinery_utilisation": Concept(
        "Refinery Utilization",
        "Share of refining capacity in use: how much crude refiners are demanding.",
    ),
    "gasoline_inventories": Concept(
        "Gasoline Inventories",
        "Gasoline in storage; low stocks ahead of driving season support prices.",
    ),
    "diesel_inventories": Concept(
        "Distillate Fuel Inventories (Diesel and Heating Oil)",
        "Distillate fuel in storage, used by trucks, industry and heating.",
    ),
    "crude_oil_imports": Concept(
        "Crude Oil Imports",
        "Barrels of crude oil bought from abroad per day.",
    ),
    "crude_oil_exports": Concept(
        "Crude Oil Exports",
        "Barrels of crude oil sold abroad per day.",
    ),
    "total_fuel_demand": Concept(
        "Total Fuel Demand (Product Supplied)",
        "All petroleum products supplied to users per day: implied consumption.",
    ),
    "gasoline_demand": Concept(
        "Gasoline Demand (Product Supplied)",
        "Gasoline supplied to users per day: a read on driving demand.",
    ),
    "diesel_demand": Concept(
        "Diesel and Heating Oil Demand (Product Supplied)",
        "Diesel and heating oil supplied per day: a read on freight and industry.",
    ),
    # --- Markets (reference prices) -------------------------------------------------------------
    "fx_eurusd": Concept("EUR/USD", "US dollars per euro."),
    "fx_gbpusd": Concept("GBP/USD", "US dollars per British pound."),
    "fx_usdjpy": Concept("USD/JPY", "Japanese yen per US dollar."),
    "fx_audusd": Concept("AUD/USD", "US dollars per Australian dollar."),
    "fx_nzdusd": Concept("NZD/USD", "US dollars per New Zealand dollar."),
    "fx_usdcad": Concept("USD/CAD", "Canadian dollars per US dollar."),
    "fx_usdchf": Concept("USD/CHF", "Swiss francs per US dollar."),
    **{f.concept: Concept(f.pair, f.explanation) for f in FX_RATES},
    "crude_oil_wti": Concept("WTI Crude Oil", "US benchmark crude price at Cushing, Oklahoma."),
    "crude_oil_brent": Concept("Brent Crude Oil", "International benchmark crude price."),
    "natural_gas": Concept("Natural Gas (Henry Hub)", "US benchmark natural gas price."),
    **{e.concept: Concept(e.name, e.explanation) for e in ENERGY_SERIES},
    **{p.concept: Concept(p.name, p.explanation) for p in PRICE_SERIES},
}

# Series id -> concept, per country (US on FRED today; other countries add their own maps).
US_SERIES_CONCEPTS: dict[str, str] = {
    "AWHMAN": "factory_workweek",
    "ICSA": "initial_jobless_claims",
    "CCSA": "continuing_jobless_claims",
    "TEMPHELPS": "temporary_staffing_jobs",
    "JTSJOL": "job_openings",
    "JTSQUR": "quit_rate",
    "PAYEMS": "nonfarm_payrolls",
    "UNRATE": "unemployment_rate",
    "UEMPMEAN": "unemployment_duration",
    "ACOGNO": "consumer_goods_orders",
    "NEWORDER": "core_capital_goods_orders",
    "NOCDFSA066MSFRBPHI": "manufacturing_new_orders_survey",
    "GACDISA066MSFRBNY": "empire_state_manufacturing",
    "BACTSAMFRBDAL": "dallas_fed_manufacturing",
    "PERMIT": "building_permits",
    "HOUST": "housing_starts",
    "HSN1F": "new_home_sales",
    "GDPC1": "real_gdp",
    "WEI": "weekly_economic_index",
    "INDPRO": "industrial_production",
    "RRSFS": "retail_trade_volume",
    "PCEC96": "real_consumer_spending",
    "PI": "personal_income",
    "W875RX1": "real_income_excl_transfers",
    "CP": "corporate_profits",
    "ISRATIO": "inventories_to_sales",
    "CPIAUCSL": "consumer_prices",
    "CPILFESL": "core_consumer_prices",
    "CUSR0000SAS": "services_prices",
    "PCEPILFE": "core_pce_prices",
    "PPIFIS": "producer_prices",
    "PPIIDC": "industrial_producer_prices",
    "CE16OV": "employment",
    "ULCMFG": "unit_labour_costs",
    "T10YIE": "inflation_expectations_10y",
    "GASREGW": "gasoline_price",
    "FEDFUNDS": "policy_rate",
    "DGS2": "yield_2y",
    "DFII10": "real_yield_10y",
    "T10Y3M": "yield_curve_10y_3m",
    "T10YFF": "long_rate_vs_policy_rate",
    "WALCL": "central_bank_balance_sheet",
    "M2SL": "money_supply",
    "BUSLOANS": "business_loans",
    "TOTALSL": "consumer_credit",
    "UMCSENT": "consumer_sentiment",
    "USALOLITOAASTSAM": "leading_index",
    "NFCI": "financial_conditions",
    "STLFSI4": "financial_stress",
    "BAA10Y": "corporate_credit_spread",
    "DTWEXBGS": "trade_weighted_currency",
    "BOPGSTB": "trade_balance",
    "MTSDS133FMS": "budget_balance",
    "GFDEGDQ188S": "government_debt_to_gdp",
    "TREAS_DEBT_TOTAL": "government_debt_outstanding",
    "TREAS_AVG_RATE_MARKETABLE": "government_debt_average_rate",
    "TREAS_INTEREST_EXPENSE": "government_interest_expense",
    "TREAS_RESERVES_XGOLD": "fx_reserves",
    "WCESTUS1": "crude_oil_inventories",
    "W_EPC0_SAX_YCUOK_MBBL": "cushing_crude_stocks",
    "WCSSTUS1": "strategic_petroleum_reserve",
    "WCRFPUS2": "crude_oil_production",
    "WPULEUS3": "refinery_utilisation",
    "WGTSTUS1": "gasoline_inventories",
    "WDISTUS1": "diesel_inventories",
    "WCRIMUS2": "crude_oil_imports",
    "WCREXUS2": "crude_oil_exports",
    "WRPUPUS2": "total_fuel_demand",
    "WGFUPUS2": "gasoline_demand",
    "WDIUPUS2": "diesel_demand",
    "DEXUSEU": "fx_eurusd",
    "DEXUSUK": "fx_gbpusd",
    "DEXJPUS": "fx_usdjpy",
    "DEXUSAL": "fx_audusd",
    "DEXUSNZ": "fx_nzdusd",
    "DEXCAUS": "fx_usdcad",
    "DEXSZUS": "fx_usdchf",
    "DCOILWTICO": "crude_oil_wti",
    "DCOILBRENTEU": "crude_oil_brent",
    "DHHNGSP": "natural_gas",
    "ECIALLCIV": "employment_cost_index",
}

# Euro area: the same concept keys as the US, so names match across countries (rule 18).
EA_SERIES_CONCEPTS: dict[str, str] = {
    "FM.D.U2.EUR.4F.KR.DFR.LEV": "policy_rate",
    "HICP.M.U2.N.000000.4D0.ANR": "consumer_prices",
    "HICP.M.U2.N.XEF000.4D0.ANR": "core_consumer_prices",
    "BSI.M.U2.Y.V.M30.X.1.U2.2300.Z01.E": "money_supply",
    "BSI.M.U2.Y.U.A20.A.1.U2.2240.Z01.E": "business_loans",
    "BSI.M.U2.Y.U.A21.A.1.U2.2250.Z01.E": "consumer_credit",
    "RESC.Q.I9._T.N._TC.TVAL.4F0.TH.N.IX": "commercial_property_prices",
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y": "yield_2y",  # as the US 2-year yield (rule 18)
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y": "yield_10y",
    "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_3M": "yield_3m",
    "CISS.D.U2.Z0Z.4F.EC.SS_CIN.IDX": "financial_stress",
}

# OECD series in every covered country, with the same concept keys as the US (rule 18).
_OECD_CONCEPT = {
    "LI": "leading_index",
    "BCICP": "business_confidence",
    "CCICP": "consumer_sentiment",
}

SERIES_CONCEPTS: dict[tuple[str, str], str] = {
    ("US", series_id): concept for series_id, concept in US_SERIES_CONCEPTS.items()
} | {("EA", series_id): concept for series_id, concept in EA_SERIES_CONCEPTS.items()}

_EIA_REASON = "EIA Weekly Petroleum Status Report series are not on FRED (checked 4 Nov 2026)"

# Series whose source was chosen for a recorded reason, not by default. Under rule 38 the earliest
# eligible source wins and FRED is not preferred for being FRED; the older entries were made under
# the retired rule 17 (FRED first) and have not been re-measured. This is a record, not a gate:
# whether a native source (Part 0) was a candidate for a pair needs a table of candidates per pair
# that does not exist yet (docs/assumptions-register.md, section 4t).
SOURCE_REASONS: dict[str, str] = {
    series_id: _EIA_REASON
    for series_id in (
        "WCESTUS1",
        "W_EPC0_SAX_YCUOK_MBBL",
        "WCSSTUS1",
        "WCRFPUS2",
        "WPULEUS3",
        "WGTSTUS1",
        "WDISTUS1",
        "WCRIMUS2",
        "WCREXUS2",
        "WRPUPUS2",
        "WGFUPUS2",
        "WDIUPUS2",
    )
} | {
    **{
        e.id: "The EIA is the original producer; the FRED search found no copy (26 Dec 2026)"
        for e in ENERGY_SERIES
    },
    "BIS_SPP_US": "FRED's copy of the BIS index (QUSN628BIS, NSA, with vintages) was a quarter "
    "behind the BIS API on 13 Nov 2026 (FRED to 2026 Q1, BIS to Q2)",
    "BIS_CPP_US": "The BIS index (CoStar repeat sales) held 2026 Q2 on 19 Nov 2026; FRED's "
    "COMREPUSQ159N (the IMF's financial soundness indicator, annual change) stopped at "
    "2026 Q1 and reached FRED in batches, the latest on 1 Oct 2026 (rule 38)",
    # The thirteen BIS measures promoted for the US on 14 Dec 2026: no catalog series served these
    # pairs (the coverage matrix showed each as a gap), so the BIS is the only candidate (rule 38).
    **{
        f"BIS_{code}_US": "No catalog series serves this pair and the BIS is its only registered "
        "candidate (coverage matrix, 14 Dec 2026); rule 38 measures it against any later candidate"
        for code in (
            "NEER",
            "REER",
            "CREDIT",
            "CREDGAP",
            "TCHH",
            "TCGOV",
            "DSRP",
            "DSRH",
            "DSRN",
            "IDS",
            "DSSGOV",
            "DSSNFC",
            "DSSFIN",
        )
    },
    # Mandatory lagging fiscal gauges of a currency (old rule 17); FRED carries debt only quarterly.
    "TREAS_DEBT_TOTAL": "Daily Debt to the Penny is not on FRED, which has quarterly debt only "
    "(checked 5 Nov 2026)",
    "TREAS_RESERVES_XGOLD": "Treasury is the original producer of the weekly reserve position "
    "(the IMF and FRED copies are monthly and later); the US was a gap in the reserves concept "
    "(rule 38)",
    "TREAS_AVG_RATE_MARKETABLE": "Treasury average interest rates are not on FRED "
    "(checked 5 Nov 2026)",
    "TREAS_INTEREST_EXPENSE": "Monthly interest expense on the public debt is not on FRED, "
    "which has quarterly interest payments only (checked 5 Nov 2026)",
}

# Not stored because they are exactly derivable from series that are (no duplicated data).
REDUNDANT: dict[str, str] = {
    "DGS10": "10-year yield = real 10-year yield (DFII10) + 10-year breakeven (T10YIE)",
    "T10Y2Y": "10y minus 2y = (DFII10 + T10YIE) minus DGS2",
    "MPRIME": "Prime rate = fed funds + 3 points by banks' convention",
    "RSAFS": "Nominal retail sales = real retail sales (RRSFS) x CPI",
    "BIS_TC_NFS": "Credit to the non-financial sector, ratio to GDP (BIS WS_TC, borrower C) = "
    "private sector (BIS_CREDIT) + general government (BIS_TCGOV); checked 17 Nov 2026",
    "BIS_TC_NFC": "Credit to non-financial corporations, ratio to GDP (BIS WS_TC, borrower N) = "
    "private sector (BIS_CREDIT) - households (BIS_TCHH); checked 17 Nov 2026",
}


def concept_for(country: str, series_id: str) -> Concept | None:
    key = SERIES_CONCEPTS.get((country, series_id))
    return CONCEPTS[key] if key else None


SERIES_CONCEPTS |= {
    (BY_ID[series_id].country, series_id): _OECD_CONCEPT[measure]
    for series_id, (_area, measure) in OECD_SERIES.items()
}

SERIES_CONCEPTS |= {(country, series_id): "fx_reserves" for series_id, country in RESERVES.items()}

# Consumer prices (IMF) and unemployment (OECD) in every country the comparison view covers.
SERIES_CONCEPTS |= {(BY_ID[sid].country, sid): "consumer_prices" for sid in IMF_CPI}
SERIES_CONCEPTS |= {(BY_ID[sid].country, sid): "unemployment_rate" for sid in OECD_MACRO}

BIS_CONCEPT = {
    "CBPOL": "policy_rate",
    "NEER": "nominal_effective_exchange_rate",
    "REER": "real_effective_exchange_rate",
    "CREDIT": "credit_to_gdp_ratio",
    "CREDGAP": "credit_to_gdp_gap",
    "SPP": "residential_property_prices",
    "TCHH": "household_credit_to_gdp",
    "TCGOV": "government_credit_to_gdp",
    "TCGOVN": "government_credit_to_gdp",
    "DSRP": "debt_service_ratio",
    "DSRH": "household_debt_service_ratio",
    "DSRN": "corporate_debt_service_ratio",
    "GLIUSD": "usd_credit_to_non_banks",
    "CBTA": "central_bank_balance_sheet",
    "IDS": "international_debt_securities",
    "DSSGOV": "government_debt_securities",
    "DSSCG": "government_debt_securities",
    "DSSNFC": "corporate_debt_securities",
    "DSSFIN": "financial_debt_securities",
    "CPP": "commercial_property_prices",
    "CPI": "consumer_prices",
}
SERIES_CONCEPTS |= {
    (BIS_COUNTRIES[series_id], series_id): BIS_CONCEPT[code]
    for series_id, (code, _area) in BIS_SERIES.items()
}

# Coverage gaps (Sprints 1-4): FRED series of other economies and the UK's ONS series.
SERIES_CONCEPTS |= {(a.country, a.id): a.concept for a in FRED_ADDITIONS}
SERIES_CONCEPTS |= {("GB", s.id): s.concept for s in ONS_SERIES}
SERIES_CONCEPTS |= {("GB", s.id): s.concept for s in BOE_SERIES}
SERIES_CONCEPTS |= {("EA", s.id): s.concept for s in ECB_BOP}
SERIES_CONCEPTS |= {(s.country, s.id): s.concept for s in ECB_COUNTRY_SERIES}
CONCEPTS |= {
    s.own_concept: Concept(s.name, s.explanation) for s in STAND_INS
}  # an indicator of one country (rule 39)
SERIES_CONCEPTS |= {("JP", s.id): s.concept for s in MOF_SERIES}
SERIES_CONCEPTS |= {("JP", s.id): s.concept for s in BOJ_SERIES}
SERIES_CONCEPTS |= {("MX", s.id): s.concept for s in BANXICO_SERIES}
SERIES_CONCEPTS |= {(s.country, s.id): s.concept for s in TRADE_VOLUMES}
SERIES_CONCEPTS |= {("MX", s.id): s.concept for s in INEGI_SERIES}
SERIES_CONCEPTS |= {("JP", s.id): s.concept for s in ESTAT_SERIES}
SERIES_CONCEPTS |= {("JP", s.id): s.concept for s in MLIT_SERIES}
SERIES_CONCEPTS |= {("CA", s.id): s.concept for s in STATCAN_SERIES}
SERIES_CONCEPTS |= {("CH", s.id): s.concept for s in FSO_SERIES}
SERIES_CONCEPTS |= {("CH", s.id): s.concept for s in SNB_SERIES}
SERIES_CONCEPTS |= {(s.country, s.id): s.concept for s in CB_YIELDS}
SERIES_CONCEPTS |= {(NBS_COUNTRY, s.id): s.concept for s in NBS_SERIES}
SERIES_CONCEPTS |= {(COMMODITY_COUNTRY, e.id): e.concept for e in ENERGY_SERIES}
SERIES_CONCEPTS |= {(COMMODITY_COUNTRY, p.id): p.concept for p in PRICE_SERIES}
SERIES_CONCEPTS |= {("US", f.id): f.concept for f in FX_RATES}
SERIES_CONCEPTS |= {("HK", s.id): s.concept for s in HK_SERIES}
SERIES_CONCEPTS |= {("SG", s.id): s.concept for s in SG_SERIES}
SERIES_CONCEPTS |= {(p.country, p.id): p.concept for p in IMF_FLOW_SERIES}
SERIES_CONCEPTS |= {("NZ", n.id): n.concept for n in NZ_SERIES}
SERIES_CONCEPTS |= {("UA", u.id): u.concept for u in UA_SERIES}
SERIES_CONCEPTS |= {(c.country, c.id): "consumer_prices" for c in NATIONAL_CPI}
SERIES_CONCEPTS |= {("AR", a.id): a.concept for a in AR_SERIES}
SERIES_CONCEPTS |= {("MY", m.id): m.concept for m in MY_SERIES}
SERIES_CONCEPTS |= {("SE", w.id): w.concept for w in SE_SERIES}
SERIES_CONCEPTS |= {("CA", s.id): s.concept for s in BOC_SERIES}
SERIES_CONCEPTS |= {("AU", s.id): s.concept for s in ABS_SERIES}
SERIES_CONCEPTS |= {("AU", s.id): s.concept for s in RBA_SERIES}
SERIES_CONCEPTS[("EA", ECB_RESERVES_XGOLD.id)] = ECB_RESERVES_XGOLD.concept
SERIES_CONCEPTS |= {("US", s.id): s.concept for s in BEA_SERIES}
SERIES_CONCEPTS |= {("US", s.id): s.concept for s in CENSUS_SERIES}
SERIES_CONCEPTS |= {(e.country, e.id): e.concept for e in EUROSTAT_SERIES}
SERIES_CONCEPTS |= {(o.country, o.id): o.concept for o in OECD_FLOW_SERIES}
SERIES_CONCEPTS |= {(a.country, a.id): a.concept for a in ALIASES}  # read-time, never stored
SERIES_CONCEPTS |= {(w.iso2, w.id): w.indicator.concept for w in WB_SERIES}
SERIES_CONCEPTS |= {(w.iso2, w.id): w.indicator.concept for w in WTO_SERIES}
SERIES_CONCEPTS |= {(BCB_COUNTRY, b.id): b.concept for b in BCB_SERIES}
SERIES_CONCEPTS |= {(SINGSTAT_COUNTRY, s.id): s.concept for s in SINGSTAT_SERIES}


# Concepts whose series do not share one scale as stored, and the basis countries are compared on.
# A concept is one indicator in every country (rules 18 and 19), but the countries' offices publish
# it differently; ranking or pooling the stored values would compare unlike numbers (rule 23).
# `check-data` fails for a concept that mixes scales and is not declared here.
COMPARED_AS: dict[str, str] = {
    "housing_starts": (
        "Year-on-year change: the US and Canada count starts at annual rates (thousands), "
        "Australia counts dwelling units commenced in the quarter, not seasonally adjusted"
    ),
    "producer_prices": (
        "Year-on-year change: each country's index has its own base period and scope (the ABS "
        "series is final demand excluding exports, base November 2009)"
    ),
    "government_debt_securities": (
        "Year-on-year change: BIS amounts are in US dollars, Australia's (RBA) is the amount of "
        "long-term government securities in Australian dollars"
    ),
    "corporate_debt_securities": (
        "Year-on-year change: BIS amounts are in US dollars, Australia's (RBA) is the amount of "
        "long-term securities of non-financial corporations in Australian dollars"
    ),
    "financial_debt_securities": (
        "Year-on-year change: BIS amounts are in US dollars, Australia's (RBA) is the amount of "
        "long-term securities of banks and other financial corporations in Australian dollars"
    ),
    "auto_dealer_sales": (
        "Year-on-year change: the US series is motor vehicle and parts dealer sales in US "
        "dollars, Canada's is new motor vehicle sales in Canadian dollars, not seasonally adjusted"
    ),
    "factory_orders": (
        "Year-on-year change: the US series is new orders in US dollars, Canada's the Monthly "
        "Survey of Manufacturing's new orders in Canadian dollars"
    ),
    "personal_income": (
        "Year-on-year change: the US series is personal income in US dollars, Canada's is "
        "household disposable income (after tax) in Canadian dollars"
    ),
    "employment_cost_index": (
        "Year-on-year change: the US series is the employment cost index (wages and benefits of a "
        "fixed job mix, December 2005=100), Canada's is compensation per hour worked in the "
        "business sector (2017=100), whose job mix changes"
    ),
    "government_interest_expense": (
        "Year-on-year change or a share of revenue: the US series is interest on the public debt "
        "in US dollars, Canada's is the central government's public debt charges in Canadian "
        "dollars, other countries' is the interest of all levels of government"
    ),
    "government_debt_outstanding": (
        "Percent of GDP or year-on-year change: the US series is federal debt in US dollars, "
        "Canada's and other countries' are general government gross debt (all levels), each in "
        "its own currency"
    ),
    "retail_food_services_sales": (
        "Year-on-year change: the US series includes food services in US dollars, Canada's is "
        "retail trade only, in Canadian dollars"
    ),
    "consumer_credit": (
        "Year-on-year change: the US series is consumer credit (cards, auto and student loans), "
        "Canada's is household non-mortgage loans, each in its own currency"
    ),
    "business_loans": (
        "Year-on-year change: the US series is commercial and industrial loans at banks in US "
        "dollars, Canada's is chartered banks' non-mortgage loans to companies in Canadian dollars"
    ),
    "building_permits": (
        "Year-on-year change: the US series counts permits (units), Canada's is their value in "
        "Canadian dollars"
    ),
    "unit_labour_costs": (
        "Year-on-year change: each country's index has its own base year and sector (the US "
        "series is manufacturing, Canada's the business sector)"
    ),
    "current_account": (
        "Percent of GDP or year-on-year change: the US series is in US dollars, Canada's in "
        "Canadian dollars (balances, not growth rates)"
    ),
    "corporate_profits": (
        "Year-on-year change: the US series is in US dollars, Canada's in Canadian dollars; the "
        "profit definitions differ (US after tax with adjustments, Canada before tax)"
    ),
    "budget_balance": (
        "Percent of GDP or a rolling 12-month sum: the US series is in US dollars (all of the "
        "federal government), Canada's in Canadian dollars (central government), other "
        "countries' cover general government as each publisher defines it"
    ),
    "wholesale_sales": (
        "Year-on-year change: the US series is in US dollars, Canada's in Canadian dollars, each "
        "with its own coverage of the wholesale industry"
    ),
    "job_openings": (
        "Year-on-year change or the vacancy rate: the US count is JOLTS openings, Canada's the "
        "Job Vacancy and Wage Survey count of vacancies"
    ),
    "consumer_prices": (
        "Year-on-year change: the US series is an index level (1982-84=100), the euro area's is "
        "already an annual rate of change"
    ),
    "core_consumer_prices": (
        "Year-on-year change: the US series is an index level (1982-84=100), the euro area's is "
        "already an annual rate of change"
    ),
    "consumer_sentiment": (
        "Standardised against each series' own history: the Michigan survey (1966:Q1=100), the "
        "OECD indicators (long-term average = 100) and the European Commission's balances of "
        "opinion (percentage points) have different bases"
    ),
    "business_confidence": (
        "Standardised against each series' own history: the OECD indicators (long-term average = "
        "100) and the European Commission's balances of opinion (percentage points) have different "
        "bases"
    ),
    "leading_index": (
        "The same OECD amplitude-adjusted composite leading indicator (long-term average = 100): "
        "FRED's unit text for the US series omits the base"
    ),
    "merchandise_trade_balance": (
        "Standardised against each series' own history: Eurostat values are in euros, the UK "
        "series is in pounds, the US (BEA, balance-of-payments basis) and OECD/BCB values are in "
        "US dollars (OECD figures converted at exchange rates)"
    ),
    "employment": (
        "Year-on-year change: the US series is the household survey's count of employed civilians "
        "(thousands), the euro area's the national accounts' employed persons (thousands, domestic "
        "concept); the two are not the same count"
    ),
    "services_prices": (
        "Year-on-year change: the US series is an index level (1982-84=100), the euro area's is "
        "already an annual rate of change"
    ),
    "financial_stress": (
        "Standardised against each series' own history: the St. Louis Fed index is centred on zero "
        "(above zero is more stress than usual), the ECB's composite runs from 0 (calm) to 1 "
        "(severe), and the Bank of Canada's starts at 0 and rises with stress"
    ),
    "real_consumer_spending": (
        "Year-on-year growth: the US amount is in chained 2017 dollars, the euro area's in euro "
        "chained to 2020, and the US series is monthly while the euro area's is quarterly"
    ),
    "industrial_producer_prices": (
        "Year-on-year change: the index of the euro area and each European country is 2021=100 "
        "(Eurostat, industry excluding construction, domestic market), the US index 1982=100 (BLS "
        "industrial commodities); none is seasonally adjusted"
    ),
    "retail_trade_volume": (
        "Year-on-year change: each country's volume index has its own base year (Eurostat "
        "2021=100, the ONS and the OECD's Japan series their own); the US series is retail and "
        "food services sales deflated by the CPI, in millions of 1982-84 dollars"
    ),
    "trade_balance": (
        "Standardised against each series' own history: the US (Census and BEA) balance is in "
        "dollars, the euro area's in euro, Japan's in 100 million yen and the OECD figures in US "
        "dollars at exchange rates"
    ),
    "fx_reserves": (
        "Standardised against each series' own history: every series is an amount in US dollars "
        "(the sources only word the unit differently); the euro area's and the US Treasury's "
        "exclude gold, as the IMF's and FRED's do"
    ),
    "industrial_production": (
        "Year-on-year change: the US index is 2017=100, Eurostat's is 2021=100. China publishes "
        "the growth rate itself, for enterprises above a sales threshold"
    ),
    "real_gdp": (
        "Year-on-year growth: each country's real GDP is an amount in its own currency and chained "
        "base year, and the US series is a seasonally adjusted annual rate. China's is the growth "
        "rate its statistics office publishes"
    ),
    "central_bank_balance_sheet": (
        "Year-on-year change: the US series is an amount in dollars, the BIS series of the other "
        "economies are amounts in their own currencies"
    ),
    "commercial_property_prices": (
        "Year-on-year change: each country's index has its own base year, property type "
        "(all commercial, offices, retail) and coverage (whole country or its big cities)"
    ),
    "residential_property_prices": (
        "Compare on year-on-year change, not the index level: Eurostat HPI uses 2015=100, while "
        "BIS nominal property indexes use 2010=100"
    ),
    "money_supply": (
        "Year-on-year change: the US amount is in dollars and the euro area's in euro"
    ),
    "services_balance": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "primary_income_balance": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "secondary_income_balance": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "capital_account_balance": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "goods_exports": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "goods_imports": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "services_exports": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "services_imports": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "net_international_investment_position": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "external_assets": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
    "external_liabilities": (
        "Standardised against each series' own history: the US (BEA) amount is in dollars and "
        "the Eurostat economies' in euro"
    ),
}
