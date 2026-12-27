# Zippto Night Owl

**Decision:** stop free night delivery; keep nights only where they can break even. Night orders lose ₹21.52 each after store cost.

- Report: [report/report.pdf](report/report.pdf)
- CFO memo: [report/cfo_memo.pdf](report/cfo_memo.pdf)
- Answers and queries: [answers.md](answers.md)
- AI judgment: [AI_JUDGMENT.md](AI_JUDGMENT.md)
- Live dashboard: [STREAMLIT_LINK_HERE](https://zippto-night-owl-application-mithil.streamlit.app/)

## Run
```
pip install -r requirements.txt
python analysis/run.py        # downloads the dataset if data_raw/ is empty
python analysis/check.py      # independent check of the 12 answers
python analysis/make_docs.py  # PDFs (needs DejaVu fonts; path set in the script)
streamlit run dashboard/app.py
```

Raw data is not committed. `dashboard/data/orders.parquet` is a cleaned extract so the hosted dashboard can run.

flowchart TD
    A[Dataset ZIP<br/>orders, stores, customers,<br/>experiment, costs] --> B[common.py<br/>download and load]
    B --> C[01_clean.sql<br/>IST, cities, duplicates,<br/>tests, refunds]
    C --> D[02_answers.sql<br/>12 questions]
    C --> E[run.py<br/>economics, experiment,<br/>scenarios, forecast]
    D --> E
    E --> F[answers.md]
    E --> G[outputs CSVs]
    E --> H[dashboard/data]
    B --> I[check.py<br/>pandas cross-check]
    G --> J[make_docs.py]
    J --> K[Report and CFO memo PDFs]
    H --> L[app.py<br/>Streamlit and Plotly]
    G --> L
    L --> M[Streamlit Community Cloud]
    M --> N[Evaluator's browser]
