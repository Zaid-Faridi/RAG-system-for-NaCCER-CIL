// Reviewer Dashboard JavaScript Functions

// Open export modal
function openExportModal(docId) {
    document.getElementById('exportModalDocId').value = docId;
    document.getElementById('exportModal').classList.add('active');
}

// Close export modal
function closeExportModal() {
    const modal = document.getElementById('exportModal');
    const content = modal.querySelector('.status-modal-content');
    if (content) {
        content.style.animation = 'slideUp 0.3s ease reverse';
    }
    modal.style.opacity = '0';
    setTimeout(() => {
        modal.classList.remove('active');
        if (content) {
            content.style.animation = '';
        }
        modal.style.opacity = '';
    }, 300);
}

// Download Original PDF from modal
async function downloadOriginalPdfFromModal() {
    const docId = document.getElementById('exportModalDocId').value;
    if (!docId) {
        alert('Error: No document ID found');
        return;
    }
    
    // Close the modal first
    closeExportModal();
    
    try {
        // Fetch the ZIP file which contains the original PDF
        const zipBlob = await exportProposal(docId, true);
        
        if (!zipBlob) {
            alert('Error: Could not retrieve the proposal file.');
            return;
        }
        
        // Extract and download the PDF from the ZIP
        const existingZip = await JSZip.loadAsync(zipBlob);
        let pdfFound = false;
        
        for (const [filename, file] of Object.entries(existingZip.files)) {
            if (!file.dir && (filename.endsWith('.pdf') || filename.toLowerCase().includes('proposal'))) {
                const content = await file.async('blob');
                const url = URL.createObjectURL(content);
                const link = document.createElement('a');
                link.href = url;
                // Use original filename or create a default one
                const pdfFilename = filename.endsWith('.pdf') ? filename : `proposal_${docId.substring(0, 8)}.pdf`;
                link.download = pdfFilename;
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                URL.revokeObjectURL(url);
                pdfFound = true;
                break;
            }
        }
        
        if (!pdfFound) {
            alert('Error: PDF file not found in the proposal archive.');
        }
    } catch (error) {
        alert(`Error downloading original PDF: ${error.message}`);
        console.error('Error downloading original PDF:', error);
    }
}

// Export proposal and analysis (opens modal - kept for backward compatibility)
async function exportProposalData(docId) {
    openExportModal(docId);
}

// Create evaluation PDF from HTML content
async function createEvaluationPdf(docId, evaluationData, parserOutput) {
    // Create a container for PDF generation - positioned off-screen but fully rendered
    const pdfContainer = document.createElement('div');
    pdfContainer.id = 'pdf-export-container';
    pdfContainer.style.position = 'absolute';
    pdfContainer.style.left = '-10000px';
    pdfContainer.style.top = '0';
    pdfContainer.style.width = '210mm';
    pdfContainer.style.minHeight = '297mm';
    pdfContainer.style.backgroundColor = 'white';
    pdfContainer.style.color = '#333';
    pdfContainer.style.visibility = 'visible';
    pdfContainer.style.display = 'block';
    document.body.appendChild(pdfContainer);
    
    try {
        // Build complete HTML content for PDF with inline styles
        let htmlContent = buildEvaluationPdfHtml(docId, evaluationData, parserOutput);
        pdfContainer.innerHTML = htmlContent;
        
        // Force a reflow to ensure content is rendered
        pdfContainer.offsetHeight;
        
        // Wait for any dynamic content
        await new Promise(resolve => setTimeout(resolve, 1500));
        
        // Check if container has content
        if (!pdfContainer.innerHTML || pdfContainer.innerHTML.trim().length < 100) {
            throw new Error('PDF container is empty or has insufficient content');
        }
        
        // Configure html2pdf options
        const opt = {
            margin: [10, 10, 10, 10],
            filename: `evaluation_${docId.substring(0, 8)}.pdf`,
            image: { type: 'jpeg', quality: 0.95 },
            html2canvas: { 
                scale: 2,
                useCORS: true,
                logging: false,
                letterRendering: true,
                backgroundColor: '#ffffff',
                width: pdfContainer.scrollWidth,
                height: pdfContainer.scrollHeight,
                windowWidth: pdfContainer.scrollWidth,
                windowHeight: pdfContainer.scrollHeight
            },
            jsPDF: { 
                unit: 'mm', 
                format: 'a4', 
                orientation: 'portrait',
                compress: true
            },
            pagebreak: { mode: ['avoid-all', 'css', 'legacy'] }
        };
        
        // Generate PDF
        const pdfBlob = await html2pdf().set(opt).from(pdfContainer).outputPdf('blob');
        
        // Cleanup
        document.body.removeChild(pdfContainer);
        
        return pdfBlob;
    } catch (error) {
        console.error('Error creating evaluation PDF:', error);
        // Cleanup on error
        if (pdfContainer && pdfContainer.parentNode) {
            document.body.removeChild(pdfContainer);
        }
        throw error;
    }
}

// Build HTML content for evaluation PDF
function buildEvaluationPdfHtml(docId, evaluationData, parserOutput) {
    const moduleScores = evaluationData.module_scores || {};
    const finalScore = ((evaluationData.final_score || 0) * 100).toFixed(1);
    const recommendation = evaluationData.recommendation || 'N/A';
    
    // Helper to get node data
    function getNodeData(nodeName) {
        const node = moduleScores[nodeName] || evaluationData[`${nodeName}_result`] || {};
        if (node.details && Object.keys(node.details).length > 4) {
            return { ...node, ...node.details };
        }
        return node;
    }
    
    // Helper to get score
    function getNodeScore(nodeName, nodeData) {
        switch(nodeName) {
            case 'technical': return nodeData.score || nodeData.feasibility_score || 0;
            case 'potential_impact': return nodeData.score || nodeData.impact_score || 0;
            case 'novelty': return nodeData.score || nodeData.novelty_score || 0;
            case 'commercialization': return nodeData.score || nodeData.commercialization_score || 0;
            case 'team': return nodeData.score || nodeData.team_score || 0;
            case 'financial': return nodeData.score || nodeData.financial_score || 0;
            default: return 0;
        }
    }
    
    const novelty = getNodeData('novelty');
    const financial = getNodeData('financial');
    const technical = getNodeData('technical');
    const potential_impact = getNodeData('potential_impact');
    const commercialization = getNodeData('commercialization');
    const team = getNodeData('team');
    
    let html = '<div style="width: 100%; max-width: 210mm; margin: 0 auto; padding: 20mm; box-sizing: border-box; font-family: Arial, sans-serif; color: #333; background: white;">';
    
    // Header
    html += '<div style="text-align: center; margin-bottom: 30px; border-bottom: 3px solid #667eea; padding-bottom: 20px; page-break-after: avoid;">';
    html += '<h1 style="color: #667eea; margin: 0 0 10px 0; font-size: 24pt; font-weight: bold;">Proposal Evaluation Report</h1>';
    html += '<p style="color: #666; margin: 5px 0; font-size: 11pt;">Document ID: ' + docId.substring(0, 16) + '...</p>';
    html += '<p style="color: #666; margin: 5px 0; font-size: 11pt;">Generated: ' + new Date().toLocaleString() + '</p>';
    html += '</div>';
    
    // Final Score Section
    html += '<div style="background: #ff8c00; color: white; padding: 25px; border-radius: 8px; margin-bottom: 30px; text-align: center; page-break-inside: avoid;">';
    html += '<h2 style="color: white; margin: 0 0 15px 0; font-size: 20pt; font-weight: bold;">Final Evaluation Score</h2>';
    html += '<div style="font-size: 56pt; font-weight: bold; margin: 25px 0; text-shadow: 2px 2px 4px rgba(0,0,0,0.3);">' + finalScore + '%</div>';
    html += '<div style="font-size: 16pt; font-weight: 600; margin-top: 15px; background: rgba(255,255,255,0.2); padding: 10px; border-radius: 6px;">Recommendation: ' + recommendation.toUpperCase() + '</div>';
    html += '</div>';
    
    // Summary Section - try to extract from proposal summary function if available
    let summaryText = evaluationData.summary || '';
    if (!summaryText && typeof extractProposalSummary === 'function') {
        try {
            summaryText = extractProposalSummary(evaluationData, parserOutput);
        } catch (e) {
            console.warn('Could not extract proposal summary:', e);
        }
    }
    if (!summaryText) {
        summaryText = 'This proposal has been evaluated across multiple dimensions including novelty, technical feasibility, potential impact, commercialization potential, team capabilities, and financial compliance.';
    }
    
    html += '<div style="margin-bottom: 30px; page-break-inside: avoid;">';
    html += '<h2 style="color: #667eea; border-bottom: 2px solid #667eea; padding-bottom: 10px; margin-bottom: 15px; font-size: 18pt;">Executive Summary</h2>';
    html += '<p style="text-align: justify; line-height: 1.8; font-size: 11pt; margin: 0;">' + summaryText.replace(/\n/g, '<br>') + '</p>';
    html += '</div>';
    
    // Node Scores Table
    html += '<div style="margin-bottom: 30px; page-break-inside: avoid;">';
    html += '<h2 style="color: #667eea; border-bottom: 2px solid #667eea; padding-bottom: 10px; margin-bottom: 15px;">Evaluation Node Scores</h2>';
    html += '<table style="width: 100%; border-collapse: collapse; margin: 20px 0;">';
    html += '<thead><tr style="background: #667eea; color: white;">';
    html += '<th style="padding: 12px; text-align: left; border: 1px solid #ddd;">Node</th>';
    html += '<th style="padding: 12px; text-align: center; border: 1px solid #ddd;">Score</th>';
    html += '<th style="padding: 12px; text-align: center; border: 1px solid #ddd;">Weight</th>';
    html += '<th style="padding: 12px; text-align: center; border: 1px solid #ddd;">Status</th>';
    html += '</tr></thead><tbody>';
    
    const nodes = [
        { name: 'Novelty', data: novelty, weight: '15%' },
        { name: 'Technical Feasibility', data: technical, weight: '15%' },
        { name: 'Potential Impact', data: potential_impact, weight: '15%' },
        { name: 'Commercialization', data: commercialization, weight: '40%' },
        { name: 'Team', data: team, weight: '15%' },
        { name: 'Financial', data: financial, weight: 'N/A' }
    ];
    
    nodes.forEach(node => {
        const score = getNodeScore(node.name.toLowerCase().replace(' ', '_'), node.data);
        const scorePercent = (score * 100).toFixed(1);
        const scoreClass = score >= 0.8 ? 'high' : score >= 0.5 ? 'medium' : 'low';
        const statusColor = scoreClass === 'high' ? '#28a745' : scoreClass === 'medium' ? '#ffc107' : '#dc3545';
        
        html += '<tr style="border-bottom: 1px solid #ddd;">';
        html += '<td style="padding: 12px; border: 1px solid #ddd; font-weight: 600;">' + node.name + '</td>';
        html += '<td style="padding: 12px; border: 1px solid #ddd; text-align: center;">' + scorePercent + '%</td>';
        html += '<td style="padding: 12px; border: 1px solid #ddd; text-align: center;">' + node.weight + '</td>';
        html += '<td style="padding: 12px; border: 1px solid #ddd; text-align: center; color: ' + statusColor + '; font-weight: 600;">' + scoreClass.toUpperCase() + '</td>';
        html += '</tr>';
    });
    
    html += '</tbody></table></div>';
    
    // Red Flags Section
    const redFlags = extractRedFlagsForPdf(evaluationData, parserOutput);
    if (redFlags && redFlags.length > 0) {
        html += '<div style="margin-bottom: 30px; page-break-inside: avoid;">';
        html += '<h2 style="color: #dc3545; border-bottom: 2px solid #dc3545; padding-bottom: 10px; margin-bottom: 15px;">Red Flags & Issues (' + redFlags.length + ')</h2>';
        redFlags.forEach((flag, index) => {
            html += '<div style="background: #fff; border-left: 4px solid #dc3545; padding: 15px; margin-bottom: 15px; border-radius: 4px;">';
            html += '<div style="font-weight: 600; color: #721c24; margin-bottom: 8px;">';
            if (flag.category) html += '[' + flag.category + '] ';
            html += flag.message + '</div>';
            if (flag.section || flag.page) {
                html += '<div style="font-size: 10pt; color: #666;">Section ' + (flag.section || 'N/A') + ', Page ' + (flag.page || 'N/A') + '</div>';
            }
            html += '</div>';
        });
        html += '</div>';
    }
    
    // Detailed Node Information
    html += '<div style="page-break-before: always; margin-top: 30px;">';
    html += '<h2 style="color: #667eea; border-bottom: 2px solid #667eea; padding-bottom: 10px; margin-bottom: 20px;">Detailed Node Analysis</h2>';
    
    // Novelty Details
    if (novelty && (novelty.score !== undefined || novelty.novelty_score !== undefined)) {
        html += '<div style="margin-bottom: 25px; page-break-inside: avoid;">';
        html += '<h3 style="color: #667eea; margin-bottom: 10px;">Novelty Analysis</h3>';
        html += '<p><strong>Score:</strong> ' + ((getNodeScore('novelty', novelty) * 100).toFixed(1)) + '%</p>';
        if (novelty.is_novel !== undefined) {
            html += '<p><strong>Status:</strong> ' + (novelty.is_novel ? 'Novel' : 'Not Novel') + '</p>';
        }
        if (novelty.is_duplicate !== undefined && novelty.is_duplicate) {
            html += '<p style="color: #dc3545;"><strong>Warning:</strong> High similarity to existing proposals detected</p>';
        }
        html += '</div>';
    }
    
    // Financial Details
    if (financial && financial.budget_breakdown) {
        html += '<div style="margin-bottom: 25px; page-break-inside: avoid;">';
        html += '<h3 style="color: #667eea; margin-bottom: 10px;">Financial Analysis</h3>';
        html += '<p><strong>Compliance Score:</strong> ' + ((getNodeScore('financial', financial) * 100).toFixed(1)) + '%</p>';
        if (financial.budget_total !== undefined) {
            html += '<p><strong>Total Budget:</strong> ₹' + financial.budget_total.toFixed(2) + ' Lakhs</p>';
        }
        if (financial.rule_violations && financial.rule_violations.length > 0) {
            html += '<p style="color: #dc3545;"><strong>Compliance Violations:</strong> ' + financial.rule_violations.length + '</p>';
        }
        html += '</div>';
    }
    
    // Technical Details
    if (technical && (technical.score !== undefined || technical.feasibility_score !== undefined)) {
        html += '<div style="margin-bottom: 25px; page-break-inside: avoid;">';
        html += '<h3 style="color: #667eea; margin-bottom: 10px;">Technical Feasibility</h3>';
        html += '<p><strong>Score:</strong> ' + ((getNodeScore('technical', technical) * 100).toFixed(1)) + '%</p>';
        if (technical.risk_assessment) {
            html += '<p><strong>Risk Assessment:</strong> Available</p>';
        }
        html += '</div>';
    }
    
    // Commercialization Details
    if (commercialization && (commercialization.score !== undefined || commercialization.commercialization_score !== undefined)) {
        html += '<div style="margin-bottom: 25px; page-break-inside: avoid;">';
        html += '<h3 style="color: #667eea; margin-bottom: 10px;">Commercialization Potential</h3>';
        html += '<p><strong>Score:</strong> ' + ((getNodeScore('commercialization', commercialization) * 100).toFixed(1)) + '%</p>';
        html += '</div>';
    }
    
    // Impact Details
    if (potential_impact && (potential_impact.score !== undefined || potential_impact.impact_score !== undefined)) {
        html += '<div style="margin-bottom: 25px; page-break-inside: avoid;">';
        html += '<h3 style="color: #667eea; margin-bottom: 10px;">Potential Impact</h3>';
        html += '<p><strong>Score:</strong> ' + ((getNodeScore('potential_impact', potential_impact) * 100).toFixed(1)) + '%</p>';
        html += '</div>';
    }
    
    // Team Details
    if (team && (team.score !== undefined || team.team_score !== undefined)) {
        html += '<div style="margin-bottom: 25px; page-break-inside: avoid;">';
        html += '<h3 style="color: #667eea; margin-bottom: 10px;">Team Assessment</h3>';
        html += '<p><strong>Score:</strong> ' + ((getNodeScore('team', team) * 100).toFixed(1)) + '%</p>';
        html += '</div>';
    }
    
    html += '</div>';
    
    // Footer
    html += '<div style="margin-top: 40px; padding-top: 20px; border-top: 2px solid #ddd; text-align: center; color: #666; font-size: 10pt; page-break-inside: avoid;">';
    html += '<p style="margin: 5px 0;">This evaluation report was generated automatically by the Proposal Evaluation System</p>';
    html += '<p style="margin: 5px 0;">Document ID: ' + docId + '</p>';
    html += '</div>';
    
    html += '</div>';
    
    return html;
}

// Extract red flags for PDF (simplified version)
function extractRedFlagsForPdf(data, parserOutput) {
    const redFlags = [];
    const moduleScores = data.module_scores || {};
    
    function getNodeData(nodeName) {
        const node = moduleScores[nodeName] || data[`${nodeName}_result`] || {};
        if (node.details && typeof node.details === 'object') {
            return { ...node, ...node.details };
        }
        return node;
    }
    
    // Financial violations
    const financial = getNodeData('financial');
    if (financial.rule_violations && Array.isArray(financial.rule_violations)) {
        financial.rule_violations.forEach(violation => {
            const message = violation.message || violation.rule_name || violation.rule || 'Financial rule violation';
            let section = null;
            if (Array.isArray(violation.section) && violation.section.length > 0) {
                section = violation.section[0];
            } else if (violation.section && typeof violation.section === 'string') {
                section = violation.section;
            }
            redFlags.push({
                message: message,
                category: 'Financial Compliance',
                severity: violation.severity || 'medium',
                section: section || '9',
                page: 1
            });
        });
    }
    
    // Novelty flags
    const novelty = getNodeData('novelty');
    if (novelty.is_duplicate === true) {
        redFlags.push({
            message: 'Proposal shows high similarity to existing proposals (potential duplicate)',
            category: 'Novelty',
            severity: 'high',
            section: '5',
            page: 1
        });
    }
    
    const noveltyScore = novelty.score || novelty.novelty_score || 0;
    if (noveltyScore < 0.5) {
        redFlags.push({
            message: 'Low novelty score (' + (noveltyScore * 100).toFixed(1) + '%) indicates limited innovation',
            category: 'Novelty',
            severity: 'medium',
            section: '5',
            page: 1
        });
    }
    
    return redFlags;
}

// Create standalone HTML with embedded data
async function createStandaloneEvaluationHtml(docId, evaluationData, parserOutput) {
    // Fetch the view-evaluation.html template
    const htmlResponse = await fetch('/static/view-evaluation.html');
    let htmlContent = await htmlResponse.text();
    
    // Create embedded data script content
    const evaluationDataJson = JSON.stringify(evaluationData, null, 2);
    const parserOutputJson = JSON.stringify(parserOutput, null, 2);
    const docIdJson = JSON.stringify(docId);
    
    // Create embedded data script that runs immediately (before other scripts)
    const embeddedDataScript = '<script>\n' +
        '                    // Embedded evaluation data - loaded immediately\n' +
        '                    (function() {\n' +
        '                        window.EMBEDDED_EVALUATION_DATA = ' + evaluationDataJson + ';\n' +
        '                        window.EMBEDDED_PARSER_OUTPUT = ' + parserOutputJson + ';\n' +
        '                        window.EMBEDDED_DOC_ID = ' + docIdJson + ';\n' +
        '                        window.IS_STANDALONE_EXPORT = true;\n' +
        '                        \n' +
        '                        // Initialize global variables immediately\n' +
        '                        if (typeof currentDocId === \'undefined\') window.currentDocId = window.EMBEDDED_DOC_ID;\n' +
        '                        if (typeof parserOutput === \'undefined\') window.parserOutput = window.EMBEDDED_PARSER_OUTPUT;\n' +
        '                        if (typeof evaluationData === \'undefined\') window.evaluationData = window.EMBEDDED_EVALUATION_DATA;\n' +
        '                    })();\n' +
        '                </script>\n';
    
    // Create modified load function that uses embedded data immediately
    const modifiedLoadFunction = '<script>\n' +
        '                    // Modified loadEvaluation function for standalone export\n' +
        '                    async function loadEvaluation() {\n' +
        '                        try {\n' +
        '                            // Use embedded data immediately - no API calls\n' +
        '                            if (!window.IS_STANDALONE_EXPORT || !window.EMBEDDED_EVALUATION_DATA || !window.EMBEDDED_PARSER_OUTPUT) {\n' +
        '                                document.getElementById(\'loadingMessage\').style.display = \'none\';\n' +
        '                                document.getElementById(\'errorMessage\').style.display = \'block\';\n' +
        '                                document.getElementById(\'errorMessage\').textContent = \'Error: Embedded data not found. This is a standalone export file.\';\n' +
        '                                return;\n' +
        '                            }\n' +
        '                            \n' +
        '                            const docId = window.EMBEDDED_DOC_ID;\n' +
        '                            const data = window.EMBEDDED_EVALUATION_DATA;\n' +
        '                            const parserOutputData = window.EMBEDDED_PARSER_OUTPUT;\n' +
        '                            \n' +
        '                            // Set global variables\n' +
        '                            currentDocId = docId;\n' +
        '                            parserOutput = parserOutputData;\n' +
        '                            evaluationData = data;\n' +
        '                            \n' +
        '                            // Transform data if needed\n' +
        '                            if (!data.module_scores && (data.novelty_result || data.financial_result)) {\n' +
        '                                data.module_scores = {\n' +
        '                                    novelty: data.novelty_result || {},\n' +
        '                                    financial: data.financial_result || {},\n' +
        '                                    technical: data.technical_result || {},\n' +
        '                                    potential_impact: data.potential_impact_result || {},\n' +
        '                                    commercialization: data.commercialization_result || {},\n' +
        '                                    team: data.team_result || {},\n' +
        '                                };\n' +
        '                            }\n' +
        '                            \n' +
        '                            // Hide loading message immediately\n' +
        '                            const loadingMessage = document.getElementById(\'loadingMessage\');\n' +
        '                            if (loadingMessage) loadingMessage.style.display = \'none\';\n' +
        '                            \n' +
        '                            // Build side navigator\n' +
        '                            try {\n' +
        '                                if (typeof buildSideNavigator === \'function\') {\n' +
        '                                    buildSideNavigator(data);\n' +
        '                                } else if (typeof window.buildSideNavigator === \'function\') {\n' +
        '                                    window.buildSideNavigator(data);\n' +
        '                                }\n' +
        '                            } catch (e) { console.warn(\'buildSideNavigator error:\', e); }\n' +
        '                            \n' +
        '                            // Display final evaluation score, proposal summary, and red flags\n' +
        '                            try {\n' +
        '                                if (typeof displayFinalScore === \'function\') {\n' +
        '                                    displayFinalScore(data);\n' +
        '                                } else if (typeof window.displayFinalScore === \'function\') {\n' +
        '                                    window.displayFinalScore(data);\n' +
        '                                }\n' +
        '                            } catch (e) { console.warn(\'displayFinalScore error:\', e); }\n' +
        '                            \n' +
        '                            try {\n' +
        '                                if (typeof extractProposalSummary === \'function\' && typeof displayProposalSummary === \'function\') {\n' +
        '                                    const proposalSummary = extractProposalSummary(data, parserOutputData);\n' +
        '                                    displayProposalSummary(proposalSummary);\n' +
        '                                } else if (typeof window.extractProposalSummary === \'function\' && typeof window.displayProposalSummary === \'function\') {\n' +
        '                                    const proposalSummary = window.extractProposalSummary(data, parserOutputData);\n' +
        '                                    window.displayProposalSummary(proposalSummary);\n' +
        '                                }\n' +
        '                            } catch (e) { console.warn(\'proposal summary error:\', e); }\n' +
        '                            \n' +
        '                            try {\n' +
        '                                if (typeof extractRedFlags === \'function\' && typeof displayRedFlags === \'function\') {\n' +
        '                                    const redFlagsList = extractRedFlags(data, parserOutputData);\n' +
        '                                    displayRedFlags(redFlagsList);\n' +
        '                                } else if (typeof window.extractRedFlags === \'function\' && typeof window.displayRedFlags === \'function\') {\n' +
        '                                    const redFlagsList = window.extractRedFlags(data, parserOutputData);\n' +
        '                                    window.displayRedFlags(redFlagsList);\n' +
        '                                }\n' +
        '                            } catch (e) { console.warn(\'red flags error:\', e); }\n' +
        '                            \n' +
        '                            // Pre-build stats content\n' +
        '                            try {\n' +
        '                                if (typeof buildStatsContent === \'function\') {\n' +
        '                                    const statsContent = buildStatsContent(data);\n' +
        '                                    const mainContent = document.querySelector(\'.main-content\');\n' +
        '                                    if (mainContent) {\n' +
        '                                        mainContent.insertAdjacentHTML(\'beforeend\', statsContent);\n' +
        '                                    }\n' +
        '                                } else if (typeof window.buildStatsContent === \'function\') {\n' +
        '                                    const statsContent = window.buildStatsContent(data);\n' +
        '                                    const mainContent = document.querySelector(\'.main-content\');\n' +
        '                                    if (mainContent) {\n' +
        '                                        mainContent.insertAdjacentHTML(\'beforeend\', statsContent);\n' +
        '                                    }\n' +
        '                                }\n' +
        '                            } catch (e) { console.warn(\'buildStatsContent error:\', e); }\n' +
        '                            \n' +
        '                            // Display evaluation results\n' +
        '                            try {\n' +
        '                                const displayFn = window.displayEvaluationResults || (typeof displayEvaluationResults !== \'undefined\' ? displayEvaluationResults : null);\n' +
        '                                if (displayFn && typeof displayFn === \'function\') {\n' +
        '                                    displayFn(data);\n' +
        '                                    const evaluationResults = document.getElementById(\'evaluationResults\');\n' +
        '                                    if (evaluationResults) evaluationResults.style.display = \'none\';\n' +
        '                                }\n' +
        '                            } catch (e) { console.warn(\'displayEvaluationResults error:\', e); }\n' +
        '                            \n' +
        '                            // Ensure summary node is visible and active\n' +
        '                            const summaryNode = document.getElementById(\'node-summary\');\n' +
        '                            if (summaryNode) {\n' +
        '                                summaryNode.style.display = \'block\';\n' +
        '                                summaryNode.classList.add(\'active\');\n' +
        '                            }\n' +
        '                            \n' +
        '                            // Ensure stats node is hidden initially\n' +
        '                            const statsNode = document.getElementById(\'node-stats\');\n' +
        '                            if (statsNode) {\n' +
        '                                statsNode.style.display = \'none\';\n' +
        '                                statsNode.classList.remove(\'active\');\n' +
        '                            }\n' +
        '                            \n' +
        '                            // Set initial active node in navigator to summary\n' +
        '                            if (typeof updateActiveNodeInNavigator === \'function\') {\n' +
        '                                setTimeout(() => {\n' +
        '                                    updateActiveNodeInNavigator(\'summary\');\n' +
        '                                }, 200);\n' +
        '                            }\n' +
        '                            \n' +
        '                            // Hide the loading card\n' +
        '                            const loadingCard = document.getElementById(\'loadingCard\');\n' +
        '                            if (loadingCard) {\n' +
        '                                loadingCard.style.display = \'none\';\n' +
        '                            }\n' +
        '                        } catch (error) {\n' +
        '                            console.error(\'Error loading embedded evaluation:\', error);\n' +
        '                            const loadingMessage = document.getElementById(\'loadingMessage\');\n' +
        '                            const errorMessage = document.getElementById(\'errorMessage\');\n' +
        '                            if (loadingMessage) loadingMessage.style.display = \'none\';\n' +
        '                            if (errorMessage) {\n' +
        '                                errorMessage.style.display = \'block\';\n' +
        '                                errorMessage.textContent = \'Error loading evaluation: \' + error.message;\n' +
        '                            }\n' +
        '                        }\n' +
        '                    }\n' +
        '                    \n' +
        '                    // Wait for required functions to be available, then run\n' +
        '                    function waitForFunctionsAndLoad() {\n' +
        '                        // Check if key functions are available (they should be from loaded scripts)\n' +
        '                        const hasDisplayFn = typeof window.displayEvaluationResults === \'function\' || typeof displayEvaluationResults === \'function\';\n' +
        '                        const hasBuildFn = typeof window.buildSideNavigator === \'function\' || typeof buildSideNavigator === \'function\';\n' +
        '                        \n' +
        '                        // If functions are available or we\'ve waited long enough (max 5 seconds), proceed\n' +
        '                        if (hasDisplayFn && hasBuildFn) {\n' +
        '                            loadEvaluation();\n' +
        '                        } else if (document.readyState === \'complete\') {\n' +
        '                            // Page fully loaded, try anyway (functions might be available)\n' +
        '                            setTimeout(function() { loadEvaluation(); }, 100);\n' +
        '                        } else {\n' +
        '                            // Wait a bit more and try again (max 50 tries = 5 seconds)\n' +
        '                            if (!window._loadEvaluationTries) window._loadEvaluationTries = 0;\n' +
        '                            window._loadEvaluationTries++;\n' +
        '                            if (window._loadEvaluationTries < 50) {\n' +
        '                                setTimeout(waitForFunctionsAndLoad, 100);\n' +
        '                            } else {\n' +
        '                                // Timeout - try to load anyway\n' +
        '                                console.warn(\'Some functions may not be available, attempting to load anyway...\');\n' +
        '                                loadEvaluation();\n' +
        '                            }\n' +
        '                        }\n' +
        '                    }\n' +
        '                    \n' +
        '                    // Start waiting when DOM is ready\n' +
        '                    if (document.readyState === \'loading\') {\n' +
        '                        document.addEventListener(\'DOMContentLoaded\', function() {\n' +
        '                            setTimeout(waitForFunctionsAndLoad, 300);\n' +
        '                        });\n' +
        '                    } else {\n' +
        '                        // DOM already loaded, start waiting\n' +
        '                        setTimeout(waitForFunctionsAndLoad, 300);\n' +
        '                    }\n' +
        '                    \n' +
        '                    // Also set window.onload as fallback\n' +
        '                    window.onload = function() {\n' +
        '                        if (window.IS_STANDALONE_EXPORT) {\n' +
        '                            setTimeout(waitForFunctionsAndLoad, 200);\n' +
        '                        }\n' +
        '                    };\n' +
        '                </script>\n';
    
    // Insert embedded data script very early - right after <head> tag so it loads first
    // This ensures data is available before any other scripts run
    htmlContent = htmlContent.replace(/<head[^>]*>/i, function(match) {
        return match + '\n' + embeddedDataScript;
    });
    
    // Extract just the JavaScript code from modifiedLoadFunction (without script tags)
    const modifiedLoadFunctionCode = modifiedLoadFunction.replace(/<\/?script[^>]*>/g, '');
    
    // Find the script tag that contains loadEvaluation function
    const loadEvaluationStart = htmlContent.indexOf('async function loadEvaluation()');
    if (loadEvaluationStart !== -1) {
        // Find the start of the script tag containing this function
        let scriptTagStart = loadEvaluationStart;
        while (scriptTagStart > 0 && htmlContent.substring(scriptTagStart - 7, scriptTagStart) !== '<script') {
            scriptTagStart--;
            if (scriptTagStart < 0) break;
        }
        scriptTagStart = htmlContent.lastIndexOf('<script', scriptTagStart);
        
        // Find the end of window.onload assignment
        const windowOnloadStart = htmlContent.indexOf('window.onload = function()', loadEvaluationStart);
        if (windowOnloadStart !== -1) {
            const windowOnloadEnd = htmlContent.indexOf('};', windowOnloadStart) + 2;
            // Find the script closing tag after window.onload
            const scriptTagEnd = htmlContent.indexOf('</script>', windowOnloadEnd);
            
            if (scriptTagStart !== -1 && scriptTagEnd !== -1) {
                // Get everything before the script tag and after it
                const beforeScript = htmlContent.substring(0, scriptTagStart);
                const afterScript = htmlContent.substring(scriptTagEnd + 9); // +9 for '</script>'
                
                // Get the script tag opening (to preserve any attributes)
                const scriptTagMatch = htmlContent.substring(scriptTagStart).match(/<script[^>]*>/);
                const scriptTagOpen = scriptTagMatch ? scriptTagMatch[0] : '<script>';
                
                // Replace the entire script block with our modified version
                htmlContent = beforeScript + scriptTagOpen + '\n' + modifiedLoadFunctionCode + '\n                </script>' + afterScript;
            }
        }
    } else {
        // If function not found, append before closing </body>
        htmlContent = htmlContent.replace('</body>', modifiedLoadFunction + '</body>');
    }
    
    return htmlContent;
}

// Make functions globally available
if (typeof window !== 'undefined') {
    window.exportProposalData = exportProposalData;
    window.createStandaloneEvaluationHtml = createStandaloneEvaluationHtml;
    window.createEvaluationPdf = createEvaluationPdf;
    window.openExportModal = openExportModal;
    window.closeExportModal = closeExportModal;
    window.downloadOriginalPdfFromModal = downloadOriginalPdfFromModal;
}

