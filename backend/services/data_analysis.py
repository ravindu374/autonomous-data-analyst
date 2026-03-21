import pandas as pd

def analyze_dataset(df):

    rows, cols = df.shape

    column_types = {col: str(dtype) for col, dtype in df.dtypes.items()}

    missing_values = {col: int(val) for col, val in df.isnull().sum().items()}

    summary = df.describe(include="all").fillna("")

    summary_stats = {}

    for column in summary.columns:
        summary_stats[column] = {
            stat: str(value) for stat, value in summary[column].items()
        }

    analysis = {
        "rows": int(rows),
        "columns": int(cols),
        "column_types": column_types,
        "missing_values": missing_values,
        "summary_statistics": summary_stats
    }

    return analysis