
# AURA FLOW — Market Time Converter
# Version 1.0.0

import pandas as pd


HISTDATA_TIMEZONE = "Etc/GMT+5"
NEW_YORK_TIMEZONE = "America/New_York"


def convert_histdata_to_new_york(timestamps):
    """
    Convertit les horaires HistData (EST fixe UTC-5)
    vers le fuseau horaire de New York (EST/EDT).
    """

    values = pd.to_datetime(timestamps, errors="coerce")

    if values.isna().any():
        raise ValueError("Horodatage HistData invalide.")

    if values.dt.tz is not None:
        raise ValueError(
            "Les horaires HistData doivent être sans fuseau horaire."
        )

    fixed_est = values.dt.tz_localize(
        HISTDATA_TIMEZONE
    )

    return fixed_est.dt.tz_convert(
        NEW_YORK_TIMEZONE
    )
