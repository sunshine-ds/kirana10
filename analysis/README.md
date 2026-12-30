# Kirana10 reproducible analysis

This directory contains the analysis code. The supplied dataset and generated answers are not included. Place the six supplied CSV files in a local `data/` directory, install dependencies with `python -m pip install -r requirements.txt`, then run:

```sh
python reproduce.py
```

The workflow reads raw data without modifying it and produces a local answer sheet, monthly economics, dashboard aggregates, GMV reconciliation and independent calculations. Business dates use Asia/Kolkata; the code documents the inferred POS unit correction and candidate-group methodology. The dashboard application is maintained separately in the repository.
