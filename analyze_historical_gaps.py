
# AURA FLOW — Historical Gap Analysis
# Version 1.0.0

import argparse
from pathlib import Path

import pandas as pd

from engine.data_loader import load_market_data
from engine.data_validation import validate_market_data
from engine.gap_analysis import analyze_gaps, holiday_calendar_overlap


def gap_boundary_price_context(data, gap):
    start = pd.Timestamp(gap["start"])
    end = pd.Timestamp(gap["end"])
    before = data.loc[data["time"] <= start]
    after = data.loc[data["time"] >= end]

    if before.empty or after.empty:
        return {
            "last_close_before_gap": None,
            "first_open_after_gap": None,
            "price_gap": None,
            "price_gap_percent": None
        }

    last_close = float(before.iloc[-1]["close"])
    first_open = float(after.iloc[0]["open"])
    price_gap = first_open - last_close
    price_gap_percent = (
        price_gap / last_close * 100 if last_close else None
    )

    return {
        "last_close_before_gap": last_close,
        "first_open_after_gap": first_open,
        "price_gap": round(price_gap, 3),
        "price_gap_percent": round(price_gap_percent, 4)
        if price_gap_percent is not None else None
    }


def gap_review_priority(duration_minutes):
    if duration_minutes >= 1440:
        return "HIGH"
    if duration_minutes >= 60:
        return "MEDIUM"
    return "LOW"


def gap_review_assessment(gap):
    """Add review guidance without automatically confirming market closures."""
    if gap["classification"] != "data_gap":
        return "NOT_REQUIRED"

    start = pd.Timestamp(gap["start"])
    end = pd.Timestamp(gap["end"])
    holiday = gap.get("us_holiday_calendar_overlap", "")

    if holiday:
        if start.weekday() == 4 and end.weekday() == 6:
            return "HOLIDAY_AND_WEEKEND_OVERLAP_VERIFY_EXACT_FEED_HOURS"
        return "HOLIDAY_OVERLAP_VERIFY_EXACT_FEED_HOURS"

    if (
        start.weekday() == 4
        and end.weekday() == 6
        and (start.hour < 15 or (start.hour == 15 and start.minute < 55))
    ):
        return "FRIDAY_GAP_BEFORE_OBSERVED_WEEKLY_CLOSE_VERIFY_SOURCE"

    return "NO_HOLIDAY_OVERLAP_VERIFY_SOURCE"


def main():
    parser = argparse.ArgumentParser(
        description="Analyse des interruptions historiques XAUUSD."
    )
    parser.add_argument("file", help="Chemin du CSV historique.")
    args = parser.parse_args()

    file_path = Path(args.file)

    if not file_path.is_file():
        print(f"ERREUR : fichier introuvable : {file_path}")
        return 1

    try:
        print("\n===================================")
        print(" AURA FLOW — HISTORICAL GAP REPORT")
        print("===================================")

        data = load_market_data(str(file_path))
        print(f"\nBougies exploitables : {len(data)}")

        validation = validate_market_data(data)

        if not validation["valid"]:
            print("\nDonnées invalides :")
            for error in validation["errors"]:
                print("-", error)
            return 1

        gaps = analyze_gaps(data)

        for gap in gaps:
            gap.update(gap_boundary_price_context(data, gap))
            gap["us_holiday_calendar_overlap"] = holiday_calendar_overlap(
                gap["start"], gap["end"]
            )
            gap["review_priority"] = (
                gap_review_priority(gap["duration_minutes"])
                if gap["classification"] == "data_gap"
                else "NOT_REQUIRED"
            )
            gap["review_assessment"] = gap_review_assessment(gap)

        categories = {
            "daily_closure_candidate": 0,
            "weekend_closure_candidate": 0,
            "data_gap": 0
        }

        for gap in gaps:
            categories[gap["classification"]] += 1

        print("\nRÉSULTATS")
        print("-----------------------------")
        print("Interruptions détectées :", len(gaps))
        print("Fermetures quotidiennes probables :",
              categories["daily_closure_candidate"])
        print("Fermetures hebdomadaires probables :",
              categories["weekend_closure_candidate"])
        print("Anomalies à examiner :",
              categories["data_gap"])

        report_path = file_path.with_name(
            file_path.stem + "_gap_report.csv"
        )

        columns = [
            "start",
            "end",
            "duration_minutes",
            "classification",
            "review_priority",
            "review_assessment",
            "last_close_before_gap",
            "first_open_after_gap",
            "price_gap",
            "price_gap_percent",
            "us_holiday_calendar_overlap"
        ]

        pd.DataFrame(gaps, columns=columns).to_csv(
            report_path,
            index=False
        )

        print("\nRapport enregistré :", report_path.name)

        print("\nANOMALIES HIGH — CONTRÔLE PRIORITAIRE")
        print("-----------------------------")
        high_priority = [
            gap for gap in gaps
            if gap["classification"] == "data_gap"
            and gap["review_priority"] == "HIGH"
        ]
        for gap in high_priority:
            print(
                f'{gap["start"]} -> {gap["end"]} | '
                f'{gap["duration_minutes"]} min | '
                f'écart prix {gap["price_gap"]} '
                f'({gap["price_gap_percent"]} %) | '
                f'{gap["review_assessment"]}'
            )

        print("\n10 PLUS LONGUES INTERRUPTIONS")
        print("-----------------------------")

        longest = sorted(
            gaps,
            key=lambda item: item["duration_minutes"],
            reverse=True
        )[:10]

        for gap in longest:
            print(
                f'{gap["start"]} -> {gap["end"]} | '
                f'{gap["duration_minutes"]} min | '
                f'{gap["classification"]} | '
                f'priorité {gap["review_priority"]}'
            )

        context_rows = []
        unresolved = sorted(
            [
                gap for gap in gaps
                if gap["classification"] == "data_gap"
            ],
            key=lambda gap: gap["duration_minutes"],
            reverse=True
        )

        for gap_number, gap in enumerate(unresolved, start=1):
            start = pd.Timestamp(gap["start"])
            end = pd.Timestamp(gap["end"])
            before = data.index[data["time"] <= start]
            after = data.index[data["time"] >= end]

            if len(before) == 0 or len(after) == 0:
                continue

            before_position = int(before[-1])
            after_position = int(after[0])
            first_position = max(0, before_position - 2)
            last_position = min(len(data) - 1, after_position + 2)

            for position in range(first_position, last_position + 1):
                candle = data.iloc[position]
                if position <= before_position:
                    relative = "BEFORE_GAP"
                elif position >= after_position:
                    relative = "AFTER_GAP"
                else:
                    relative = "BETWEEN_GAP_BOUNDARIES"

                context_rows.append({
                    "gap_number": gap_number,
                    "gap_start": gap["start"],
                    "gap_end": gap["end"],
                    "gap_duration_minutes": gap["duration_minutes"],
                    "gap_priority": gap["review_priority"],
                    "relative_position": relative,
                    "candle_time": candle["time"],
                    "open": candle["open"],
                    "high": candle["high"],
                    "low": candle["low"],
                    "close": candle["close"],
                    "volume": candle.get("volume", None),
                    "tick_volume": candle.get("tick_volume", None),
                    "spread": candle.get("spread", None)
                })

        context_path = file_path.with_name(
            file_path.stem + "_gap_context.csv"
        )
        pd.DataFrame(context_rows).to_csv(context_path, index=False)
        print("Contexte OHLC des anomalies :", context_path.name)

        print("\nAnalyse terminée.")
        print("Aucune bougie n'a été créée ni supprimée.")

        return 0

    except Exception as error:
        print("\nERREUR :", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
