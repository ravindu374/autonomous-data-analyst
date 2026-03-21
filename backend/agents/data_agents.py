from services.data_analysis import analyze_dataset
from services.visualization_service import generate_charts
from services.ai_service import explain_dataset

def dataset_agent(state):
    df = state["dataframe"]
    rows, cols = df.shape

    state["dataset_info"] = {
        "rows": rows,
        "columns": cols,
        "column_names": list(df.columns)
    }

    return state


def cleaning_agent(state):
    df = state["dataframe"]

    missing = df.isnull().sum().to_dict()

    state["missing_values"] = missing

    return state


def analysis_agent(state):
    df = state["dataframe"]

    analysis = analyze_dataset(df)

    state["analysis"] = analysis

    return state


def visualization_agent(state):
    df = state["dataframe"]

    charts = generate_charts(df)

    state["charts"] = charts

    return state


def report_agent(state):
    analysis = state["analysis"]

    explanation = explain_dataset(analysis)

    state["report"] = explanation

    return state