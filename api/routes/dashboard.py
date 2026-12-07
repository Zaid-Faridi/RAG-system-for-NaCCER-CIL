"""Dashboard routes."""

from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any
from api.middleware.auth import verify_firebase_token
from services.database.mongodb_client import MongoDBClient

router = APIRouter()


@router.get("/stats")
async def get_dashboard_stats(user: dict = Depends(verify_firebase_token)):
    """Get dashboard statistics using pre-calculated novelty metrics from evaluation results."""
    try:
        db_client = MongoDBClient()
        
        # Get all proposals from MongoDB
        all_proposals = db_client.list_all_proposals()
        
        total_proposals = len(all_proposals)
        pending_evaluations = 0
        completed_evaluations = 0
        
        # Aggregate novelty metrics
        novel_count = 0
        duplicate_count = 0
        exact_duplicate_count = 0
        novelty_scores = []
        similar_docs_counts = []
        
        for proposal in all_proposals:
            status = proposal.get("status", "unknown")
            if status in ["pending_submission", "pending_approval"]:
                pending_evaluations += 1
            elif status in ["approved", "rejected", "completed"]:
                completed_evaluations += 1
            
            # Extract novelty metrics from evaluation results
            evaluation_results = proposal.get("evaluation_results", {})
            
            # Check both applicant and reviewer evaluation results for novelty
            applicant_results = evaluation_results.get("applicant_dashboard", {})
            reviewer_results = evaluation_results.get("reviewer_dashboard", {})
            
            novelty_result = None
            if reviewer_results:
                module_scores = reviewer_results.get("module_scores", {})
                novelty_result = module_scores.get("novelty", {})
            elif applicant_results:
                novelty_result = applicant_results.get("novelty_result", {})
            
            # Use pre-calculated novelty metrics
            if novelty_result:
                is_novel = novelty_result.get("is_novel", False)
                is_duplicate = novelty_result.get("is_duplicate", False)
                is_exact_duplicate = novelty_result.get("is_exact_duplicate", False)
                novelty_score = novelty_result.get("novelty_score") or novelty_result.get("score")
                similar_docs_count = novelty_result.get("similar_docs_count") or len(novelty_result.get("similar_doc_ids", []))
                
                # Aggregate counts
                if is_exact_duplicate:
                    exact_duplicate_count += 1
                elif is_duplicate:
                    duplicate_count += 1
                elif is_novel:
                    novel_count += 1
                
                # Collect scores for averaging
                if novelty_score is not None:
                    novelty_scores.append(novelty_score)
                if similar_docs_count is not None:
                    similar_docs_counts.append(similar_docs_count)
        
        # Calculate averages
        avg_novelty_score = sum(novelty_scores) / len(novelty_scores) if novelty_scores else 0.0
        avg_similar_docs_count = sum(similar_docs_counts) / len(similar_docs_counts) if similar_docs_counts else 0.0
        
        return {
            "total_proposals": total_proposals,
            "pending_evaluations": pending_evaluations,
            "completed_evaluations": completed_evaluations,
            "novelty_stats": {
                "novel_count": novel_count,
                "duplicate_count": duplicate_count,
                "exact_duplicate_count": exact_duplicate_count,
                "avg_novelty_score": round(avg_novelty_score, 3),
                "avg_similar_docs_count": round(avg_similar_docs_count, 1),
                "proposals_with_novelty_data": len(novelty_scores),
            },
        }
        
    except Exception as e:
        print(f"ERROR in get_dashboard_stats: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get dashboard stats: {str(e)}")

