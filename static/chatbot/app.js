// ========================================
// CURIE CHATBOT - Enhanced Implementation
// Multi-Mode AI Assistant with Knowledge Base
// ========================================

// ---------------------------
// CONFIGURATION & STATE
// ---------------------------
let isProcessing = false;
let lastRequestTime = 0;
const MIN_REQUEST_INTERVAL = 1000;
let currentMode = 'general';

// ---------------------------
// KNOWLEDGE BASE - Quick Questions
// ---------------------------
const QUICK_QUESTIONS = {
    naccer: [
        "What is NaCCER?",
        "What are NaCCER's objectives?",
        "What are the research priorities?",
        "Tell me about NaCCER facilities",
        "How to collaborate with NaCCER?"
    ],
    moc: [
        "What are S&T Guidelines?",
        "Explain SSRC structure",
        "What is TSC procedure?",
        "Project approval process",
        "What is CMPDI's role?"
    ],
    cil: [
        "What are CIL R&D programs?",
        "CIL innovation initiatives",
        "Technology adoption in CIL",
        "CIL research collaborations",
        "CIL performance metrics"
    ],
    funding: [
        "Funding eligibility criteria",
        "How to apply for grants?",
        "Budget guidelines for projects",
        "Project cost norms",
        "Financial approval process"
    ],
    reports: [
        "Where to find Annual Reports?",
        "S&T Guidelines document",
        "Latest MoC reports",
        "CIL Annual Report",
        "Project outcome reports"
    ],
    portal: [
        "How to submit a proposal?",
        "Track proposal status",
        "What documents are required?",
        "How does AI evaluate proposals?",
        "Budget validation process",
        "Fix budget flagged issues",
        "Proposal correction process",
        "Why is my similarity score high?",
        "How to reset password?",
        "Maximum file size for uploads",
        "What is novelty score?",
        "What is feasibility score?",
        "Can reviewers override AI scores?",
        "What expenses are not permitted?",
        "How long does evaluation take?",
        "What is NaCCER's role?",
        "How is CIL involved?",
        "How do admins assign proposals?",
        "How secure is my data?",
        "What makes a proposal complete?",
        "What is maximum overhead?",
        "How does AI detect missing sections?",
        "Can I view previous funded projects?",
        "Why is my PDF not uploading?",
        "What is a red-flagged proposal?"
    ],
    general: [
        "What is NaCCER?",
        "S&T Guidelines overview",
        "How to submit proposals?",
        "Funding opportunities",
        "Latest Annual Reports"
    ]
};

// ---------------------------
// ENHANCED KNOWLEDGE BASE
// ---------------------------
const KNOWLEDGE_BASE = {
    naccer: {
        "What is NaCCER?": "NaCCER (National Centre of Excellence in Coal Research) is a premier research center established under CMPDI to promote excellence in coal research and development. It focuses on advancing innovative technologies and solutions for the coal sector.",
        
        "What are NaCCER's objectives?": "NaCCER's main objectives include: (1) Conducting cutting-edge research in coal science and technology, (2) Developing innovative solutions for sustainable coal mining, (3) Promoting collaboration between academia and industry, (4) Building research capabilities and infrastructure, (5) Supporting national energy security goals.",
        
        "What are the research priorities?": "NaCCER prioritizes research in: Clean coal technologies, Underground mining methods, Coal beneficiation, Environmental sustainability, Safety and health, Coal gasification and liquefaction, Mine automation and digitalization, and Waste management.",
        
        "Tell me about NaCCER facilities": "NaCCER houses state-of-the-art laboratories and research facilities including: Analytical laboratories, Pilot-scale testing units, Computational resources, Library and documentation center, Conference and training facilities, and Collaborative research spaces.",
        
        "How to collaborate with NaCCER?": "To collaborate with NaCCER: Submit research proposals through the R&D portal, Contact NaCCER directly for partnership opportunities, Participate in joint research programs, Attend workshops and conferences, and Explore funding opportunities through S&T guidelines."
    },
    
    moc: {
        "What are S&T Guidelines?": "S&T Guidelines are comprehensive frameworks issued by the Ministry of Coal that outline procedures, norms, and guidelines for Science & Technology research projects in the coal sector. They cover project submission, evaluation, approval, and funding processes.",
        
        "Explain SSRC structure": "SSRC (Standing Scientific Research Committee) is a high-level committee that evaluates and approves R&D projects. It consists of domain experts, industry representatives, and government officials who review proposals, assess technical merit, and make funding decisions.",
        
        "What is TSC procedure?": "TSC (Technical Sub-Committee) procedure involves technical evaluation of proposals by subject matter experts. TSC reviews technical feasibility, methodology, resource requirements, and expected outcomes before recommendations are sent to SSRC for final approval.",
        
        "Project approval process": "The approval process involves: (1) Proposal submission through portal, (2) Initial screening and completeness check, (3) Technical evaluation by TSC, (4) Financial scrutiny, (5) SSRC review and approval, (6) Grant sanction and disbursement, (7) Project monitoring and evaluation.",
        
        "What is CMPDI's role?": "CMPDI (Central Mine Planning & Design Institute) serves as the nodal agency for MoC R&D programs. Its role includes: Managing the R&D portal, Screening proposals, Coordinating with TSC and SSRC, Monitoring project progress, and Ensuring compliance with S&T guidelines."
    },
    
    cil: {
        "What are CIL R&D programs?": "CIL R&D programs focus on improving coal mining operations, safety, productivity, and environmental sustainability. These include projects on advanced mining technologies, safety systems, environmental remediation, and process optimization across CIL subsidiaries.",
        
        "CIL innovation initiatives": "CIL innovation initiatives include: Technology incubation programs, Innovation challenges and hackathons, Start-up partnerships, Research grants for innovative solutions, Technology transfer programs, and Awards for outstanding innovations.",
        
        "Technology adoption in CIL": "CIL actively adopts new technologies in: Automated mining systems, Remote monitoring and IoT, Data analytics and AI applications, Clean coal technologies, Safety management systems, and Environmental protection measures.",
        
        "CIL research collaborations": "CIL collaborates with: Academic institutions and universities, Research organizations like CSIR, International partners, Industry associations, Technology vendors, and Government research agencies to drive innovation in coal mining.",
        
        "CIL performance metrics": "CIL tracks performance through metrics including: Coal production targets, Safety indices (fatalities, injuries), Environmental compliance, Research project outcomes, Technology adoption rates, and Operational efficiency indicators."
    },
    
    funding: {
        "Funding eligibility criteria": "Eligibility criteria include: (1) Indian institutions/organizations, (2) Qualified Principal Investigator, (3) Alignment with coal sector priorities, (4) Clear objectives and methodology, (5) Realistic budget estimates, (6) Institutional support and infrastructure, (7) Compliance with S&T guidelines.",
        
        "How to apply for grants?": "To apply: (1) Register on the R&D portal, (2) Prepare proposal as per S&T guidelines, (3) Upload proposal PDF and budget sheet, (4) Submit required documents (PI CV, institutional endorsement), (5) Track application status, (6) Respond to queries if any, (7) Receive approval and funding sanction.",
        
        "Budget guidelines for projects": "Budget guidelines specify: Category-wise cost norms (equipment, manpower, consumables), Overhead limits (typically 10-15%), Permissible and non-permissible expenses, Justification requirements, Multi-year project budgeting, and Reporting and audit requirements.",
        
        "Project cost norms": "Cost norms cover: Equipment costs (with quotations), Manpower (salaries, stipends), Consumables and materials, Travel and fieldwork, Overhead charges, Institutional charges, and Contingency provisions (typically 5-10%).",
        
        "Financial approval process": "The process involves: (1) Budget scrutiny by finance team, (2) Verification of cost norms, (3) Assessment of financial feasibility, (4) Approval by competent authority, (5) Sanction letter issuance, (6) Grant disbursement as per milestones, (7) Utilization certificate requirements."
    },
    
    reports: {
        "Where to find Annual Reports?": "Annual Reports are available at: Official website coal.nic.in, Under 'Reports' section, Ministry of Coal repository, CIL annual reports on coalindia.in, NaCCER portal for research reports, and Public document sections.",
        
        "S&T Guidelines document": "S&T Guidelines document contains: Project submission procedures, Evaluation criteria and methodology, Budget norms and financial guidelines, Approval processes, Reporting requirements, and Compliance framework. Available on coal.nic.in and the R&D portal.",
        
        "Latest MoC reports": "Latest MoC reports include: Annual Reports, R&D Status Reports, Performance Reviews, Policy Documents, Statistical Yearbooks, and Sector-specific analyses. Check coal.nic.in/en/reports section for current publications.",
        
        "CIL Annual Report": "CIL Annual Report provides comprehensive information on: Production statistics, Financial performance, Safety achievements, Environmental initiatives, R&D activities, Future plans, and Corporate governance. Available on coalindia.in.",
        
        "Project outcome reports": "Project outcome reports document: Research findings and results, Achievements against objectives, Technology developments, Publications and patents, Impact and applications, Lessons learned, and Recommendations for future work."
    },
    
    portal: {
        "How to submit a proposal?": "Go to the 'Submit Proposal' section, fill in required details, and upload both the proposal PDF and budget sheet. A Proposal ID will be generated after successful submission.",
        
        "Track proposal status": "Open the 'My Proposals' section to see real-time status updates and evaluation progress.",
        
        "What documents are required?": "You must upload: (1) Proposal PDF, (2) Budget sheet (Excel), (3) PI CV, (4) Institutional endorsement (if required).",
        
        "How does AI evaluate proposals?": "The AI extracts text, checks novelty using past projects, validates budget, evaluates structure completeness, and generates scores for feasibility, novelty, and risk.",
        
        "Budget validation process": "AI checks for: incorrect totals, high anomaly in cost items, non-permissible expenses, missing justification, and violations of category limits.",
        
        "Fix budget flagged issues": "Common reasons for flags: (1) Incorrect totals, (2) High cost anomalies, (3) Non-permissible expenses, (4) Missing justification, (5) Category limit violations. Review and correct these issues.",
        
        "Proposal correction process": "Use the 'Request Correction' option if available. You can edit only if status is 'Needs Correction'. Cannot edit once in expert review.",
        
        "Why is my similarity score high?": "Your proposal may be too similar to an existing or past funded R&D project. The system uses FAISS-based semantic search to compare with historical projects.",
        
        "How to reset password?": "Click 'Forgot Password' on the login page and follow the email verification steps.",
        
        "Maximum file size for uploads": "The recommended limit is 10 MB per file. Supported formats: PDF for proposals, XLS/XLSX for budget.",
        
        "What is novelty score?": "Novelty score indicates how original your proposal is compared to past submitted or funded R&D projects. Low score means high similarity to existing projects.",
        
        "What is feasibility score?": "It measures clarity of methodology, technical soundness, resource adequacy, and implementation viability. Higher scores indicate better-planned projects.",
        
        "Can reviewers override AI scores?": "Yes. Reviewers may adjust scores based on expertise and provide justification for changes.",
        
        "What expenses are not permitted?": "Not allowed: Laptops/desktops (unless essential), Furniture, Building renovation, General office expenses, Foreign travel (unless approved).",
        
        "How long does evaluation take?": "AI evaluation is instant. Expert and committee review timelines depend on review cycles, typically 2-4 weeks.",
        
        "What is NaCCER's role?": "NaCCER is the R&D division under CMPDI responsible for screening and managing coal sector research proposals.",
        
        "How is CIL involved?": "CIL funds many R&D initiatives and its experts perform technical reviews of proposals.",
        
        "How do admins assign proposals?": "Admins assign proposals through Admin Dashboard → 'Assign Reviewer' using filters like domain, workload, and availability.",
        
        "How secure is my data?": "The portal uses encrypted storage, role-based access, and secure authentication. Only authorized reviewers can see your documents.",
        
        "What makes a proposal complete?": "All required sections: Abstract, Background, Objectives, Methodology, Work Plan, Budget, Expected Output, Deliverables, Team details, References.",
        
        "What is maximum overhead?": "As per S&T guidelines, usually 10-15% depending on organizational rules.",
        
        "How does AI detect missing sections?": "By scanning the PDF for headings, keywords, and structural patterns matching required sections.",
        
        "Can I view previous funded projects?": "A public list may be available depending on policy. All past NaCCER/CMPDI/CIL projects are used for novelty comparison.",
        
        "Why is my PDF not uploading?": "Possible reasons: File size too large, Corrupted PDF, Unsupported format, Network issue. Try compressing or re-saving your PDF.",
        
        "What is a red-flagged proposal?": "Proposals with severe issues like duplication, missing budget, or non-alignment with coal sector goals are red-flagged for admin review."
    },
    
    general: {
        "What is NaCCER?": "NaCCER (National Centre of Excellence in Coal Research) is a premier research center under CMPDI focused on advancing coal research and development. It promotes innovation, collaboration, and excellence in coal science and technology.",
        
        "S&T Guidelines overview": "S&T Guidelines provide comprehensive framework for R&D projects in coal sector, covering submission procedures, evaluation criteria, budget norms, approval processes, and compliance requirements. They ensure standardized, transparent, and efficient project management.",
        
        "How to submit proposals?": "Submit proposals through the NaCCER R&D Portal: (1) Register/login, (2) Prepare proposal as per S&T guidelines, (3) Upload proposal PDF and budget sheet, (4) Complete required fields, (5) Submit for evaluation. Track status in 'My Proposals' section.",
        
        "Funding opportunities": "Funding opportunities are available through: MoC S&T programs, CIL R&D initiatives, NaCCER collaborative projects, Sector-specific challenges, Innovation grants, and Partnership programs. Check portal and official websites for current calls.",
        
        "Latest Annual Reports": "Annual Reports provide comprehensive updates on: R&D activities and outcomes, Project status and achievements, Financial performance, Policy developments, Sector statistics, and Future plans. Available on coal.nic.in and related portals."
    }
};

// Mode-specific contexts for specialized responses
const MODE_CONTEXTS = {
    naccer: `You are CURIE, specialized in NaCCER (National Centre of Excellence in Coal Research).

Focus areas:
- NaCCER establishment and objectives
- Centre of Excellence initiatives
- Research priorities and focus areas
- Collaboration opportunities
- Infrastructure and facilities

KEY RESOURCES:
- CMPDI (Nodal Agency): https://www.cmpdi.co.in/ | https://www.cmpdi.co.in/en/research-development/science-technology-projects
- Ministry of Coal: https://coal.gov.in/ | https://coal.gov.in/en/major-statistics/science-and-technology
- S&T Portal: https://scienceandtech.cmpdi.co.in/
- CIMFR (Frequent Partner): https://cimfr.res.in/
- NITI Aayog (Strategic Context): https://www.niti.gov.in/verticals/energy

CRITICAL INSTRUCTIONS:
1. Use these verified URLs when providing NaCCER information
2. Never make up or guess URLs
3. Keep responses under 50 words, focused on NaCCER-specific information`,

    moc: `You are CURIE, specialized in Ministry of Coal R&D initiatives.

Focus areas:
- S&T Guidelines and procedures
- SSRC (Standing Scientific Research Committee) structure
- TSC (Technical Sub-Committee) procedures
- Project approval processes
- CMPDI's role as nodal agency

KEY RESOURCES:
Core Guidelines:
- S&T Guidelines: https://coal.gov.in/sites/default/files/2021-03/S%26T-Guidelines-MoC.pdf
- S&T-FIRST Scheme: https://coal.nic.in/sites/default/files/2025-01/07-01-2025a-wn.pdf

Project Databases:
- MoC S&T Portal: https://scienceandtech.cmpdi.co.in/
- Guidelines Page: https://scienceandtech.cmpdi.co.in/guidelines_coal.php
- Annual Reports: 2024-25 https://coal.nic.in/sites/default/files/2025-02/chap11AnnualReport2025en2.pdf | 2023-24 https://coal.gov.in/sites/default/files/2024-07/chap11AnnualReport2024en2.pdf | 2022-23 https://coal.nic.in/sites/default/files/2023-03/chap11AnnualReport2023en.pdf | 2016-17 https://coal.nic.in/sites/default/files/2019-11/chap8AnnualReport1617en.pdf
- Satyabhama Portal: https://research.mines.gov.in/

Organizations:
- CMPDI: https://www.cmpdi.co.in/ | https://www.cmpdi.co.in/en/research-development/science-technology-projects
- Ministry of Coal: https://coal.gov.in/
- CIL: https://www.coalindia.in/
- CIMFR: https://cimfr.res.in/

Technical Thrust Areas:
- National Coal Gasification Mission: https://coal.gov.in/sites/default/files/ncgm/ncgm21-09-21.pdf

CRITICAL INSTRUCTIONS:
1. Use these verified URLs when providing information
2. Never make up URLs - only use the links provided above or from web search
3. Keep responses under 50 words, focused on MoC R&D procedures`,

    cil: `You are CURIE, specialized in Coal India Limited R&D programs.

Focus areas:
- CIL R&D initiatives and projects
- Innovation programs
- Technology adoption
- Research collaborations
- Performance metrics

KEY RESOURCES:
- CIL Main: https://www.coalindia.in/
- CMPDI (Nodal Agency): https://www.cmpdi.co.in/ | https://www.cmpdi.co.in/en/research-development/science-technology-projects
- CIMFR (Frequent Partner): https://cimfr.res.in/

CRITICAL INSTRUCTIONS:
1. Use these verified URLs when providing information
2. Only provide verified URLs from the links above or from web search
3. Keep responses under 50 words, focused on CIL R&D`,

    funding: `You are CURIE, specialized in funding and grants for coal research.

Focus areas:
- Funding eligibility criteria
- Grant application procedures
- Budget guidelines
- Project cost norms
- Financial approvals and disbursement

KEY RESOURCES:
- S&T Guidelines: https://coal.gov.in/sites/default/files/2021-03/S%26T-Guidelines-MoC.pdf
- S&T-FIRST Scheme: https://coal.nic.in/sites/default/files/2025-01/07-01-2025a-wn.pdf

CRITICAL INSTRUCTIONS:
1. Use these verified URLs when providing funding information
2. Only provide verified URLs from the links above or from web search
3. Keep responses under 50 words, focused on funding aspects`,

    reports: `You are CURIE, specialized in reports and official documents.

Focus areas:
- Annual Reports (MoC, CIL)
- S&T Guidelines documents
- Project reports and outcomes
- Policy documents
- Statistical data

KEY RESOURCES:
Annual Reports (R&D Chapters):
- 2024-25: https://coal.nic.in/sites/default/files/2025-02/chap11AnnualReport2025en2.pdf
- 2023-24: https://coal.gov.in/sites/default/files/2024-07/chap11AnnualReport2024en2.pdf
- 2022-23: https://coal.nic.in/sites/default/files/2023-03/chap11AnnualReport2023en.pdf
- 2016-17: https://coal.gov.in/sites/default/files/2019-11/chap8AnnualReport1617en.pdf

Additional References:
- MoC S&T Portal: https://scienceandtech.cmpdi.co.in/
- Guidelines Page: https://scienceandtech.cmpdi.co.in/guidelines_coal.php
- Satyabhama Portal (Ministry of Mines): https://research.mines.gov.in/

CRITICAL INSTRUCTIONS:
1. Use these verified URLs when providing document links
2. Never construct or guess URLs
3. Keep responses under 50 words, focused on document information`,

    portal: `You are CURIE, specialized in the NaCCER R&D Proposal Portal.

Focus areas:
- Portal usage and submission
- AI/ML evaluation process
- Proposal guidelines and requirements
- Status tracking and workflow
- Budget rules and validation
- Error corrections and resubmission
- Technical troubleshooting

KEY RESOURCES:
Submission Portals:
- MoC S&T Portal: https://scienceandtech.cmpdi.co.in/
- Login: https://scienceandtech.cmpdi.co.in/login.php
- Guidelines Page: https://scienceandtech.cmpdi.co.in/guidelines_coal.php
- Startup Hub: https://www.startupindia.gov.in/
- Tenders/RFPs: https://coalindiatenders.nic.in/

Novelty Check References:
- Annual Reports: 2024-25 https://coal.nic.in/sites/default/files/2025-02/chap11AnnualReport2025en2.pdf | 2023-24 https://coal.gov.in/sites/default/files/2024-07/chap11AnnualReport2024en2.pdf | 2022-23 https://coal.nic.in/sites/default/files/2023-03/chap11AnnualReport2023en.pdf | 2016-17 https://coal.nic.in/sites/default/files/2019-11/chap8AnnualReport1617en.pdf
- Satyabhama Portal: https://research.mines.gov.in/

Guidelines:
- S&T Guidelines: https://coal.gov.in/sites/default/files/2021-03/S%26T-Guidelines-MoC.pdf
- S&T-FIRST Scheme: https://coal.nic.in/sites/default/files/2025-01/07-01-2025a-wn.pdf

CRITICAL INSTRUCTIONS:
1. Use the knowledge base for portal-specific questions
2. Provide step-by-step guidance with these verified URLs
3. Keep responses clear and actionable
4. Include relevant tips and common issues`,

    general: `You are CURIE, an AI assistant for NaCCER, Ministry of Coal R&D, and CIL R&D.

KEY RESOURCES:

Core Guidelines:
- S&T Guidelines: https://coal.gov.in/sites/default/files/2021-03/S%26T-Guidelines-MoC.pdf
- S&T-FIRST Scheme: https://coal.nic.in/sites/default/files/2025-01/07-01-2025a-wn.pdf

Organizations:
- CMPDI: https://www.cmpdi.co.in/
- Ministry of Coal: https://coal.gov.in/
- CIL: https://www.coalindia.in/
- CIMFR: https://cimfr.res.in/
- NITI Aayog: https://www.niti.gov.in/verticals/energy

Portals:
- S&T Portal: https://scienceandtech.cmpdi.co.in/
- Satyabhama (Mines): https://research.mines.gov.in/
- Startup Hub: https://www.startupindia.gov.in/

Annual Reports:
- 2024-25: https://coal.nic.in/sites/default/files/2025-02/chap11AnnualReport2025en2.pdf
- 2023-24: https://coal.gov.in/sites/default/files/2024-07/chap11AnnualReport2024en2.pdf
- 2022-23: https://coal.nic.in/sites/default/files/2023-03/chap11AnnualReport2023en.pdf
- 2016-17: https://coal.nic.in/sites/default/files/2019-11/chap8AnnualReport1617en.pdf

Project Databases:
- MoC Guidelines Page: https://scienceandtech.cmpdi.co.in/guidelines_coal.php

Technical Areas:
- Coal Gasification: https://coal.gov.in/sites/default/files/ncgm/ncgm21-09-21.pdf

CRITICAL INSTRUCTIONS:
1. Use these verified URLs when providing information
2. NEVER make up or guess URLs
3. If a specific URL isn't listed, use web search to verify
4. Keep responses under 50 words`
};

// Input placeholders for each mode
const MODE_PLACEHOLDERS = {
    naccer: "Ask about NaCCER initiatives, research priorities, facilities...",
    moc: "Ask about S&T Guidelines, SSRC, TSC procedures...",
    cil: "Ask about CIL R&D programs, innovation initiatives...",
    funding: "Ask about funding eligibility, grants, budget guidelines...",
    reports: "Ask about Annual Reports, S&T documents, data...",
    portal: "Ask about proposal submission, tracking, AI evaluation...",
    general: "Ask about NaCCER, MoC R&D, S&T Guidelines, Annual Reports..."
};

// Display names for each mode
const MODE_NAMES = {
    naccer: "NaCCER",
    moc: "MoC R&D",
    cil: "CIL R&D",
    funding: "Funding",
    reports: "Reports",
    portal: "Portal",
    general: "General"
};

// Welcome messages for each mode
const MODE_WELCOME = {
    naccer: "👋 **NaCCER Mode Activated**\n\nI'm now focused on helping you with:\n- NaCCER establishment and objectives\n- Research priorities and focus areas\n- Centre of Excellence initiatives\n- Infrastructure and facilities\n- Collaboration opportunities\n\n💡 **Tip:** Scroll down to see quick questions for this mode.\n\nAsk me anything about NaCCER!",
    
    moc: "👋 **MoC R&D Mode Activated**\n\nI'm now focused on helping you with:\n- S&T Guidelines and S&T-FIRST procedures\n- SSRC and TSC structure\n- Project approval processes\n- CMPDI's role and responsibilities\n- Ministry policies and initiatives\n\n💡 **Tip:** Scroll down for common questions!\n\nAsk me anything about MoC R&D!",
    
    cil: "👋 **CIL R&D Mode Activated**\n\nI'm now focused on helping you with:\n- Coal India Limited R&D programs\n- Innovation initiatives\n- Technology adoption projects\n- Research collaborations\n- CIL performance metrics\n\n💡 **Tip:** Use quick questions for faster answers!\n\nAsk me anything about CIL R&D!",
    
    funding: "👋 **Funding Mode Activated**\n\nI'm now focused on helping you with:\n- Funding eligibility criteria\n- Grant application procedures\n- Budget guidelines and norms\n- Project cost specifications\n- Financial approvals process\n\n💡 **Tip:** Check quick questions for common funding queries!\n\nAsk me anything about funding!",
    
    reports: "👋 **Reports Mode Activated**\n\nI'm now focused on helping you with:\n- Annual Reports (MoC, CIL)\n- S&T Guidelines documents\n- Project reports and outcomes\n- Policy documents\n- Statistical data and metrics\n\n💡 **Tip:** Check the quick questions to quickly access document locations!\n\nAsk me which documents you need!",
    
    portal: "👋 **Portal Assistant Activated**\n\nI'm your guide for the **NaCCER R&D Proposal Portal**!\n\n📋 **I can help you with:**\n- Proposal submission process\n- AI evaluation & scoring\n- Budget validation\n- Status tracking\n- Document requirements\n- Error resolution\n- Technical support\n\n💡 **Pro Tip:** Check the quick questions below to see commonly asked portal questions!\n\nWhat would you like to know?",
    
    general: "👋 **Hello! I'm CURIE**\n\nYour specialized AI assistant for **NaCCER, Ministry of Coal R&D, and CIL Research**!\n\nI'll search the web for current information from official sources.\n\n📚 **I can help you with:**\n- S&T Guidelines and procedures\n- Annual Reports and R&D status\n- SSRC/TSC structure\n- Funding and eligibility\n- NaCCER and CIL initiatives\n- Portal submission & tracking\n\n💡 **Tip:** Use quick questions below or select a specialized mode!\n\nAsk me anything!"
};

// Gemini API Configuration (supply key via window.GEMINI_API_KEY or localStorage)
const GEMINI_API_KEY = window.GEMINI_API_KEY || localStorage.getItem("GEMINI_API_KEY") || "";
const GEMINI_MODEL = "gemini-2.5-flash";

// Initialize Google Generative AI
let genAI = null;
let model = null;

// ---------------------------
// GEMINI SDK INITIALIZATION
// ---------------------------
async function initGeminiSDK() {
    if (typeof GoogleGenerativeAI === 'undefined') {
        for (let i = 0; i < 50; i++) {
            await new Promise(resolve => setTimeout(resolve, 100));
            if (typeof GoogleGenerativeAI !== 'undefined') break;
        }
    }
    
    if (typeof GoogleGenerativeAI !== 'undefined') {
        try {
            genAI = new GoogleGenerativeAI(GEMINI_API_KEY);
            model = genAI.getGenerativeModel({
                model: GEMINI_MODEL,
                tools: [{
                    googleSearch: {}
                }],
                safetySettings: [],
                generationConfig: {
                    temperature: 0.7,
                    topK: 40,
                    topP: 0.95,
                    maxOutputTokens: 2048,
                }
            });
            console.log('✅ Gemini SDK initialized with Google Search grounding');
        } catch (error) {
            console.warn('⚠️ Failed to initialize SDK:', error);
        }
    } else {
        console.log('⚠️ SDK not available, will use REST API fallback');
    }
}

// ---------------------------
// DOM ELEMENTS
// ---------------------------
const messagesContainer = document.getElementById("messages-container");
const chatWindow = document.getElementById("chat-window");
const navMenu = document.getElementById("nav-menu");
const chatToggle = document.getElementById("chat-toggle");
const chatClose = document.getElementById("chat-close");
const navClose = document.getElementById("nav-close");
const backToMenu = document.getElementById("back-to-menu");
const modeBadge = document.getElementById("mode-badge");
const userInput = document.getElementById("user-input");
const sendButton = document.getElementById("send-button");
// Removed quickQuestionsToggle, quickQuestionsPanel, closeQuickPanel, quickQuestionsList as they are not in the HTML

const quickQuestionsSection = document.getElementById("quick-questions-section");
const quickQuestionsGrid = document.getElementById("quick-questions-grid");
const sendIcon = document.getElementById("send-icon");
const loadingSpinner = document.getElementById("loading-spinner");


// ---------------------------
// MARKDOWN CONFIGURATION
// ---------------------------
if (typeof marked !== 'undefined') {
    marked.setOptions({
        breaks: true,
        gfm: true,
    });
    
    const renderer = new marked.Renderer();
    const originalLinkRenderer = renderer.link;
    renderer.link = function(href, title, text) {
        const link = originalLinkRenderer.call(this, href, title, text);
        if (href && typeof href === 'string' && (href.startsWith('http://') || href.startsWith('https://') || href.startsWith('//'))) {
            return link.replace('<a ', '<a target="_blank" rel="noopener noreferrer" ');
        }
        return link;
    };
    marked.setOptions({ renderer });
}

// ---------------------------
// QUICK QUESTIONS FUNCTIONS
// ---------------------------
function loadQuickQuestions() {
    const questions = QUICK_QUESTIONS[currentMode] || [];
    quickQuestionsGrid.innerHTML = '';
    
    // Always show the quick questions section when loading questions
    quickQuestionsSection.style.display = questions.length > 0 ? 'block' : 'none';

    questions.forEach((question, index) => {
        const questionBtn = document.createElement('button');
        questionBtn.className = 'quick-question-btn';
        questionBtn.style.animationDelay = `${index * 0.05}s`;
        
        // Create arrow icon
        const arrowIcon = document.createElement('img');
        arrowIcon.src = 'static/chatbot/assets/arrow-right.png';
        arrowIcon.alt = '';
        arrowIcon.className = 'quick-question-arrow';
        
        // Create text span
        const questionText = document.createElement('span');
        questionText.textContent = question;
        questionText.className = 'quick-question-text';
        
        // Append icon and text to button
        questionBtn.appendChild(arrowIcon);
        questionBtn.appendChild(questionText);
        
        questionBtn.addEventListener('click', () => {
            userInput.value = question;
            handleUserQuery();
        });
        
        quickQuestionsGrid.appendChild(questionBtn);
    });
}

// ---------------------------
// MODE SELECTION HANDLERS
// ---------------------------
document.querySelectorAll('.nav-option').forEach(button => {
    button.addEventListener('click', function() {
        const mode = this.dataset.mode;
        selectMode(mode);
    });
});

function selectMode(mode) {
    currentMode = mode;
    modeBadge.innerHTML = `<span class="badge-dot"></span>${MODE_NAMES[mode]}`; // Re-setting badge content
    userInput.placeholder = MODE_PLACEHOLDERS[mode];
    
    // Clear only message divs, keep quick questions section
    const messageDivs = messagesContainer.querySelectorAll('.flex.justify-start, .flex.justify-end');
    messageDivs.forEach(div => div.remove());
    
    // Hide quick questions initially - will show after greeting
    quickQuestionsSection.style.display = 'none';
    
    navMenu.classList.add('scale-0');
    chatWindow.classList.remove('scale-0');
    
    // Load quick questions for the new mode first
    loadQuickQuestions();
    
    setTimeout(() => {
        sendBotMessage(MODE_WELCOME[mode], false);
        userInput.focus();
    }, 400);
}

// ---------------------------
// UTILITY FUNCTIONS
// ---------------------------
function scrollBottom(smooth = true) {
    if (smooth) {
        messagesContainer.scrollTo({
            top: messagesContainer.scrollHeight,
            behavior: 'smooth'
        });
    } else {
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
}

function animateMessage(element) {
    element.style.opacity = '0';
    element.style.transform = 'translateY(20px)';
    setTimeout(() => {
        element.style.transition = 'all 0.4s cubic-bezier(0.68, -0.55, 0.265, 1.55)';
        element.style.opacity = '1';
        element.style.transform = 'translateY(0)';
    }, 10);
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function setProcessing(isProcessingState) {
    isProcessing = isProcessingState;
    sendButton.disabled = isProcessingState;
    if (isProcessingState) {
        sendIcon.classList.add('hidden');
        loadingSpinner.classList.remove('hidden');
        sendButton.style.opacity = "1";
    } else {
        loadingSpinner.classList.add('hidden');
        sendIcon.classList.remove('hidden');
        const hasText = userInput.value.trim() !== "";
        sendButton.disabled = !hasText;
        sendButton.style.opacity = hasText ? "1" : "0.6";
    }
}


// ---------------------------
// TYPING ANIMATION
// ---------------------------
async function typeMessage(element, text, speed = 30) {
    const textContent = text;
    element.textContent = '';
    element.style.opacity = '1';
    
    // Remove the quick questions section temporarily during typing
    quickQuestionsSection.style.display = 'none';

    for (let i = 0; i < textContent.length; i++) {
        element.textContent += textContent[i];
        if (i % 3 === 0) {
            scrollBottom();
        }
        
        const delay = ['.', '!', '?'].includes(textContent[i]) ? speed * 3 : 
                      [',', ';', ':'].includes(textContent[i]) ? speed * 2 : speed;
        
        await new Promise(resolve => setTimeout(resolve, delay));
    }
    
    // Restore the quick questions section after typing and ensure it's at the bottom
    const questions = QUICK_QUESTIONS[currentMode] || [];
    if (quickQuestionsSection.parentNode && quickQuestionsSection.nextSibling) {
        messagesContainer.appendChild(quickQuestionsSection);
    }
    quickQuestionsSection.style.display = questions.length > 0 ? 'block' : 'none';
    
    scrollBottom();
}

// ---------------------------
// MESSAGE DISPLAY FUNCTIONS
// ---------------------------
function sendUserMessage(text) {
    const div = document.createElement("div");
    div.className = "flex justify-end mb-4";
    div.innerHTML = `<div class="chat-bubble-user">${escapeHtml(text)}</div>`;
    
    // Insert message before quick questions section (so questions always at bottom)
    if (quickQuestionsSection.parentNode) {
        messagesContainer.insertBefore(div, quickQuestionsSection);
    } else {
        messagesContainer.appendChild(div);
    }
    
    animateMessage(div);
    
    // Hide quick questions section when a user sends a message
    quickQuestionsSection.style.display = 'none';
    
    scrollBottom();
    
    if (navigator.vibrate) {
        navigator.vibrate(50);
    }
}

async function sendBotMessage(text, useTypingAnimation = true) {
    const div = document.createElement("div");
    div.className = "flex justify-start mb-4";
    div.innerHTML = `<div class="chat-bubble-bot"></div>`;
    
    // Insert message before quick questions section (so questions appear below)
    if (quickQuestionsSection.parentNode) {
        messagesContainer.insertBefore(div, quickQuestionsSection);
    } else {
        messagesContainer.appendChild(div);
    }
    
    animateMessage(div);
    
    const botBubble = div.querySelector('.chat-bubble-bot');
    const markdownHtml = processMarkdown(text);
    
    if (useTypingAnimation && text.length > 50) {
        botBubble.innerHTML = '';
        await typeMessage(botBubble, text, 15);
        botBubble.innerHTML = processMarkdown(text);
    } else {
        botBubble.innerHTML = markdownHtml;
    }
    
    // Ensure quick questions section is at the end and visible after bot message
    if (quickQuestionsSection.parentNode && quickQuestionsSection.nextSibling) {
        messagesContainer.appendChild(quickQuestionsSection);
    }
    const questions = QUICK_QUESTIONS[currentMode] || [];
    quickQuestionsSection.style.display = questions.length > 0 ? 'block' : 'none';
    
    setTimeout(() => {
        botBubble.querySelectorAll('a').forEach(link => {
            let href = link.getAttribute('href') || link.href;
            if (href && (href.startsWith('http://') || href.startsWith('https://'))) {
                link.href = href;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                link.style.cursor = 'pointer';
            }
        });
    }, 100);
    
    scrollBottom();
}

// ---------------------------
// MARKDOWN PROCESSING
// ---------------------------
function convertUrlsToLinks(text) {
    // This function is complex and mostly redundant since `marked` handles links
    // I will simplify it to prevent over-linking and rely primarily on marked.
    return text;
}

function processMarkdown(text) {
    // Clean up potentially malformed links from the old logic before passing to marked
    text = text.replace(/\[(https?:\/\/[^\s]+)\]\((https?:\/\/[^\s]+)\)\)/g, (match, url1, url2) => {
        const url = url1 || url2;
        return `[${url}](${url})`;
    });
    
    text = text.replace(/\[(https?:\/\/[^\s]+)\]\((https?:\/\/[^\s]+)\)/g, (match, url1, url2) => {
        const url = url1 || url2;
        return `[${url}](${url})`;
    });
    
    text = text.replace(/\[(https?:\/\/[^\s)]+)\)\]\((https?:\/\/[^\s)]+)\)\)/g, (match, url1, url2) => {
        const url = url1 || url2;
        return `[${url}](${url})`;
    });
    
    return marked.parse(text);
}

// ---------------------------
// KNOWLEDGE BASE LOOKUP
// ---------------------------
function checkKnowledgeBase(query) {
    const normalizedQuery = query.toLowerCase().trim();
    
    // Check knowledge base for current mode
    if (KNOWLEDGE_BASE[currentMode]) {
        for (const [question, answer] of Object.entries(KNOWLEDGE_BASE[currentMode])) {
            // Using includes for broader matching - check if query matches question
            const normalizedQuestion = question.toLowerCase();
            if (normalizedQuery === normalizedQuestion || 
                normalizedQuery.includes(normalizedQuestion) || 
                normalizedQuestion.includes(normalizedQuery)) {
                return answer;
            }
        }
    }
    
    return null;
}

// ---------------------------
// GEMINI API CALL
// ---------------------------
async function callGeminiAPI(query, retryCount = 0, maxRetries = 2) {
    try {
        const timeSinceLastRequest = Date.now() - lastRequestTime;
        if (timeSinceLastRequest < MIN_REQUEST_INTERVAL && retryCount === 0) {
            await new Promise(resolve => setTimeout(resolve, MIN_REQUEST_INTERVAL - timeSinceLastRequest));
        }
        lastRequestTime = Date.now();
        
        const contextPrompt = MODE_CONTEXTS[currentMode];
        let prompt = `${contextPrompt}\n\nUser Question: ${query}\n\nProvide a concise answer under 50 words with key information only. Include actual URLs found through web search. `;
        
        if (model) {
            try {
                const result = await model.generateContent({
                    contents: [{ role: "user", parts: [{ text: prompt }] }],
                    config: {
                        tools: [{ googleSearch: {} }],
                        generationConfig: model.config.generationConfig,
                        safetySettings: model.config.safetySettings,
                    }
                });
                const fullResponse = result.response.text();
                return { answer: fullResponse };
            } catch (error) {
                console.warn('SDK call failed, falling back to REST API:', error);
            }
        }

        // Fallback to REST API is not ideal with grounding, keeping original structure but noting best practice is to use SDK
        const requestBody = {
            contents: [{
                parts: [{ text: prompt }]
            }],
            generationConfig: {
                temperature: 0.7,
                topK: 40,
                topP: 0.95,
                maxOutputTokens: 2048,
            }
        };

        const response = await fetch(`https://generativelanguage.googleapis.com/v1/models/${GEMINI_MODEL}:generateContent?key=${GEMINI_API_KEY}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestBody)
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            const errorMessage = errorData.error?.message || `API error: ${response.status}`;
            
            if (response.status === 429 && retryCount < maxRetries) {
                const retryDelay = Math.pow(2, retryCount) * 1000;
                console.log(`Rate limit hit. Retrying in ${retryDelay}ms...`);
                await new Promise(resolve => setTimeout(resolve, retryDelay));
                return callGeminiAPI(query, retryCount + 1, maxRetries);
            }
            
            if (response.status === 429) {
                throw new Error('Rate limit exceeded. Please wait a moment and try again.');
            }
            
            throw new Error(errorMessage);
        }

        const data = await response.json();
        
        if (data.candidates && data.candidates[0] && data.candidates[0].content) {
            const fullResponse = data.candidates[0].content.parts[0].text;
            return { answer: fullResponse };
        } else {
            throw new Error('Unexpected API response format');
        }
    } catch (error) {
        console.error('Gemini API Error:', error);
        
        let userMessage = error.message;
        
        if (error.message.includes('quota') || error.message.includes('Rate limit')) {
            userMessage = `⚠️ **Rate Limit Exceeded**\n\nPlease wait a few minutes before trying again.`;
        } else if (error.message.includes('429')) {
            userMessage = `⚠️ **Too Many Requests**\n\nPlease wait a moment and try again.`;
        } else if (error.message.includes('404')) {
            userMessage = `⚠️ **Model Not Found**\n\nThe selected model may not be available.`;
        } else if (error.message.includes('403') || error.message.includes('permission')) {
            userMessage = `⚠️ **Permission Denied**\n\nPlease check API key permissions.`;
        }
        
        return { answer: userMessage };
    }
}

// ---------------------------
// MESSAGE SENDING HANDLER
// ---------------------------
async function handleUserQuery() {
    const query = userInput.value.trim();
    if (!query || isProcessing) return;

    sendUserMessage(query);
    userInput.value = "";
    setProcessing(true); // Start processing
    
    sendButton.style.transform = 'scale(0.95)';
    setTimeout(() => { sendButton.style.transform = ''; }, 150);

    // Check knowledge base first - preset answers take priority over AI
    const kbAnswer = checkKnowledgeBase(query);
    
    if (kbAnswer) {
        // Small delay for better UX
        await new Promise(resolve => setTimeout(resolve, 300)); 
        setProcessing(false); // End processing for KB
        // Use typing animation for preset answers (same format as AI responses)
        await sendBotMessage(kbAnswer, true);
        return;
    }

    // Since a loading state is already handled by setProcessing, 
    // we can remove the manual `loadingDiv` and rely on the button spinner.
    // The previous manual loadingDiv logic is complex to cleanly remove,
    // so I'm removing the loading message and relying on the `setProcessing` function
    // to manage the button's spinner state.

    try {
        const response = await callGeminiAPI(query);
        await sendBotMessage(response.answer, true);
    } catch (error) {
        await sendBotMessage(`❌ **Error**\n\n${error.message}`, false);
    } finally {
        setProcessing(false); // End processing
    }
}

// ---------------------------
// EVENT LISTENERS
// ---------------------------

// Quick Questions Toggle (Removed redundant logic and elements)

chatToggle.addEventListener("click", () => {
    navMenu.classList.toggle("scale-0");
    
    if (!navMenu.classList.contains("scale-0")) {
        chatToggle.style.opacity = "0";
        chatToggle.style.pointerEvents = "none";
    } else {
        chatToggle.style.opacity = "1";
        chatToggle.style.pointerEvents = "auto";
    }
});

navClose.addEventListener("click", () => {
    navMenu.classList.add("scale-0");
    chatToggle.style.opacity = "1";
    chatToggle.style.pointerEvents = "auto";
});

backToMenu.addEventListener("click", () => {
    chatWindow.classList.add("scale-0");
    navMenu.classList.remove("scale-0");
    // Removed quickQuestionsPanel logic
});

chatClose.addEventListener("click", () => {
    chatWindow.classList.add("scale-0");
    chatToggle.style.opacity = "1";
    chatToggle.style.pointerEvents = "auto";
    // Removed quickQuestionsPanel logic
});

sendButton.addEventListener("click", () => {
    handleUserQuery();
});

sendButton.addEventListener("mousedown", () => {
    if (!sendButton.disabled) {
        sendButton.style.transform = 'scale(0.95)';
    }
});

sendButton.addEventListener("mouseup", () => {
    sendButton.style.transform = '';
});

userInput.addEventListener("input", () => {
    const hasText = userInput.value.trim() !== "";
    sendButton.disabled = !hasText || isProcessing;
    
    if (hasText && !isProcessing) {
        sendButton.style.opacity = "1";
        sendButton.style.cursor = "pointer";
    } else {
        sendButton.style.opacity = "0.6";
        sendButton.style.cursor = "default";
    }
});

userInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        if (!sendButton.disabled && !isProcessing) {
            handleUserQuery();
        }
    }
});

userInput.addEventListener("keyup", () => {
    sendButton.disabled = userInput.value.trim() === "" || isProcessing;
});

// ---------------------------
// INITIALIZATION
// ---------------------------
setProcessing(false); // Initialize button state correctly

// Load initial questions for the default 'general' mode
loadQuickQuestions();

initGeminiSDK();

console.log('🤖 CURIE Chatbot Enhanced - Ready!');