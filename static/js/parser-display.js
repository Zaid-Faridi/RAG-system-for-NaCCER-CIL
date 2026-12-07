// Functions for displaying parser output sections

function displaySections(sections) {
    const container = document.getElementById('parserOutputContent');
    if (!container || !sections || sections.length === 0) {
        container.innerHTML = '<p>No sections found in the parsed document.</p>';
        return;
    }
    
    container.innerHTML = sections.map((section, index) => {
        return createSectionHTML(section, index);
    }).join('');
    
    // Add click handlers for expand/collapse
    container.querySelectorAll('.section-item').forEach(item => {
        item.addEventListener('click', function(e) {
            if (e.target.tagName !== 'BUTTON' && !e.target.closest('button')) {
                this.classList.toggle('expanded');
            }
        });
    });
}

function createSectionHTML(section, index) {
    const sectionId = section.section_id || `Section ${index + 1}`;
    const title = section.title || 'Untitled Section';
    const text = section.text || '';
    const tables = section.tables || [];
    const images = section.images || [];
    const startPage = section.start_page || 'N/A';
    const endPage = section.end_page || 'N/A';
    
    let badges = [];
    if (tables.length > 0) {
        badges.push(`<span class="section-badge">${tables.length} Table${tables.length > 1 ? 's' : ''}</span>`);
    }
    if (images.length > 0) {
        badges.push(`<span class="section-badge">${images.length} Image${images.length > 1 ? 's' : ''}</span>`);
    }
    
    return `
        <div class="section-item">
            <div class="section-header">
                <div>
                    <span class="section-id">${sectionId}</span>
                    <span class="section-title">${title}</span>
                    ${badges.join('')}
                </div>
                <span class="section-meta">Pages: ${startPage}-${endPage}</span>
            </div>
            <div class="section-content">
                ${text ? `<div class="section-text">${escapeHtml(text)}</div>` : ''}
                ${tables.length > 0 ? tables.map((table, idx) => createTableHTML(table, idx)).join('') : ''}
                ${images.length > 0 ? images.map((image, idx) => createImageHTML(image, idx)).join('') : ''}
            </div>
        </div>
    `;
}

function createTableHTML(table, index) {
    // Check if table is in HTML format (from LlamaParse)
    if (table.html) {
        const page = table.page || 'N/A';
        return `<div class="section-table" style="margin-top: 15px;">
            <p style="margin-bottom: 10px; font-weight: 600;">Table ${index + 1} (Page ${page})</p>
            <div style="overflow-x: auto;">
                ${table.html}
            </div>
        </div>`;
    }
    
    // Handle JSON format tables (from regular parser)
    const data = table.data || [];
    if (data.length === 0) return '';
    
    const page = table.page || 'N/A';
    const rowCount = table.row_count || data.length;
    const colCount = table.col_count || (data[0] ? data[0].length : 0);
    
    let tableHTML = `<div class="section-table" style="margin-top: 15px;">
        <p style="margin-bottom: 10px; font-weight: 600;">Table ${index + 1} (Page ${page}, ${rowCount} rows × ${colCount} cols)</p>
        <table>`;
    
    data.forEach((row, rowIdx) => {
        tableHTML += '<tr>';
        row.forEach(cell => {
            const cellContent = cell ? escapeHtml(String(cell)) : '';
            const tag = rowIdx === 0 ? 'th' : 'td';
            tableHTML += `<${tag}>${cellContent}</${tag}>`;
        });
        tableHTML += '</tr>';
    });
    
    tableHTML += '</table></div>';
    return tableHTML;
}

function createImageHTML(image, index) {
    const base64 = image.base64_data || '';
    const format = image.format || 'png';
    const page = image.page || 'N/A';
    const width = image.width || '';
    const height = image.height || '';
    
    if (!base64) return '';
    
    return `
        <div style="margin-top: 15px;">
            <p style="margin-bottom: 10px; font-weight: 600;">Image ${index + 1} (Page ${page}${width && height ? `, ${width}×${height}px` : ''})</p>
            <img src="data:image/${format};base64,${base64}" alt="Section Image ${index + 1}" class="section-image" />
        </div>
    `;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

