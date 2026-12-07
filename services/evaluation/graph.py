"""LangGraph evaluation pipeline definition - S&T-FIRST criteria."""

from langgraph.graph import StateGraph, END
from .state import EvaluationState
from .nodes import (
    novelty_node,
    technical_node,
    potential_impact_node,
    commercialization_node,
    team_node,
    financial_node,
)


def create_evaluation_graph():
    """Create LangGraph evaluation pipeline based on S&T-FIRST criteria.
    
    Evaluation Criteria (with weightage):
    - Technical Feasibility (15%)
    - Potential Impact (15%)
    - Novelty (15%)
    - Commercialization Strategy (40%)
    - Team (15%)
    
    Returns:
        Compiled LangGraph workflow
    """
    workflow = StateGraph(EvaluationState)
    
    # Add nodes - S&T-FIRST evaluation pipeline + Financial (for applicant dashboard)
    workflow.add_node("novelty", novelty_node)
    workflow.add_node("technical", technical_node)
    workflow.add_node("potential_impact", potential_impact_node)
    workflow.add_node("commercialization", commercialization_node)
    workflow.add_node("team", team_node)
    workflow.add_node("financial", financial_node)  # For applicant dashboard
    
    # Define edges - sequential evaluation flow
    workflow.set_entry_point("novelty")
    workflow.add_edge("novelty", "technical")
    workflow.add_edge("technical", "potential_impact")
    workflow.add_edge("potential_impact", "commercialization")
    workflow.add_edge("commercialization", "team")
    workflow.add_edge("team", "financial")  # Run financial after all S&T-FIRST nodes
    workflow.add_edge("financial", END)
    
    return workflow.compile()


def create_applicant_evaluation_graph():
    """Create LangGraph evaluation pipeline for applicant dashboard (Novelty + Financial only).
    
    Returns:
        Compiled LangGraph workflow with only Novelty and Financial nodes
    """
    workflow = StateGraph(EvaluationState)
    
    # Add only Novelty and Financial nodes for applicant dashboard
    workflow.add_node("novelty", novelty_node)
    workflow.add_node("financial", financial_node)
    
    # Define edges - only Novelty then Financial
    workflow.set_entry_point("novelty")
    workflow.add_edge("novelty", "financial")
    workflow.add_edge("financial", END)
    
    return workflow.compile()

