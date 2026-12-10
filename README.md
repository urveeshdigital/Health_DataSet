# Healthcare Data Analysis

A simple repository for basic exploratory analysis of healthcare datasets.

## Folder Structure

- `datasets/raw/` — Original datasets (keep private/de-identified).
- `datasets/processed/` — Cleaned datasets.
- `notebooks/` — Jupyter notebooks for basic analysis.
- `reports/figures/` — Exported charts and plots.

## Analysis Workflow

1. Data overview
2. Data cleaning
3. Missing-value analysis
4. Univariate analysis
5. Bivariate analysis
6. Data visualization

## Setup

```bash
python -m venv venv
```

Activate the environment, then install dependencies:

```bash
pip install -r requirements.txt
jupyter notebook
```

## Privacy

Do not commit identifiable patient information, including names, phone numbers,
addresses, medical record numbers, or other direct identifiers. Use de-identified
or synthetic data and keep sensitive files out of version control.
