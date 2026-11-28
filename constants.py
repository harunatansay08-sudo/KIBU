"""Fixed lists used by both the backend (validation) and the templates (select boxes).

Keeping them in ONE place means the form options and the server-side
validation can never disagree.
"""

# Cities shown in location filters and forms.
LOCATIONS = ["Girne", "Lefkoşa", "Gazimağusa", "Güzelyurt", "İskele", "Lefke"]

# Stored code -> Turkish label shown to the user.
EMPLOYMENT_TYPES = {
    "full_time": "Tam zamanlı",
    "part_time": "Yarı zamanlı",
    "internship": "Staj",
    "contract": "Sözleşmeli",
}

# Application status code -> (Turkish label, pill colour class in style.css)
APPLICATION_STATUSES = {
    "pending": ("Beklemede", "blue"),
    "under_review": ("İnceleniyor", "yellow"),
    "interview": ("Mülakat", "green"),
    "accepted": ("Kabul edildi", "green"),
    "rejected": ("Reddedildi", "red"),
    "withdrawn": ("Geri çekildi", "gray"),
}

# Statuses an EMPLOYER may choose. "withdrawn" is set only by the applicant.
EMPLOYER_STATUS_CHOICES = ["pending", "under_review", "interview", "accepted", "rejected"]

# An applicant may withdraw while the process is still open.
WITHDRAWABLE_STATUSES = ["pending", "under_review", "interview"]

# Applicant's answer to an interview proposal.
INTERVIEW_RESPONSES = {
    "pending": ("Yanıt bekleniyor", "yellow"),
    "accepted": ("Aday onayladı", "green"),
    "declined": ("Aday uygun değil", "red"),
}

INTERVIEW_MODES = {
    "in_person": "Yüz yüze",
    "online": "Online",
    "phone": "Telefon",
}

ROLES = {
    "seeker": "İş arayan",
    "employer": "İşveren",
}
