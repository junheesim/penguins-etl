#!/usr/bin/env python3
"""Extract, transform, and load the Palmer Penguins data.

The pipeline reads penguins.csv, rejects the penguins without a body mass,
converts body mass from g to kg, and saves the number of penguins and
their average body mass for each species and island as a CSV.
"""

import argparse
import logging
import sys
import time
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# the columns the transformations use; extract() stops early if one is missing
REQUIRED_COLUMNS = ["species", "island", "body_mass_g"]


def extract(input_path):
    """Return the rows of the penguins CSV file as a DataFrame"""
    try:
        # pandas reads the text "NA" in the file as a missing value (NaN)
        penguins = pd.read_csv(input_path)
    except (OSError, ValueError) as e:  # a missing file, or a file pandas cannot read
        logger.error("Cannot read %s: %s", input_path, e)
        raise

    # find any required column that is not in the file
    missing = [column for column in REQUIRED_COLUMNS if column not in penguins.columns]
    if missing:
        logger.error("%s is missing the column(s) %s", input_path, ", ".join(missing))
        raise ValueError(f"{input_path} is missing the column(s): {', '.join(missing)}")

    logger.info("Read %d records from %s", len(penguins), input_path)
    return penguins


def reject_missing_mass(penguins):
    """Return the penguins that have a body mass, and how many were rejected

    Only body_mass_g is checked, since missing sex or bill length won't affect the summary,
    which only uses body mass
    """
    # drop a row only if body_mass_g is empty
    kept = penguins.dropna(subset=["body_mass_g"])
    rejected = len(penguins) - len(kept)
    logger.info("Rejected %d records with a missing body_mass_g", rejected)
    return kept, rejected


def add_mass_kg(penguins):
    """Return a copy of the data with a new column body_mass_kg, converted from grams"""
    # work on a copy so the data passed in is not changed
    with_kg = penguins.copy()
    with_kg["body_mass_kg"] = with_kg["body_mass_g"] / 1000
    return with_kg


def summarize(penguins):
    """Return the number of penguins and their average body mass in kg per species and island"""
    # one row per species and island, with the count and the average mass
    summary = penguins.groupby(["species", "island"], as_index=False).agg(
        penguins=("body_mass_kg", "count"),
        avg_mass_kg=("body_mass_kg", "mean"),
    )
    # round to 2 decimals, like the expected output
    summary["avg_mass_kg"] = summary["avg_mass_kg"].round(2)
    return summary


def transform(penguins):
    """Run all transformations, returning the summary and the number of rejected records"""
    kept, rejected = reject_missing_mass(penguins)
    summary = summarize(add_mass_kg(kept))
    return summary, rejected


def load(summary, output_path):
    """Save the summary as a CSV and return the number of rows written"""
    try:
        # create the output folder if it does not exist yet
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        # index=False leaves out the row numbers pandas would add
        summary.to_csv(output_path, index=False)
    except OSError as e:
        logger.error("Cannot write %s: %s", output_path, e)
        raise
    logger.info("Wrote %d rows to %s", len(summary), output_path)
    return len(summary)


def run_pipeline(input_path, output_path):
    """Run the ETL process, and return the run metrics as a dictionary"""
    # start the timer for the elapsed time metric
    start = time.time()
    penguins = extract(input_path)
    summary, rejected = transform(penguins)
    written = load(summary, output_path)
    return {
        "records_read": len(penguins),
        "records_rejected": rejected,
        "rows_written": written,
        "elapsed_seconds": round(time.time() - start, 3),
    }


def main():
    """Run the pipeline on the files given in the command line and print the run metrics"""
    # the defaults are the same paths as the CMD in the Dockerfile
    parser = argparse.ArgumentParser(
        description="Summarize Palmer Penguins body mass by species and island"
    )
    parser.add_argument("--input", default="data/penguins.csv",
                        help="penguins CSV file to read (default: %(default)s)")
    parser.add_argument("--output", default="output/mass_by_species_island.csv",
                        help="CSV file to write the summary to (default: %(default)s)")
    args = parser.parse_args()

    # log lines look like "INFO Read 344 records from data/penguins.csv"
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        metrics = run_pipeline(args.input, args.output)
    except (OSError, ValueError):
        # the stage that failed has already logged the cause
        sys.exit(1)

    # one line with all the run metrics
    print(f"Read {metrics['records_read']} records, rejected {metrics['records_rejected']}, "
          f"wrote {metrics['rows_written']} rows to {args.output} "
          f"in {metrics['elapsed_seconds']:.3f} s")


if __name__ == "__main__":
    main()
