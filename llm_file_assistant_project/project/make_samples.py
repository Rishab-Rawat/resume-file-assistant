"""
One-off script used to generate the sample resume files in resumes/.
Not part of the deliverable tools — kept here for transparency/reproducibility.
"""
import os
from docx import Document
from fpdf import FPDF

OUT = os.path.join(os.path.dirname(__file__), "resumes")
os.makedirs(OUT, exist_ok=True)

RESUMES = [
    {
        "name": "john_doe",
        "fmt": "pdf",
        "text": """John Doe
Software Engineer
Email: john.doe@example.com | Phone: (555) 123-4567

SUMMARY
Backend-focused software engineer with 6 years of experience building
scalable web services. Strong Python experience, including Django and
FastAPI, plus working knowledge of Go.

SKILLS
Python, Go, Django, FastAPI, PostgreSQL, Docker, Kubernetes, AWS

EXPERIENCE
Senior Software Engineer, Acme Corp (2021-Present)
- Led migration of monolith to microservices using Python and gRPC
- Mentored 3 junior engineers

Software Engineer, Beta Inc (2018-2021)
- Built internal tools with Python and Flask
- Automated CI/CD pipelines with Jenkins

EDUCATION
B.S. Computer Science, State University, 2018
""",
    },
    {
        "name": "jane_smith",
        "fmt": "docx",
        "text": """Jane Smith
Data Scientist
Email: jane.smith@example.com | Phone: (555) 987-6543

SUMMARY
Data scientist with 4 years of Python experience specializing in
machine learning and statistical modeling.

SKILLS
Python, R, TensorFlow, PyTorch, SQL, pandas, scikit-learn

EXPERIENCE
Data Scientist, DataCo (2020-Present)
- Built Python-based forecasting models used across 5 product teams
- Presented findings to executive stakeholders

Data Analyst, InfoWorks (2018-2020)
- Wrote Python and SQL scripts for reporting automation

EDUCATION
M.S. Statistics, Tech University, 2018
""",
    },
    {
        "name": "michael_lee",
        "fmt": "txt",
        "text": """Michael Lee
Frontend Developer
Email: michael.lee@example.com | Phone: (555) 222-3344

SUMMARY
Frontend developer with 5 years of experience in React and TypeScript.
Limited backend exposure, mostly Node.js.

SKILLS
JavaScript, TypeScript, React, Redux, CSS, Node.js, Webpack

EXPERIENCE
Frontend Developer, PixelWorks (2019-Present)
- Built component libraries used across 10+ internal apps
- Improved page load speed by 40%

EDUCATION
B.A. Design & Computer Science, Riverside College, 2019
""",
    },
    {
        "name": "priya_patel",
        "fmt": "pdf",
        "text": """Priya Patel
Machine Learning Engineer
Email: priya.patel@example.com | Phone: (555) 444-5566

SUMMARY
Machine learning engineer with 7 years of Python experience, including
deep learning research and production ML pipelines.

SKILLS
Python, C++, PyTorch, TensorFlow, MLflow, AWS SageMaker, Docker

EXPERIENCE
ML Engineer, VisionAI (2020-Present)
- Developed Python computer vision pipelines deployed to production
- Reduced inference latency by 35%

Research Assistant, Tech University (2017-2020)
- Published 2 papers on deep learning for image classification

EDUCATION
Ph.D. Computer Science, Tech University, 2020
""",
    },
    {
        "name": "carlos_gomez",
        "fmt": "docx",
        "text": """Carlos Gomez
DevOps Engineer
Email: carlos.gomez@example.com | Phone: (555) 777-8899

SUMMARY
DevOps engineer with 5 years of experience automating infrastructure.
Some Python scripting experience, primarily for tooling and automation.

SKILLS
Terraform, AWS, Kubernetes, Python, Bash, Ansible, Jenkins

EXPERIENCE
DevOps Engineer, CloudNine (2019-Present)
- Wrote Python automation scripts to manage cloud infrastructure
- Reduced deployment time from 1 hour to 10 minutes

EDUCATION
B.S. Information Technology, Coastal University, 2019
""",
    },
    {
        "name": "emily_wong",
        "fmt": "txt",
        "text": """Emily Wong
Product Manager
Email: emily.wong@example.com | Phone: (555) 333-2211

SUMMARY
Product manager with 6 years of experience in B2B SaaS products.
Non-technical background, no programming experience.

SKILLS
Product Strategy, Roadmapping, Agile, Jira, Stakeholder Management

EXPERIENCE
Senior Product Manager, SaaSly (2020-Present)
- Owned roadmap for a product used by 500+ enterprise customers

Product Manager, StartupHub (2017-2020)
- Launched 3 major product features

EDUCATION
MBA, Business School, 2017
""",
    },
    {
        "name": "ahmed_khan",
        "fmt": "pdf",
        "text": """Ahmed Khan
Full Stack Developer
Email: ahmed.khan@example.com | Phone: (555) 666-1122

SUMMARY
Full stack developer with 8 years of experience. Extensive Python
and JavaScript experience across the stack.

SKILLS
Python, Django, JavaScript, React, PostgreSQL, Redis, Docker

EXPERIENCE
Lead Developer, WebWorks (2018-Present)
- Architected Python/Django backend serving 2M+ requests/day
- Led a team of 6 engineers

Full Stack Developer, AppBuilders (2015-2018)
- Built Python and React based web applications

EDUCATION
B.S. Software Engineering, Metro University, 2015
""",
    },
]


def write_txt(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def write_docx(path, text):
    doc = Document()
    for line in text.split("\n"):
        doc.add_paragraph(line)
    doc.save(path)


def write_pdf(path, text):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in text.split("\n"):
        pdf.set_x(10)
        if line.strip() == "":
            pdf.ln(6)
        else:
            pdf.multi_cell(190, 6, line)
    pdf.output(path)


for r in RESUMES:
    filename = f"resume_{r['name']}.{r['fmt']}"
    path = os.path.join(OUT, filename)
    if r["fmt"] == "txt":
        write_txt(path, r["text"])
    elif r["fmt"] == "docx":
        write_docx(path, r["text"])
    elif r["fmt"] == "pdf":
        write_pdf(path, r["text"])
    print("wrote", path)
