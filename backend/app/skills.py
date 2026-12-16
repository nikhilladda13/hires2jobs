"""Skill taxonomy and keyword extraction.

A small, editable taxonomy is enough for deterministic matching and ATS checks.
The AI parser (llm.py) adds skills the taxonomy misses when an API key is set.
"""
import re

# canonical skill -> aliases (lowercase)
SKILLS: dict[str, list[str]] = {
    # languages
    "Python": ["python"], "Java": ["java"], "JavaScript": ["javascript", "js", "es6"],
    "TypeScript": ["typescript", "ts"], "Go": ["golang", "go lang"], "C++": ["c++", "cpp"],
    "C": ["c language"], "C#": ["c#", "csharp"], "Kotlin": ["kotlin"], "Swift": ["swift"],
    "Rust": ["rust"], "PHP": ["php"], "Ruby": ["ruby"], "Scala": ["scala"], "Dart": ["dart"],
    "SQL": ["sql", "mysql", "postgresql", "postgres", "sqlite", "pl/sql"], "R": ["r programming"],
    # web / backend
    "React": ["react", "react.js", "reactjs"], "Next.js": ["next.js", "nextjs"],
    "Angular": ["angular"], "Vue": ["vue", "vue.js", "vuejs"], "Node.js": ["node", "node.js", "nodejs"],
    "Express": ["express", "express.js"], "Django": ["django"], "Flask": ["flask"],
    "FastAPI": ["fastapi"], "Spring Boot": ["spring boot", "springboot", "spring"],
    "HTML": ["html", "html5"], "CSS": ["css", "css3", "tailwind", "sass"],
    "REST APIs": ["rest", "rest api", "restful", "rest apis"], "GraphQL": ["graphql"],
    "Microservices": ["microservices", "microservice"], "System Design": ["system design", "distributed systems"],
    "Redux": ["redux"], "Flutter": ["flutter"], "React Native": ["react native"], "Android": ["android"],
    "iOS": ["ios"],
    # data / ml
    "Machine Learning": ["machine learning", "ml"], "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"], "Computer Vision": ["computer vision", "opencv"],
    "TensorFlow": ["tensorflow"], "PyTorch": ["pytorch"], "scikit-learn": ["scikit-learn", "sklearn"],
    "Pandas": ["pandas"], "NumPy": ["numpy"], "LLMs": ["llm", "llms", "generative ai", "genai", "langchain", "rag"],
    "Data Analysis": ["data analysis", "data analytics"], "Statistics": ["statistics", "statistical"],
    "Power BI": ["power bi", "powerbi"], "Tableau": ["tableau"], "Excel": ["excel", "advanced excel"],
    "Spark": ["spark", "pyspark"], "Airflow": ["airflow"], "ETL": ["etl", "data pipelines", "data pipeline"],
    "Snowflake": ["snowflake"], "BigQuery": ["bigquery"],
    # infra
    "AWS": ["aws", "amazon web services", "ec2", "s3", "lambda"], "GCP": ["gcp", "google cloud"],
    "Azure": ["azure"], "Docker": ["docker"], "Kubernetes": ["kubernetes", "k8s"],
    "CI/CD": ["ci/cd", "jenkins", "github actions", "gitlab ci"], "Terraform": ["terraform"],
    "Linux": ["linux", "unix", "bash", "shell scripting"], "Git": ["git", "github"],
    "MongoDB": ["mongodb", "mongo"], "Redis": ["redis"], "Kafka": ["kafka"],
    "Elasticsearch": ["elasticsearch"], "DynamoDB": ["dynamodb"],
    # qa / other
    "Selenium": ["selenium"], "Testing": ["unit testing", "jest", "pytest", "junit", "automation testing"],
    "DSA": ["data structures", "algorithms", "dsa"], "OOP": ["oop", "object oriented"],
    "Figma": ["figma"], "UI/UX": ["ui/ux", "ux design", "ui design", "user research"],
    "Product Management": ["product management", "roadmap", "prd"], "Agile": ["agile", "scrum", "jira"],
    "SEO": ["seo"], "Digital Marketing": ["digital marketing", "performance marketing", "google ads"],
    "Communication": ["communication skills", "stakeholder management"],
}

# domain -> (title keywords, core skills)
DOMAINS: dict[str, dict] = {
    "Backend Development": {"titles": ["backend", "back end", "sde", "software engineer", "software developer", "api"],
                            "skills": ["Python", "Java", "Go", "Node.js", "SQL", "REST APIs", "Microservices", "System Design", "Spring Boot", "Django"]},
    "Frontend Development": {"titles": ["frontend", "front end", "ui engineer", "react", "web developer"],
                             "skills": ["JavaScript", "TypeScript", "React", "Next.js", "HTML", "CSS", "Redux"]},
    "Full Stack Development": {"titles": ["full stack", "fullstack", "mern", "software engineer"],
                               "skills": ["JavaScript", "React", "Node.js", "SQL", "MongoDB", "REST APIs", "TypeScript"]},
    "Mobile Development": {"titles": ["android", "ios", "mobile", "flutter", "react native"],
                           "skills": ["Kotlin", "Swift", "Flutter", "React Native", "Android", "iOS", "Dart"]},
    "Data Science / ML": {"titles": ["data scientist", "machine learning", "ml engineer", "ai engineer", "applied scientist"],
                          "skills": ["Python", "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow", "scikit-learn", "Statistics", "SQL", "LLMs"]},
    "Data Analytics": {"titles": ["data analyst", "business analyst", "analytics", "bi developer"],
                       "skills": ["SQL", "Excel", "Power BI", "Tableau", "Python", "Data Analysis", "Statistics"]},
    "Data Engineering": {"titles": ["data engineer", "etl", "big data"],
                         "skills": ["Python", "SQL", "Spark", "Airflow", "ETL", "Kafka", "AWS", "Snowflake"]},
    "DevOps / Cloud": {"titles": ["devops", "sre", "site reliability", "cloud engineer", "platform engineer"],
                       "skills": ["AWS", "Docker", "Kubernetes", "CI/CD", "Terraform", "Linux", "GCP", "Azure"]},
    "QA / Testing": {"titles": ["qa", "test engineer", "sdet", "quality"],
                     "skills": ["Selenium", "Testing", "Java", "Python", "CI/CD"]},
    "Product Management": {"titles": ["product manager", "product owner", "apm"],
                           "skills": ["Product Management", "Agile", "Data Analysis", "SQL", "Communication"]},
    "UI/UX Design": {"titles": ["designer", "ui/ux", "product design", "ux"],
                     "skills": ["Figma", "UI/UX", "HTML", "CSS"]},
    "Digital Marketing": {"titles": ["marketing", "seo", "growth"],
                          "skills": ["SEO", "Digital Marketing", "Excel", "Data Analysis"]},
}

INDIA_CITIES = ["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Chennai", "Gurugram", "Noida",
                "Delhi", "Kolkata", "Ahmedabad", "Jaipur", "Kochi", "Indore", "Chandigarh", "Coimbatore"]
CITY_ALIASES = {"bangalore": "Bengaluru", "gurgaon": "Gurugram", "new delhi": "Delhi", "bombay": "Mumbai",
                "madras": "Chennai", "calcutta": "Kolkata", "delhi ncr": "Delhi", "ncr": "Delhi"}

_patterns: list[tuple[str, re.Pattern]] = []
for canon, aliases in SKILLS.items():
    for a in sorted(set(aliases + [canon.lower()]), key=len, reverse=True):
        # word-ish boundaries that still allow symbols like c++ / c# / ci/cd
        _patterns.append((canon, re.compile(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9+#])")))


def extract_skills(text: str) -> list[str]:
    t = (text or "").lower()
    found: dict[str, int] = {}
    for canon, pat in _patterns:
        n = len(pat.findall(t))
        if n:
            found[canon] = found.get(canon, 0) + n
    # "go" and "r" are too ambiguous as bare words; they only count via their aliases above
    return sorted(found, key=lambda s: -found[s])


def skill_counts(text: str) -> dict[str, int]:
    t = (text or "").lower()
    out: dict[str, int] = {}
    for canon, pat in _patterns:
        n = len(pat.findall(t))
        if n:
            out[canon] = out.get(canon, 0) + n
    return out


def normalize_city(s: str) -> str | None:
    t = (s or "").lower()
    for alias, canon in CITY_ALIASES.items():
        if alias in t:
            return canon
    for c in INDIA_CITIES:
        if c.lower() in t:
            return c
    return None


def guess_domains(title: str, skills: list[str]) -> list[str]:
    t = (title or "").lower()
    scored = []
    for d, info in DOMAINS.items():
        s = sum(3 for k in info["titles"] if re.search(r"\b" + re.escape(k) + r"\b", t)) + len(set(skills) & set(info["skills"]))
        if s:
            scored.append((s, d))
    return [d for _, d in sorted(scored, reverse=True)[:3]]
