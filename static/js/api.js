// Shared API configuration and utilities
const API_BASE = 'http://localhost:8000';
const AUTH_TOKEN = 'Bearer test-token'; // Mock token for testing

// Make API_BASE available globally
if (typeof window !== 'undefined') {
    window.API_BASE = API_BASE;
    window.AUTH_TOKEN = AUTH_TOKEN;
}

// Helper function for API calls
async function apiCall(endpoint, method = 'GET', body = null) {
    const options = {
        method,
        headers: {
            'Content-Type': 'application/json',
            'Authorization': AUTH_TOKEN
        }
    };
    
    if (body) {
        options.body = JSON.stringify(body);
    }
    
    const response = await fetch(`${API_BASE}${endpoint}`, options);
    
    // Check if response is JSON before parsing
    const contentType = response.headers.get('content-type');
    let data;
    if (contentType && contentType.includes('application/json')) {
        data = await response.json();
    } else {
        const text = await response.text();
        console.error('Non-JSON response from', endpoint, ':', text);
        throw new Error(`Server returned non-JSON response: ${text}`);
    }
    
    if (!response.ok) {
        console.error(`API request failed for ${endpoint}:`, response.status, data);
        throw new Error(data.detail || data.message || `API request failed with status ${response.status}`);
    }
    
    return data;
}

// Health check
async function checkHealth() {
    try {
        const response = await fetch(`${API_BASE}/health`);
        const data = await response.json();
        return data.status === 'healthy';
    } catch (error) {
        return false;
    }
}

// Upload and parse document
async function uploadAndParse(file, fileName, projectId = null, collectionId = null, tags = null, issuingAuthorityName = null, pdfType = 'regular') {
    // Validate file exists
    if (!file) {
        throw new Error('No file provided');
    }
    
    console.log('uploadAndParse: Preparing FormData');
    console.log('File:', file.name, 'Size:', file.size, 'Type:', file.type, 'PDF Type:', pdfType);
    
    // Use FormData for file upload
    // Always send all fields (even if empty) to avoid FastAPI validation errors
    const formData = new FormData();
    formData.append('file', file, fileName || file.name);
    formData.append('file_name', fileName || file.name || 'proposal.pdf');
    formData.append('issuing_authority_name', issuingAuthorityName || '');
    formData.append('project_id', projectId || '');
    formData.append('collection_id', collectionId || '');
    formData.append('tags', tags ? JSON.stringify(tags) : '');
    formData.append('pdf_type', pdfType || 'regular');
    
    // Debug: Log FormData contents
    console.log('FormData entries:');
    for (let pair of formData.entries()) {
        console.log(pair[0], ':', pair[1]);
    }
    
    const options = {
        method: 'POST',
        headers: {
            'Authorization': AUTH_TOKEN
            // Don't set Content-Type - browser will set it with boundary for FormData
        },
        body: formData
    };
    
    console.log('Sending request to:', `${API_BASE}/api/v1/proposals/upload`);
    
    const response = await fetch(`${API_BASE}/api/v1/proposals/upload`, options);
    
    // Check if response is JSON before parsing
    const contentType = response.headers.get('content-type');
    let data;
    if (contentType && contentType.includes('application/json')) {
        data = await response.json();
    } else {
        const text = await response.text();
        console.error('Non-JSON response:', text);
        throw new Error(`Server error: ${text}`);
    }
    
    if (!response.ok) {
        console.error('Upload failed:', data);
        throw new Error(data.detail || data.message || JSON.stringify(data) || 'API request failed');
    }
    
    return data;
}

// Get parser output
async function getParserOutput(docId) {
    return await apiCall(`/api/v1/approvals/parser-output/${docId}`);
}

// Get parsed document (for viewing)
async function getParsedDocument(docId) {
    return await apiCall(`/api/v1/proposals/parsed-document/${docId}`);
}

// Submit proposal manually
async function submitProposal(docId) {
    return await apiCall(`/api/v1/proposals/submit`, 'POST', {
        doc_id: docId
    });
}

// Ensure functions are available globally
if (typeof window !== 'undefined') {
    window.getParsedDocument = getParsedDocument;
    window.submitProposal = submitProposal;
}

// Get approval status
async function getApprovalStatus(docId) {
    return await apiCall(`/api/v1/approvals/status/${docId}`);
}

// Approve document
async function approveDocument(docId, reason = null) {
    return await apiCall(`/api/v1/approvals/approve/${docId}`, 'POST', {
        approved: true,
        reason: reason
    });
}

// Reject document
async function rejectDocument(docId, reason = null) {
    return await apiCall(`/api/v1/approvals/approve/${docId}`, 'POST', {
        approved: false,
        reason: reason
    });
}

// Evaluate proposal
async function evaluateProposal(proposalId, proposalText, proposalChunks, metadata, fileHash, evaluationType = "full") {
    return await apiCall(`/api/v1/proposals/${proposalId}/evaluate`, 'POST', {
        proposal_id: proposalId,
        proposal_text: proposalText,
        proposal_chunks: proposalChunks,
        metadata: metadata,
        file_hash: fileHash,
        evaluation_type: evaluationType  // "applicant" for applicant dashboard, "full" for reviewer
    });
}

// Get evaluation results
async function getEvaluationResults(proposalId) {
    return await apiCall(`/api/v1/proposals/${proposalId}/results`);
}

// Get reviewer evaluation results (fetches stored results, doesn't re-run)
async function getReviewerEvaluationResults(docId) {
    return await apiCall(`/api/v1/reviewer/proposals/${docId}/evaluation`);
}

// Ensure getReviewerEvaluationResults is available globally
if (typeof window !== 'undefined') {
    window.getReviewerEvaluationResults = getReviewerEvaluationResults;
}

// Get dashboard stats
async function getDashboardStats() {
    return await apiCall('/api/v1/reviewer/dashboard/overview');
}

// Reviewer dashboard API functions
async function listProposals(status = null, sortBy = 'final_score', sortOrder = 'desc', limit = 100, offset = 0) {
    const params = new URLSearchParams({
        sort_by: sortBy,
        sort_order: sortOrder,
        limit: limit.toString(),
        offset: offset.toString()
    });
    if (status) {
        params.append('status', status);
    }
    return await apiCall(`/api/v1/reviewer/proposals?${params.toString()}`);
}

async function updateProposalStatus(docId, status, reviewerReasoning = null) {
    return await apiCall(`/api/v1/reviewer/proposals/${docId}/status`, 'POST', {
        status: status,
        reviewer_reasoning: reviewerReasoning
    });
}

async function exportProposal(docId, includeAnalysis = true) {
    // Export returns a ZIP file, so we need to handle it as a blob
    const response = await fetch(`${API_BASE}/api/v1/reviewer/proposals/${docId}/export?include_analysis=${includeAnalysis}`, {
        method: 'GET',
        headers: {
            'Authorization': AUTH_TOKEN
        }
    });
    
    if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Export failed' }));
        throw new Error(errorData.detail || errorData.message || `Export failed with status ${response.status}`);
    }
    
    // Return the blob for download
    return await response.blob();
}

async function deleteProposal(docId) {
    return await apiCall(`/api/v1/reviewer/proposals/${docId}`, 'DELETE');
}

// Utility functions
function showResult(elementId, data, isError = false) {
    const resultEl = document.getElementById(elementId);
    if (!resultEl) return;
    
    resultEl.className = `result show ${isError ? 'error' : 'success'}`;
    
    if (typeof data === 'object') {
        // Format upload/parse results nicely
        if (data.message && (data.doc_id || data.submission_id)) {
            let html = `<div style="margin-bottom: 12px;"><strong>${isError ? 'Error' : 'Success'}</strong></div>`;
            html += `<div style="margin-bottom: 10px; font-size: 1em;">${data.message}</div>`;
            
            if (data.submission_id) {
                html += `<div style="margin-top: 12px; padding: 10px; background: #f8f9fa; border-radius: 5px; border-left: 3px solid #667eea;">`;
                html += `<div style="font-size: 0.85em; color: #666; margin-bottom: 4px;">Submission ID:</div>`;
                html += `<div style="font-family: monospace; font-weight: bold; color: #667eea; font-size: 1em;">${data.submission_id}</div>`;
                html += `</div>`;
            }
            
            if (data.doc_id) {
                html += `<div style="margin-top: 8px; padding: 10px; background: #f8f9fa; border-radius: 5px; border-left: 3px solid #28a745;">`;
                html += `<div style="font-size: 0.85em; color: #666; margin-bottom: 4px;">Document ID:</div>`;
                html += `<div style="font-family: monospace; font-weight: bold; color: #28a745; font-size: 0.9em; word-break: break-all;">${data.doc_id}</div>`;
                html += `</div>`;
            }
            
            if (data.status) {
                const formattedStatus = data.status.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                html += `<div style="margin-top: 8px; font-size: 0.85em; color: #666;">`;
                html += `Status: <span style="font-weight: 600; color: #667eea;">${formattedStatus}</span>`;
                html += `</div>`;
            }
            
            resultEl.innerHTML = html;
        } else {
            // Fallback to JSON for other objects
            resultEl.innerHTML = `
                <strong>${isError ? 'Error' : 'Success'}</strong>
                <pre>${JSON.stringify(data, null, 2)}</pre>
            `;
        }
    } else {
        resultEl.innerHTML = `<strong>${isError ? 'Error' : 'Success'}</strong><p>${data}</p>`;
    }
}

function showLoading(button, text = 'Loading...') {
    button.disabled = true;
    button.innerHTML = `${text} <span class="loading"></span>`;
}

function hideLoading(button, originalText) {
    button.disabled = false;
    button.innerHTML = originalText;
}

// Store current document ID in sessionStorage
function setCurrentDocId(docId) {
    sessionStorage.setItem('currentDocId', docId);
}

function getCurrentDocId() {
    return sessionStorage.getItem('currentDocId');
}

function clearCurrentDocId() {
    sessionStorage.removeItem('currentDocId');
}

