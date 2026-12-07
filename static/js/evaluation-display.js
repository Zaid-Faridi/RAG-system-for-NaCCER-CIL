// Functions for displaying evaluation results - S&T-FIRST criteria

console.log('evaluation-display.js: Script loaded');

// Utility functions - define at top so they're available everywhere
// Only define formatScore if it doesn't already exist (to avoid conflicts)
if (typeof formatScore === 'undefined') {
    function formatScore(score) {
        if (score === undefined || score === null) return 'N/A';
        return (score * 100).toFixed(1) + '%';
    }
    // Make it globally available
    window.formatScore = formatScore;
}

// Define getScoreClass at top as well - only if not already defined
// Don't declare it as a function/const to avoid conflicts - just assign to window
if (typeof window.getScoreClass === 'undefined') {
    window.getScoreClass = function(score) {
        if (score === undefined || score === null) return 'low';
        if (score >= 0.7) return 'high';
        if (score >= 0.4) return 'medium';
        return 'low';
    };
}

// Ensure function is globally available
function displayEvaluationResults(data) {
    console.log('evaluation-display.js: displayEvaluationResults called with data:', data);
    const container = document.getElementById('evaluationResults');
    if (!container) return;
    
    container.innerHTML = buildEvaluationHTML(data);
    container.style.display = 'block';
    
    // Add tab click handlers after a short delay to ensure DOM is ready
    setTimeout(() => {
        container.querySelectorAll('.node-tab').forEach(tab => {
            tab.addEventListener('click', function() {
                showNodeTab(this.getAttribute('data-node'));
            });
        });
    }, 100);
}

// Make it globally available immediately (multiple ways to ensure it's accessible)
if (typeof window !== 'undefined') {
    window.displayEvaluationResults = displayEvaluationResults;
    // Also make it available in global scope (for non-window contexts)
    if (typeof global !== 'undefined') {
        global.displayEvaluationResults = displayEvaluationResults;
    }
}
console.log('evaluation-display.js: displayEvaluationResults exported to window:', typeof window.displayEvaluationResults);

function buildEvaluationHTML(data) {
    const moduleScores = data.module_scores || {};
    
    // S&T-FIRST Evaluation Criteria
    // Check if data is in details (from ModuleScore) or directly in the result
    let technical = moduleScores.technical || {};
    if (technical.details && Object.keys(technical.details).length > 4) {
        // If details has more than just score/explanation/details/confidence, use it
        technical = {...technical, ...technical.details};
    }
    // Also check if technical_result is available (from reviewer_evaluation_results)
    if (data.technical_result && Object.keys(data.technical_result).length > Object.keys(technical).length) {
        technical = data.technical_result;
    }
    
    let potential_impact = moduleScores.potential_impact || {};
    if (potential_impact.details && Object.keys(potential_impact.details).length > 4) {
        potential_impact = {...potential_impact, ...potential_impact.details};
    }
    if (data.potential_impact_result && Object.keys(data.potential_impact_result).length > Object.keys(potential_impact).length) {
        potential_impact = data.potential_impact_result;
    }
    
    let novelty = moduleScores.novelty || {};
    if (novelty.details && Object.keys(novelty.details).length > 4) {
        novelty = {...novelty, ...novelty.details};
    }
    if (data.novelty_result && Object.keys(data.novelty_result).length > Object.keys(novelty).length) {
        novelty = data.novelty_result;
    }
    
    let commercialization = moduleScores.commercialization || {};
    if (commercialization.details && Object.keys(commercialization.details).length > 4) {
        commercialization = {...commercialization, ...commercialization.details};
    }
    if (data.commercialization_result && Object.keys(data.commercialization_result).length > Object.keys(commercialization).length) {
        commercialization = data.commercialization_result;
    }
    
    let team = moduleScores.team || {};
    if (team.details && Object.keys(team.details).length > 4) {
        team = {...team, ...team.details};
    }
    if (data.team_result && Object.keys(data.team_result).length > Object.keys(team).length) {
        team = data.team_result;
    }
    
    // Debug: Log technical node data structure
    console.log('DEBUG buildEvaluationHTML - technical node data:', technical);
    console.log('DEBUG buildEvaluationHTML - technical node keys:', Object.keys(technical));
    console.log('DEBUG buildEvaluationHTML - technical node has llm_raw_response:', !!technical.llm_raw_response);
    console.log('DEBUG buildEvaluationHTML - technical node has subscores:', !!technical.subscores);
    console.log('DEBUG buildEvaluationHTML - technical node has criterion_scores:', !!technical.criterion_scores);
    console.log('DEBUG buildEvaluationHTML - technical node has analysis:', !!technical.analysis);
    
    return `
        <div class="card evaluation-results">
            <!-- Final Score Card -->
            <div class="score-card">
                <h3>Final Evaluation Score</h3>
                <div class="final-score">${formatScore(data.final_score)}</div>
                <div class="recommendation">
                    <strong>Recommendation:</strong> ${data.recommendation || 'N/A'}
                </div>
                <div style="margin-top: 15px; font-size: 0.9em; opacity: 0.9;">
                    <p><strong>S&T-FIRST Evaluation Criteria:</strong></p>
                    <p>Technical Feasibility (15%) | Potential Impact (15%) | Novelty (15%)<br>
                    Commercialization Strategy (40%) | Team (15%)</p>
                </div>
            </div>
            
            <!-- Summary -->
            ${data.summary ? `
                <div class="summary-box">
                    <h4>Summary</h4>
                    <p>${data.summary}</p>
                </div>
            ` : ''}
            
            <!-- Key Findings -->
            ${data.key_findings && data.key_findings.length > 0 ? `
                <div class="summary-box">
                    <h4>Key Findings</h4>
                    <ul class="key-findings">
                        ${data.key_findings.map(f => `<li>${f}</li>`).join('')}
                    </ul>
                </div>
            ` : ''}
            
            <!-- Red Flags -->
            ${data.red_flags && data.red_flags.length > 0 ? `
                <div class="summary-box">
                    <h4>Red Flags</h4>
                    <ul class="red-flags">
                        ${data.red_flags.map(f => `<li>${f}</li>`).join('')}
                    </ul>
                </div>
            ` : ''}
            
            <!-- Node Tabs - S&T-FIRST Criteria -->
            <div class="node-tabs">
                <button class="node-tab active" data-node="technical">
                     Technical (15%) <span class="node-score ${window.getScoreClass(technical.score || technical.feasibility_score)}">${formatScore(technical.score || technical.feasibility_score)}</span>
                </button>
                <button class="node-tab" data-node="potential_impact">
                     Impact (15%) <span class="node-score ${window.getScoreClass(potential_impact.score || potential_impact.impact_score)}">${formatScore(potential_impact.score || potential_impact.impact_score)}</span>
                </button>
                <button class="node-tab" data-node="novelty">
                    Novelty (15%) <span class="node-score ${window.getScoreClass(novelty.score || novelty.novelty_score)}">${formatScore(novelty.score || novelty.novelty_score)}</span>
                </button>
                <button class="node-tab" data-node="commercialization">
                     Commercialization (40%) <span class="node-score ${window.getScoreClass(commercialization.score || commercialization.commercialization_score)}">${formatScore(commercialization.score || commercialization.commercialization_score)}</span>
                </button>
                <button class="node-tab" data-node="team">
                     Team (15%) <span class="node-score ${window.getScoreClass(team.score || team.team_score)}">${formatScore(team.score || team.team_score)}</span>
                </button>
                ${moduleScores.financial ? `
                <button class="node-tab" data-node="financial">
                    Financial <span class="node-score ${window.getScoreClass(moduleScores.financial.score || moduleScores.financial.financial_score)}">${formatScore(moduleScores.financial.score || moduleScores.financial.financial_score)}</span>
                </button>
                ` : ''}
            </div>
            
            ${buildNodeContent('technical', technical, true)}
            ${buildNodeContent('potential_impact', potential_impact, false)}
            ${buildNodeContent('novelty', novelty, false)}
            ${buildNodeContent('commercialization', commercialization, false)}
            ${buildNodeContent('team', team, false)}
            ${moduleScores.financial ? buildNodeContent('financial', moduleScores.financial, false) : ''}
        </div>
    `;
}

function buildNodeContent(nodeName, nodeData, isActive) {
    const activeClass = isActive ? 'active' : '';
    
    switch(nodeName) {
        case 'technical': {
            // Check if data is nested in 'details'
            const details = nodeData.details || {};
            console.log('DEBUG technical node - details keys:', Object.keys(details));
            console.log('DEBUG technical node - details:', details);
            
            // Always try to parse data from llm_raw_response to ensure we have all data
            let parsedData = {};
            const llmRawResponse = nodeData.llm_raw_response || details.llm_raw_response;
            if (llmRawResponse) {
                try {
                    let cleanedResponse = typeof llmRawResponse === 'string' ? llmRawResponse : JSON.stringify(llmRawResponse);
                    // Strip markdown code blocks if present
                    if (cleanedResponse.trim().startsWith('```')) {
                        cleanedResponse = cleanedResponse.replace(/^```(?:json)?\s*\n?/i, '').replace(/\n?```\s*$/i, '');
                    }
                    parsedData = JSON.parse(cleanedResponse);
                    console.log('DEBUG technical node: Parsed llm_raw_response, found keys:', Object.keys(parsedData));
                } catch (e) {
                    console.warn('Could not parse llm_raw_response for technical node:', e);
                }
            }
            
            // Support both new structured format and old format
            // Check details first, then nodeData, then parsedData
            const analysis = details.analysis || nodeData.analysis || parsedData.analysis || {};
            const subscores = details.subscores || nodeData.subscores || details.criterion_scores || nodeData.criterion_scores || parsedData.criterion_scores || parsedData.subscores || {};
            const riskAssessment = details.risk_assessment || analysis.risk_assessment || nodeData.risk_assessment || parsedData.risk_assessment || {};
            const sectionCompleteness = details.section_completeness || analysis.section_completeness || nodeData.section_completeness || parsedData.section_completeness || {};
            const resourceAdequacy = details.resource_adequacy || nodeData.resource_adequacy || parsedData.resource_adequacy || {};
            const timelineMetrics = details.timeline_metrics || nodeData.timeline_metrics || parsedData.timeline_metrics || {};
            const resourceRequirements = details.resource_requirements || nodeData.resource_requirements || parsedData.resource_requirements || {};
            const guidelineMapping = details.guideline_mapping || nodeData.guideline_mapping || {};
            const overallScore = nodeData.score || details.score || nodeData.feasibility_score || parsedData.feasibility_score || parsedData.score || 0;
            
            // Extract assessment texts from all possible locations
            const technicalClaimsAssessment = details.technical_claims_assessment || analysis.technical_claims_assessment || nodeData.technical_claims_assessment || parsedData.technical_claims_assessment || '';
            const methodologyValidation = details.methodology_validation || analysis.validation_methodology_assessment || nodeData.methodology_validation || parsedData.methodology_validation || '';
            const technologyRoadmap = details.technology_roadmap || analysis.roadmap_assessment || nodeData.technology_roadmap || parsedData.technology_roadmap || '';
            const timelineAssessment = details.timeline_assessment || analysis.timeline_assessment || nodeData.timeline_assessment || parsedData.timeline_assessment || '';
            const timelineDetails = details.timeline_details || analysis.timeline_assessment || nodeData.timeline_details || parsedData.timeline_details || '';
            const resourceAssessment = details.resource_assessment || analysis.resource_assessment || parsedData.resource_assessment || '';
            const technologyReadinessLevel = details.technology_readiness_level || analysis.technology_readiness_level || nodeData.technology_readiness_level || parsedData.technology_readiness_level || '';
            const methodologyRobustnessScore = details.methodology_robustness_score || nodeData.methodology_robustness_score || parsedData.methodology_robustness_score;
            const strengths = details.strengths || nodeData.strengths || parsedData.strengths || [];
            const weaknesses = details.weaknesses || nodeData.weaknesses || parsedData.weaknesses || [];
            const explanation = nodeData.explanation || details.explanation || parsedData.explanation || '';
            const decisionData = details.decision_data || nodeData.decision_data || {};
            
            // Debug logging
            console.log('DEBUG technical node - nodeData keys:', Object.keys(nodeData));
            console.log('DEBUG technical node - details keys:', Object.keys(details));
            console.log('DEBUG technical node - has llm_raw_response:', !!llmRawResponse);
            console.log('DEBUG technical node - parsedData keys:', Object.keys(parsedData));
            console.log('DEBUG technical node - subscores:', subscores);
            console.log('DEBUG technical node - subscores keys:', Object.keys(subscores));
            console.log('DEBUG technical node - technicalClaimsAssessment length:', technicalClaimsAssessment.length);
            console.log('DEBUG technical node - methodologyValidation length:', methodologyValidation.length);
            console.log('DEBUG technical node - technologyRoadmap length:', technologyRoadmap.length);
            console.log('DEBUG technical node - resourceAdequacy:', resourceAdequacy);
            console.log('DEBUG technical node - resourceAdequacy keys:', Object.keys(resourceAdequacy));
            console.log('DEBUG technical node - timelineMetrics:', timelineMetrics);
            console.log('DEBUG technical node - timelineMetrics keys:', Object.keys(timelineMetrics));
            console.log('DEBUG technical node - riskAssessment:', riskAssessment);
            console.log('DEBUG technical node - riskAssessment keys:', Object.keys(riskAssessment));
            console.log('DEBUG technical node - sectionCompleteness:', sectionCompleteness);
            console.log('DEBUG technical node - sectionCompleteness keys:', Object.keys(sectionCompleteness));
            console.log('DEBUG technical node - strengths count:', strengths.length);
            console.log('DEBUG technical node - weaknesses count:', weaknesses.length);
            console.log('DEBUG technical node - resourceRequirements:', resourceRequirements);
            console.log('DEBUG technical node - resourceRequirements keys:', Object.keys(resourceRequirements));
            console.log('DEBUG technical node - decisionData:', decisionData);
            console.log('DEBUG technical node - decisionData keys:', Object.keys(decisionData));
            
            return `
                <div id="node-technical" class="node-content ${activeClass}">
                    <!-- Header Section -->
                    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;">
                        <h3 style="margin: 0 0 10px 0; font-size: 1.5em;">Technical Feasibility Evaluation</h3>
                        <div style="display: flex; align-items: center; gap: 20px; flex-wrap: wrap;">
                            <div>
                                <div style="font-size: 0.9em; opacity: 0.9;">Overall Score</div>
                                <div style="font-size: 2.5em; font-weight: bold;">${formatScore(overallScore)}</div>
                            </div>
                            ${analysis.technology_readiness_level || nodeData.technology_readiness_level ? `
                                <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                                    <div style="font-size: 0.9em; opacity: 0.9;">Technology Readiness Level</div>
                                    <div style="font-size: 2em; font-weight: bold;">TRL ${analysis.technology_readiness_level || nodeData.technology_readiness_level}/9</div>
                                </div>
                            ` : ''}
                            ${riskAssessment.overall_risk_score !== undefined ? `
                                <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                                    <div style="font-size: 0.9em; opacity: 0.9;">Overall Risk</div>
                                    <div style="font-size: 2em; font-weight: bold;">${formatScore(riskAssessment.overall_risk_score)}</div>
                                    <div style="font-size: 0.8em; opacity: 0.8;">${riskAssessment.overall_risk_score < 0.3 ? 'Low' : riskAssessment.overall_risk_score < 0.6 ? 'Medium' : 'High'}</div>
                                </div>
                            ` : ''}
                        </div>
                        <div style="margin-top: 15px; font-size: 0.85em; opacity: 0.9;">
                            <strong>Weightage:</strong> 15% of Final Score
                        </div>
                    </div>
                    
                    <!-- Criterion Scores Grid -->
                    ${Object.keys(subscores).length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #667eea; padding-bottom: 8px;">Evaluation Criteria Scores</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 15px;">
                                ${subscores.technical_claims_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.technical_claims_score >= 0.7 ? '#28a745' : subscores.technical_claims_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Technical Claims</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.technical_claims_score >= 0.7 ? '#28a745' : subscores.technical_claims_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.technical_claims_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.validation_methodology_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.validation_methodology_score >= 0.7 ? '#28a745' : subscores.validation_methodology_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Validation Methodology</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.validation_methodology_score >= 0.7 ? '#28a745' : subscores.validation_methodology_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.validation_methodology_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.technology_roadmap_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.technology_roadmap_score >= 0.7 ? '#28a745' : subscores.technology_roadmap_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Technology Roadmap</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.technology_roadmap_score >= 0.7 ? '#28a745' : subscores.technology_roadmap_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.technology_roadmap_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.technical_soundness_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.technical_soundness_score >= 0.7 ? '#28a745' : subscores.technical_soundness_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Technical Soundness</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.technical_soundness_score >= 0.7 ? '#28a745' : subscores.technical_soundness_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.technical_soundness_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.resource_adequacy_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.resource_adequacy_score >= 0.7 ? '#28a745' : subscores.resource_adequacy_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Resource Adequacy</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.resource_adequacy_score >= 0.7 ? '#28a745' : subscores.resource_adequacy_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.resource_adequacy_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.timeline_realism_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.timeline_realism_score >= 0.7 ? '#28a745' : subscores.timeline_realism_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Timeline Realism</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.timeline_realism_score >= 0.7 ? '#28a745' : subscores.timeline_realism_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.timeline_realism_score)}
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Detailed Assessments Section -->
                    ${(technicalClaimsAssessment || methodologyValidation || technologyRoadmap) ? `
                        <div style="display: grid; grid-template-columns: 1fr; gap: 20px; margin-top: 20px;">
                            ${technicalClaimsAssessment ? `
                                <div class="summary-box" style="background: #f8f9fa; border-left: 4px solid #667eea;">
                                    <h4 style="margin-top: 0; color: #667eea; display: flex; align-items: center; gap: 8px;">
                                        <span></span> Technical Claims Assessment
                                        ${subscores.technical_claims_score !== undefined ? `
                                            <span style="margin-left: auto; font-size: 0.9em; color: #333; background: white; padding: 4px 12px; border-radius: 12px;">
                                                Score: ${formatScore(subscores.technical_claims_score)}
                                            </span>
                                        ` : ''}
                                    </h4>
                                    <p style="line-height: 1.6; color: #333;">${technicalClaimsAssessment}</p>
                                </div>
                            ` : ''}
                            
                            ${methodologyValidation ? `
                                <div class="summary-box" style="background: #f8f9fa; border-left: 4px solid #28a745;">
                                    <h4 style="margin-top: 0; color: #28a745; display: flex; align-items: center; gap: 8px;">
                                        <span></span> Validation Methodology Assessment
                                        ${subscores.validation_methodology_score !== undefined ? `
                                            <span style="margin-left: auto; font-size: 0.9em; color: #333; background: white; padding: 4px 12px; border-radius: 12px;">
                                                Score: ${formatScore(subscores.validation_methodology_score)}
                                            </span>
                                        ` : ''}
                                        ${methodologyRobustnessScore !== undefined ? `
                                            <span style="font-size: 0.9em; color: #333; background: white; padding: 4px 12px; border-radius: 12px; margin-left: 8px;">
                                                Robustness: ${formatScore(methodologyRobustnessScore)}
                                            </span>
                                        ` : ''}
                                    </h4>
                                    <p style="line-height: 1.6; color: #333;">${methodologyValidation}</p>
                                </div>
                            ` : ''}
                            
                            ${technologyRoadmap ? `
                                <div class="summary-box" style="background: #f8f9fa; border-left: 4px solid #17a2b8;">
                                    <h4 style="margin-top: 0; color: #17a2b8; display: flex; align-items: center; gap: 8px;">
                                        <span></span> Technology Roadmap Assessment
                                        ${subscores.technology_roadmap_score !== undefined ? `
                                            <span style="margin-left: auto; font-size: 0.9em; color: #333; background: white; padding: 4px 12px; border-radius: 12px;">
                                                Score: ${formatScore(subscores.technology_roadmap_score)}
                                            </span>
                                        ` : ''}
                                    </h4>
                                    <p style="line-height: 1.6; color: #333;">${technologyRoadmap}</p>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Resource Assessment -->
                    ${(resourceAssessment || resourceRequirements.equipment || resourceRequirements.personnel || resourceRequirements.infrastructure || Object.keys(resourceAdequacy).length > 0) ? `
                        <div class="summary-box" style="background: #fff3cd; border-left: 4px solid #ffc107;">
                            <h4 style="margin-top: 0; color: #856404; display: flex; align-items: center; gap: 8px;">
                                <span></span> Resource Assessment
                                ${subscores.resource_adequacy_score !== undefined ? `
                                    <span style="margin-left: auto; font-size: 0.9em; color: #333; background: white; padding: 4px 12px; border-radius: 12px;">
                                        Overall: ${formatScore(subscores.resource_adequacy_score)}
                                    </span>
                                ` : ''}
                            </h4>
                            
                            ${resourceAssessment ? `
                                <p style="line-height: 1.6; color: #333; margin-bottom: 15px;">${resourceAssessment}</p>
                            ` : ''}
                            
                            ${(resourceRequirements.equipment || resourceRequirements.personnel || resourceRequirements.infrastructure) ? `
                                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 15px; margin-bottom: 15px;">
                                    ${resourceRequirements.equipment ? `
                                        <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                            <strong style="color: #856404;"> Equipment:</strong>
                                            <p style="margin: 8px 0 0 0; line-height: 1.5; color: #333; font-size: 0.95em;">${resourceRequirements.equipment}</p>
                                        </div>
                                    ` : ''}
                                    ${resourceRequirements.personnel ? `
                                        <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                            <strong style="color: #856404;">Personnel:</strong>
                                            <p style="margin: 8px 0 0 0; line-height: 1.5; color: #333; font-size: 0.95em;">${resourceRequirements.personnel}</p>
                                        </div>
                                    ` : ''}
                                    ${resourceRequirements.infrastructure ? `
                                        <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                            <strong style="color: #856404;">Infrastructure:</strong>
                                            <p style="margin: 8px 0 0 0; line-height: 1.5; color: #333; font-size: 0.95em;">${resourceRequirements.infrastructure}</p>
                                        </div>
                                    ` : ''}
                                </div>
                            ` : ''}
                            
                            ${Object.keys(resourceAdequacy).length > 0 ? `
                                <div style="margin-top: 15px; padding-top: 15px; border-top: 2px solid #ffc107;">
                                    <strong style="color: #856404; font-size: 1.1em;">Resource Adequacy Scores:</strong>
                                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-top: 12px;">
                                        ${resourceAdequacy.equipment_score !== undefined ? `
                                            <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${resourceAdequacy.equipment_score >= 0.7 ? '#28a745' : resourceAdequacy.equipment_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                                <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Equipment</div>
                                                <div style="font-size: 1.5em; font-weight: bold; color: ${resourceAdequacy.equipment_score >= 0.7 ? '#28a745' : resourceAdequacy.equipment_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                                    ${formatScore(resourceAdequacy.equipment_score)}
                                                </div>
                                            </div>
                                        ` : ''}
                                        ${resourceAdequacy.personnel_score !== undefined ? `
                                            <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${resourceAdequacy.personnel_score >= 0.7 ? '#28a745' : resourceAdequacy.personnel_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                                <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Personnel</div>
                                                <div style="font-size: 1.5em; font-weight: bold; color: ${resourceAdequacy.personnel_score >= 0.7 ? '#28a745' : resourceAdequacy.personnel_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                                    ${formatScore(resourceAdequacy.personnel_score)}
                                                </div>
                                            </div>
                                        ` : ''}
                                        ${resourceAdequacy.infrastructure_score !== undefined ? `
                                            <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${resourceAdequacy.infrastructure_score >= 0.7 ? '#28a745' : resourceAdequacy.infrastructure_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                                <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Infrastructure</div>
                                                <div style="font-size: 1.5em; font-weight: bold; color: ${resourceAdequacy.infrastructure_score >= 0.7 ? '#28a745' : resourceAdequacy.infrastructure_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                                    ${formatScore(resourceAdequacy.infrastructure_score)}
                                                </div>
                                            </div>
                                        ` : ''}
                                    </div>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Timeline Assessment -->
                    ${(timelineAssessment || timelineDetails || Object.keys(timelineMetrics).length > 0) ? `
                        <div class="summary-box" style="background: #e7f3ff; border-left: 4px solid #17a2b8;">
                            <h4 style="margin-top: 0; color: #0c5460; display: flex; align-items: center; gap: 8px;">
                                <span></span> Timeline Assessment
                                ${subscores.timeline_realism_score !== undefined ? `
                                    <span style="margin-left: auto; font-size: 0.9em; color: #333; background: white; padding: 4px 12px; border-radius: 12px;">
                                        Realism: ${formatScore(subscores.timeline_realism_score)}
                                    </span>
                                ` : ''}
                            </h4>
                            
                            ${timelineAssessment && typeof timelineAssessment === 'string' ? `
                                <div style="padding: 10px; background: white; border-radius: 6px; margin-bottom: 15px;">
                                    <strong style="color: #0c5460;">Overall Assessment:</strong>
                                    <span style="text-transform: capitalize; font-weight: bold; color: ${timelineAssessment.toLowerCase() === 'realistic' ? '#28a745' : '#dc3545'};">
                                        ${timelineAssessment}
                                    </span>
                                </div>
                            ` : ''}
                            
                            ${Object.keys(timelineMetrics).length > 0 ? `
                                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 15px;">
                                    ${timelineMetrics.duration_months ? `
                                        <div style="padding: 12px; background: white; border-radius: 6px; text-align: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                            <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Duration</div>
                                            <div style="font-size: 1.8em; font-weight: bold; color: #17a2b8;">${timelineMetrics.duration_months}</div>
                                            <div style="font-size: 0.85em; color: #666;">months</div>
                                        </div>
                                    ` : ''}
                                    ${timelineMetrics.milestones_count ? `
                                        <div style="padding: 12px; background: white; border-radius: 6px; text-align: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                            <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Milestones</div>
                                            <div style="font-size: 1.8em; font-weight: bold; color: #17a2b8;">${timelineMetrics.milestones_count}</div>
                                        </div>
                                    ` : ''}
                                    ${timelineMetrics.phases_count ? `
                                        <div style="padding: 12px; background: white; border-radius: 6px; text-align: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                            <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Phases</div>
                                            <div style="font-size: 1.8em; font-weight: bold; color: #17a2b8;">${timelineMetrics.phases_count}</div>
                                        </div>
                                    ` : ''}
                                    ${timelineMetrics.has_parallel_activities !== undefined ? `
                                        <div style="padding: 12px; background: white; border-radius: 6px; text-align: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                            <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Parallel Activities</div>
                                            <div style="font-size: 1.8em; font-weight: bold; color: ${timelineMetrics.has_parallel_activities ? '#28a745' : '#dc3545'};">
                                                ${timelineMetrics.has_parallel_activities ? 'Yes' : 'No'}
                                            </div>
                                        </div>
                                    ` : ''}
                                    ${timelineMetrics.buffer_percentage !== undefined && timelineMetrics.buffer_percentage !== null ? `
                                        <div style="padding: 12px; background: white; border-radius: 6px; text-align: center; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                            <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Buffer</div>
                                            <div style="font-size: 1.8em; font-weight: bold; color: #17a2b8;">
                                                ${timelineMetrics.buffer_percentage > 1 ? timelineMetrics.buffer_percentage.toFixed(1) : (timelineMetrics.buffer_percentage * 100).toFixed(1)}%
                                            </div>
                                        </div>
                                    ` : ''}
                                </div>
                            ` : ''}
                            
                            ${timelineDetails ? `
                                <div style="padding: 12px; background: white; border-radius: 6px; margin-top: 10px;">
                                    <p style="line-height: 1.6; color: #333; margin: 0;">${timelineDetails}</p>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    ${technologyReadinessLevel ? `
                        <div class="summary-box">
                            <strong>Technology Readiness Level (TRL):</strong>
                            <p>TRL ${technologyReadinessLevel} / 9</p>
                            ${methodologyRobustnessScore !== undefined ? `
                                <p style="margin-top: 8px;"><strong>Methodology Robustness Score:</strong> ${formatScore(methodologyRobustnessScore)}</p>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Guideline Mapping -->
                    ${nodeData.guideline_mapping && Object.keys(nodeData.guideline_mapping).length > 0 ? `
                        <div class="summary-box">
                            <strong>S&T-FIRST Guideline Mapping:</strong>
                            <div style="margin-top: 10px;">
                                ${Object.entries(nodeData.guideline_mapping).map(([guideline, scoreKey]) => `
                                    <div style="margin-bottom: 8px; padding: 8px; background: #f8f9fa; border-radius: 4px;">
                                        <strong>${guideline.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}:</strong>
                                        <span style="color: #667eea;">${scoreKey.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}</span>
                                        ${subscores[scoreKey] !== undefined ? `
                                            <span style="float: right; font-weight: bold;">${formatScore(subscores[scoreKey])}</span>
                                        ` : ''}
                                    </div>
                                `).join('')}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Risk Assessment -->
                    ${Object.keys(riskAssessment).length > 0 ? `
                        <div class="summary-box">
                            <strong>Risk Assessment:</strong>
                            <p style="font-size: 0.9em; color: #666; margin-bottom: 10px;">(Lower is better - 0.0 = Low Risk, 1.0 = High Risk)</p>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-top: 10px;">
                                ${riskAssessment.technical_risk_score !== undefined ? `
                                    <div style="padding: 8px; background: ${riskAssessment.technical_risk_score < 0.3 ? '#d4edda' : riskAssessment.technical_risk_score < 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Technical Risk:</strong> ${formatScore(riskAssessment.technical_risk_score)}
                                    </div>
                                ` : ''}
                                ${riskAssessment.timeline_risk_score !== undefined ? `
                                    <div style="padding: 8px; background: ${riskAssessment.timeline_risk_score < 0.3 ? '#d4edda' : riskAssessment.timeline_risk_score < 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Timeline Risk:</strong> ${formatScore(riskAssessment.timeline_risk_score)}
                                    </div>
                                ` : ''}
                                ${riskAssessment.resource_risk_score !== undefined ? `
                                    <div style="padding: 8px; background: ${riskAssessment.resource_risk_score < 0.3 ? '#d4edda' : riskAssessment.resource_risk_score < 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Resource Risk:</strong> ${formatScore(riskAssessment.resource_risk_score)}
                                    </div>
                                ` : ''}
                                ${riskAssessment.overall_risk_score !== undefined ? `
                                    <div style="padding: 8px; background: ${riskAssessment.overall_risk_score < 0.3 ? '#d4edda' : riskAssessment.overall_risk_score < 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px; border: 2px solid ${riskAssessment.overall_risk_score < 0.3 ? '#28a745' : riskAssessment.overall_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                        <strong>Overall Risk:</strong> ${formatScore(riskAssessment.overall_risk_score)}
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Section Completeness -->
                    ${Object.keys(sectionCompleteness).length > 0 ? `
                        <div class="summary-box">
                            <strong>Section Completeness:</strong>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; margin-top: 10px;">
                                ${sectionCompleteness.section_1_completeness !== undefined ? `
                                    <div style="padding: 8px; background: ${sectionCompleteness.section_1_completeness >= 0.8 ? '#d4edda' : sectionCompleteness.section_1_completeness >= 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Section 1:</strong> ${formatScore(sectionCompleteness.section_1_completeness)}
                                    </div>
                                ` : ''}
                                ${sectionCompleteness.section_4_completeness !== undefined ? `
                                    <div style="padding: 8px; background: ${sectionCompleteness.section_4_completeness >= 0.8 ? '#d4edda' : sectionCompleteness.section_4_completeness >= 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Section 4:</strong> ${formatScore(sectionCompleteness.section_4_completeness)}
                                    </div>
                                ` : ''}
                                ${sectionCompleteness.section_8_completeness !== undefined ? `
                                    <div style="padding: 8px; background: ${sectionCompleteness.section_8_completeness >= 0.8 ? '#d4edda' : sectionCompleteness.section_8_completeness >= 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Section 8:</strong> ${formatScore(sectionCompleteness.section_8_completeness)}
                                    </div>
                                ` : ''}
                                ${sectionCompleteness.section_8_1_completeness !== undefined ? `
                                    <div style="padding: 8px; background: ${sectionCompleteness.section_8_1_completeness >= 0.8 ? '#d4edda' : sectionCompleteness.section_8_1_completeness >= 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Section 8.1:</strong> ${formatScore(sectionCompleteness.section_8_1_completeness)}
                                    </div>
                                ` : ''}
                                ${sectionCompleteness.section_8_2_completeness !== undefined ? `
                                    <div style="padding: 8px; background: ${sectionCompleteness.section_8_2_completeness >= 0.8 ? '#d4edda' : sectionCompleteness.section_8_2_completeness >= 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Section 8.2:</strong> ${formatScore(sectionCompleteness.section_8_2_completeness)}
                                    </div>
                                ` : ''}
                                ${sectionCompleteness.section_8_3_completeness !== undefined ? `
                                    <div style="padding: 8px; background: ${sectionCompleteness.section_8_3_completeness >= 0.8 ? '#d4edda' : sectionCompleteness.section_8_3_completeness >= 0.6 ? '#fff3cd' : '#f8d7da'}; border-radius: 4px;">
                                        <strong>Section 8.3:</strong> ${formatScore(sectionCompleteness.section_8_3_completeness)}
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Strengths and Weaknesses Side by Side -->
                    ${(strengths.length > 0 || weaknesses.length > 0) ? `
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin-top: 20px;">
                            ${strengths.length > 0 ? `
                                <div class="summary-box" style="background: #d4edda; border-left: 4px solid #28a745;">
                                    <h4 style="margin-top: 0; color: #155724; display: flex; align-items: center; gap: 8px;">
                                        <span></span> Strengths (${strengths.length})
                                    </h4>
                                    <ul style="margin: 10px 0 0 0; padding-left: 20px; line-height: 1.8;">
                                        ${strengths.map(s => `<li style="margin-bottom: 8px; color: #155724;">${s}</li>`).join('')}
                                    </ul>
                                </div>
                            ` : ''}
                            
                            ${weaknesses.length > 0 ? `
                                <div class="summary-box" style="background: #f8d7da; border-left: 4px solid #dc3545;">
                                    <h4 style="margin-top: 0; color: #721c24; display: flex; align-items: center; gap: 8px;">
                                        <span></span> Weaknesses (${weaknesses.length})
                                    </h4>
                                    <ul style="margin: 10px 0 0 0; padding-left: 20px; line-height: 1.8;">
                                        ${weaknesses.map(w => `<li style="margin-bottom: 8px; color: #721c24;">${w}</li>`).join('')}
                                    </ul>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Explanation and Confidence -->
                    ${explanation ? `
                        <div class="summary-box" style="margin-top: 20px; background: #e7f3ff; border-left: 4px solid #0066cc;">
                            <h4 style="margin-top: 0; color: #004085; display: flex; align-items: center; gap: 8px;">
                                <span></span> Overall Assessment
                                ${nodeData.confidence !== undefined ? `
                                    <span style="margin-left: auto; font-size: 0.9em; color: #333; background: white; padding: 4px 12px; border-radius: 12px;">
                                        Confidence: ${formatScore(nodeData.confidence)}
                                    </span>
                                ` : ''}
                            </h4>
                            <p style="line-height: 1.7; color: #004085; margin: 0;">${explanation}</p>
                        </div>
                    ` : ''}
                    
                    <!-- Sections Processed -->
                    ${(decisionData && (decisionData.sections_used || decisionData.has_section_83_images !== undefined || decisionData.image_count !== undefined)) ? `
                        <div class="summary-box" style="background: #f8f9fa; border-left: 4px solid #667eea;">
                            <h4 style="margin-top: 0; color: #667eea; display: flex; align-items: center; gap: 8px;">
                                <span></span> Data Used for Decision
                            </h4>
                            
                            <div style="margin-top: 15px;">
                                <strong style="color: #333; font-size: 1.05em;">Sections Processed:</strong>
                                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; margin-top: 12px;">
                                    ${(() => {
                                        // Technical node uses sections: 1, 4, 8, 8.1, 8.2, 8.3
                                        const technicalSections = ['1', '4', '8', '8.1', '8.2', '8.3'];
                                        let sectionsUsed = decisionData.sections_used || [];
                                        
                                        // Handle both array and object formats
                                        if (Array.isArray(sectionsUsed)) {
                                            // Normalize section IDs (remove .0 suffix if present)
                                            sectionsUsed = sectionsUsed.map(s => String(s).replace(/\.0$/, ''));
                                        } else if (typeof sectionsUsed === 'object' && sectionsUsed !== null) {
                                            // If it's an object, convert to array of keys
                                            sectionsUsed = Object.keys(sectionsUsed).map(k => k.replace(/^section_/, '').replace(/\.0$/, ''));
                                        } else {
                                            sectionsUsed = [];
                                        }
                                        
                                        return technicalSections.map(sectionId => {
                                            // Check if section is found (handle both "1" and "1.0" formats)
                                            const found = sectionsUsed.includes(sectionId) || 
                                                         sectionsUsed.includes(sectionId + '.0') ||
                                                         sectionsUsed.some(s => String(s).replace(/\.0$/, '') === sectionId);
                                            return `
                                                <div style="padding: 10px; background: white; border-radius: 6px; border: 1px solid ${found ? '#28a745' : '#dc3545'}; text-align: center;">
                                                    <div style="font-size: 0.9em; color: #666; margin-bottom: 4px;">Section ${sectionId}</div>
                                                    <div style="font-size: 1.2em; font-weight: bold; color: ${found ? '#28a745' : '#dc3545'};">
                                                        ${found ? 'Found' : 'Not Found'}
                                                    </div>
                                                </div>
                                            `;
                                        }).join('');
                                    })()}
                                </div>
                            </div>
                            
                            ${decisionData.has_section_83_images !== undefined ? `
                                <div style="margin-top: 15px; padding-top: 15px; border-top: 1px solid #ddd;">
                                    <strong style="color: #333;">Section 8.3 Images:</strong>
                                    <span style="margin-left: 8px; font-weight: bold; color: ${decisionData.has_section_83_images ? '#28a745' : '#dc3545'};">
                                        ${decisionData.has_section_83_images ? 'Yes' : 'No'}
                                    </span>
                                </div>
                            ` : ''}
                            
                            ${decisionData.image_count !== undefined ? `
                                <div style="margin-top: 10px;">
                                    <strong style="color: #333;">Images Processed:</strong>
                                    <span style="margin-left: 8px; font-weight: bold; color: #667eea;">${decisionData.image_count}</span>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Decision Data & Raw LLM Response -->
                    ${buildDecisionDataSection({...nodeData, decision_data: decisionData, llm_raw_response: llmRawResponse})}
                </div>
            `;
        }
        
        case 'potential_impact': {
            // Check if data is nested in 'details'
            const details = nodeData.details || {};
            
            // Always try to parse data from llm_raw_response to ensure we have all data
            let parsedData = {};
            const llmRawResponse = nodeData.llm_raw_response || details.llm_raw_response;
            if (llmRawResponse) {
                try {
                    let cleanedResponse = typeof llmRawResponse === 'string' ? llmRawResponse : JSON.stringify(llmRawResponse);
                    // Strip markdown code blocks if present
                    if (cleanedResponse.trim().startsWith('```')) {
                        cleanedResponse = cleanedResponse.replace(/^```(?:json)?\s*\n?/i, '').replace(/\n?```\s*$/i, '');
                    }
                    parsedData = JSON.parse(cleanedResponse);
                    console.log('DEBUG potential_impact node: Parsed llm_raw_response, found keys:', Object.keys(parsedData));
                } catch (e) {
                    console.warn('Could not parse llm_raw_response for potential_impact node:', e);
                }
            }
            
            // Support both new structured format and old format
            // Check details first, then nodeData, then parsedData
            const analysis = details.analysis || nodeData.analysis || parsedData.analysis || {};
            const subscores = details.subscores || nodeData.subscores || parsedData.subscores || {};
            const impactMetrics = details.impact_metrics || nodeData.impact_metrics || parsedData.impact_metrics || {};
            const evidence = details.evidence || nodeData.evidence || parsedData.evidence || {};
            const flags = details.flags || nodeData.flags || parsedData.flags || {};
            const riskAssessment = details.risk_assessment || nodeData.risk_assessment || parsedData.risk_assessment || {};
            const sectionCompleteness = details.section_completeness || nodeData.section_completeness || parsedData.section_completeness || {};
            const overallScore = nodeData.score || details.score || parsedData.score || 0;
            const strengths = details.strengths || nodeData.strengths || parsedData.strengths || [];
            const weaknesses = details.weaknesses || nodeData.weaknesses || parsedData.weaknesses || [];
            const explanation = nodeData.explanation || details.explanation || parsedData.explanation || '';
            const decisionData = details.decision_data || nodeData.decision_data || {};
            
            return `
                <div id="node-potential_impact" class="node-content ${activeClass}">
                    <!-- Header Section -->
                    <div style="background: linear-gradient(135deg, #28a745 0%, #20c997 100%); color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;">
                        <h3 style="margin: 0 0 10px 0; font-size: 1.5em;">Potential Impact Evaluation</h3>
                        <div style="display: flex; align-items: center; gap: 20px; flex-wrap: wrap;">
                            <div>
                                <div style="font-size: 0.9em; opacity: 0.9;">Overall Score</div>
                                <div style="font-size: 2.5em; font-weight: bold;">${formatScore(overallScore)}</div>
                            </div>
                            ${riskAssessment.overall_impact_risk_score !== undefined ? `
                                <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                                    <div style="font-size: 0.9em; opacity: 0.9;">Overall Impact Risk</div>
                                    <div style="font-size: 2em; font-weight: bold;">${formatScore(riskAssessment.overall_impact_risk_score)}</div>
                                    <div style="font-size: 0.8em; opacity: 0.8;">${riskAssessment.overall_impact_risk_score < 0.3 ? 'Low' : riskAssessment.overall_impact_risk_score < 0.6 ? 'Medium' : 'High'}</div>
                                </div>
                            ` : ''}
                        </div>
                        <div style="margin-top: 15px; font-size: 0.85em; opacity: 0.9;">
                            <strong>Weightage:</strong> 15% of Final Score
                        </div>
                    </div>
                    
                    <!-- Criterion Scores Grid -->
                    ${Object.keys(subscores).length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #28a745; padding-bottom: 8px;">Evaluation Criteria Scores</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 15px;">
                                ${subscores.environmental_sustainability_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.environmental_sustainability_score >= 0.7 ? '#28a745' : subscores.environmental_sustainability_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;"> Environmental Sustainability</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.environmental_sustainability_score >= 0.7 ? '#28a745' : subscores.environmental_sustainability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.environmental_sustainability_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.market_size_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.market_size_score >= 0.7 ? '#28a745' : subscores.market_size_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Market Size</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.market_size_score >= 0.7 ? '#28a745' : subscores.market_size_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.market_size_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.customer_demographic_relevance_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.customer_demographic_relevance_score >= 0.7 ? '#28a745' : subscores.customer_demographic_relevance_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;"> Customer Demographics</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.customer_demographic_relevance_score >= 0.7 ? '#28a745' : subscores.customer_demographic_relevance_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.customer_demographic_relevance_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.technology_effect_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.technology_effect_score >= 0.7 ? '#28a745' : subscores.technology_effect_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;"> Technology's Effect</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.technology_effect_score >= 0.7 ? '#28a745' : subscores.technology_effect_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.technology_effect_score)}
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Detailed Analysis Sections -->
                    ${analysis.impact_summary || analysis.environmental_benefit_assessment || analysis.market_opportunity_assessment ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #28a745; padding-bottom: 8px;">Detailed Analysis</h4>
                            
                            ${analysis.impact_summary ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #28a745;">
                                    <strong style="color: #28a745; display: block; margin-bottom: 8px;">Impact Summary:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.impact_summary}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.environmental_benefit_assessment ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #20c997;">
                                    <strong style="color: #20c997; display: block; margin-bottom: 8px;"> Environmental Benefit Assessment:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.environmental_benefit_assessment}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.market_opportunity_assessment ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #17a2b8;">
                                    <strong style="color: #17a2b8; display: block; margin-bottom: 8px;">Market Opportunity Assessment:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.market_opportunity_assessment}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.customer_demographic_analysis ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #6f42c1;">
                                    <strong style="color: #6f42c1; display: block; margin-bottom: 8px;"> Customer Demographic Analysis:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.customer_demographic_analysis}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.sectoral_effect_analysis ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #fd7e14;">
                                    <strong style="color: #fd7e14; display: block; margin-bottom: 8px;"> Sectoral Effect Analysis:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.sectoral_effect_analysis}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.policy_alignment_notes ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #e83e8c;">
                                    <strong style="color: #e83e8c; display: block; margin-bottom: 8px;">Policy Alignment Notes:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.policy_alignment_notes}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.long_term_value_creation ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #20c997;">
                                    <strong style="color: #20c997; display: block; margin-bottom: 8px;"> Long-term Value Creation:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.long_term_value_creation}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.risk_of_low_impact ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #fff3cd; border-radius: 6px; border-left: 4px solid #ffc107;">
                                    <strong style="color: #856404; display: block; margin-bottom: 8px;">Risk of Low Impact:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.risk_of_low_impact}</p>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Impact Metrics -->
                    ${Object.keys(impactMetrics).length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #28a745; padding-bottom: 8px;">Impact Metrics</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 10px; margin-top: 10px;">
                                ${impactMetrics.estimated_market_size_in_crores !== null && impactMetrics.estimated_market_size_in_crores !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                        <div style="font-size: 0.85em; color: #666;">Estimated Market Size</div>
                                        <div style="font-size: 1.3em; font-weight: bold; color: #28a745;">₹${impactMetrics.estimated_market_size_in_crores} Cr</div>
                                    </div>
                                ` : ''}
                                ${impactMetrics.target_user_population ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                        <div style="font-size: 0.85em; color: #666;">Target User Population</div>
                                        <div style="font-size: 1em; font-weight: bold; color: #333; margin-top: 5px;">${impactMetrics.target_user_population}</div>
                                    </div>
                                ` : ''}
                                ${impactMetrics.sectoral_benefit_index !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                        <div style="font-size: 0.85em; color: #666;">Sectoral Benefit Index</div>
                                        <div style="font-size: 1.3em; font-weight: bold; color: #28a745;">${formatScore(impactMetrics.sectoral_benefit_index)}</div>
                                    </div>
                                ` : ''}
                                ${impactMetrics.environmental_gain_indicator !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                        <div style="font-size: 0.85em; color: #666;">Environmental Gain Indicator</div>
                                        <div style="font-size: 1.3em; font-weight: bold; color: #20c997;">${formatScore(impactMetrics.environmental_gain_indicator)}</div>
                                    </div>
                                ` : ''}
                                ${impactMetrics.carbon_reduction_estimate_tonnes !== null && impactMetrics.carbon_reduction_estimate_tonnes !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                        <div style="font-size: 0.85em; color: #666;">Carbon Reduction Estimate</div>
                                        <div style="font-size: 1.3em; font-weight: bold; color: #20c997;">${impactMetrics.carbon_reduction_estimate_tonnes} tonnes</div>
                                    </div>
                                ` : ''}
                                ${impactMetrics.adoption_readiness_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                        <div style="font-size: 0.85em; color: #666;">Adoption Readiness Score</div>
                                        <div style="font-size: 1.3em; font-weight: bold; color: ${impactMetrics.adoption_readiness_score >= 0.7 ? '#28a745' : impactMetrics.adoption_readiness_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(impactMetrics.adoption_readiness_score)}
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Risk Assessment -->
                    ${Object.keys(riskAssessment).length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #dc3545; padding-bottom: 8px;">Risk Assessment</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; margin-top: 10px;">
                                ${riskAssessment.impact_risk_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${riskAssessment.impact_risk_score < 0.3 ? '#28a745' : riskAssessment.impact_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Impact Risk</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${riskAssessment.impact_risk_score < 0.3 ? '#28a745' : riskAssessment.impact_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(riskAssessment.impact_risk_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${riskAssessment.adoption_risk_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${riskAssessment.adoption_risk_score < 0.3 ? '#28a745' : riskAssessment.adoption_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Adoption Risk</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${riskAssessment.adoption_risk_score < 0.3 ? '#28a745' : riskAssessment.adoption_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(riskAssessment.adoption_risk_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${riskAssessment.market_uncertainty_risk_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${riskAssessment.market_uncertainty_risk_score < 0.3 ? '#28a745' : riskAssessment.market_uncertainty_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Market Uncertainty Risk</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${riskAssessment.market_uncertainty_risk_score < 0.3 ? '#28a745' : riskAssessment.market_uncertainty_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(riskAssessment.market_uncertainty_risk_score)}
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Strengths and Weaknesses -->
                    ${(strengths.length > 0 || weaknesses.length > 0) ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #28a745; padding-bottom: 8px;">Strengths & Weaknesses</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 15px; margin-top: 10px;">
                                ${strengths.length > 0 ? `
                                    <div style="padding: 15px; background: #d4edda; border-radius: 8px; border-left: 4px solid #28a745;">
                                        <h5 style="margin: 0 0 10px 0; color: #155724; font-size: 1.1em;">Strengths (${strengths.length})</h5>
                                        <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
                                            ${strengths.map(s => `<li style="margin-bottom: 8px; color: #155724;">${s}</li>`).join('')}
                                        </ul>
                                    </div>
                                ` : ''}
                                ${weaknesses.length > 0 ? `
                                    <div style="padding: 15px; background: #f8d7da; border-radius: 8px; border-left: 4px solid #dc3545;">
                                        <h5 style="margin: 0 0 10px 0; color: #721c24; font-size: 1.1em;">Weaknesses (${weaknesses.length})</h5>
                                        <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
                                            ${weaknesses.map(w => `<li style="margin-bottom: 8px; color: #721c24;">${w}</li>`).join('')}
                                        </ul>
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Explanation -->
                    ${explanation ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #28a745; padding-bottom: 8px;">Overall Assessment</h4>
                            <p style="line-height: 1.8; color: #333; margin: 0;">${explanation}</p>
                        </div>
                    ` : ''}
                    
                    <!-- Sections Processed -->
                    ${(decisionData && (decisionData.sections_used || decisionData.sections_processed)) ? `
                        <div class="summary-box" style="background: #f8f9fa; border-left: 4px solid #28a745;">
                            <h4 style="margin-top: 0; color: #28a745; display: flex; align-items: center; gap: 8px;">
                                <span></span> Data Used for Decision
                            </h4>
                            
                            <div style="margin-top: 15px;">
                                <strong style="color: #333; font-size: 1.05em;">Sections Processed:</strong>
                                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; margin-top: 12px;">
                                    ${(() => {
                                        // Potential Impact node uses sections: 1, 4, 7
                                        const impactSections = ['1', '4', '7'];
                                        let sectionsUsed = decisionData.sections_used || decisionData.sections_processed || [];
                                        
                                        // Handle both array and object formats
                                        if (Array.isArray(sectionsUsed)) {
                                            sectionsUsed = sectionsUsed.map(s => String(s).replace(/\.0$/, ''));
                                        } else if (typeof sectionsUsed === 'object' && sectionsUsed !== null) {
                                            sectionsUsed = Object.keys(sectionsUsed).map(k => k.replace(/^section_/, '').replace(/\.0$/, ''));
                                        } else {
                                            sectionsUsed = [];
                                        }
                                        
                                        return impactSections.map(sectionId => {
                                            const found = sectionsUsed.includes(sectionId) || 
                                                         sectionsUsed.includes(sectionId + '.0') ||
                                                         sectionsUsed.some(s => String(s).replace(/\.0$/, '') === sectionId);
                                            return `
                                                <div style="padding: 10px; background: white; border-radius: 6px; border: 1px solid ${found ? '#28a745' : '#dc3545'}; text-align: center;">
                                                    <div style="font-size: 0.9em; color: #666; margin-bottom: 4px;">Section ${sectionId}</div>
                                                    <div style="font-size: 1.2em; font-weight: bold; color: ${found ? '#28a745' : '#dc3545'};">
                                                        ${found ? 'Found' : 'Not Found'}
                                                    </div>
                                                </div>
                                            `;
                                        }).join('');
                                    })()}
                                </div>
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Decision Data & Raw LLM Response -->
                    ${buildDecisionDataSection({...nodeData, decision_data: decisionData, llm_raw_response: llmRawResponse})}
                </div>
            `;
        }
        
        case 'novelty': {
            // Use the same detailed display as applicant dashboard since data is identical
            if (typeof buildNoveltyNodeContent === 'function') {
                return buildNoveltyNodeContent(nodeData, isActive);
            }
            // Fallback to basic display if function not available
            const noveltyDetails = nodeData.details || nodeData;
            const similarDocsDetails = nodeData.similar_docs_details || nodeData.decision_data?.similar_docs_details || [];
            const similarDocIds = nodeData.similar_doc_ids || [];
            
            return `
                <div id="node-novelty" class="node-content ${activeClass}">
                    <h4>Novelty (15% Weightage)</h4>
                    <p><strong>Score:</strong> ${formatScore(nodeData.score || nodeData.novelty_score)}</p>
                    <p><strong>Is Novel:</strong> ${nodeData.is_novel ? 'Yes' : 'No'}</p>
                    <p><strong>Is Duplicate:</strong> ${nodeData.is_duplicate ? 'Yes' : 'No'}</p>
                    <p><strong>Max Similarity:</strong> ${((nodeData.max_similarity || 0) * 100).toFixed(1)}%</p>
                    
                    ${similarDocsDetails && similarDocsDetails.length > 0 ? `
                        <div class="summary-box">
                            <strong>Similar Documents Found (${similarDocsDetails.length}):</strong>
                            ${(() => {
                                // Check if all documents have identical similarity scores (potential duplicates)
                                const allSameSimilarity = similarDocsDetails.length > 1 && 
                                    similarDocsDetails.every(d => d.similarity === similarDocsDetails[0].similarity);
                                const allSameDistance = similarDocsDetails.length > 1 && 
                                    similarDocsDetails.every(d => d.distance === similarDocsDetails[0].distance);
                                
                                if (allSameSimilarity && allSameDistance) {
                                    return `<p style="margin-top: 10px; padding: 10px; background: #fff3cd; color: #856404; border-radius: 5px; border-left: 4px solid #ffc107;"><strong>Warning:</strong> All ${similarDocsDetails.length} documents have identical similarity scores (${(similarDocsDetails[0].similarity * 100).toFixed(1)}%). This may indicate duplicate uploads of the same document. Check file hashes below.</p>`;
                                }
                                return '';
                            })()}
                            <div style="margin-top: 10px;">
                        ${similarDocsDetails.map((doc, idx) => {
                            // Check if this looks like a duplicate (same similarity, distance, and preview)
                            const isSuspiciousDuplicate = idx > 0 && 
                                doc.similarity === similarDocsDetails[0].similarity &&
                                doc.distance === similarDocsDetails[0].distance &&
                                doc.preview === similarDocsDetails[0].preview;
                            
                            return `
                            <div style="margin-bottom: 12px; padding: 10px; background: #f8f9fa; border-left: 3px solid ${doc.similarity > 0.7 ? '#dc3545' : doc.similarity > 0.5 ? '#ffc107' : '#28a745'}; border-radius: 4px; ${isSuspiciousDuplicate ? 'border: 2px dashed #ffc107;' : ''}">
                                ${isSuspiciousDuplicate ? `<p style="margin: 0 0 8px 0; padding: 5px; background: #fff3cd; color: #856404; border-radius: 3px; font-size: 0.85em;"><strong>Warning:</strong> This document appears identical to Document 1 (possible duplicate upload)</p>` : ''}
                                <p style="margin: 0 0 5px 0;">
                                    <strong>Document ${idx + 1}:</strong> 
                                    <code style="background: #e9ecef; padding: 2px 6px; border-radius: 3px; font-size: 0.9em;">${doc.doc_id}</code>
                                    <span style="float: right; font-weight: bold; color: ${doc.similarity > 0.7 ? '#dc3545' : doc.similarity > 0.5 ? '#ffc107' : '#28a745'};">
                                        ${(doc.similarity_percent || (doc.similarity * 100)).toFixed(1)}% similar
                                    </span>
                                </p>
                                ${doc.file_name ? `<p style="margin: 3px 0; font-size: 0.9em; color: #666;"><strong>File:</strong> ${doc.file_name}</p>` : ''}
                                ${doc.file_hash ? `<p style="margin: 3px 0; font-size: 0.85em; color: #999;"><strong>File Hash:</strong> <code style="font-size: 0.85em;">${doc.file_hash}</code></p>` : ''}
                                ${doc.chunk_index !== undefined ? `<p style="margin: 3px 0; font-size: 0.85em; color: #999;"><strong>Chunk Index:</strong> ${doc.chunk_index}</p>` : ''}
                                ${doc.preview ? `<p style="margin: 5px 0 0 0; font-size: 0.85em; color: #888; font-style: italic;">Preview: ${doc.preview}</p>` : ''}
                            </div>
                        `;
                        }).join('')}
                            </div>
                        </div>
                    ` : similarDocIds && similarDocIds.length > 0 ? `
                        <div class="summary-box">
                            <strong>Similar Documents Found (${similarDocIds.length}):</strong>
                            <ul style="margin-top: 10px;">
                                ${similarDocIds.map(docId => `
                                    <li style="margin-bottom: 5px;">
                                        <code style="background: #e9ecef; padding: 2px 6px; border-radius: 3px;">${docId}</code>
                                    </li>
                                `).join('')}
                            </ul>
                        </div>
                    ` : `
                        <div class="summary-box">
                            <strong>Similar Documents:</strong>
                            <p style="color: #28a745;">No similar documents found. This proposal appears to be unique.</p>
                        </div>
                    `}
                    
                    <div class="summary-box">
                        <strong>Novelty Assessment & Justification:</strong>
                        <div style="margin-top: 10px; line-height: 1.6;">
                            ${(nodeData.explanation || noveltyDetails.explanation || 'No explanation available').split('\n').map(para => para.trim()).filter(para => para.length > 0).map(para => `<p style="margin-bottom: 10px;">${para}</p>`).join('')}
                        </div>
                        <p style="margin-top: 15px; font-size: 0.9em; color: #666; border-top: 1px solid #dee2e6; padding-top: 10px;">
                            <em><strong>Evaluation Criteria:</strong> USP(s) of the technology | National importance | Uniqueness compared to similar proposals</em>
                        </p>
                    </div>
                    
                    <!-- Decision Data & Raw LLM Response -->
                    ${buildDecisionDataSection(nodeData)}
                </div>
            `;
        }
        
        case 'commercialization': {
            // Check if data is nested in 'details'
            const details = nodeData.details || {};
            
            // Always try to parse data from llm_raw_response to ensure we have all data
            let parsedData = {};
            const llmRawResponse = nodeData.llm_raw_response || details.llm_raw_response;
            if (llmRawResponse) {
                try {
                    let cleanedResponse = typeof llmRawResponse === 'string' ? llmRawResponse : JSON.stringify(llmRawResponse);
                    // Strip markdown code blocks if present
                    if (cleanedResponse.trim().startsWith('```')) {
                        cleanedResponse = cleanedResponse.replace(/^```(?:json)?\s*\n?/i, '').replace(/\n?```\s*$/i, '');
                    }
                    parsedData = JSON.parse(cleanedResponse);
                    console.log('DEBUG commercialization node: Parsed llm_raw_response, found keys:', Object.keys(parsedData));
                } catch (e) {
                    console.warn('Could not parse llm_raw_response for commercialization node:', e);
                }
            }
            
            // Support both new structured format and old format
            // Check details first, then nodeData, then parsedData
            const analysis = details.analysis || nodeData.analysis || parsedData.analysis || {};
            const subscores = details.subscores || nodeData.subscores || parsedData.subscores || {};
            const commercialMetrics = details.commercial_metrics || nodeData.commercial_metrics || parsedData.commercial_metrics || {};
            const marketAnalysis = details.market_analysis || nodeData.market_analysis || parsedData.market_analysis || {};
            const scalabilityAnalysis = details.scalability_analysis || nodeData.scalability_analysis || parsedData.scalability_analysis || {};
            const evidence = details.evidence || nodeData.evidence || parsedData.evidence || {};
            const flags = details.flags || nodeData.flags || parsedData.flags || {};
            const riskAssessment = details.risk_assessment || nodeData.risk_assessment || parsedData.risk_assessment || {};
            const sectionCompleteness = details.section_completeness || nodeData.section_completeness || parsedData.section_completeness || {};
            const overallScore = nodeData.score || details.score || parsedData.score || 0;
            const strengths = details.strengths || nodeData.strengths || parsedData.strengths || [];
            const weaknesses = details.weaknesses || nodeData.weaknesses || parsedData.weaknesses || [];
            const recommendations = details.recommendations || nodeData.recommendations || parsedData.recommendations || [];
            const explanation = nodeData.explanation || details.explanation || parsedData.explanation || '';
            const decisionData = details.decision_data || nodeData.decision_data || {};
            
            return `
                <div id="node-commercialization" class="node-content ${activeClass}">
                    <!-- Header Section -->
                    <div style="background: linear-gradient(135deg, #ff6b6b 0%, #ee5a6f 100%); color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;">
                        <h3 style="margin: 0 0 10px 0; font-size: 1.5em;">Commercialization Strategy Evaluation</h3>
                        <div style="display: flex; align-items: center; gap: 20px; flex-wrap: wrap;">
                            <div>
                                <div style="font-size: 0.9em; opacity: 0.9;">Overall Score</div>
                                <div style="font-size: 2.5em; font-weight: bold;">${formatScore(overallScore)}</div>
                            </div>
                            ${riskAssessment.overall_commercial_risk_score !== undefined ? `
                                <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                                    <div style="font-size: 0.9em; opacity: 0.9;">Overall Commercial Risk</div>
                                    <div style="font-size: 2em; font-weight: bold;">${formatScore(riskAssessment.overall_commercial_risk_score)}</div>
                                    <div style="font-size: 0.8em; opacity: 0.8;">${riskAssessment.overall_commercial_risk_score < 0.3 ? 'Low' : riskAssessment.overall_commercial_risk_score < 0.6 ? 'Medium' : 'High'}</div>
                                </div>
                            ` : ''}
                        </div>
                        <div style="margin-top: 15px; font-size: 0.85em; opacity: 0.9;">
                            <strong>Weightage:</strong> 40% of Final Score (MOST IMPORTANT)
                        </div>
                    </div>
                    
                    <!-- Criterion Scores Grid -->
                    ${Object.keys(subscores).length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #ff6b6b; padding-bottom: 8px;">Evaluation Criteria Scores</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 15px;">
                                ${subscores.productization_feasibility_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.productization_feasibility_score >= 0.7 ? '#28a745' : subscores.productization_feasibility_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;"> Productization Feasibility</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.productization_feasibility_score >= 0.7 ? '#28a745' : subscores.productization_feasibility_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.productization_feasibility_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.market_positioning_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.market_positioning_score >= 0.7 ? '#28a745' : subscores.market_positioning_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Market Positioning</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.market_positioning_score >= 0.7 ? '#28a745' : subscores.market_positioning_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.market_positioning_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.value_addition_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.value_addition_score >= 0.7 ? '#28a745' : subscores.value_addition_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;"> Value Addition</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.value_addition_score >= 0.7 ? '#28a745' : subscores.value_addition_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.value_addition_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.go_to_market_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.go_to_market_score >= 0.7 ? '#28a745' : subscores.go_to_market_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;"> Go-to-Market</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.go_to_market_score >= 0.7 ? '#28a745' : subscores.go_to_market_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.go_to_market_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.techno_commercial_viability_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.techno_commercial_viability_score >= 0.7 ? '#28a745' : subscores.techno_commercial_viability_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Techno-Commercial Viability</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.techno_commercial_viability_score >= 0.7 ? '#28a745' : subscores.techno_commercial_viability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.techno_commercial_viability_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${subscores.scalability_score !== undefined ? `
                                    <div style="padding: 15px; background: white; border-radius: 8px; border-left: 5px solid ${subscores.scalability_score >= 0.7 ? '#28a745' : subscores.scalability_score >= 0.4 ? '#ffc107' : '#dc3545'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 5px;">Scalability</div>
                                        <div style="font-size: 1.8em; font-weight: bold; color: ${subscores.scalability_score >= 0.7 ? '#28a745' : subscores.scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(subscores.scalability_score)}
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Detailed Analysis Sections -->
                    ${analysis.commercial_plan_summary || analysis.productization_pathway || analysis.target_customers ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #ff6b6b; padding-bottom: 8px;">Commercial Strategy Analysis</h4>
                            
                            ${analysis.commercial_plan_summary ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #ff6b6b;">
                                    <strong style="color: #ff6b6b; display: block; margin-bottom: 8px;">Commercial Plan Summary:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.commercial_plan_summary}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.productization_pathway ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #17a2b8;">
                                    <strong style="color: #17a2b8; display: block; margin-bottom: 8px;">Productization Pathway:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.productization_pathway}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.target_customers ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #6f42c1;">
                                    <strong style="color: #6f42c1; display: block; margin-bottom: 8px;">Target Customers:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.target_customers}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.unique_value_proposition ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #28a745;">
                                    <strong style="color: #28a745; display: block; margin-bottom: 8px;">Unique Value Proposition:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.unique_value_proposition}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.pricing_strategy ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #fd7e14;">
                                    <strong style="color: #fd7e14; display: block; margin-bottom: 8px;">Pricing Strategy:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.pricing_strategy}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.distribution_and_delivery_model ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #20c997;">
                                    <strong style="color: #20c997; display: block; margin-bottom: 8px;">Distribution & Delivery Model:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.distribution_and_delivery_model}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.customer_acquisition_strategy ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #e83e8c;">
                                    <strong style="color: #e83e8c; display: block; margin-bottom: 8px;">Customer Acquisition Strategy:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.customer_acquisition_strategy}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.competitive_landscape_analysis ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8f9fa; border-radius: 6px; border-left: 4px solid #dc3545;">
                                    <strong style="color: #dc3545; display: block; margin-bottom: 8px;">Competitive Landscape:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.competitive_landscape_analysis}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.barriers_to_adoption ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #fff3cd; border-radius: 6px; border-left: 4px solid #ffc107;">
                                    <strong style="color: #856404; display: block; margin-bottom: 8px;">Barriers to Adoption:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.barriers_to_adoption}</p>
                                </div>
                            ` : ''}
                            
                            ${analysis.risk_of_market_failure ? `
                                <div style="margin-bottom: 15px; padding: 12px; background: #f8d7da; border-radius: 6px; border-left: 4px solid #dc3545;">
                                    <strong style="color: #721c24; display: block; margin-bottom: 8px;">Risk of Market Failure:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${analysis.risk_of_market_failure}</p>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Market Analysis -->
                    ${Object.keys(marketAnalysis).length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #17a2b8; padding-bottom: 8px;">Market Analysis</h4>
                            ${marketAnalysis.tam_total_addressable_market_crores !== null && marketAnalysis.tam_total_addressable_market_crores !== undefined ? `
                                <div style="margin-bottom: 10px; padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                    <strong style="color: #17a2b8;">TAM (Total Addressable Market):</strong>
                                    <span style="margin-left: 8px; font-size: 1.2em; font-weight: bold; color: #17a2b8;">₹${marketAnalysis.tam_total_addressable_market_crores} Cr</span>
                                </div>
                            ` : ''}
                            ${marketAnalysis.competitor_list && marketAnalysis.competitor_list.length > 0 ? `
                                <div style="margin-bottom: 10px; padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                    <strong style="color: #333; display: block; margin-bottom: 8px;">Competitors:</strong>
                                    <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
                                        ${marketAnalysis.competitor_list.map(c => `<li style="color: #333;">${c}</li>`).join('')}
                                    </ul>
                                </div>
                            ` : ''}
                            ${marketAnalysis.competitor_comparison ? `
                                <div style="margin-bottom: 10px; padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                    <strong style="color: #333; display: block; margin-bottom: 8px;">Competitive Comparison:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${marketAnalysis.competitor_comparison}</p>
                                </div>
                            ` : ''}
                            ${marketAnalysis.differentiation_score !== undefined ? `
                                <div style="margin-bottom: 10px; padding: 12px; background: white; border-radius: 6px; border: 1px solid #ddd;">
                                    <strong style="color: #333;">Differentiation Score:</strong>
                                    <span style="margin-left: 8px; font-size: 1.2em; font-weight: bold; color: ${marketAnalysis.differentiation_score >= 0.7 ? '#28a745' : marketAnalysis.differentiation_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                        ${formatScore(marketAnalysis.differentiation_score)}
                                    </span>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Scalability Analysis -->
                    ${Object.keys(scalabilityAnalysis).length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #20c997; padding-bottom: 8px;">Scalability Analysis</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; margin-top: 10px;">
                                ${scalabilityAnalysis.technical_scalability_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${scalabilityAnalysis.technical_scalability_score >= 0.7 ? '#28a745' : scalabilityAnalysis.technical_scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Technical Scalability</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${scalabilityAnalysis.technical_scalability_score >= 0.7 ? '#28a745' : scalabilityAnalysis.technical_scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(scalabilityAnalysis.technical_scalability_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${scalabilityAnalysis.manufacturing_scalability_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${scalabilityAnalysis.manufacturing_scalability_score >= 0.7 ? '#28a745' : scalabilityAnalysis.manufacturing_scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Manufacturing Scalability</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${scalabilityAnalysis.manufacturing_scalability_score >= 0.7 ? '#28a745' : scalabilityAnalysis.manufacturing_scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(scalabilityAnalysis.manufacturing_scalability_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${scalabilityAnalysis.deployment_scalability_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${scalabilityAnalysis.deployment_scalability_score >= 0.7 ? '#28a745' : scalabilityAnalysis.deployment_scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Deployment Scalability</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${scalabilityAnalysis.deployment_scalability_score >= 0.7 ? '#28a745' : scalabilityAnalysis.deployment_scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(scalabilityAnalysis.deployment_scalability_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${scalabilityAnalysis.economic_scalability_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${scalabilityAnalysis.economic_scalability_score >= 0.7 ? '#28a745' : scalabilityAnalysis.economic_scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Economic Scalability</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${scalabilityAnalysis.economic_scalability_score >= 0.7 ? '#28a745' : scalabilityAnalysis.economic_scalability_score >= 0.4 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(scalabilityAnalysis.economic_scalability_score)}
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                            ${scalabilityAnalysis.scaling_constraints ? `
                                <div style="margin-top: 15px; padding: 12px; background: #fff3cd; border-radius: 6px; border-left: 4px solid #ffc107;">
                                    <strong style="color: #856404; display: block; margin-bottom: 8px;">Scaling Constraints:</strong>
                                    <p style="margin: 0; line-height: 1.6; color: #333;">${scalabilityAnalysis.scaling_constraints}</p>
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Risk Assessment -->
                    ${Object.keys(riskAssessment).length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #dc3545; padding-bottom: 8px;">Commercial Risk Assessment</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; margin-top: 10px;">
                                ${riskAssessment.market_risk_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${riskAssessment.market_risk_score < 0.3 ? '#28a745' : riskAssessment.market_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Market Risk</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${riskAssessment.market_risk_score < 0.3 ? '#28a745' : riskAssessment.market_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(riskAssessment.market_risk_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${riskAssessment.demand_risk_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${riskAssessment.demand_risk_score < 0.3 ? '#28a745' : riskAssessment.demand_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Demand Risk</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${riskAssessment.demand_risk_score < 0.3 ? '#28a745' : riskAssessment.demand_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(riskAssessment.demand_risk_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${riskAssessment.pricing_risk_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${riskAssessment.pricing_risk_score < 0.3 ? '#28a745' : riskAssessment.pricing_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Pricing Risk</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${riskAssessment.pricing_risk_score < 0.3 ? '#28a745' : riskAssessment.pricing_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(riskAssessment.pricing_risk_score)}
                                        </div>
                                    </div>
                                ` : ''}
                                ${riskAssessment.go_to_market_risk_score !== undefined ? `
                                    <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${riskAssessment.go_to_market_risk_score < 0.3 ? '#28a745' : riskAssessment.go_to_market_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                        <div style="font-size: 0.85em; color: #666;">Go-to-Market Risk</div>
                                        <div style="font-size: 1.5em; font-weight: bold; color: ${riskAssessment.go_to_market_risk_score < 0.3 ? '#28a745' : riskAssessment.go_to_market_risk_score < 0.6 ? '#ffc107' : '#dc3545'};">
                                            ${formatScore(riskAssessment.go_to_market_risk_score)}
                                        </div>
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Strengths and Weaknesses -->
                    ${(strengths.length > 0 || weaknesses.length > 0) ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #ff6b6b; padding-bottom: 8px;">Strengths & Weaknesses</h4>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 15px; margin-top: 10px;">
                                ${strengths.length > 0 ? `
                                    <div style="padding: 15px; background: #d4edda; border-radius: 8px; border-left: 4px solid #28a745;">
                                        <h5 style="margin: 0 0 10px 0; color: #155724; font-size: 1.1em;">Strengths (${strengths.length})</h5>
                                        <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
                                            ${strengths.map(s => `<li style="margin-bottom: 8px; color: #155724;">${s}</li>`).join('')}
                                        </ul>
                                    </div>
                                ` : ''}
                                ${weaknesses.length > 0 ? `
                                    <div style="padding: 15px; background: #f8d7da; border-radius: 8px; border-left: 4px solid #dc3545;">
                                        <h5 style="margin: 0 0 10px 0; color: #721c24; font-size: 1.1em;">Weaknesses (${weaknesses.length})</h5>
                                        <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
                                            ${weaknesses.map(w => `<li style="margin-bottom: 8px; color: #721c24;">${w}</li>`).join('')}
                                        </ul>
                                    </div>
                                ` : ''}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Recommendations -->
                    ${recommendations.length > 0 ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #17a2b8; padding-bottom: 8px;">Recommendations</h4>
                            <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
                                ${recommendations.map(r => `<li style="margin-bottom: 8px; color: #333;">${r}</li>`).join('')}
                            </ul>
                        </div>
                    ` : ''}
                    
                    <!-- Explanation -->
                    ${explanation ? `
                        <div class="summary-box" style="margin-bottom: 20px;">
                            <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #ff6b6b; padding-bottom: 8px;">Overall Assessment</h4>
                            <p style="line-height: 1.8; color: #333; margin: 0;">${explanation}</p>
                        </div>
                    ` : ''}
                    
                    <!-- Sections Processed -->
                    ${(decisionData && (decisionData.sections_used || decisionData.sections_processed)) ? `
                        <div class="summary-box" style="background: #f8f9fa; border-left: 4px solid #ff6b6b;">
                            <h4 style="margin-top: 0; color: #ff6b6b; display: flex; align-items: center; gap: 8px;">
                                <span></span> Data Used for Decision
                            </h4>
                            
                            <div style="margin-top: 15px;">
                                <strong style="color: #333; font-size: 1.05em;">Sections Processed:</strong>
                                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; margin-top: 12px;">
                                    ${(() => {
                                        // Commercialization node uses sections: 1, 4, 7, 6, 8, 8.1, 8.2, 18
                                        const commercializationSections = ['1', '4', '7', '6', '8', '8.1', '8.2', '18'];
                                        let sectionsUsed = decisionData.sections_used || decisionData.sections_processed || [];
                                        
                                        // Handle both array and object formats
                                        if (Array.isArray(sectionsUsed)) {
                                            sectionsUsed = sectionsUsed.map(s => String(s).replace(/\.0$/, ''));
                                        } else if (typeof sectionsUsed === 'object' && sectionsUsed !== null) {
                                            sectionsUsed = Object.keys(sectionsUsed).map(k => k.replace(/^section_/, '').replace(/\.0$/, ''));
                                        } else {
                                            sectionsUsed = [];
                                        }
                                        
                                        return commercializationSections.map(sectionId => {
                                            const found = sectionsUsed.includes(sectionId) || 
                                                         sectionsUsed.includes(sectionId + '.0') ||
                                                         sectionsUsed.some(s => String(s).replace(/\.0$/, '') === sectionId);
                                            return `
                                                <div style="padding: 10px; background: white; border-radius: 6px; border: 1px solid ${found ? '#28a745' : '#dc3545'}; text-align: center;">
                                                    <div style="font-size: 0.9em; color: #666; margin-bottom: 4px;">Section ${sectionId}</div>
                                                    <div style="font-size: 1.2em; font-weight: bold; color: ${found ? '#28a745' : '#dc3545'};">
                                                        ${found ? 'Found' : 'Not Found'}
                                                    </div>
                                                </div>
                                            `;
                                        }).join('');
                                    })()}
                                </div>
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Decision Data & Raw LLM Response -->
                    ${buildDecisionDataSection({...nodeData, decision_data: decisionData, llm_raw_response: llmRawResponse})}
                </div>
            `;
        }
        
        case 'team': {
            // Handle ModuleScore structure - data might be in nodeData.details
            const teamDetails = nodeData.details || nodeData;
            const technicalExp = teamDetails.technical_expertise || nodeData.technical_expertise || {};
            const businessExp = teamDetails.business_expertise || nodeData.business_expertise || {};
            const mentors = teamDetails.mentors_advisors || nodeData.mentors_advisors || {};
            const sectionsProcessed = teamDetails.sections_processed || nodeData.sections_processed || {};
            const sectionDetails = sectionsProcessed.section_details || {};
            const teamMembers = sectionsProcessed.team_members_extracted || [];
            
            // Get team score
            const teamScore = nodeData.score || nodeData.team_score || 0;
            
            // Calculate total team members
            const totalMembers = teamMembers ? teamMembers.length : (sectionDetails.section_16?.team_members_count || 0);
            
            // Determine team strength status
            const teamStrength = teamScore >= 0.7 ? 'Strong' : teamScore >= 0.4 ? 'Moderate' : 'Needs Improvement';
            const teamStrengthIcon = '';
            
            return `
                <div id="node-team" class="node-content ${activeClass}">
                    <!-- Header Section -->
                    <div style="background: linear-gradient(135deg, #0066cc 0%, #00bfff 100%); color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;">
                        <h3 style="margin: 0 0 10px 0; font-size: 1.5em;">Team Evaluation</h3>
                        <div style="display: flex; align-items: center; gap: 20px; flex-wrap: wrap;">
                            <div>
                                <div style="font-size: 0.9em; opacity: 0.9;">Overall Score</div>
                                <div style="font-size: 2.5em; font-weight: bold;">${formatScore(teamScore)}</div>
                            </div>
                            <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                                <div style="font-size: 0.9em; opacity: 0.9;">Team Strength</div>
                                <div style="font-size: 1.5em; font-weight: bold;">
                                    ${teamStrengthIcon} ${teamStrength}
                                </div>
                            </div>
                            <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                                <div style="font-size: 0.9em; opacity: 0.9;">Team Members</div>
                                <div style="font-size: 1.5em; font-weight: bold;">${totalMembers}</div>
                            </div>
                        </div>
                        <div style="margin-top: 15px; font-size: 0.85em; opacity: 0.9;">
                            <strong>Weightage:</strong> 15% of Final Score
                        </div>
                    </div>
                    
                    <!-- Sections Processed -->
                    <div class="summary-box">
                        <strong>Sections Processed:</strong>
                        ${sectionsProcessed.sections_found && sectionsProcessed.sections_found.length > 0 ? `
                            <p><strong>Found:</strong> ${sectionsProcessed.sections_found.map(s => s.replace('section_', 'Section ')).join(', ')}</p>
                        ` : ''}
                        ${sectionsProcessed.sections_missing && sectionsProcessed.sections_missing.length > 0 ? `
                            <p style="color: #dc3545;"><strong>Missing:</strong> ${sectionsProcessed.sections_missing.map(s => s.replace('section_', 'Section ')).join(', ')}</p>
                        ` : ''}
                        ${sectionDetails.section_2 ? `
                            <p><strong>Section 2:</strong> ${sectionDetails.section_2.found ? (sectionDetails.section_2.title || 'Principal Implementing Agency') : 'Not found'}</p>
                        ` : ''}
                        ${sectionDetails.section_3 ? `
                            <p><strong>Section 3:</strong> ${sectionDetails.section_3.found ? (sectionDetails.section_3.title || 'Sub-Implementing Agency') : 'Not found'}</p>
                        ` : ''}
                        ${sectionDetails.section_16 ? `
                            <p><strong>Section 16:</strong> ${sectionDetails.section_16.found ? (sectionDetails.section_16.title || 'CV of Project Proponents') : 'Not found'}</p>
                            ${sectionDetails.section_16.team_members_count !== undefined ? `
                                <p><strong>Team Members Extracted:</strong> ${sectionDetails.section_16.team_members_count}</p>
                            ` : ''}
                        ` : ''}
                    </div>
                    
                    <!-- Team Members Extracted -->
                    ${teamMembers && teamMembers.length > 0 ? `
                        <div class="summary-box">
                            <strong>Team Members Extracted from Section 16:</strong>
                            ${teamMembers.map((member, idx) => `
                                <div style="margin: 10px 0; padding: 10px; background: #f8f9fa; border-radius: 5px;">
                                    <p><strong>${member.name || 'Unknown'} (${member.role || 'Member'})</strong></p>
                                    ${member.designation ? `<p><em>${member.designation}</em></p>` : ''}
                                    ${member.qualifications && member.qualifications.length > 0 ? `
                                        <p><strong>Qualifications:</strong> ${member.qualifications.join(', ')}</p>
                                    ` : ''}
                                    ${member.years_experience ? `<p><strong>Experience:</strong> ${member.years_experience} years</p>` : ''}
                                    ${member.project_count ? `<p><strong>Projects:</strong> ${member.project_count}</p>` : ''}
                                    ${member.publication_count ? `<p><strong>Publications:</strong> ${member.publication_count}</p>` : ''}
                                </div>
                            `).join('')}
                        </div>
                    ` : ''}
                    
                    ${technicalExp ? `
                        <div class="summary-box">
                            <strong>Technical Expertise:</strong>
                            <p>Score: ${formatScore(technicalExp.score)}</p>
                            <p>${technicalExp.assessment || ''}</p>
                            ${technicalExp.years_experience ? `<p><strong>Total Years of Experience:</strong> ${technicalExp.years_experience}</p>` : ''}
                            ${technicalExp.project_count ? `<p><strong>Total Projects:</strong> ${technicalExp.project_count}</p>` : ''}
                            ${technicalExp.publication_count ? `<p><strong>Total Publications:</strong> ${technicalExp.publication_count}</p>` : ''}
                            ${technicalExp.qualifications && technicalExp.qualifications.length > 0 ? `
                                <p><strong>Qualifications:</strong></p>
                                <ul class="key-findings">
                                    ${technicalExp.qualifications.map(q => `<li>${q}</li>`).join('')}
                                </ul>
                            ` : ''}
                            ${technicalExp.key_skills && technicalExp.key_skills.length > 0 ? `
                                <p><strong>Key Skills:</strong></p>
                                <ul class="key-findings">
                                    ${technicalExp.key_skills.map(s => `<li>${s}</li>`).join('')}
                                </ul>
                            ` : ''}
                            ${technicalExp.experience_level ? `<p><strong>Experience Level:</strong> ${technicalExp.experience_level}</p>` : ''}
                        </div>
                    ` : ''}
                    
                    ${businessExp ? `
                        <div class="summary-box">
                            <strong>💼 Business Expertise:</strong>
                            <p>Score: ${formatScore(businessExp.score)}</p>
                            <p>${businessExp.assessment || ''}</p>
                            ${businessExp.commercial_experience ? `<p><strong>Commercial Experience:</strong> ${businessExp.commercial_experience}</p>` : ''}
                            ${businessExp.market_understanding ? `<p><strong>Market Understanding:</strong> ${businessExp.market_understanding}</p>` : ''}
                            ${businessExp.has_commercial_background !== undefined ? `
                                <p><strong>Has Commercial Background:</strong> ${businessExp.has_commercial_background ? 'Yes' : 'No'}</p>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    ${mentors ? `
                        <div class="summary-box">
                            <strong>Mentors/Advisors:</strong>
                            <p>Score: ${formatScore(mentors.score)}</p>
                                    ${mentors.mentors_list && mentors.mentors_list.length > 0 ? `
                                <div style="margin-top: 10px;">
                                    <p><strong>Mentors/Advisors:</strong></p>
                                    ${mentors.mentors_list.map((m, idx) => {
                                        // Handle both string format (backward compatibility) and object format
                                        if (typeof m === 'string') {
                                            return `<div style="margin: 10px 0; padding: 10px; background: #f8f9fa; border-radius: 5px;">
                                                <p><strong>${m}</strong></p>
                                            </div>`;
                                        } else {
                                            // Object format with detailed information
                                            return `<div style="margin: 10px 0; padding: 10px; background: #f8f9fa; border-radius: 5px;">
                                                <p><strong>${m.name || 'Unknown'}</strong> ${m.role ? `<span style="color: #666;">(${m.role})</span>` : ''}</p>
                                                ${m.designation ? `<p><em>${m.designation}</em></p>` : ''}
                                                ${m.institutional_affiliation && m.institutional_affiliation !== 'N/A' ? `<p><strong>Institution:</strong> ${m.institutional_affiliation}</p>` : ''}
                                                ${m.qualifications && m.qualifications.length > 0 ? `
                                                    <p><strong>Qualifications:</strong></p>
                                                    <ul class="key-findings" style="margin: 5px 0;">
                                                        ${m.qualifications.map(q => `<li>${q}</li>`).join('')}
                                                    </ul>
                                                ` : ''}
                                                ${m.years_experience ? `<p><strong>Years of Experience:</strong> ${m.years_experience}</p>` : ''}
                                                ${m.expertise && m.expertise !== 'N/A' ? `<p><strong>Expertise:</strong> ${m.expertise}</p>` : ''}
                                            </div>`;
                                        }
                                    }).join('')}
                                </div>
                            ` : ''}
                            ${mentors.relevance ? `<p><strong>Relevance:</strong> ${mentors.relevance}</p>` : ''}
                            ${mentors.contribution ? `<p><strong>Contribution:</strong> ${mentors.contribution}</p>` : ''}
                            ${mentors.has_institutional_support !== undefined ? `
                                <p><strong>Institutional Support:</strong> ${mentors.has_institutional_support ? 'Yes' : 'No'}</p>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    ${nodeData.strengths && nodeData.strengths.length > 0 ? `
                        <div class="summary-box">
                            <strong>Strengths:</strong>
                            <ul class="key-findings">
                                ${nodeData.strengths.map(s => `<li>${s}</li>`).join('')}
                            </ul>
                        </div>
                    ` : ''}
                    
                    ${nodeData.weaknesses && nodeData.weaknesses.length > 0 ? `
                        <div class="summary-box">
                            <strong>Weaknesses:</strong>
                            <ul class="red-flags">
                                ${nodeData.weaknesses.map(w => `<li>${w}</li>`).join('')}
                            </ul>
                        </div>
                    ` : ''}
                    
                    ${nodeData.recommendations && nodeData.recommendations.length > 0 ? `
                        <div class="summary-box">
                            <strong>Recommendations:</strong>
                            <ul class="key-findings">
                                ${nodeData.recommendations.map(r => `<li>${r}</li>`).join('')}
                            </ul>
                        </div>
                    ` : ''}
                    
                    <div class="summary-box">
                        <strong>Explanation:</strong>
                        <p>${nodeData.explanation || 'No explanation available'}</p>
                    </div>
                    
                    <!-- Decision Data & Raw LLM Response -->
                    ${buildDecisionDataSection(nodeData)}
                </div>
            `;
        }
        
        case 'financial':
            // Use the same detailed display as applicant dashboard since data is identical
            if (typeof buildFinancialNodeContent === 'function') {
                return buildFinancialNodeContent(nodeData, isActive);
            }
            // Fallback to basic display if function not available
            {
            // Handle ModuleScore structure - data might be in nodeData.details
            const financialDetails = nodeData.details || nodeData;
            const financial = financialDetails;
            const sectionsProcessed = financial.sections_processed || {};
            const sectionDetails = sectionsProcessed.section_details || {};
            const budgetReasonableness = financial.budget_reasonableness || {};
            const financialFeasibility = financial.financial_feasibility || {};
            const violations = financial.rule_violations || financial.violations || [];
            const complianceChecks = financial.compliance_checks || {};
            const decisionData = financial.decision_data || {};
            const financialData = decisionData.financial_data || financial.financial_data || {};
            const complianceScore = financial.compliance_score || financial.financial_score || financial.score || 0;
            
            return `
                <div id="node-financial" class="node-content ${activeClass}">
                    <h4>Financial Analysis & Compatibility</h4>
                    <p><strong>Score:</strong> ${formatScore(complianceScore)}</p>
                    <p><strong>Financial Compatibility:</strong> 
                        <span style="color: ${financial.financial_compatibility === 'compatible' ? '#28a745' : financial.financial_compatibility === 'moderately compatible' ? '#ffc107' : '#dc3545'}; font-weight: bold;">
                            ${financial.financial_compatibility || 'Needs Review'}
                        </span>
                    </p>
                    <p><strong>Compliance Status:</strong> 
                        <span style="color: ${financial.compliance_status === 'compliant' ? '#28a745' : financial.compliance_status === 'non-compliant' ? '#dc3545' : '#ffc107'}; font-weight: bold;">
                            ${financial.compliance_status || 'Under Review'}
                        </span>
                    </p>
                    <p><strong>Budget Total:</strong> ₹${(financial.budget_total || 0).toLocaleString()} lakhs</p>
                    
                    <!-- Violations (like Similar Documents for Novelty) -->
                    ${violations && violations.length > 0 ? `
                        <div class="summary-box">
                            <strong>🚨 Compliance Violations Found (${violations.length}):</strong>
                            <div style="margin-top: 10px;">
                                ${violations.map((violation, idx) => {
                                    const severity = violation.severity || 'medium';
                                    const severityColor = severity === 'high' || severity === 'error' ? '#dc3545' : severity === 'medium' || severity === 'warning' ? '#ffc107' : '#17a2b8';
                                    
                                    return `
                                    <div style="margin-bottom: 12px; padding: 10px; background: #f8f9fa; border-left: 3px solid ${severityColor}; border-radius: 4px;">
                                        <p style="margin: 0 0 5px 0;">
                                            <strong>Violation ${idx + 1}:</strong> 
                                            <span style="float: right; font-weight: bold; color: ${severityColor}; font-size: 0.9em; text-transform: uppercase;">
                                                ${severity}
                                            </span>
                                        </p>
                                        ${violation.rule || violation.message || violation.rule_name ? `
                                            <p style="margin: 3px 0; font-size: 0.9em;"><strong>Rule:</strong> ${violation.rule || violation.message || violation.rule_name}</p>
                                        ` : ''}
                                        ${violation.value !== undefined ? `
                                            <p style="margin: 3px 0; font-size: 0.85em; color: #666;">
                                                <strong>Value:</strong> ${typeof violation.value === 'number' ? violation.value.toLocaleString() : violation.value}
                                                ${violation.max_allowed !== undefined ? ` | <strong>Max Allowed:</strong> ${typeof violation.max_allowed === 'number' ? violation.max_allowed.toLocaleString() : violation.max_allowed}` : ''}
                                            </p>
                                        ` : ''}
                                        ${violation.section || violation.citation ? `
                                            <p style="margin: 3px 0; font-size: 0.85em; color: #999;">
                                                <strong>Reference:</strong> ${Array.isArray(violation.citation) ? violation.citation.join(', ') : violation.section || ''}
                                            </p>
                                        ` : ''}
                                    </div>
                                `;
                                }).join('')}
                            </div>
                        </div>
                    ` : `
                        <div class="summary-box">
                            <strong>Compliance Violations:</strong>
                            <p style="color: #28a745;">No violations found. Proposal appears compliant.</p>
                        </div>
                    `}
                    
                    <!-- Sections Processed (Detailed like Novelty) -->
                    <div class="summary-box">
                        <strong>Financial Sections Processed:</strong>
                        ${sectionsProcessed.sections_found && sectionsProcessed.sections_found.length > 0 ? `
                            <p style="color: #28a745;"><strong>Found (${sectionsProcessed.sections_found.length}):</strong> ${sectionsProcessed.sections_found.map(s => s.replace('section_', 'Section ')).join(', ')}</p>
                        ` : ''}
                        ${sectionsProcessed.sections_missing && sectionsProcessed.sections_missing.length > 0 ? `
                            <p style="color: #dc3545;"><strong>Missing (${sectionsProcessed.sections_missing.length}):</strong> ${sectionsProcessed.sections_missing.map(s => s.replace('section_', 'Section ')).join(', ')}</p>
                        ` : ''}
                        
                        ${sectionDetails.section_9 ? `
                            <div style="margin: 10px 0; padding: 8px; background: #f0f0f0; border-radius: 5px;">
                                <strong>Section 9:</strong> ${sectionDetails.section_9.found ? (sectionDetails.section_9.title || 'Details of Proposed Outlay') : 'Not found'}
                                ${sectionDetails.section_9.budget_total ? `<br><span style="margin-left: 20px; font-size: 0.9em;">Budget: ₹${sectionDetails.section_9.budget_total.toLocaleString()} lakhs</span>` : ''}
                            </div>
                        ` : ''}
                        ${sectionDetails.section_10 ? `
                            <div style="margin: 10px 0; padding: 8px; background: #f0f0f0; border-radius: 5px;">
                                <strong>Section 10:</strong> ${sectionDetails.section_10.found ? (sectionDetails.section_10.title || 'Phasing of Fund Requirement') : 'Not found'}
                            </div>
                        ` : ''}
                        ${sectionDetails.section_13 ? `
                            <div style="margin: 10px 0; padding: 8px; background: #f0f0f0; border-radius: 5px;">
                                <strong>Section 13:</strong> ${sectionDetails.section_13.found ? (sectionDetails.section_13.title || 'Outlay for Equipment') : 'Not found'}
                                ${sectionDetails.section_13.equipment_total ? `<br><span style="margin-left: 20px; font-size: 0.9em;">Equipment: ₹${sectionDetails.section_13.equipment_total.toLocaleString()} lakhs</span>` : ''}
                            </div>
                        ` : ''}
                        ${sectionDetails.section_15 ? `
                            <div style="margin: 10px 0; padding: 8px; background: #f0f0f0; border-radius: 5px;">
                                <strong>Section 15:</strong> ${sectionDetails.section_15.found ? (sectionDetails.section_15.title || 'Outlay for Consumable Materials') : 'Not found'}
                                ${sectionDetails.section_15.consumables_total ? `<br><span style="margin-left: 20px; font-size: 0.9em;">Consumables: ₹${sectionDetails.section_15.consumables_total.toLocaleString()} lakhs</span>` : ''}
                            </div>
                        ` : ''}
                    </div>
                    
                    <!-- Financial Data Extracted (like Similar Docs Details) -->
                    ${financialData && Object.keys(financialData).length > 0 ? `
                        <div class="summary-box">
                            <strong>Financial Data Extracted:</strong>
                            ${financialData.capital_expenditure ? `
                                <div style="margin: 10px 0; padding: 10px; background: #e7f3ff; border-radius: 5px;">
                                    <strong>Capital Expenditure:</strong>
                                    ${financialData.capital_expenditure.land_building?.amount !== undefined ? `
                                        <p style="margin: 5px 0; margin-left: 15px;">Land & Building: ₹${(financialData.capital_expenditure.land_building.amount || 0).toLocaleString()} lakhs</p>
                                    ` : ''}
                                    ${financialData.capital_expenditure.equipment?.amount !== undefined ? `
                                        <p style="margin: 5px 0; margin-left: 15px;">Equipment: ₹${(financialData.capital_expenditure.equipment.amount || 0).toLocaleString()} lakhs</p>
                                    ` : ''}
                                    ${financialData.capital_expenditure.capital_total?.amount !== undefined ? `
                                        <p style="margin: 5px 0; margin-left: 15px;"><strong>Total: ₹${(financialData.capital_expenditure.capital_total.amount || 0).toLocaleString()} lakhs</strong></p>
                                    ` : ''}
                                </div>
                            ` : ''}
                            ${financialData.revenue_expenditure ? `
                                <div style="margin: 10px 0; padding: 10px; background: #fff3cd; border-radius: 5px;">
                                    <strong>Revenue Expenditure:</strong>
                                    ${financialData.revenue_expenditure.salaries?.amount !== undefined ? `
                                        <p style="margin: 5px 0; margin-left: 15px;">Salaries: ₹${(financialData.revenue_expenditure.salaries.amount || 0).toLocaleString()} lakhs</p>
                                    ` : ''}
                                    ${financialData.revenue_expenditure.travel?.amount !== undefined ? `
                                        <p style="margin: 5px 0; margin-left: 15px;">Travel/TA: ₹${(financialData.revenue_expenditure.travel.amount || 0).toLocaleString()} lakhs</p>
                                    ` : ''}
                                    ${financialData.revenue_expenditure.contingency?.amount !== undefined ? `
                                        <p style="margin: 5px 0; margin-left: 15px;">Contingency: ₹${(financialData.revenue_expenditure.contingency.amount || 0).toLocaleString()} lakhs (${financialData.revenue_expenditure.contingency.percent || 0}%)</p>
                                    ` : ''}
                                </div>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Budget Breakdown -->
                    ${financial.budget_breakdown && Object.keys(financial.budget_breakdown).length > 0 ? `
                        <div class="summary-box">
                            <strong>Budget Breakdown:</strong>
                            <div style="margin-top: 10px;">
                                ${Object.entries(financial.budget_breakdown).map(([key, value]) => {
                                    if (value === 0 || !value) return '';
                                    return `<p style="margin: 5px 0;"><strong>${key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}:</strong> ₹${typeof value === 'number' ? value.toLocaleString() : value} lakhs</p>`;
                                }).filter(p => p).join('')}
                            </div>
                        </div>
                    ` : ''}
                    
                    <!-- Budget Reasonableness -->
                    ${budgetReasonableness ? `
                        <div class="summary-box">
                            <strong>Budget Reasonableness:</strong>
                            <p>Score: ${formatScore(budgetReasonableness.score)}</p>
                            <p>${budgetReasonableness.assessment || 'Budget reasonableness assessment based on available financial data.'}</p>
                            ${budgetReasonableness.is_appropriate !== undefined && budgetReasonableness.is_appropriate !== null ? `
                                <p><strong>Is Appropriate:</strong> ${budgetReasonableness.is_appropriate ? 'Yes' : 'No'}</p>
                            ` : '<p><strong>Is Appropriate:</strong> To be determined</p>'}
                        </div>
                    ` : ''}
                    
                    <!-- Financial Feasibility -->
                    ${financialFeasibility ? `
                        <div class="summary-box">
                            <strong>Financial Feasibility:</strong>
                            <p>Score: ${formatScore(financialFeasibility.score)}</p>
                            <p>${financialFeasibility.assessment || 'Financial feasibility assessment based on available financial sections.'}</p>
                            ${financialFeasibility.risks && financialFeasibility.risks.length > 0 ? `
                                <p><strong>Risks:</strong></p>
                                <ul class="red-flags">
                                    ${financialFeasibility.risks.map(r => `<li>${r}</li>`).join('')}
                                </ul>
                            ` : ''}
                        </div>
                    ` : ''}
                    
                    <!-- Compliance Status -->
                    <p><strong>Compliance Status:</strong> 
                            <span style="color: ${financial.compliance_status === 'compliant' ? '#28a745' : financial.compliance_status === 'non-compliant' ? '#dc3545' : '#ffc107'};">
                            ${financial.compliance_status || 'Needs Review'}
                        </span>
                    </p>
                    
                    ${financial.compliance_checks ? `
                        <div class="summary-box">
                            <strong>Compliance Checks:</strong>
                            <p>Errors: ${financial.compliance_checks.errors || 0}</p>
                            <p>Warnings: ${financial.compliance_checks.warnings || 0}</p>
                            <p>Info: ${financial.compliance_checks.info || 0}</p>
                            <p>Status: ${financial.compliance_checks.status || 'Unknown'}</p>
                        </div>
                    ` : ''}
                    
                    ${financial.rule_violations && financial.rule_violations.length > 0 ? `
                        <div class="summary-box">
                            <strong>🚨 Rule Violations Found (${financial.rule_violations.length}):</strong>
                            <div style="margin-top: 10px;">
                                ${financial.rule_violations.map((violation, idx) => {
                                    const severity = violation.severity || 'medium';
                                    const severityColor = severity === 'high' || severity === 'error' ? '#dc3545' : severity === 'medium' || severity === 'warning' ? '#ffc107' : '#17a2b8';
                                    
                                    return `
                                    <div style="margin-bottom: 12px; padding: 10px; background: #f8f9fa; border-left: 3px solid ${severityColor}; border-radius: 4px;">
                                        <p style="margin: 0 0 5px 0;">
                                            <strong>Violation ${idx + 1}:</strong> 
                                            <span style="float: right; font-weight: bold; color: ${severityColor}; font-size: 0.9em; text-transform: uppercase;">
                                                ${severity}
                                            </span>
                                        </p>
                                        ${violation.rule || violation.message || violation.rule_name ? `
                                            <p style="margin: 3px 0; font-size: 0.9em;"><strong>Rule:</strong> ${violation.rule || violation.message || violation.rule_name}</p>
                                        ` : ''}
                                        ${violation.value !== undefined ? `
                                            <p style="margin: 3px 0; font-size: 0.85em; color: #666;">
                                                <strong>Value:</strong> ${typeof violation.value === 'number' ? violation.value.toLocaleString() : violation.value}
                                                ${violation.max_allowed !== undefined ? ` | <strong>Max Allowed:</strong> ${typeof violation.max_allowed === 'number' ? violation.max_allowed.toLocaleString() : violation.max_allowed}` : ''}
                                            </p>
                                        ` : ''}
                                        ${violation.section || violation.citation ? `
                                            <p style="margin: 3px 0; font-size: 0.85em; color: #999;">
                                                <strong>Reference:</strong> ${Array.isArray(violation.citation) ? violation.citation.join(', ') : violation.section || ''}
                                            </p>
                                        ` : ''}
                                    </div>
                                `;
                                }).join('')}
                            </div>
                        </div>
                    ` : financial.violations && financial.violations.length > 0 ? `
                        <div class="summary-box">
                            <strong>🚨 Compliance Violations Found (${financial.violations.length}):</strong>
                            <div style="margin-top: 10px;">
                                ${financial.violations.map((violation, idx) => {
                                    const severity = violation.severity || 'medium';
                                    const severityColor = severity === 'high' || severity === 'error' ? '#dc3545' : severity === 'medium' || severity === 'warning' ? '#ffc107' : '#17a2b8';
                                    
                                    return `
                                    <div style="margin-bottom: 12px; padding: 10px; background: #f8f9fa; border-left: 3px solid ${severityColor}; border-radius: 4px;">
                                        <p style="margin: 0 0 5px 0;">
                                            <strong>Violation ${idx + 1}:</strong> 
                                            <span style="float: right; font-weight: bold; color: ${severityColor}; font-size: 0.9em; text-transform: uppercase;">
                                                ${severity}
                                            </span>
                                        </p>
                                        ${violation.rule || violation.message ? `
                                            <p style="margin: 3px 0; font-size: 0.9em;"><strong>Rule:</strong> ${violation.rule || violation.message}</p>
                                        ` : ''}
                                        ${violation.value !== undefined ? `
                                            <p style="margin: 3px 0; font-size: 0.85em; color: #666;">
                                                <strong>Value:</strong> ${typeof violation.value === 'number' ? violation.value.toLocaleString() : violation.value}
                                                ${violation.max_allowed !== undefined ? ` | <strong>Max Allowed:</strong> ${typeof violation.max_allowed === 'number' ? violation.max_allowed.toLocaleString() : violation.max_allowed}` : ''}
                                            </p>
                                        ` : ''}
                                        ${violation.citation ? `
                                            <p style="margin: 3px 0; font-size: 0.85em; color: #999;">
                                                <strong>Citation:</strong> ${Array.isArray(violation.citation) ? violation.citation.join(', ') : violation.citation}
                                            </p>
                                        ` : ''}
                                    </div>
                                `;
                                }).join('')}
                            </div>
                        </div>
                    ` : `
                        <div class="summary-box">
                            <strong>Compliance Violations:</strong>
                            <p style="color: #28a745;">No violations found. Proposal appears compliant.</p>
                        </div>
                    `}
                    
                    ${financial.recommendations && financial.recommendations.length > 0 ? `
                        <div class="summary-box">
                            <strong>Recommendations:</strong>
                            <ul class="key-findings">
                                ${financial.recommendations.map(r => `<li>${r}</li>`).join('')}
                            </ul>
                        </div>
                    ` : ''}
                    
                    <div class="summary-box">
                        <strong>Financial Compliance Assessment & Justification:</strong>
                        <div style="margin-top: 10px; line-height: 1.6;">
                            ${(financial.explanation || financial.budget_assessment || 'Financial compliance assessment completed.').split('\n').map(para => para.trim()).filter(para => para.length > 0).map(para => `<p style="margin-bottom: 10px;">${para}</p>`).join('')}
                        </div>
                        <p style="margin-top: 15px; font-size: 0.9em; color: #666; border-top: 1px solid #dee2e6; padding-top: 10px;">
                            <em><strong>Evaluation Criteria:</strong> Budget reasonableness | Financial feasibility | Compliance with S&T-FIRST guidelines</em>
                        </p>
                    </div>
                    
                    <!-- Decision Data & Raw LLM Response -->
                    ${buildDecisionDataSection(financial)}
                </div>
            `;
        }
        
        default:
            return '';
    }
}

// formatScore and getScoreClass are now defined at the top of the file

function buildDecisionDataSection(nodeData) {
    // Handle ModuleScore structure - data might be in nodeData.details
    const details = nodeData.details || nodeData;
    const decisionData = details.decision_data || nodeData.decision_data;
    const llmRawResponse = details.llm_raw_response || nodeData.llm_raw_response;
    
    if (!decisionData && !llmRawResponse) {
        return '';
    }
    
    return `
        <div class="summary-box" style="margin-top: 20px; border-top: 2px solid #ddd; padding-top: 15px;">
            <details style="cursor: pointer;">
                <summary style="font-weight: bold; font-size: 1.1em; margin-bottom: 10px; user-select: none;">
                    Decision Data & Raw LLM Response
                </summary>
                
                ${decisionData ? `
                    <div style="margin-top: 15px;">
                        <h5 style="margin-bottom: 10px;">Data Used for Decision:</h5>
                        ${decisionData.sections_used ? `
                            <div style="margin-left: 10px;">
                                <strong>Sections Processed:</strong>
                                ${(() => {
                                    // Handle both array and object formats
                                    if (Array.isArray(decisionData.sections_used)) {
                                        // Array format - just list the sections
                                        return decisionData.sections_used.map(sectionId => `
                                            <div style="margin: 10px 0; padding: 10px; background: #f0f0f0; border-radius: 5px;">
                                                <strong>Section ${sectionId}:</strong> Found
                                            </div>
                                        `).join('');
                                    } else if (typeof decisionData.sections_used === 'object') {
                                        // Object format - has detailed info
                                        return Object.entries(decisionData.sections_used).map(([sectionId, sectionInfo]) => {
                                            const sectionLabel = sectionId.replace(/^section_/, '').replace(/_/g, ' ');
                                            return `
                                                <div style="margin: 10px 0; padding: 10px; background: #f0f0f0; border-radius: 5px;">
                                                    <strong>Section ${sectionLabel}:</strong>
                                                    ${sectionInfo.found !== undefined ? (sectionInfo.found ? 'Found' : 'Not Found') : 'Found'}
                                                    ${sectionInfo.title ? `<br><em>${sectionInfo.title}</em>` : ''}
                                                    ${sectionInfo.text_preview ? `
                                                        <details style="margin-top: 5px;">
                                                            <summary style="cursor: pointer; color: #0066cc;">View Text Preview</summary>
                                                            <pre style="white-space: pre-wrap; font-size: 0.85em; margin-top: 5px; background: #fff; padding: 10px; border-radius: 3px; max-height: 200px; overflow-y: auto;">${sectionInfo.text_preview}</pre>
                                                        </details>
                                                    ` : ''}
                                                </div>
                                            `;
                                        }).join('');
                                    }
                                    return '';
                                })()}
                            </div>
                        ` : ''}
                        
                        ${decisionData.commercialization_indicators_extracted ? `
                            <div style="margin-top: 15px; margin-left: 10px;">
                                <strong>Extracted Indicators:</strong>
                                <pre style="white-space: pre-wrap; font-size: 0.85em; margin-top: 5px; background: #fff; padding: 10px; border-radius: 3px; max-height: 200px; overflow-y: auto;">${JSON.stringify(decisionData.commercialization_indicators_extracted, null, 2)}</pre>
                            </div>
                        ` : ''}
                        
                        ${decisionData.team_members_extracted && decisionData.team_members_extracted.length > 0 ? `
                            <div style="margin-top: 15px; margin-left: 10px;">
                                <strong>Team Members Extracted:</strong>
                                <pre style="white-space: pre-wrap; font-size: 0.85em; margin-top: 5px; background: #fff; padding: 10px; border-radius: 3px; max-height: 200px; overflow-y: auto;">${JSON.stringify(decisionData.team_members_extracted, null, 2)}</pre>
                            </div>
                        ` : ''}
                        
                        ${decisionData.context_preview ? `
                            <div style="margin-top: 15px; margin-left: 10px;">
                                <strong>Context Preview:</strong>
                                <pre style="white-space: pre-wrap; font-size: 0.85em; margin-top: 5px; background: #fff; padding: 10px; border-radius: 3px; max-height: 200px; overflow-y: auto;">${decisionData.context_preview}</pre>
                            </div>
                        ` : ''}
                    </div>
                ` : ''}
                
                ${llmRawResponse ? `
                    <div style="margin-top: 15px;">
                        <h5 style="margin-bottom: 10px;">Raw LLM Response:</h5>
                        <details>
                            <summary style="cursor: pointer; color: #0066cc;">View Raw JSON Response</summary>
                            <pre style="white-space: pre-wrap; font-size: 0.85em; margin-top: 5px; background: #f9f9f9; padding: 15px; border-radius: 5px; max-height: 400px; overflow-y: auto; border: 1px solid #ddd; font-family: 'Courier New', monospace;">${(() => {
                                try {
                                    let cleanedResponse = typeof llmRawResponse === 'string' ? llmRawResponse : JSON.stringify(llmRawResponse);
                                    
                                    // Strip markdown code blocks if present
                                    if (cleanedResponse.trim().startsWith('```')) {
                                        // Remove opening ```json or ```
                                        cleanedResponse = cleanedResponse.replace(/^```(?:json)?\s*\n?/i, '');
                                        // Remove closing ```
                                        cleanedResponse = cleanedResponse.replace(/\n?```\s*$/i, '');
                                    }
                                    
                                    // Try to parse as JSON and format it nicely
                                    try {
                                        const parsed = JSON.parse(cleanedResponse);
                                        return JSON.stringify(parsed, null, 2);
                                    } catch (e) {
                                        // If parsing fails, return the cleaned string
                                        return cleanedResponse;
                                    }
                                } catch (e) {
                                    // Fallback: just stringify whatever we have
                                    return typeof llmRawResponse === 'string' ? llmRawResponse : JSON.stringify(llmRawResponse, null, 2);
                                }
                            })()}</pre>
                        </details>
                    </div>
                ` : ''}
            </details>
        </div>
    `;
}

function showNodeTab(nodeName) {
    // Hide all node contents
    document.querySelectorAll('.node-content').forEach(el => {
        el.classList.remove('active');
    });
    
    // Remove active class from all tabs
    document.querySelectorAll('.node-tab').forEach(el => {
        el.classList.remove('active');
    });
    
    // Show selected node content
    const contentEl = document.getElementById(`node-${nodeName}`);
    if (contentEl) {
        contentEl.classList.add('active');
    }
    
    // Add active class to corresponding tab
    document.querySelectorAll('.node-tab').forEach(tab => {
        if (tab.getAttribute('data-node') === nodeName) {
            tab.classList.add('active');
        }
    });
}

// Initialize tab click handlers
document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('.node-tab').forEach(tab => {
        tab.addEventListener('click', function() {
            const nodeName = this.getAttribute('data-node');
            showNodeTab(nodeName);
        });
    });
});

// Explicitly attach functions to window object for global access
if (typeof window !== 'undefined') {
    window.displayEvaluationResults = displayEvaluationResults;
    window.buildEvaluationHTML = buildEvaluationHTML;
    window.buildNodeContent = buildNodeContent;
    window.formatScore = formatScore;
    window.getScoreClass = getScoreClass;
    window.showNodeTab = showNodeTab;
    console.log('evaluation-display.js: All functions exported to window object');
    console.log('  - displayEvaluationResults:', typeof window.displayEvaluationResults);
    console.log('  - buildEvaluationHTML:', typeof window.buildEvaluationHTML);
}
