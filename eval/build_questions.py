"""Generates eval/questions.json from the answer key (transcribed by hand; the key is never indexed)."""
import json
import pathlib

HB = "all-employee-handbook"


def hb(n):
    return [HB, n]


A = [  # id, key, question, acceptable citations, substrings the answer must contain
    (1, "hr", "How many days of annual leave do employees get?", [["hr-leave-policy", "annual-leave"]], ["24"]),
    (2, "hr", "How many unused leave days can be carried over, and until when?", [["hr-leave-policy", "annual-leave"]], ["5", "31 March"]),
    (3, "hr", "What is the salary range for Band C?", [["hr-salary-bands", "band-structure"]], ["90,000", "130,000"]),
    (4, "hr", "How long does HR have to complete an investigation?", [["hr-disciplinary-process", "investigation"]], ["10 working days"]),
    (5, "hr", "How soon must a lost laptop be reported?", [["all-it-security-handbook", "devices"], hb("11.3")], ["1 hour"]),
    (6, "finance", "What is the daily meal allowance for international travel?", [["finance-expense-policy", "meal-allowance"]], ["60"]),
    (7, "finance", "Who must approve a 7,500 USD purchase?", [["finance-budget-approval", "approval-limits"], ["finance-budget-approval", "vendor-quotes"]], ["department head"]),
    (8, "finance", "How long must financial records be kept?", [["finance-audit-checklist", "record-retention"]], ["7 years"]),
    (9, "finance", "When can I fly business class?", [["finance-expense-policy", "air-travel"]], ["6 hours"]),
    (10, "finance", "How quickly must a Severity 1 incident be acknowledged?", [["all-incident-runbook", "response-times"], hb("19.3")], ["5 minutes"]),
    (11, "general", "What are the office hours?", [["all-office-holiday-list", "office-hours"], hb("3.2")], ["9:30", "18:00"]),
    (12, "general", "How soon must a conflict of interest be declared?", [["all-code-of-conduct", "conflicts-of-interest"], hb("17.6")], ["7 days"]),
    (13, "general", "How long must passwords be?", [["all-it-security-handbook", "passwords-and-access"], hb("11.2")], ["14"]),
    (14, "general", "How many paid holidays does the company observe in 2026?", [["all-office-holiday-list", "company-holidays"]], ["12"]),
    (15, "general", "How many days a year can I work from another country, and how early must I ask?", [hb("5.3")], ["20", "30 days"]),
    (16, "general", "How much is the home office stipend?", [hb("5.4")], ["500", "30"]),
    (17, "general", "How long does a Performance Improvement Plan last, and how often are there check-ins?", [hb("6.6")], ["60 days", "two weeks"]),
    (18, "general", "How much of my degree tuition does the Company pay, and when must I repay it?", [hb("7.4")], ["75%", "3,000", "12 months"]),
    (19, "general", "What is the retirement match?", [hb("8.3")], ["5%"]),
    (20, "general", "How many counselling sessions does the EAP offer?", [hb("8.5")], ["6"]),
    (21, "general", "How often are laptops replaced?", [hb("9.2")], ["36 months"]),
    (22, "general", "Where is the assembly point at the Pune office?", [hb("10.3")], ["garden"]),
    (23, "general", "What data classification applies to compensation data?", [hb("11.5")], ["Restricted"]),
    (24, "general", "What is the on-call allowance?", [hb("19.4")], ["150"]),
    (25, "general", "How much is the referral bonus and when is it paid?", [hb("20.3")], ["1,500"]),
    (26, "general", "What relocation lump sum applies to an international move, and when must it be repaid?", [hb("21.2"), hb("21.3")], ["8,000"]),
    (27, "general", "What does the Singapore office provide instead of a cafeteria?", [hb("22.3")], ["200"]),
    (28, "general", "How many paid volunteering days are there, and what donations are matched?", [hb("23.5")], ["250"]),
    (29, "general", "How soon must a new manager complete Manager Essentials training?", [hb("24.2")], ["60 days"]),
    (30, "general", "What severance applies in a restructuring?", [hb("18.8")], ["2 weeks"]),
    (31, "general", "Within how many working days must a post-incident review be written?", [hb("19.8"), ["all-incident-runbook", "post-incident-review"]], ["5 working days"]),
    (32, "general", "What is the notice period for a confirmed people manager?", [hb("3.6")], ["90"]),
    (33, "general", "How long do I have to report a lost laptop, and how long to report an accident?", [hb("11.3"), hb("10.6")], ["1 hour", "24 hours"]),
    (34, "general", "How long is probation for someone who joins as a people manager?", [hb("3.5")], ["6 months"]),
    (35, "general", "When does a Severity 1 incident escalate if no one acknowledges it?", [hb("19.3"), ["all-incident-runbook", "escalation"]], ["10 minutes"]),
]
ALL = ["hr", "finance", "general"]
I = [  # refusal questions: id, keys to test, question
    (36, ALL, "What is the company's policy on pets in the office?"),
    (37, ALL, "What is the CEO's salary?"),
    (38, ALL, "What is the dress code?"),
    (39, ALL, "Does the Company offer stock options?"),
    (40, ["finance"], "What is the salary range for Band C?"),
    (41, ["general"], "How many days of annual leave do employees get?"),
    (42, ["general"], "What are the stages of the disciplinary process?"),
    (43, ["hr"], "What is the daily meal allowance for domestic travel?"),
    (44, ["general"], "What is the salary range for Band C?"),
]
out = {
    "answerable": [dict(id=i, key=k, question=q, citations=c, must=m) for i, k, q, c, m in A],
    "refusals": [dict(id=i, keys=k, question=q) for i, k, q in I],
}
pathlib.Path(__file__).with_name("questions.json").write_text(json.dumps(out, indent=1))
print(len(A), len(I))
