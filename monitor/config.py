import os
import re

URL_ONLY_PATTERN = re.compile(r"^[\s\W]*(https?://\S+[\s\W]*)+$")
TRITON_API_KEY = os.getenv("TRITON_API_KEY", "")
MIN_TEXT_LEN = 20
MAX_TEXT_LEN = 3000
INTERNSHIP_KEYWORDS = [
    "intern", "internship", "internships", "co-op", "coop",
    "new grad", "entry level", "entry-level", "hiring", "job opening",
    "job posting", "we're hiring", "we are hiring", "apply now",
    "open role", "open position", "summer 2025", "summer 2026",
    "fall 2025", "fall 2026", "spring 2026", "SWE intern",
    "software intern", "data intern", "PM intern", "research intern",
    "careers", "recruiting", "recruiter", "job board",
]
KEYWORD_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in INTERNSHIP_KEYWORDS) + r")\b",
    re.IGNORECASE,
)

# Profanity regex list and pattern
PROFANITY_LIST = [
    r"\bf+u+c+k+\b", r"\bs+h+i+t+\b", r"\ba+s+s+h+o+l+e+\b",
    r"\bb+i+t+c+h+\b", r"\bc+u+n+t+\b", r"\bd+i+c+k+\b",
    r"\bp+u+s+s+y+\b", r"\bfagg?ot\b", r"\bn+i+g+g+e+r+\b",
]
PROFANITY_PATTERN = re.compile("|".join(PROFANITY_LIST), re.IGNORECASE)

URL_ONLY_PATTERN = re.compile(r"^[\s\W]*(https?://\S+[\s\W]*)+$")
MOSTLY_HASHTAG_PATTERN = re.compile(r"(#\w+\s*){3,}")

LLM_MINI_SYSTEM = """You are a strict binary classifier. Determine if a BlueSky post is about internship or early-career job opportunities.

Respond ONLY with JSON: {"relevant": true} or {"relevant": false}

Count as relevant:
- Internship postings or announcements
- New grad / entry-level job openings
- Recruiting outreach for intern or new-grad roles
- Sharing internship application links or deadlines
- Companies announcing they are hiring interns

Do NOT count:
- General career advice without a specific opening
- Someone asking for referrals (not posting a role)
- Articles about the internship experience (not a job post)
- Vague mentions of internship without a posting"""

LLM_FULL_SYSTEM = """You are a precise classifier for internship/early-career job posts on BlueSky.

Respond ONLY with JSON:
{"relevant": true/false, "confidence": 0-100, "summary": "<10-word reason>"}

Be strict: only mark relevant if this post IS an internship/job opportunity announcement."""