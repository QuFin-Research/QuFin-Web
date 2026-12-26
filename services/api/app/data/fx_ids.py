"""Exchange rates against the US dollar beyond the seven majors (Fed H.10, public domain).

Noon buying rates in New York from the Federal Reserve Board, read through FRED with their
vintages, like the majors in `price_catalog.py`. Units and dates checked at FRED on 26 Dec 2026.
Every rate is quoted as units of the currency per US dollar. Added for the currencies of economies
QuFin covers that the H.10 release publishes; the Venezuelan bolivar is left out (an official rate
with redenominations, not a market price), as are currencies of economies QuFin does not cover
(Taiwan, Thailand, Sri Lanka). Turkey, Poland, Czechia, Hungary, Israel, Indonesia and Saudi
Arabia are not in the release.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FxRate:
    id: str  # the FRED series
    currency: str
    explanation: str

    @property
    def concept(self) -> str:
        return f"fx_usd{self.currency.lower()}"

    @property
    def pair(self) -> str:
        return f"USD/{self.currency}"


FX_RATES: tuple[FxRate, ...] = (
    FxRate("DEXSDUS", "SEK", "Swedish kronor per US dollar."),
    FxRate("DEXNOUS", "NOK", "Norwegian kroner per US dollar."),
    FxRate("DEXDNUS", "DKK", "Danish kroner per US dollar; the krone is held near the euro."),
    FxRate("DEXCHUS", "CNY", "Chinese yuan per US dollar, a managed rate."),
    FxRate("DEXINUS", "INR", "Indian rupees per US dollar."),
    FxRate("DEXMXUS", "MXN", "Mexican pesos per US dollar."),
    FxRate("DEXBZUS", "BRL", "Brazilian reais per US dollar."),
    FxRate("DEXSFUS", "ZAR", "South African rand per US dollar."),
    FxRate("DEXKOUS", "KRW", "South Korean won per US dollar."),
    FxRate("DEXHKUS", "HKD", "Hong Kong dollars per US dollar; the rate is held near 7.8."),
    FxRate("DEXSIUS", "SGD", "Singapore dollars per US dollar."),
    FxRate("DEXMAUS", "MYR", "Malaysian ringgit per US dollar."),
)
FX_BY_ID = {f.id: f for f in FX_RATES}
