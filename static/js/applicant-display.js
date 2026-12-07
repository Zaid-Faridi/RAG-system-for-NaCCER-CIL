// Applicant Dashboard Display - Only shows Novelty and Financial Compliance

console.log('applicant-display.js: Script loaded');

// Use shared utility functions from evaluation-display.js if available
// Only define formatScore if it doesn't already exist (to avoid conflicts)
if (typeof window.formatScore === 'undefined') {
    window.formatScore = (score) => {
        if (score === undefined || score === null) return 'N/A';
        return (score * 100).toFixed(1) + '%';
    };
}
const formatScore = window.formatScore;

// Only define getScoreClass if it doesn't already exist (to avoid conflicts)
if (typeof window.getScoreClass === 'undefined') {
    window.getScoreClass = (score) => {
        if (score === undefined || score === null) return 'low';
        if (score >= 0.7) return 'high';
        if (score >= 0.4) return 'medium';
        return 'low';
    };
}
// Don't create a const binding - just use window.getScoreClass directly when needed

// Convert markdown-style formatting to HTML
function formatMarkdownToHTML(text) {
    if (!text) return '';
    
    // First, escape any existing HTML tags to prevent XSS
    const escapeHtml = (str) => {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    };
    
    // Escape the text first
    let escaped = escapeHtml(text);
    
    // Convert **text** to <strong>text</strong> (handle multiple occurrences)
    // This must come before single * processing
    escaped = escaped.replace(/\*\*([^*]+?)\*\*/g, '<strong>$1</strong>');
    
    // Convert standalone *text* to <em>text</em> (but not if part of ** or at start of line)
    // Don't convert * at the start of a line (likely bullet points) or when part of **
    escaped = escaped.replace(/(?<!^|\n|>|\*)\*([^*\n]+?)\*(?!\*)/g, '<em>$1</em>');
    
    return escaped;
}

// Derive domain and favicon for display
function getDomainFromUrl(url) {
    try {
        const u = new URL(url);
        return (u.hostname || '').replace(/^www\./, '');
    } catch (e) {
        return '';
    }
}

function getFaviconUrl(url) {
    const domain = getDomainFromUrl(url);
    return domain ? `https://www.google.com/s2/favicons?domain=${domain}&sz=32` : '';
}

function displayApplicantResults(data) {
    console.log('applicant-display.js: displayApplicantResults called with data:', data);
    const container = document.getElementById('evaluationResults');
    if (!container) return;
    
    container.innerHTML = buildApplicantHTML(data);
    container.style.display = 'block';
    
    // Add tab click handlers
    setTimeout(() => {
        container.querySelectorAll('.node-tab').forEach(tab => {
            tab.addEventListener('click', function() {
                showNodeTab(this.getAttribute('data-node'));
            });
        });
    }, 100);
}

function buildApplicantHTML(data) {
    const moduleScores = data.module_scores || {};
    
    // Applicant only sees: Novelty and Financial
    const novelty = moduleScores.novelty || {};
    let financial = moduleScores.financial || {};
    
    // Debug logging
    console.log('DEBUG buildApplicantHTML - financial before merge:', financial);
    console.log('DEBUG buildApplicantHTML - financial.score:', financial.score);
    console.log('DEBUG buildApplicantHTML - financial.details:', financial.details);
    
    // Merge details into financial object (similar to how novelty works)
    if (financial.details) {
        financial = { ...financial, ...financial.details };
    }
    
    // Debug after merge
    console.log('DEBUG buildApplicantHTML - financial after merge:', financial);
    console.log('DEBUG buildApplicantHTML - financial.score after merge:', financial.score);
    console.log('DEBUG buildApplicantHTML - financial.financial_score after merge:', financial.financial_score);
    console.log('DEBUG buildApplicantHTML - financial.budget_total after merge:', financial.budget_total);
    
    // Calculate applicant-specific final score (only novelty + financial) - 50-50 weightage
    const noveltyWeight = 0.50;
    const financialWeight = 0.50;
    const noveltyScore = novelty.score || novelty.novelty_score || 0;
    const financialScore = financial.score || financial.financial_score || financial.compliance_score || 0;
    console.log('DEBUG buildApplicantHTML - financialScore calculated:', financialScore);
    const applicantFinalScore = (noveltyScore * noveltyWeight) + (financialScore * financialWeight);
    
    return `
        <div class="card evaluation-results">
            <!-- Final Score Card -->
            <div class="score-card">
                <h3>Your Proposal Evaluation</h3>
                <div class="final-score">${formatScore(applicantFinalScore)}</div>
                <div class="recommendation">
                    <strong>Status:</strong> ${data.recommendation || 'Under Review'}
                </div>
                <div style="margin-top: 15px; font-size: 0.9em; opacity: 0.9;">
                    <p><strong>Evaluation Criteria:</strong></p>
                    <p>Novelty (50%) | Financial Compliance (50%)</p>
                </div>
            </div>
            
            <!-- Node Tabs - Applicant View (Only Novelty & Financial) -->
            <div class="node-tabs">
                <button class="node-tab active" data-node="novelty">
                    Novelty (50%) <span class="node-score ${window.getScoreClass(novelty.score || novelty.novelty_score)}">${formatScore(novelty.score || novelty.novelty_score)}</span>
                </button>
                <button class="node-tab" data-node="financial">
                    Financial Compliance <span class="node-score ${window.getScoreClass(financial.score || financial.financial_score)}">${formatScore(financial.score || financial.financial_score)}</span>
                </button>
            </div>
            
            ${buildNoveltyNodeContent(novelty, true)}
            ${buildFinancialNodeContent(financial, false)}
        </div>
    `;
}

function buildNoveltyNodeContent(nodeData, active) {
    const activeClass = active ? 'active' : '';
    const noveltyDetails = nodeData.details || nodeData;
    const similarDocsDetails = nodeData.similar_docs_details || nodeData.decision_data?.similar_docs_details || [];
    const similarDocIds = nodeData.similar_doc_ids || [];
    
    // Get max_similarity from multiple possible locations
    const maxSimilarity = nodeData.max_similarity || nodeData.decision_data?.max_similarity || 
                         (similarDocsDetails.length > 0 ? Math.max(...similarDocsDetails.map(d => d.similarity || 0)) : 0) || 0;
    
    // Extract decision data structure - check multiple possible locations
    const decisionData = nodeData.decision_data || noveltyDetails.decision_data || nodeData.details?.decision_data || {};
    const databaseMetrics = decisionData.database_metrics || nodeData.database_metrics || {};
    
    // Extract web search analysis - check multiple possible locations
    const webSearchAnalysis = nodeData.web_search_analysis || 
                              decisionData.web_search_analysis || 
                              noveltyDetails.web_search_analysis ||
                              nodeData.details?.web_search_analysis || 
                              {};
    
    // Check if web search was mentioned in LLM reasoning (fallback detection)
    const llmReasoning = nodeData.explanation || noveltyDetails.explanation || llmAnalysis.reasoning || '';
    const webSearchMentioned = llmReasoning.toLowerCase().includes('external search') || 
                               llmReasoning.toLowerCase().includes('web search') ||
                               llmReasoning.toLowerCase().includes('online search') ||
                               llmReasoning.toLowerCase().includes('internet search') ||
                               llmReasoning.toLowerCase().includes('searched the web') ||
                               llmReasoning.toLowerCase().includes('searched online');
    
    // Web search is ALWAYS enabled for novelty evaluation - show section always
    // If web search was mentioned but not in webSearchAnalysis, create a basic entry
    const effectiveWebSearch = {
        enabled: webSearchAnalysis.enabled !== undefined ? webSearchAnalysis.enabled : true, // Always enabled
        grounding_used: webSearchAnalysis.grounding_used !== undefined ? webSearchAnalysis.grounding_used : webSearchMentioned,
        citations_found: webSearchAnalysis.citations_found !== undefined ? webSearchAnalysis.citations_found : (webSearchMentioned ? -1 : 0),
        citations: webSearchAnalysis.citations || []
    };
    
    // If grounding was used but citations weren't extracted, assume web search happened
    if (effectiveWebSearch.grounding_used && effectiveWebSearch.citations_found === 0 && webSearchMentioned) {
        effectiveWebSearch.citations_found = -1; // Special value to indicate "searched but no citations extracted"
    }
    
    // Extract LLM analysis - CRITICAL: LLM analysis is the source of truth
    // Priority order: 1) Parse from llm_raw_response (most reliable), 2) decision_data.llm_analysis, 3) fallback
    let llmAnalysis = {};
    
    // Priority 1: ALWAYS parse from llm_raw_response first if available (this is the definitive source)
    // Check multiple possible locations for llm_raw_response
    const llmRawResponse = nodeData.llm_raw_response || noveltyDetails.llm_raw_response || decisionData.llm_raw_response;
    
    if (llmRawResponse) {
        try {
            let rawResponse;
            if (typeof llmRawResponse === 'string') {
                // Strip markdown code blocks if present (```json ... ``` or ``` ... ```)
                let cleanedResponse = llmRawResponse.trim();
                if (cleanedResponse.startsWith('```')) {
                    // Remove opening ```json or ```
                    cleanedResponse = cleanedResponse.replace(/^```(?:json)?\s*\n?/, '');
                    // Remove closing ```
                    cleanedResponse = cleanedResponse.replace(/\n?```\s*$/, '');
                }
                rawResponse = JSON.parse(cleanedResponse);
            } else {
                rawResponse = llmRawResponse;
            }
            if (rawResponse && typeof rawResponse === 'object') {
                // Extract all LLM fields from raw response - this is the authoritative source
                // The raw LLM response is the definitive source, use all its values directly
                llmAnalysis = {
                    novelty_score: rawResponse.novelty_score,
                    is_novel: rawResponse.is_novel,
                    is_duplicate: rawResponse.is_duplicate,
                    confidence: rawResponse.confidence,
                    reasoning: rawResponse.reasoning,
                    usps: rawResponse.usps,
                    national_importance: rawResponse.national_importance,
                    key_differences: rawResponse.key_differences,
                };
            }
        } catch (e) {
            console.warn('Could not parse llm_raw_response:', e);
        }
    }
    
    // Priority 2: If raw response was not found or incomplete, check decision_data.llm_analysis
    // Merge decision_data values to fill in any missing fields
    if (decisionData.llm_analysis) {
        llmAnalysis = { ...llmAnalysis, ...decisionData.llm_analysis };
    }
    
    // Get LLM-based final score and decision (LLM analysis is ALWAYS authoritative)
    // CRITICAL: Always prefer llmAnalysis values over root nodeData values
    const noveltyScore = (llmAnalysis.novelty_score !== undefined && llmAnalysis.novelty_score !== null) 
        ? llmAnalysis.novelty_score 
        : ((nodeData.score !== undefined && nodeData.score !== null)
            ? nodeData.score
            : (nodeData.novelty_score || 0));
    
    // For is_novel and is_duplicate, check in order: llmAnalysis -> decisionData.llm_analysis -> nodeData
    let llmIsNovel;
    if (llmAnalysis.is_novel !== undefined && llmAnalysis.is_novel !== null) {
        llmIsNovel = llmAnalysis.is_novel;
    } else if (decisionData.llm_analysis && decisionData.llm_analysis.is_novel !== undefined && decisionData.llm_analysis.is_novel !== null) {
        llmIsNovel = decisionData.llm_analysis.is_novel;
    } else {
        // Final fallback to root level values
        llmIsNovel = (nodeData.is_novel !== undefined && nodeData.is_novel !== null)
            ? nodeData.is_novel
            : (noveltyDetails.is_novel !== undefined ? noveltyDetails.is_novel : true);
    }
    
    let llmIsDuplicate;
    if (llmAnalysis.is_duplicate !== undefined && llmAnalysis.is_duplicate !== null) {
        llmIsDuplicate = llmAnalysis.is_duplicate;
    } else if (decisionData.llm_analysis && decisionData.llm_analysis.is_duplicate !== undefined && decisionData.llm_analysis.is_duplicate !== null) {
        llmIsDuplicate = decisionData.llm_analysis.is_duplicate;
    } else {
        llmIsDuplicate = (nodeData.is_duplicate !== undefined && nodeData.is_duplicate !== null)
            ? nodeData.is_duplicate
            : (noveltyDetails.is_duplicate || false);
    }
    
    const llmConfidence = (llmAnalysis.confidence !== undefined && llmAnalysis.confidence !== null)
        ? llmAnalysis.confidence
        : ((decisionData.llm_analysis && decisionData.llm_analysis.confidence !== undefined) 
            ? decisionData.llm_analysis.confidence
            : (nodeData.confidence || 0.8));
    
    // Database metrics for reference
    const databaseMaxSimilarity = databaseMetrics.max_similarity !== undefined ? databaseMetrics.max_similarity : maxSimilarity;
    
    // Use LLM decisions as final - alias for template consistency
    const llmNoveltyScore = noveltyScore;
    
    // Determine weightage - check if this is initial evaluation (50%) or final (15%)
    const isInitialEvaluation = nodeData.score !== undefined && nodeData.score < 1.0; // Heuristic
    const weightage = isInitialEvaluation ? '50%' : '15%';
    
    return `
        <div id="node-novelty" class="node-content ${activeClass}">
            <!-- Header Section -->
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;">
                <h3 style="margin: 0 0 10px 0; font-size: 1.5em;">Novelty Evaluation</h3>
                <div style="display: flex; align-items: center; gap: 20px; flex-wrap: wrap;">
                    <div>
                        <div style="font-size: 0.9em; opacity: 0.9;">Overall Score</div>
                        <div style="font-size: 2.5em; font-weight: bold;">${formatScore(llmNoveltyScore)}</div>
                    </div>
                    <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                        <div style="font-size: 0.9em; opacity: 0.9;">Status</div>
                        <div style="font-size: 1.5em; font-weight: bold;">
                            ${llmIsNovel ? 'Novel' : 'Duplicate'}
                        </div>
                    </div>
                    <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                        <div style="font-size: 0.9em; opacity: 0.9;">Confidence</div>
                        <div style="font-size: 1.5em; font-weight: bold;">${(llmConfidence * 100).toFixed(0)}%</div>
                    </div>
                </div>
                <div style="margin-top: 15px; font-size: 0.85em; opacity: 0.9;">
                    <strong>Weightage:</strong> ${weightage} of Final Score
                </div>
            </div>
            
            <!-- Database Matching Metrics (Compact) -->
            ${databaseMaxSimilarity > 0 ? `
                <div class="summary-box" style="background: #fff3cd; border-left: 4px solid #ffc107; margin-bottom: 20px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;">
                        <div>
                            <h5 style="margin: 0 0 5px 0; color: #856404; font-size: 1em;">Database Similarity Metrics</h5>
                            <div style="display: flex; gap: 20px; flex-wrap: wrap; font-size: 0.9em;">
                                <span><strong>Max Similarity:</strong> ${(databaseMaxSimilarity * 100).toFixed(1)}%</span>
                                ${databaseMetrics.overall_similarity !== undefined ? `<span><strong>Overall:</strong> ${(databaseMetrics.overall_similarity * 100).toFixed(1)}%</span>` : ''}
                                <span><strong>Similar Docs:</strong> ${databaseMetrics.similar_docs_count || similarDocIds.length || 0}</span>
                            </div>
                        </div>
                        <div style="font-size: 0.85em; color: #856404; font-style: italic;">
                            (Reference only - Final decision by LLM)
                        </div>
                    </div>
                </div>
            ` : ''}
            
            <!-- Web Search Results - Simple Section (ALWAYS SHOW) -->
            ${(() => {
                const webSearchLinks = nodeData.web_search_links || 
                                      decisionData.web_search_links || 
                                      noveltyDetails.web_search_links || 
                                      nodeData.details?.web_search_links || 
                                      effectiveWebSearch.top_links || 
                                      [];
                const webLinksSummary = nodeData.web_links_summary || 
                                        decisionData.web_links_summary || 
                                        noveltyDetails.web_links_summary || 
                                        nodeData.details?.web_links_summary || 
                                        [];
                return `
                    <div class="summary-box" style="background: #f8f9fa; border-left: 4px solid #0066cc; margin-bottom: 20px; padding: 20px;">
                        <h5 style="margin: 0 0 15px 0; color: #004085; font-size: 1.2em; font-weight: 600;">Web Search Results</h5>
                        ${webLinksSummary && webLinksSummary.length > 0 ? `
                            <details open style="margin-bottom: 12px;">
                                <summary style="cursor: pointer; color: #0066cc; font-weight: 600; font-size: 0.95em;">Top 3 matched links (LLM summarized)</summary>
                                <div style="margin-top: 10px; display: grid; gap: 10px;">
                                    ${webLinksSummary.slice(0,3).map((item, idx) => {
                                        const url = item.url || '';
                                        const title = item.title || 'Web result';
                                        const why = item.why_relevant || '';
                                        const bullets = Array.isArray(item.match_summary) ? item.match_summary : [];
                                        const domain = getDomainFromUrl(url);
                                        const favicon = getFaviconUrl(url);
                                        return `
                                            <div style="background: white; border: 1px solid #e0e0e0; border-radius: 6px; padding: 10px;">
                                                <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 6px; font-weight: 600; color: #003d80;">
                                                    <span style="background: #e8f1ff; color: #004085; border-radius: 4px; padding: 2px 6px; font-size: 0.8em;">${idx + 1}</span>
                                                    ${favicon ? `<img src="${favicon}" alt="${domain}" style="width: 18px; height: 18px; border-radius: 4px;">` : ''}
                                                    <div style="display: flex; flex-direction: column; gap: 2px;">
                                                        <a href="${url}" target="_blank" rel="noopener noreferrer" style="color: #004085; text-decoration: none;">${title}</a>
                                                        ${domain ? `<span style="font-size: 0.8em; color: #555;">${domain}</span>` : ''}
                                                    </div>
                                                </div>
                                                ${why ? `<div style="font-size: 0.9em; color: #444; margin-bottom: 6px;">${why}</div>` : ''}
                                                ${bullets && bullets.length > 0 ? `
                                                    <ul style="margin: 0; padding-left: 18px; color: #333; font-size: 0.9em;">
                                                        ${bullets.slice(0,3).map(line => `<li>${line}</li>`).join('')}
                                                    </ul>
                                                ` : ''}
                                            </div>
                                        `;
                                    }).join('')}
                                </div>
                            </details>
                        ` : ''}
                        ${webSearchLinks.length > 0 ? `
                            <ul style="margin: 0; padding-left: 20px; list-style-type: disc;">
                                ${webSearchLinks.map(link => {
                                    const url = link.url || link.link || '';
                                    const title = link.title || '';
                                    const why = link.why_relevant || '';
                                    const domain = getDomainFromUrl(url);
                                    const favicon = getFaviconUrl(url);
                                    const displayText = title || why || url;
                                    return `<li style="margin-bottom: 12px; line-height: 1.6;">
                                        <div style="display: flex; align-items: center; gap: 8px;">
                                            ${favicon ? `<img src="${favicon}" alt="${domain}" style="width: 16px; height: 16px; border-radius: 3px;">` : ''}
                                            <div style="display: flex; flex-direction: column; gap: 2px;">
                                                <a href="${url}" target="_blank" rel="noopener noreferrer" style="color: #0066cc; text-decoration: none; font-weight: 500; font-size: 0.95em;">
                                                    ${displayText}
                                                </a>
                                                ${domain ? `<span style="font-size: 0.8em; color: #666;">${domain}</span>` : ''}
                                            </div>
                                        </div>
                                    </li>`;
                                }).join('')}
                            </ul>
                        ` : `
                            <p style="margin: 0; color: #666; font-style: italic;">No web search links available yet.</p>
                        `}
                    </div>
                `;
            })()}
            
            <!-- Similar Documents (Compact) -->
            ${similarDocsDetails && similarDocsDetails.length > 0 ? `
                <div class="summary-box" style="margin-bottom: 20px;">
                    <h4 style="margin-top: 0; color: #333; border-bottom: 2px solid #667eea; padding-bottom: 8px;">
                        Similar Documents Found (${similarDocsDetails.length})
                    </h4>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 12px; margin-top: 15px;">
                        ${similarDocsDetails.slice(0, 5).map((doc, idx) => {
                            const similarityPercent = (doc.similarity_percent || (doc.similarity * 100)).toFixed(1);
                            return `
                            <div style="padding: 12px; background: white; border-radius: 6px; border-left: 4px solid ${doc.similarity > 0.9 ? '#dc3545' : doc.similarity > 0.7 ? '#ffc107' : '#28a745'}; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                                <div style="display: flex; justify-content: space-between; align-items: start; margin-bottom: 8px;">
                                    <div>
                                        <div style="font-size: 0.85em; color: #666; margin-bottom: 4px;">Document ${idx + 1}</div>
                                        <div style="font-size: 1.1em; font-weight: bold; color: ${doc.similarity > 0.9 ? '#dc3545' : doc.similarity > 0.7 ? '#ffc107' : '#28a745'};">
                                            ${similarityPercent}% similar
                                        </div>
                                    </div>
                                    <code style="background: #e9ecef; padding: 2px 6px; border-radius: 3px; font-size: 0.75em;">${doc.doc_id.substring(0, 12)}...</code>
                                </div>
                                ${doc.file_name ? `
                                    <div style="font-size: 0.85em; color: #666; margin-top: 8px; padding-top: 8px; border-top: 1px solid #eee;">
                                        <strong>File:</strong> ${doc.file_name.length > 50 ? doc.file_name.substring(0, 50) + '...' : doc.file_name}
                                    </div>
                                ` : ''}
                            </div>
                        `;
                        }).join('')}
                    </div>
                    ${similarDocsDetails.length > 5 ? `
                        <div style="margin-top: 10px; font-size: 0.9em; color: #666; text-align: center;">
                            ... and ${similarDocsDetails.length - 5} more document(s)
                        </div>
                    ` : ''}
                </div>
            ` : similarDocIds && similarDocIds.length > 0 ? `
                <div class="summary-box" style="margin-bottom: 20px;">
                    <h4 style="margin-top: 0; color: #333;">Similar Documents Found (${similarDocIds.length})</h4>
                    <div style="display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px;">
                        ${similarDocIds.slice(0, 10).map(docId => `
                            <code style="background: #e9ecef; padding: 4px 8px; border-radius: 3px; font-size: 0.85em;">${docId}</code>
                        `).join('')}
                        ${similarDocIds.length > 10 ? `<span style="color: #666;">... and ${similarDocIds.length - 10} more</span>` : ''}
                    </div>
                </div>
            ` : `
                <div class="summary-box" style="margin-bottom: 20px; background: #d4edda; border-left: 4px solid #28a745;">
                    <h4 style="margin-top: 0; color: #155724;">Similar Documents</h4>
                    <p style="color: #155724; margin: 0;">No similar documents found. This proposal appears to be unique.</p>
                </div>
            `}
            
            <!-- LLM Analysis Section -->
            <div class="summary-box" style="background: #f0f8ff; border-left: 4px solid #0066cc; margin-bottom: 20px;">
                <h4 style="margin: 0 0 15px 0; color: #004085; border-bottom: 2px solid #0066cc; padding-bottom: 8px;">
                     LLM Analysis & Justification
                </h4>
                
                ${llmAnalysis.usps && llmAnalysis.usps.length > 0 ? `
                    <div style="margin-bottom: 20px;">
                        <h5 style="margin: 0 0 10px 0; color: #004085; font-size: 1.05em;">Unique Selling Points (USPs)</h5>
                        <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
                            ${llmAnalysis.usps.map(usp => `<li style="margin-bottom: 8px; color: #333;">${usp}</li>`).join('')}
                        </ul>
                    </div>
                ` : ''}
                
                ${llmAnalysis.national_importance ? `
                    <div style="margin-bottom: 20px; padding: 15px; background: white; border-radius: 6px; border-left: 3px solid #28a745;">
                        <h5 style="margin: 0 0 10px 0; color: #155724; font-size: 1.05em;">🇮 National Importance</h5>
                        <p style="margin: 0; line-height: 1.7; color: #333;">${llmAnalysis.national_importance}</p>
                    </div>
                ` : ''}
                
                ${llmAnalysis.key_differences && llmAnalysis.key_differences.length > 0 ? `
                    <div style="margin-bottom: 20px;">
                        <h5 style="margin: 0 0 10px 0; color: #004085; font-size: 1.05em;">Key Differences from Similar Proposals</h5>
                        <ul style="margin: 0; padding-left: 20px; line-height: 1.8;">
                            ${llmAnalysis.key_differences.map(diff => `<li style="margin-bottom: 8px; color: #333;">${diff}</li>`).join('')}
                        </ul>
                    </div>
                ` : ''}
                
                ${(nodeData.explanation || noveltyDetails.explanation || llmAnalysis.reasoning) ? `
                    <div style="margin-bottom: 15px; padding: 15px; background: white; border-radius: 6px;">
                        <h5 style="margin: 0 0 10px 0; color: #004085; font-size: 1.05em;">Detailed Reasoning</h5>
                        <div style="line-height: 1.7; color: #333;">
                            ${(nodeData.explanation || noveltyDetails.explanation || llmAnalysis.reasoning || '').split('\n').map(para => para.trim()).filter(para => para.length > 0 && !para.includes('[DATABASE MATCHING METRICS')).map(para => `<p style="margin-bottom: 10px;">${formatMarkdownToHTML(para)}</p>`).join('')}
                        </div>
                    </div>
                ` : ''}
                
                <div style="margin-top: 15px; padding-top: 15px; border-top: 1px solid #dee2e6; font-size: 0.9em; color: #666;">
                    <em><strong>Evaluation Criteria:</strong> USP(s) of the technology | National importance | Uniqueness compared to similar proposals</em>
                </div>
            </div>
            
            ${buildDecisionDataSection(nodeData)}
        </div>
    `;
}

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
                        ${decisionData.similar_docs_count !== undefined ? `
                            <div style="margin-left: 10px; margin-bottom: 10px;">
                                <strong>Similar Documents Found:</strong> ${decisionData.similar_docs_count}
                            </div>
                        ` : ''}
                        
                        ${decisionData.max_similarity !== undefined ? `
                            <div style="margin-left: 10px; margin-bottom: 10px;">
                                <strong>Max Similarity:</strong> ${(decisionData.max_similarity * 100).toFixed(1)}%
                            </div>
                        ` : ''}
                        
                        ${decisionData.similar_docs_details && decisionData.similar_docs_details.length > 0 ? `
                            <div style="margin-left: 10px; margin-top: 10px;">
                                <strong>Similar Documents Details:</strong>
                                <details style="margin-top: 5px;">
                                    <summary style="cursor: pointer; color: #0066cc; font-size: 0.9em;">View ${decisionData.similar_docs_details.length} similar document(s) details</summary>
                                    <pre style="white-space: pre-wrap; font-size: 0.8em; margin-top: 5px; background: #fff; padding: 10px; border-radius: 3px; max-height: 300px; overflow-y: auto; border: 1px solid #ddd;">${JSON.stringify(decisionData.similar_docs_details, null, 2)}</pre>
                                </details>
                            </div>
                        ` : ''}
                        
                        ${decisionData.sections_compared && decisionData.sections_compared.length > 0 ? `
                            <div style="margin-left: 10px; margin-top: 10px;">
                                <strong>Sections Compared:</strong> ${decisionData.sections_compared.join(', ')}
                            </div>
                        ` : ''}
                        
                        ${decisionData.section_6_found ? `
                            <div style="margin-left: 10px; margin-top: 10px;">
                                <strong>Section 6 (Justification) Found:</strong> Yes
                                ${decisionData.section_6_preview ? `
                                    <details style="margin-top: 5px;">
                                        <summary style="cursor: pointer; color: #0066cc;">View Section 6 Preview</summary>
                                        <pre style="white-space: pre-wrap; font-size: 0.85em; margin-top: 5px; background: #fff; padding: 10px; border-radius: 3px; max-height: 200px; overflow-y: auto;">${decisionData.section_6_preview}</pre>
                                    </details>
                                ` : ''}
                            </div>
                        ` : ''}
                        
                        ${decisionData.proposal_text_preview ? `
                            <div style="margin-left: 10px; margin-top: 10px;">
                                <strong>Proposal Text Preview:</strong>
                                <details style="margin-top: 5px;">
                                    <summary style="cursor: pointer; color: #0066cc;">View Text Preview</summary>
                                    <pre style="white-space: pre-wrap; font-size: 0.85em; margin-top: 5px; background: #fff; padding: 10px; border-radius: 3px; max-height: 200px; overflow-y: auto;">${decisionData.proposal_text_preview}</pre>
                                </details>
                            </div>
                        ` : ''}
                    </div>
                ` : ''}
                
                ${llmRawResponse ? `
                    <div style="margin-top: 15px;">
                        <h5 style="margin-bottom: 10px;">🤖 Raw LLM Response:</h5>
                        <details>
                            <summary style="cursor: pointer; color: #0066cc;">View Raw Response</summary>
                            <pre style="white-space: pre-wrap; font-size: 0.85em; margin-top: 5px; background: #f9f9f9; padding: 15px; border-radius: 5px; max-height: 400px; overflow-y: auto; border: 1px solid #ddd;">${typeof llmRawResponse === 'string' ? llmRawResponse.substring(0, 5000) : JSON.stringify(llmRawResponse, null, 2).substring(0, 5000)}${(typeof llmRawResponse === 'string' ? llmRawResponse.length : JSON.stringify(llmRawResponse).length) > 5000 ? '\n... (truncated)' : ''}</pre>
                        </details>
                    </div>
                ` : ''}
            </details>
        </div>
    `;
}

function buildFinancialNodeContent(nodeData, active) {
    const activeClass = active ? 'active' : '';
    // If details are already merged (from buildApplicantHTML), use nodeData directly
    // Otherwise, extract from details
    const financial = nodeData.details ? { ...nodeData, ...nodeData.details } : nodeData;
    
    // Debug logging
    console.log('DEBUG buildFinancialNodeContent - nodeData:', nodeData);
    console.log('DEBUG buildFinancialNodeContent - financial after processing:', financial);
    console.log('DEBUG buildFinancialNodeContent - financial.score:', financial.score);
    console.log('DEBUG buildFinancialNodeContent - financial.financial_score:', financial.financial_score);
    console.log('DEBUG buildFinancialNodeContent - financial.budget_total:', financial.budget_total);
    
    const sectionsProcessed = financial.sections_processed || {};
    const sectionDetails = sectionsProcessed.section_details || {};
    const budgetReasonableness = financial.budget_reasonableness || {};
    const financialFeasibility = financial.financial_feasibility || {};
    const violations = financial.rule_violations || financial.violations || [];
    const complianceChecks = financial.compliance_checks || {};
    const financialData = financial.decision_data?.financial_data || financial.financial_data || {};
    
    // Get compliance score - check multiple possible locations
    const complianceScore = financial.compliance_score || financial.financial_score || financial.score || nodeData.score || 0;
    console.log('DEBUG buildFinancialNodeContent - complianceScore calculated:', complianceScore);
    
    // Determine compliance status display
    const complianceStatus = financial.compliance_status || 'Under Review';
    const complianceStatusIcon = '';
    const complianceStatusText = complianceStatus === 'compliant' ? 'Compliant' : complianceStatus === 'non-compliant' ? 'Non-Compliant' : 'Under Review';
    
    // Get financial compatibility for display
    const financialCompatibility = financial.financial_compatibility || 'Needs Review';
    
    return `
        <div id="node-financial" class="node-content ${activeClass}">
            <!-- Header Section -->
            <div style="background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;">
                <h3 style="margin: 0 0 10px 0; font-size: 1.5em;">Financial Compliance Evaluation</h3>
                <div style="display: flex; align-items: center; gap: 20px; flex-wrap: wrap;">
                    <div>
                        <div style="font-size: 0.9em; opacity: 0.9;">Overall Score</div>
                        <div style="font-size: 2.5em; font-weight: bold;">${formatScore(complianceScore)}</div>
                    </div>
                    <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                        <div style="font-size: 0.9em; opacity: 0.9;">Compliance Status</div>
                        <div style="font-size: 1.5em; font-weight: bold;">
                            ${complianceStatusIcon} ${complianceStatusText}
                        </div>
                    </div>
                    <div style="border-left: 2px solid rgba(255,255,255,0.3); padding-left: 20px;">
                        <div style="font-size: 0.9em; opacity: 0.9;">Budget Total</div>
                        <div style="font-size: 1.5em; font-weight: bold;">₹${(financial.budget_total || 0).toLocaleString()}L</div>
                    </div>
                </div>
                <div style="margin-top: 15px; font-size: 0.85em; opacity: 0.9;">
                    <strong>Weightage:</strong> 50% of Final Score
                </div>
            </div>
            
            <!-- Violations (like Similar Documents for Novelty) -->
            ${violations && violations.length > 0 ? `
                <div class="summary-box">
                    <strong>🚨 Compliance Violations Found (${violations.length}):</strong>
                    <div style="margin-top: 10px;">
                        ${violations.map((violation, idx) => {
                            const severity = violation.severity || violation.rule_name || 'medium';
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
                                ${violation.citation && violation.citation.length > 0 ? `
                                    <p style="margin: 3px 0; font-size: 0.85em; color: #999;">
                                        <strong>Citation:</strong> ${violation.citation.join(', ')}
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
            
            <!-- Budget Reasonableness -->
            ${budgetReasonableness ? `
                <div class="summary-box">
                    <strong>Budget Reasonableness:</strong>
                    <p>Score: ${formatScore(budgetReasonableness.score)}</p>
                    <p><strong>Status:</strong> ${budgetReasonableness.is_appropriate !== undefined ? (budgetReasonableness.is_appropriate ? 'Appropriate' : 'Needs Review') : 'Under Review'}</p>
                    <p>${budgetReasonableness.assessment || 'Budget reasonableness assessment in progress.'}</p>
                </div>
            ` : ''}
            
            <!-- Financial Feasibility -->
            ${financialFeasibility ? `
                <div class="summary-box">
                    <strong>Financial Feasibility:</strong>
                    <p>Score: ${formatScore(financialFeasibility.score)}</p>
                    <p>${financialFeasibility.assessment || 'Financial feasibility assessment in progress.'}</p>
                    ${financialFeasibility.risks && financialFeasibility.risks.length > 0 ? `
                        <p><strong>Risks:</strong></p>
                        <ul style="margin-left: 20px;">
                            ${financialFeasibility.risks.map(r => `<li>${r}</li>`).join('')}
                        </ul>
                    ` : ''}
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
            
            ${buildDecisionDataSection(nodeData)}
        </div>
    `;
}

function showNodeTab(nodeName) {
    // Hide all node contents
    document.querySelectorAll('.node-content').forEach(content => {
        content.classList.remove('active');
    });
    
    // Remove active class from all tabs
    document.querySelectorAll('.node-tab').forEach(tab => {
        tab.classList.remove('active');
    });
    
    // Show selected node content
    const selectedContent = document.getElementById(`node-${nodeName}`);
    if (selectedContent) {
        selectedContent.classList.add('active');
    }
    
    // Add active class to selected tab
    const selectedTab = document.querySelector(`.node-tab[data-node="${nodeName}"]`);
    if (selectedTab) {
        selectedTab.classList.add('active');
    }
}

// Make functions globally available
window.displayApplicantResults = displayApplicantResults;
window.displayApplicantResults = displayApplicantResults; // Main function
window.displayApplicantEvaluationResults = displayApplicantResults; // Alias for compatibility
window.showNodeTab = showNodeTab;
window.formatScore = formatScore;
window.getScoreClass = getScoreClass;
window.buildDecisionDataSection = buildDecisionDataSection;

