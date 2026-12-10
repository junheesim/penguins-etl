# penguins-etl

A containerized ETL pipeline that reads the Palmer Penguins data, rejects the penguins without a body mass, converts body mass from grams to kilograms, and saves the number of penguins and their average body mass for each species and island.

## Architecture

![Architecture: the sample input and output directories on the host are mounted into one Docker container that runs extract, transform, and load](assets/architecture.png)

The input and output directories are on the host and mounted into the container. The dashed box is the code that runs inside the container. The diagram source is [assets/architecture.mmd](assets/architecture.mmd) (Mermaid).

| Stage | Function in [`pipeline.py`](src/penguins_etl/pipeline.py) | What it does |
| --- | --- | --- |
| Extract | `extract()` | reads the CSV file (`NA` becomes a missing value) and stops with an error if `species`, `island`, or `body_mass_g` is missing |
| Transform | `reject_missing_mass()` | rejects the rows with a missing `body_mass_g` and logs how many; rows missing other values (for example `sex`) are kept, because the summary does not use them |
| | `add_mass_kg()` | adds `body_mass_kg = body_mass_g / 1000` |
| | `summarize()` | counts the penguins and averages `body_mass_kg` (rounded to 2 decimals) per species and island |
| Load | `load()` | writes the summary to a CSV file in the mounted output directory |

## Data source

[Palmer Penguins](https://allisonhorst.github.io/palmerpenguins/) by Allison Horst, Alison Hill, and Kristen Gorman: measurements of 344 penguins on three islands of the Palmer Archipelago, Antarctica, collected by Dr. Kristen Gorman and Palmer Station, Antarctica LTER. Released under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).

[`data/penguins.csv`](data/penguins.csv) is an unchanged copy of [penguins.csv](https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv). Two of its rows have no measurements at all (`body_mass_g` is `NA`); the pipeline rejects them.

## Requirements

Docker (Rancher Desktop with the `dockerd (moby)` engine, or Docker Desktop). Nothing else needs to be installed on the host: Python 3.13, pandas, and pytest are in the image.

Run every command below in a terminal on your computer: Mac Terminal, or a WSL shell on Windows (not PowerShell).

No credentials or environment variables are needed.

## Build

In the top directory of this repository:

```bash
docker build -t penguins-etl:0.1.0 .
```

## Run the pipeline

Create the output directory first, so it belongs to you and not to `root`, then run the pipeline on the sample data:

```bash
mkdir -p output
docker run --rm -v "$PWD/data":/app/data:ro -v "$PWD/output":/app/output penguins-etl:0.1.0
```

`-v "$PWD/data":/app/data:ro` mounts the input directory read-only; `-v "$PWD/output":/app/output` mounts the output directory, so the result stays on your computer after the container exits.

The run logs its metrics: records read, records rejected, rows written, and the elapsed time:

```text
INFO Read 344 records from data/penguins.csv
INFO Rejected 2 records with a missing body_mass_g
INFO Wrote 5 rows to output/mass_by_species_island.csv
Read 344 records, rejected 2, wrote 5 rows to output/mass_by_species_island.csv in 0.021 s
```

### Options

Arguments after the image name replace the defaults:

| Option | Default | Meaning |
| --- | --- | --- |
| `--input` | `data/penguins.csv` | CSV file to read, relative to `/app` in the container |
| `--output` | `output/mass_by_species_island.csv` | CSV file to write |

For example, `docker run --rm penguins-etl:0.1.0 --help` prints the help.

## Output

The pipeline writes **`output/mass_by_species_island.csv`** in this repository's directory on the host. The expected result for the sample data is in [`expected/mass_by_species_island.csv`](expected/mass_by_species_island.csv):

| species | island | penguins | avg_mass_kg |
| --- | --- | --- | --- |
| Adelie | Biscoe | 44 | 3.71 |
| Adelie | Dream | 56 | 3.69 |
| Adelie | Torgersen | 51 | 3.71 |
| Chinstrap | Dream | 68 | 3.73 |
| Gentoo | Biscoe | 123 | 5.08 |

Check that a run matches it (no output means the files are identical):

```bash
diff output/mass_by_species_island.csv expected/mass_by_species_island.csv
```

## Run the tests

The tests are in the image; run them with:

```bash
docker run --rm --entrypoint pytest penguins-etl:0.1.0 tests/
```

pytest reports each test as passed or failed, and exits with a non-zero status if any test fails. pytest's cache of the last run is turned off in `pyproject.toml` (`[tool.pytest.ini_options]`), because the container's user `app` may not write in `/app`, and the container is removed after each run.

[`tests/test_pipeline.py`](tests/test_pipeline.py) uses the 6 rows of [`tests/data/sample.csv`](tests/data/sample.csv) and small inputs written in the tests:

| Required case | Test |
| --- | --- |
| Extraction | `test_extract_reads_all_rows_and_columns` |
| Transformation | `test_add_mass_kg_converts_grams_to_kilograms`, `test_summarize_counts_and_averages_per_species_and_island` |
| Invalid or missing data | `test_missing_body_mass_is_rejected`, `test_extract_without_body_mass_column_raises_error` |
| Loading | `test_load_writes_expected_fields_and_values` |
| Complete pipeline | `test_full_pipeline_on_sample` |

## Run the published image (no build)

The image is also published on the GitHub Container Registry as `ghcr.io/junheesim/penguins-etl:0.1.0`, for `linux/amd64` and `linux/arm64`. It is public, so no login is needed. In the top directory of this repository, skip the build and run:

```bash
mkdir -p output
docker run --rm -v "$PWD/data":/app/data:ro -v "$PWD/output":/app/output ghcr.io/junheesim/penguins-etl:0.1.0
```

Docker downloads the image the first time. The run and its output are the same as in [Run the pipeline](#run-the-pipeline). The tests run from the published image too:

```bash
docker run --rm --entrypoint pytest ghcr.io/junheesim/penguins-etl:0.1.0 tests/
```

## Repository layout

```text
penguins-etl/
├── README.md, LICENSE, .gitignore
├── Dockerfile, .dockerignore
├── pyproject.toml, uv.lock, .python-version
├── src/penguins_etl/pipeline.py   # extract, transform, load, and main()
├── tests/test_pipeline.py         # pytest tests
├── tests/data/sample.csv          # fixed input for the tests
├── data/penguins.csv              # sample input (mounted into the container)
├── expected/                      # expected output for data/penguins.csv
├── output/                        # created by the run (mounted; not in git)
└── assets/                        # architecture diagram
```

## Credits

- Data: Palmer Penguins (see [Data source](#data-source)), CC0.
- The `Dockerfile` follows [Lab 09: Containers](https://github.com/ksiller/lab-09-containers) of DS 2022; the tests follow [Class 14: Testing Python code](https://github.com/ksiller/DS2022/tree/main/class/14-tests).
- Libraries: [pandas](https://pandas.pydata.org/), [pytest](https://pytest.org/), [uv](https://docs.astral.sh/uv/); diagram drawn with [Mermaid](https://mermaid.js.org/).

## License

The code is released under the [MIT License](LICENSE).
