"""Candidate profiles and search roles. Replace examples with authorized data."""

CANDIDATE_ROLES = {
    "sample_candidate": {
        "primary_role": "Java Developer",
        "search_roles": ["Java Developer", "Java Engineer", "Backend Engineer"],
        "exclusion_keywords": ["hotlist", "fulltime", "available consultant", "bench"],
    }
}

CLIENTS = {
    "sample_candidate": {
        "name": "deku",
        "email": "deku170817@gmail.com",
        "phone": "9977665544",
        "linkedin": "https://www.linkedin.com/in/deku-undefined-70962b455/",
        "location": "nagpur",
        "relocation": "pune",
        "work_auth": "yes",
        "availability": "yes",
        "experience": "2 years",
        "resume_candidates": ["clients/sample_resume.docx", "clients/sample_resume.pdf"],
    }
}

US_INDICATORS = ["united states", "usa", "u.s.", "remote - us", "remote (us)"]
NON_USA_INDICATORS = ["india", "pune", "noida", "hyderabad, india", "canada", "uk", "united kingdom"]
US_STATE_CODES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
