"""Alias maps and dictionaries used by CV fallback extraction and matching.
Matching is deterministic: two names match only if they normalise to the same key."""
import re

# canonical display name -> aliases (lowercase, punctuation stripped)
COLLEGES = {
    "SPIT": ["spit", "s p i t", "sardar patel institute of technology", "bhartiya vidya bhavans sardar patel institute of technology"],
    "IIT Bombay": ["iit bombay", "iitb", "iit b", "indian institute of technology bombay", "iit mumbai"],
    "IIT Delhi": ["iit delhi", "iitd", "indian institute of technology delhi"],
    "IIT Madras": ["iit madras", "iitm", "indian institute of technology madras"],
    "IIT Kharagpur": ["iit kharagpur", "iit kgp", "iitkgp", "indian institute of technology kharagpur"],
    "IIT Kanpur": ["iit kanpur", "iitk", "indian institute of technology kanpur"],
    "IIT Roorkee": ["iit roorkee", "iitr", "indian institute of technology roorkee"],
    "IIT Guwahati": ["iit guwahati", "iitg", "indian institute of technology guwahati"],
    "IIT Hyderabad": ["iit hyderabad", "iith", "indian institute of technology hyderabad"],
    "IIIT Hyderabad": ["iiit hyderabad", "iiith", "international institute of information technology hyderabad"],
    "IIIT Bangalore": ["iiit bangalore", "iiitb", "international institute of information technology bangalore"],
    "BITS Pilani": ["bits pilani", "birla institute of technology and science", "bits goa", "bits hyderabad"],
    "NIT Trichy": ["nit trichy", "nitt", "national institute of technology tiruchirappalli"],
    "NIT Surathkal": ["nit surathkal", "nitk", "national institute of technology karnataka"],
    "VJTI": ["vjti", "veermata jijabai technological institute"],
    "DJ Sanghvi": ["dj sanghvi", "djsce", "dwarkadas j sanghvi college of engineering"],
    "KJ Somaiya": ["kj somaiya", "kjsce", "k j somaiya college of engineering", "somaiya vidyavihar"],
    "Thadomal Shahani": ["thadomal shahani", "tsec", "thadomal shahani engineering college"],
    "VIT": ["vit vellore", "vellore institute of technology"],
    "Manipal": ["manipal institute of technology", "mit manipal", "manipal academy of higher education"],
    "Delhi Technological University": ["dtu", "delhi technological university", "delhi college of engineering"],
    "University of Mumbai": ["university of mumbai", "mumbai university"],
    "Carnegie Mellon University": ["carnegie mellon university", "carnegie mellon", "cmu"],
    "Stanford University": ["stanford university", "stanford"],
    "IIM Ahmedabad": ["iim ahmedabad", "iima", "indian institute of management ahmedabad"],
    "IIM Bangalore": ["iim bangalore", "iimb", "indian institute of management bangalore"],
    "IIM Calcutta": ["iim calcutta", "iimc", "indian institute of management calcutta"],
    "ISB": ["indian school of business", "isb hyderabad"],
    "IIT BHU": ["iit bhu", "iit varanasi", "indian institute of technology bhu", "indian institute of technology varanasi"],
    "IIT Indore": ["iit indore", "indian institute of technology indore"],
    "IIIT Delhi": ["iiit delhi", "iiitd", "indraprastha institute of information technology"],
    "NSUT": ["nsut", "nsit", "netaji subhas"],
    "COEP": ["coep", "college of engineering pune"],
    "PICT": ["pict", "pune institute of computer technology"],
    "Jadavpur University": ["jadavpur university"],
    "Harvard University": ["harvard university", "harvard business school", "harvard"],
    "MIT": ["massachusetts institute of technology"],
    "UC Berkeley": ["uc berkeley", "university of california berkeley"],
    "UIUC": ["uiuc", "university of illinois urbana champaign"],
    "Georgia Tech": ["georgia tech", "georgia institute of technology"],
    "Columbia University": ["columbia university"],
    "Wharton": ["wharton"],
    "INSEAD": ["insead"],
    "ETH Zurich": ["eth zurich", "eth zürich", "swiss federal institute of technology"],
}

COMPANIES = {
    "Google": ["google", "google india", "alphabet", "google deepmind", "deepmind"],
    "Meta": ["meta", "facebook", "meta platforms"],
    "Microsoft": ["microsoft", "microsoft india", "microsoft research", "msr"],
    "Microsoft Research": ["microsoft research", "msr india", "msr"],
    "Amazon": ["amazon", "aws", "amazon web services"],
    "Flipkart": ["flipkart"],
    "Razorpay": ["razorpay"],
    "Swiggy": ["swiggy"],
    "Zomato": ["zomato", "eternal"],
    "Dunzo": ["dunzo"],
    "Postman": ["postman"],
    "Freshworks": ["freshworks", "freshdesk"],
    "Oracle": ["oracle", "oracle cloud"],
    "IBM Research": ["ibm research", "ibm"],
    "TCS": ["tcs", "tata consultancy services"],
    "Infosys": ["infosys"],
    "Wipro": ["wipro"],
    "Accenture": ["accenture"],
    "Jio": ["jio", "reliance jio", "jio platforms"],
    "Paytm": ["paytm", "one97"],
    "PhonePe": ["phonepe"],
    "CRED": ["cred"],
    "Zerodha": ["zerodha"],
    "Ola": ["ola", "ola cabs", "krutrim"],
    "Uber": ["uber"],
    "Atlassian": ["atlassian"],
    "Nutanix": ["nutanix"],
    "UIDAI": ["uidai", "aadhaar"],
    "WorldQuant": ["worldquant"],
    "Netmagic": ["netmagic"],
    "Goldman Sachs": ["goldman sachs", "goldman"],
    "JP Morgan": ["jp morgan", "jpmorgan", "jpmorgan chase", "j p morgan"],
    "Morgan Stanley": ["morgan stanley"],
    "Airtel": ["airtel", "bharti airtel", "airtel x labs"],
    "Myntra": ["myntra"], "Meesho": ["meesho"], "Unacademy": ["unacademy"], "BYJU'S": ["byju's", "byjus"],
    "Practo": ["practo"], "InMobi": ["inmobi"], "Zoho": ["zoho"], "Juspay": ["juspay"], "Sprinklr": ["sprinklr"],
    "Directi": ["directi"], "MakeMyTrip": ["makemytrip"], "Nykaa": ["nykaa"], "Dream11": ["dream11"], "Groww": ["groww"],
    "Urban Company": ["urban company", "urbanclap"], "Zepto": ["zepto"], "ShareChat": ["sharechat"], "Rapido": ["rapido"],
    "Stripe": ["stripe"], "Salesforce": ["salesforce"], "Adobe": ["adobe"], "Apple": ["apple"], "Netflix": ["netflix"],
    "LinkedIn": ["linkedin"], "Twitter": ["twitter"], "McKinsey": ["mckinsey"], "BCG": ["boston consulting group", "bcg"],
    "Bain": ["bain and company", "bain & company"], "Deloitte": ["deloitte"], "EY": ["ernst & young", "ernst and young"],
    "KPMG": ["kpmg"], "PwC": ["pwc", "pricewaterhousecoopers"], "Samsung": ["samsung"], "Intel": ["intel"],
    "Qualcomm": ["qualcomm"], "Nvidia": ["nvidia"], "Cisco": ["cisco"], "VMware": ["vmware"], "SAP": ["sap labs"],
    "Visa": ["visa inc"], "Walmart": ["walmart", "walmart labs"], "Snapdeal": ["snapdeal"], "OYO": ["oyo"],
}


SKILLS = [
    "python", "java", "javascript", "typescript", "go", "golang", "rust", "c++", "c", "c#", "kotlin", "swift", "php", "ruby", "scala", "sql", "bash",
    "react", "next.js", "node.js", "express", "django", "flask", "fastapi", "spring boot", "vue", "angular", "tailwind", "htmx", "flutter", "react native",
    "pytorch", "tensorflow", "keras", "scikit-learn", "pandas", "numpy", "hugging face", "transformers", "opencv", "xgboost",
    "machine learning", "deep learning", "nlp", "computer vision", "reinforcement learning", "llm", "llms", "rag", "agents", "multi-agent",
    "agentic", "langchain", "langgraph", "llamaindex", "crewai", "autogen", "prompt engineering", "fine-tuning", "lora", "embeddings",
    "vector database", "pinecone", "chromadb", "faiss", "qdrant", "weaviate", "pgvector", "ollama", "openai api", "mcp", "tool calling",
    "speech recognition", "tts", "asr", "diffusion models", "stable diffusion", "generative ai", "genai", "mlops", "model serving", "inference",
    "docker", "kubernetes", "aws", "gcp", "azure", "terraform", "ci/cd", "github actions", "linux", "git", "microservices", "rest api", "graphql",
    "grpc", "kafka", "redis", "postgresql", "mysql", "mongodb", "sqlite", "elasticsearch", "clickhouse", "opentelemetry", "observability",
    "spark", "airflow", "data engineering", "etl", "power bi", "tableau", "streamlit", "gradio", "selenium", "playwright", "web scraping",
    "blockchain", "solidity", "web3", "system design", "distributed systems", "data structures", "algorithms", "cuda", "gpu",
]

SECTORS = [
    "AI agents and tooling",
    "AI infrastructure",
    "ML infrastructure",
    "AI foundation models",
    "AI dev tools",
    "Voice AI",
    "Consumer AI",
    "Dev tools",
    "Career and hiring tech",
    "Fintech infra",
    "Security and compliance SaaS",
    "B2B SaaS",
    "Consumer",
    "Healthcare",
    "Other",
]

STAGES = ["Seed", "Series A", "Series B", "Early (YC)"]  # stages where a cold email reaches the founder
CITIES = ["Bangalore", "Mumbai", "Pune", "Hyderabad", "Delhi", "Gurugram", "Noida", "Chennai", "Kochi", "Surat", "Remote"]
CITY_ALIASES = {"bengaluru": "Bangalore", "bangalore": "Bangalore", "gurgaon": "Gurugram", "gurugram": "Gurugram",
                "new delhi": "Delhi", "delhi": "Delhi", "bombay": "Mumbai", "mumbai": "Mumbai", "navi mumbai": "Mumbai",
                "noida": "Noida", "chennai": "Chennai", "pune": "Pune", "hyderabad": "Hyderabad", "kochi": "Kochi"}


def clean(s: str) -> str:
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9+#]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _lookup(name: str, table: dict) -> str:
    c = f" {clean(name)} "
    best, best_len = "", 0
    for canon, aliases in table.items():
        for a in aliases + [canon.lower()]:
            a2 = clean(a)
            if a2 and f" {a2} " in c and len(a2) > best_len:
                best, best_len = canon, len(a2)
    return best


def normalize_college(name: str) -> str:
    """Canonical college key, or the cleaned string if not in the alias map."""
    return _lookup(name, COLLEGES) or clean(re.sub(r"\(.*?\)|,.*$", "", name))


def normalize_company(name: str) -> str:
    return _lookup(name, COMPANIES) or clean(name)


def find_colleges_in(text: str) -> list[str]:
    c = f" {clean(text)} "
    found = []
    for canon, aliases in COLLEGES.items():
        if any(f" {clean(a)} " in c for a in aliases):
            found.append(canon)
    return found


def find_skills_in(text: str) -> list[str]:
    low = " " + text.lower() + " "
    found = []
    for sk in SKILLS:
        pat = r"(?<![a-z0-9+#])" + re.escape(sk) + r"(?![a-z0-9+#])"
        if sk in {"c", "go"}:
            # too ambiguous in prose; require list-like context e.g. "C," "Go," "C/C++"
            pat = r"(?<![A-Za-z])" + re.escape(sk.capitalize() if sk != "c" else "C") + r"(?=\s*[,/|;)])"
            if re.search(pat, text):
                found.append(sk)
            continue
        if re.search(pat, low):
            found.append(sk)
    # collapse synonyms
    if "golang" in found and "go" not in found:
        found.append("go")
    found = [s for s in found if s not in {"golang", "llms"}]
    return found


def find_companies_in(text: str) -> list[str]:
    low = text.lower()
    return [canon for canon, aliases in COMPANIES.items()
            if any(re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", low) for a in aliases if len(a) > 2)]


STATE_CODES = {"mh": "Maharashtra", "ka": "Karnataka", "dl": "Delhi", "hr": "Haryana", "tn": "Tamil Nadu",
               "ts": "Telangana", "tg": "Telangana", "up": "Uttar Pradesh", "gj": "Gujarat", "wb": "West Bengal", "kl": "Kerala"}


def normalize_city(raw: str) -> str:
    low = (raw or "").lower()
    first = low.split(",")[0].strip()
    if first in STATE_CODES:
        return STATE_CODES[first]
    for k, v in CITY_ALIASES.items():
        if k in low:
            return v
    return (raw or "").split(",")[0].strip()
