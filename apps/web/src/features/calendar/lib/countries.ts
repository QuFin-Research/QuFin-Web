export type CountryMeta = {
  iso3: string;
  iso2: string;
  name: string;
  currency: string;
};

/** Complete 87-economy QuFin registry (exact ISO alpha-3 codes, alpha-2 flag codes, names, and primary currencies). */
export const QUFIN_COUNTRIES: Record<string, CountryMeta> = {
  ALB: { iso3: 'ALB', iso2: 'al', name: 'Albania', currency: 'ALL' },
  AND: { iso3: 'AND', iso2: 'ad', name: 'Andorra', currency: 'EUR' },
  ARE: { iso3: 'ARE', iso2: 'ae', name: 'United Arab Emirates', currency: 'AED' },
  ARG: { iso3: 'ARG', iso2: 'ar', name: 'Argentina', currency: 'ARS' },
  ARM: { iso3: 'ARM', iso2: 'am', name: 'Armenia', currency: 'AMD' },
  AUS: { iso3: 'AUS', iso2: 'au', name: 'Australia', currency: 'AUD' },
  AUT: { iso3: 'AUT', iso2: 'at', name: 'Austria', currency: 'EUR' },
  AZE: { iso3: 'AZE', iso2: 'az', name: 'Azerbaijan', currency: 'AZN' },
  BEL: { iso3: 'BEL', iso2: 'be', name: 'Belgium', currency: 'EUR' },
  BGR: { iso3: 'BGR', iso2: 'bg', name: 'Bulgaria', currency: 'EUR' },
  BHR: { iso3: 'BHR', iso2: 'bh', name: 'Bahrain', currency: 'BHD' },
  BIH: { iso3: 'BIH', iso2: 'ba', name: 'Bosnia and Herzegovina', currency: 'BAM' },
  BLR: { iso3: 'BLR', iso2: 'by', name: 'Belarus', currency: 'BYN' },
  BRA: { iso3: 'BRA', iso2: 'br', name: 'Brazil', currency: 'BRL' },
  BRN: { iso3: 'BRN', iso2: 'bn', name: 'Brunei', currency: 'BND' },
  CAN: { iso3: 'CAN', iso2: 'ca', name: 'Canada', currency: 'CAD' },
  CHE: { iso3: 'CHE', iso2: 'ch', name: 'Switzerland', currency: 'CHF' },
  CHL: { iso3: 'CHL', iso2: 'cl', name: 'Chile', currency: 'CLP' },
  CHN: { iso3: 'CHN', iso2: 'cn', name: 'China', currency: 'CNY' },
  CMR: { iso3: 'CMR', iso2: 'cm', name: 'Cameroon', currency: 'XAF' },
  COG: { iso3: 'COG', iso2: 'cg', name: 'Republic of the Congo', currency: 'XAF' },
  COL: { iso3: 'COL', iso2: 'co', name: 'Colombia', currency: 'COP' },
  CYP: { iso3: 'CYP', iso2: 'cy', name: 'Cyprus', currency: 'EUR' },
  CZE: { iso3: 'CZE', iso2: 'cz', name: 'Czech Republic', currency: 'CZK' },
  DEU: { iso3: 'DEU', iso2: 'de', name: 'Germany', currency: 'EUR' },
  DNK: { iso3: 'DNK', iso2: 'dk', name: 'Denmark', currency: 'DKK' },
  EGY: { iso3: 'EGY', iso2: 'eg', name: 'Egypt', currency: 'EGP' },
  EMU: { iso3: 'EMU', iso2: 'eu', name: 'Euro Area', currency: 'EUR' },
  ESP: { iso3: 'ESP', iso2: 'es', name: 'Spain', currency: 'EUR' },
  EST: { iso3: 'EST', iso2: 'ee', name: 'Estonia', currency: 'EUR' },
  FIN: { iso3: 'FIN', iso2: 'fi', name: 'Finland', currency: 'EUR' },
  FRA: { iso3: 'FRA', iso2: 'fr', name: 'France', currency: 'EUR' },
  FRO: { iso3: 'FRO', iso2: 'fo', name: 'Faroe Islands', currency: 'DKK' },
  GBR: { iso3: 'GBR', iso2: 'gb', name: 'United Kingdom', currency: 'GBP' },
  GHA: { iso3: 'GHA', iso2: 'gh', name: 'Ghana', currency: 'GHS' },
  GRC: { iso3: 'GRC', iso2: 'gr', name: 'Greece', currency: 'EUR' },
  HKG: { iso3: 'HKG', iso2: 'hk', name: 'Hong Kong', currency: 'HKD' },
  HRV: { iso3: 'HRV', iso2: 'hr', name: 'Croatia', currency: 'EUR' },
  HUN: { iso3: 'HUN', iso2: 'hu', name: 'Hungary', currency: 'HUF' },
  IDN: { iso3: 'IDN', iso2: 'id', name: 'Indonesia', currency: 'IDR' },
  IMN: { iso3: 'IMN', iso2: 'im', name: 'Isle of Man', currency: 'GBP' },
  IND: { iso3: 'IND', iso2: 'in', name: 'India', currency: 'INR' },
  IRL: { iso3: 'IRL', iso2: 'ie', name: 'Ireland', currency: 'EUR' },
  IRN: { iso3: 'IRN', iso2: 'ir', name: 'Iran', currency: 'IRR' },
  ISL: { iso3: 'ISL', iso2: 'is', name: 'Iceland', currency: 'ISK' },
  ISR: { iso3: 'ISR', iso2: 'il', name: 'Israel', currency: 'ILS' },
  ITA: { iso3: 'ITA', iso2: 'it', name: 'Italy', currency: 'EUR' },
  JPN: { iso3: 'JPN', iso2: 'jp', name: 'Japan', currency: 'JPY' },
  KEN: { iso3: 'KEN', iso2: 'ke', name: 'Kenya', currency: 'KES' },
  KHM: { iso3: 'KHM', iso2: 'kh', name: 'Cambodia', currency: 'KHR' },
  KOR: { iso3: 'KOR', iso2: 'kr', name: 'South Korea', currency: 'KRW' },
  KWT: { iso3: 'KWT', iso2: 'kw', name: 'Kuwait', currency: 'KWD' },
  LIE: { iso3: 'LIE', iso2: 'li', name: 'Liechtenstein', currency: 'CHF' },
  LTU: { iso3: 'LTU', iso2: 'lt', name: 'Lithuania', currency: 'EUR' },
  LUX: { iso3: 'LUX', iso2: 'lu', name: 'Luxembourg', currency: 'EUR' },
  LVA: { iso3: 'LVA', iso2: 'lv', name: 'Latvia', currency: 'EUR' },
  MCO: { iso3: 'MCO', iso2: 'mc', name: 'Monaco', currency: 'EUR' },
  MDA: { iso3: 'MDA', iso2: 'md', name: 'Moldova', currency: 'MDL' },
  MEX: { iso3: 'MEX', iso2: 'mx', name: 'Mexico', currency: 'MXN' },
  MKD: { iso3: 'MKD', iso2: 'mk', name: 'North Macedonia', currency: 'MKD' },
  MLT: { iso3: 'MLT', iso2: 'mt', name: 'Malta', currency: 'EUR' },
  MNE: { iso3: 'MNE', iso2: 'me', name: 'Montenegro', currency: 'EUR' },
  MYS: { iso3: 'MYS', iso2: 'my', name: 'Malaysia', currency: 'MYR' },
  NGA: { iso3: 'NGA', iso2: 'ng', name: 'Nigeria', currency: 'NGN' },
  NLD: { iso3: 'NLD', iso2: 'nl', name: 'Netherlands', currency: 'EUR' },
  NOR: { iso3: 'NOR', iso2: 'no', name: 'Norway', currency: 'NOK' },
  NZL: { iso3: 'NZL', iso2: 'nz', name: 'New Zealand', currency: 'NZD' },
  OMN: { iso3: 'OMN', iso2: 'om', name: 'Oman', currency: 'OMR' },
  POL: { iso3: 'POL', iso2: 'pl', name: 'Poland', currency: 'PLN' },
  PRK: { iso3: 'PRK', iso2: 'kp', name: 'North Korea', currency: 'KPW' },
  PRT: { iso3: 'PRT', iso2: 'pt', name: 'Portugal', currency: 'EUR' },
  QAT: { iso3: 'QAT', iso2: 'qa', name: 'Qatar', currency: 'QAR' },
  ROU: { iso3: 'ROU', iso2: 'ro', name: 'Romania', currency: 'RON' },
  RUS: { iso3: 'RUS', iso2: 'ru', name: 'Russia', currency: 'RUB' },
  SAU: { iso3: 'SAU', iso2: 'sa', name: 'Saudi Arabia', currency: 'SAR' },
  SGP: { iso3: 'SGP', iso2: 'sg', name: 'Singapore', currency: 'SGD' },
  SRB: { iso3: 'SRB', iso2: 'rs', name: 'Serbia', currency: 'RSD' },
  SVK: { iso3: 'SVK', iso2: 'sk', name: 'Slovakia', currency: 'EUR' },
  SVN: { iso3: 'SVN', iso2: 'si', name: 'Slovenia', currency: 'EUR' },
  SWE: { iso3: 'SWE', iso2: 'se', name: 'Sweden', currency: 'SEK' },
  TUR: { iso3: 'TUR', iso2: 'tr', name: 'Turkey', currency: 'TRY' },
  UKR: { iso3: 'UKR', iso2: 'ua', name: 'Ukraine', currency: 'UAH' },
  USA: { iso3: 'USA', iso2: 'us', name: 'United States', currency: 'USD' },
  UZB: { iso3: 'UZB', iso2: 'uz', name: 'Uzbekistan', currency: 'UZS' },
  VEN: { iso3: 'VEN', iso2: 've', name: 'Venezuela', currency: 'VES' },
  XKX: { iso3: 'XKX', iso2: 'xk', name: 'Kosovo', currency: 'EUR' },
  ZAF: { iso3: 'ZAF', iso2: 'za', name: 'South Africa', currency: 'ZAR' }
};

export const QUFIN_COUNTRY_LIST: CountryMeta[] = Object.values(QUFIN_COUNTRIES);

export const QUFIN_CURRENCIES: string[] = Array.from(
  new Set(QUFIN_COUNTRY_LIST.map((c) => c.currency))
).toSorted();

/** Core Tier-1 currencies used when scope is set to "Main economies". */
export const MAIN_ECONOMY_ISO3 = new Set([
  'USA',
  'EMU',
  'DEU',
  'FRA',
  'ITA',
  'ESP',
  'GBR',
  'JPN',
  'CHE',
  'CAN',
  'AUS',
  'NZL',
  'CHN',
  'KOR',
  'IND',
  'BRA',
  'MEX',
  'SWE',
  'NOR',
  'SGP',
  'HKG',
  'ZAF',
  'TUR'
]);

const CURRENCY_FALLBACK_ISO2: Record<string, string> = {
  USD: 'us',
  EUR: 'eu',
  GBP: 'gb',
  JPY: 'jp',
  CHF: 'ch',
  CAD: 'ca',
  AUD: 'au',
  NZD: 'nz',
  CNY: 'cn'
};

/** Resolves a country code (alpha-3 preferred) or currency code to the matching flag meta. */
export function resolveCountryMeta(
  countryCode?: string | null,
  currency?: string | null,
  countryName?: string | null
): CountryMeta | null {
  if (countryCode) {
    const upper = countryCode.trim().toUpperCase();
    if (QUFIN_COUNTRIES[upper]) return QUFIN_COUNTRIES[upper];
  }
  if (countryName) {
    const lower = countryName.trim().toLowerCase();
    const byName = QUFIN_COUNTRY_LIST.find((c) => c.name.toLowerCase() === lower);
    if (byName) return byName;
  }
  if (currency) {
    const upperCur = currency.trim().toUpperCase();
    const iso2 = CURRENCY_FALLBACK_ISO2[upperCur];
    if (iso2) {
      return {
        iso3: upperCur === 'EUR' ? 'EMU' : upperCur,
        iso2,
        name: upperCur,
        currency: upperCur
      };
    }
  }
  return null;
}
