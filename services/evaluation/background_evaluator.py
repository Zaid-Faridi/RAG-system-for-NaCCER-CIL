"""Background evaluation service - runs remaining evaluation nodes automatically."""

from typing import Dict, Any
from datetime import datetime
from services.evaluation.graph import create_evaluation_graph
from services.evaluation.state import EvaluationState
from services.vectorstore import QdrantManager
from services.database.mongodb_client import MongoDBClient
from services.scoring import aggregate_scores, generate_report, make_decision
import json


def run_remaining_evaluation_nodes(doc_id: str) -> Dict[str, Any]:
    """Run remaining evaluation nodes (Technical, Impact, Commercialization, Team).
    
    This function:
    1. Retrieves applicant evaluation results (Novelty + Financial) from MongoDB
    2. Runs only the remaining 4 nodes: Technical, Impact, Commercialization, Team
    3. Reuses Novelty + Financial results from applicant evaluation
    4. Combines all 6 results and saves to MongoDB
    
    Args:
        doc_id: Document ID
        
    Returns:
        Dictionary with success status and evaluation results
    """
    try:
        print(f"DEBUG background_evaluator: Starting remaining evaluation for {doc_id}")
        
        # Get MongoDB client
        db_client = MongoDBClient()
        
        # Get applicant evaluation results (Novelty + Financial)
        applicant_results = db_client.get_applicant_evaluation_results(doc_id)
        if not applicant_results:
            print(f"WARNING: No applicant evaluation results found for {doc_id}. Cannot run remaining nodes.")
            return {
                "success": False,
                "error": "Applicant evaluation results not found. Please run applicant evaluation first."
            }
        
        novelty_result = applicant_results.get("novelty_result", {})
        financial_result = applicant_results.get("financial_result", {})
        
        print(f"DEBUG background_evaluator: Retrieved applicant results - Novelty: {bool(novelty_result)}, Financial: {bool(financial_result)}")
        
        # Get proposal complete data (for parser_output and metadata)
        proposal_data = db_client.get_proposal_complete(doc_id)
        if not proposal_data:
            # Fallback: get from Qdrant
            qdrant_manager = QdrantManager(collection_name="proposals")
            proposal_metadata = qdrant_manager.get_document_metadata(doc_id)
            parser_output = qdrant_manager.get_parser_output(doc_id) if qdrant_manager else None
        else:
            parser_output = proposal_data.get("parser_output")
            proposal_metadata = proposal_data.get("metadata", {})
        
        if not parser_output:
            print(f"ERROR: Parser output not found for {doc_id}")
            return {
                "success": False,
                "error": "Parser output not found. Cannot run evaluation."
            }
        
        # Create evaluation state with existing Novelty and Financial results
        initial_state: EvaluationState = {
            "proposal_id": doc_id,
            "proposal_text": "",  # Will be extracted from parser_output
            "parser_output": parser_output,
            "metadata": proposal_metadata or {},
            # Pre-populate with applicant results
            "novelty_result": novelty_result,
            "financial_result": financial_result,
        }
        
        # Extract proposal text from parser_output
        if parser_output and "sections" in parser_output:
            section_texts = []
            for section in parser_output["sections"]:
                text = section.get("text", "")
                if text and isinstance(text, str):
                    section_texts.append(text)
            if section_texts:
                initial_state["proposal_text"] = "\n\n".join(section_texts)
        
        print(f"DEBUG background_evaluator: Proposal text length: {len(initial_state['proposal_text'])} chars")
        
        # Create evaluation graph
        evaluation_graph = create_evaluation_graph()
        
        # Create a custom graph that skips Novelty and Financial nodes
        # We'll run the graph but manually skip the first two nodes
        # Actually, let's create a simpler approach: run only the nodes we need
        
        from langgraph.graph import StateGraph, END
        from services.evaluation.nodes import (
            technical_node,
            potential_impact_node,
            commercialization_node,
            team_node,
        )
        
        # Create a custom graph with only the 4 remaining nodes
        remaining_workflow = StateGraph(EvaluationState)
        
        remaining_workflow.add_node("technical", technical_node)
        remaining_workflow.add_node("potential_impact", potential_impact_node)
        remaining_workflow.add_node("commercialization", commercialization_node)
        remaining_workflow.add_node("team", team_node)
        
        # Define edges
        remaining_workflow.set_entry_point("technical")
        remaining_workflow.add_edge("technical", "potential_impact")
        remaining_workflow.add_edge("potential_impact", "commercialization")
        remaining_workflow.add_edge("commercialization", "team")
        remaining_workflow.add_edge("team", END)
        
        # Compile and run only remaining nodes
        remaining_graph = remaining_workflow.compile()
        print(f"DEBUG background_evaluator: Running remaining 4 evaluation nodes...")
        
        # Run the remaining nodes
        final_state = remaining_graph.invoke(initial_state)
        
        print(f"DEBUG background_evaluator: Evaluation complete. Gathering results...")
        
        # Extract all results (including reused Novelty + Financial)
        module_results = {
            "novelty": novelty_result,  # Reused from applicant
            "financial": financial_result,  # Reused from applicant
            "technical": final_state.get("technical_result", {}),
            "potential_impact": final_state.get("potential_impact_result", {}),
            "commercialization": final_state.get("commercialization_result", {}),
            "team": final_state.get("team_result", {}),
        }
        
        # Aggregate scores
        final_score = aggregate_scores(module_results)
        
        # Make decision
        recommendation = make_decision(final_score, module_results)
        
        # Generate report
        report = generate_report(
            doc_id,
            module_results,
            final_score,
            recommendation,
        )
        
        # Prepare complete evaluation results for reviewer dashboard
        reviewer_evaluation_results = {
            "novelty_result": novelty_result,
            "financial_result": financial_result,
            "technical_result": final_state.get("technical_result", {}),
            "potential_impact_result": final_state.get("potential_impact_result", {}),
            "commercialization_result": final_state.get("commercialization_result", {}),
            "team_result": final_state.get("team_result", {}),
            "final_score": final_score,
            "recommendation": recommendation,
            "module_scores": report.to_dict().get("module_scores", {}),
        }
        
        # Determine status based on final score and recommendation
        # If final_score >= 82.5% (0.825) and recommendation is "approve", set status to "pending approval (review)"
        if final_score >= 0.825 and recommendation.lower() == "approve":
            new_status = "pending approval (review)"
            print(f"DEBUG background_evaluator: Final score {final_score:.2%} >= 82.5% and recommendation is 'approve' - setting status to 'pending approval (review)'")
        else:
            new_status = "pending_approval"
            print(f"DEBUG background_evaluator: Final score {final_score:.2%}, recommendation '{recommendation}' - keeping status as 'pending_approval'")
        
        # Save reviewer evaluation results to MongoDB
        success = db_client.save_reviewer_evaluation_results(doc_id, reviewer_evaluation_results)
        
        if success:
            print(f"DEBUG background_evaluator: ✅ Successfully saved reviewer evaluation results for {doc_id}")
            print(f"DEBUG background_evaluator: Final score: {final_score:.2%}")
            
            # Update proposal status in MongoDB
            try:
                proposal = db_client.get_proposal_complete(doc_id)
                if proposal:
                    client = db_client._get_client()
                    if client is not None:
                        collection = db_client._db["proposals"]
                        collection.update_one(
                            {"doc_id": doc_id},
                            {"$set": {
                                "status": new_status,
                                "updated_at": datetime.utcnow().isoformat()
                            }}
                        )
                        print(f"DEBUG background_evaluator: ✅ Updated proposal status to '{new_status}' in MongoDB")
                    
                    # Also update in-memory storage
                    if hasattr(db_client.__class__, "_proposals_complete") and doc_id in db_client.__class__._proposals_complete:
                        db_client.__class__._proposals_complete[doc_id]["status"] = new_status
                        print(f"DEBUG background_evaluator: ✅ Updated proposal status to '{new_status}' in in-memory storage")
            except Exception as e:
                print(f"WARNING: Could not update proposal status in MongoDB: {e}")
        else:
            print(f"WARNING: Failed to save reviewer evaluation results to MongoDB")
        
        # Also update Qdrant metadata with evaluation result and new status
        try:
            qdrant_manager = QdrantManager(collection_name="proposals")
            qdrant_manager.update_approval_status(
                doc_id,
                status=new_status,  # Use the determined status
                approved=False,
                evaluation_result=reviewer_evaluation_results,
            )
            print(f"DEBUG background_evaluator: ✅ Updated Qdrant metadata with evaluation results and status '{new_status}'")
        except Exception as e:
            print(f"WARNING: Could not update Qdrant metadata: {e}")
        
        return {
            "success": True,
            "doc_id": doc_id,
            "final_score": final_score,
            "recommendation": recommendation,
            "evaluation_results": reviewer_evaluation_results,
        }
        
    except Exception as e:
        print(f"ERROR in background_evaluator: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "error": str(e),
            "doc_id": doc_id,
        }

