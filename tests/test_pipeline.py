"""Tests for the penguins ETL pipeline.

Each test runs one stage of the pipeline on a small, fixed input and compares the
result with values worked out by hand. tests/data/sample.csv has 6 real rows from
penguins.csv:

- Adelie, Torgersen: 3750 g, 3250 g, 4250 g (sex missing), and one row with no
  measurements at all
- Gentoo, Biscoe: 4500 g and 5700 g
"""

from pathlib import Path

import pandas as pd
import pytest

from penguins_etl.pipeline import (
    add_mass_kg,
    extract,
    load,
    reject_missing_mass,
    run_pipeline,
    summarize,
)

# the sample file sits next to this script, so the path works from any folder
SAMPLE_CSV = Path(__file__).parent / "data" / "sample.csv"

# the 8 columns of penguins.csv, in order
EXPECTED_COLUMNS = ["species", "island", "bill_length_mm", "bill_depth_mm",
                    "flipper_length_mm", "body_mass_g", "sex", "year"]

# the summary of sample.csv: the row without measurements is rejected, the row with
# a missing sex is kept. Torgersen: (3.75 + 3.25 + 4.25) / 3 = 3.75; Biscoe: (4.5 + 5.7) / 2 = 5.1
EXPECTED_SUMMARY = [
    {"species": "Adelie", "island": "Torgersen", "penguins": 3, "avg_mass_kg": 3.75},
    {"species": "Gentoo", "island": "Biscoe", "penguins": 2, "avg_mass_kg": 5.1},
]


# extraction

def test_extract_reads_all_rows_and_columns():
    """Checks that sample.csv has 6 records with the 8 penguins.csv columns; the first is a 3750 g Adelie"""
    penguins = extract(SAMPLE_CSV)
    assert len(penguins) == 6
    assert list(penguins.columns) == EXPECTED_COLUMNS
    # check one known value from the first row
    assert penguins.loc[0, "species"] == "Adelie"
    assert penguins.loc[0, "body_mass_g"] == 3750


# transformation

def test_add_mass_kg_converts_grams_to_kilograms():
    """Check that 3750 g and 4500 g correctly converts to 3.75 kg and 4.5 kg"""
    penguins = pd.DataFrame({"body_mass_g": [3750, 4500]})
    # tolist() turns the column into a plain list we can compare
    assert add_mass_kg(penguins)["body_mass_kg"].tolist() == [3.75, 4.5]


def test_summarize_counts_and_averages_per_species_and_island():
    """Two Adelie (3.0 and 4.0 kg) and one Gentoo (5.0 kg) correctly map to counts of 2 and 1, with averages 3.5 and 5.0"""
    penguins = pd.DataFrame({
        "species": ["Adelie", "Adelie", "Gentoo"],
        "island": ["Dream", "Dream", "Biscoe"],
        "body_mass_kg": [3.0, 4.0, 5.0],
    })
    # to_dict("records") gives one dictionary per row of the summary
    assert summarize(penguins).to_dict("records") == [
        {"species": "Adelie", "island": "Dream", "penguins": 2, "avg_mass_kg": 3.5},
        {"species": "Gentoo", "island": "Biscoe", "penguins": 1, "avg_mass_kg": 5.0},
    ]


# invalid or missing data

def test_missing_body_mass_is_rejected():
    """The 1 row with body_mass_g NA is rejected; the row missing only sex is kept"""
    kept, rejected = reject_missing_mass(extract(SAMPLE_CSV))
    assert rejected == 1
    assert len(kept) == 5
    # no kept row is missing its mass
    assert kept["body_mass_g"].notna().all()
    # the row missing only sex is still there
    assert kept["sex"].isna().sum() == 1


def test_extract_without_body_mass_column_raises_error(tmp_path):
    """A CSV file without a body_mass_g column -> extract() raises a ValueError that names the column"""
    # tmp_path is a new, empty folder that pytest makes for this test
    bad_csv = tmp_path / "no_mass.csv"
    bad_csv.write_text("species,island\nAdelie,Dream\n")
    # the test passes only if extract() raises this error
    with pytest.raises(ValueError, match="body_mass_g"):
        extract(bad_csv)


# loading

def test_load_writes_expected_fields_and_values(tmp_path):
    """The two summary rows goes to a CSV file with the header species, island, penguins, and avg_mass_kg and the same values."""
    output_csv = tmp_path / "summary.csv"
    rows_written = load(pd.DataFrame(EXPECTED_SUMMARY), output_csv)
    assert rows_written == 2
    # compare the file line by line, exactly as it was saved
    assert output_csv.read_text().splitlines() == [
        "species,island,penguins,avg_mass_kg",
        "Adelie,Torgersen,3,3.75",
        "Gentoo,Biscoe,2,5.1",
    ]


# complete pipeline

def test_full_pipeline_on_sample(tmp_path):
    """Check sample.csv produces 6 read, 1 rejected, 2 written, and the saved file holds the expected summary"""
    # the output folder does not exist yet, so load() has to create it
    output_csv = tmp_path / "output" / "mass_by_species_island.csv"
    metrics = run_pipeline(SAMPLE_CSV, output_csv)
    assert metrics["records_read"] == 6
    assert metrics["records_rejected"] == 1
    assert metrics["rows_written"] == 2
    # read the saved file back and compare it with the expected summary
    assert pd.read_csv(output_csv).to_dict("records") == EXPECTED_SUMMARY
