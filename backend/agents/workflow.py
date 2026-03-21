from langgraph.graph import StateGraph
from agents.data_agents import (
    dataset_agent,
    cleaning_agent,
    analysis_agent,
    visualization_agent,
    report_agent
)

def build_workflow():

    workflow = StateGraph(dict)

    workflow.add_node("dataset_agent", dataset_agent)
    workflow.add_node("cleaning_agent", cleaning_agent)
    workflow.add_node("analysis_agent", analysis_agent)
    workflow.add_node("visualization_agent", visualization_agent)
    workflow.add_node("report_agent", report_agent)

    workflow.set_entry_point("dataset_agent")

    workflow.add_edge("dataset_agent", "cleaning_agent")
    workflow.add_edge("cleaning_agent", "analysis_agent")
    workflow.add_edge("analysis_agent", "visualization_agent")
    workflow.add_edge("visualization_agent", "report_agent")

    workflow.set_finish_point("report_agent")

    return workflow.compile()