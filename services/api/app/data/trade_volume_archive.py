"""Quarters of Malaysia's trade volumes that its statistics office does not publish by month.

World Trade Organization, quarterly volume indices, seasonally adjusted, 2005 Q1 = 100
(ITS_MTP_QXVSA and ITS_MTP_QMVSA, reporter 458), read on 29 Dec 2026. The department's monthly
figures begin in January 2015; before, it published the volumes by year only (table 6.1a of its
2022 yearbook file, 1999 to 2014). So 2005 to 2014 come from the WTO (rule 40, point 6), each
quarter on its first month and never spread over the three. FACTOR is the department's 2015 total
over the WTO's, which puts them on 2010 = 100.
"""

from datetime import date

FACTOR: dict[str, float] = {
    "DOSM_EXPORT_VOLUME_SA": 1.150239,
    "DOSM_IMPORT_VOLUME_SA": 0.963571,
}
_WTO: dict[str, str] = {
    "DOSM_EXPORT_VOLUME_SA": """
100.0 97.2 93.7 97.9 102.3 102.7 106.8 103.0
97.1 95.0 96.0 97.1 93.1 95.7 88.7 76.1
71.8 73.8 76.7 87.3 88.0 84.1 83.1 84.8
91.9 88.6 89.1 88.7 86.8 87.4 85.0 84.3
85.2 82.7 89.5 91.3 92.4 94.0 92.0 92.6
""",
    "DOSM_IMPORT_VOLUME_SA": """
100.0 103.3 107.2 114.6 119.7 124.8 127.4 121.5
124.9 122.3 123.9 128.7 126.3 122.5 121.1 99.4
83.7 85.6 90.6 99.9 103.5 108.5 105.8 108.0
114.2 110.5 111.4 113.7 111.1 114.3 114.5 108.5
116.9 116.7 120.3 120.0 121.5 125.8 122.9 122.3
""",
}
OLDER_QUARTERS: dict[str, tuple[tuple[date, float], ...]] = {
    series_id: tuple(
        (date(2005 + i // 4, i % 4 * 3 + 1, 1), round(float(v) * FACTOR[series_id], 4))
        for i, v in enumerate(values.split())
    )
    for series_id, values in _WTO.items()
}
