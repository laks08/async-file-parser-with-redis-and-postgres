from pathlib import Path

import pandas as pd


def parse_csv(path: Path) -> dict:
    df = pd.read_csv(path)
    describe = df.describe(include="all").fillna("null").to_dict()
    sample = df.head(5).to_dict(orient="records")
    return {
        "type": "csv",
        "rows": len(df),
        "columns": list(df.columns),
        "summary": describe,
        "sample": sample,
    }
