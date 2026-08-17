import os
import uuid
import matplotlib.pyplot as plt
import seaborn as sns

def generate_charts(df):

    os.makedirs("charts", exist_ok=True)

    chart_id = uuid.uuid4().hex[:8]
    chart_paths = []

    numeric_cols = df.select_dtypes(include=['int64','float64']).columns

    # Histogram for first numeric column
    if len(numeric_cols) > 0:
        col = numeric_cols[0]

        plt.figure()
        sns.histplot(df[col], kde=True)

        path = f"charts/{chart_id}_{col}_hist.png"
        plt.savefig(path)
        plt.close()

        chart_paths.append(path)

    # Correlation heatmap
    if len(numeric_cols) > 1:

        plt.figure()
        corr = df[numeric_cols].corr()

        sns.heatmap(corr, annot=True)

        path = f"charts/{chart_id}_correlation_heatmap.png"
        plt.savefig(path)
        plt.close()

        chart_paths.append(path)

    return chart_paths