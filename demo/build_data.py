"""Generate the made-up complaint and police-list files used by the demo.

Every name, number, account and domain here is invented. Domains use the
reserved .test ending so they can never resolve on the public internet.
"""
import csv
from pathlib import Path

OUT = Path(__file__).parent / "data"

HEADER = ["Acknowledgement No", "Complaint Date", "Category", "Victim Name",
          "Victim Mobile", "Crime Additional Information", "Suspect Details",
          "Amount Lost"]

GANG_UPI = "hr.recruit@okaxis"
GANG_PHONE = "90000 11223"


def row(number, date, category, name, mobile, story, suspect="", amount=0):
    return [number, date, category, name, mobile, story, suspect, amount]


PAST = [
    row("TN-2026-0107", "2026-03-11", "Online Threat", "Demo Victim A", "9800000101",
        f"A caller from {GANG_PHONE} threatened to share my photos unless I paid. "
        "He said his firm is Ravi Traders.", "", 2000),
    row("TN-2026-0219", "2026-06-02", "Phishing", "Demo Victim B", "9800000102",
        "I got an SMS link https://sbi-kyc-update.test/login asking for net banking "
        "details. Number was 90000 55667.", "", 15000),
    row("TN-2026-0302", "2026-07-19", "Loan App", "Demo Victim C", "9800000103",
        "Loan app agent on +91 90000 77889 asked processing fee to quickloan@okhdfc",
        "", 3500),
]

TODAY = [
    row("TN-2026-1001", "2026-12-26", "Job Fraud", "Demo Victim 1", "9800000001",
        "I saw a data entry job on http://careerhub-jobs.test/apply and paid Rs 499 "
        "registration fee. WhatsApp 90000 11223.", "", 499),
    row("TN-2026-1002", "2026-12-26", "Job Fraud", "Demo Victim 2", "9800000002",
        "enaku oru job offer vandhuchu http://tn-jobportal.test/ la. 499 kattinen "
        "aana reply illa. avanga number 9000011223", "", 499),
    row("TN-2026-1003", "2026-12-26", "Other", "Demo Victim 3", "9800000003",
        "வேலை வாய்ப்பு என்று http://easywork-apply.test/ இணையதளத்தில் 999 ரூபாய் "
        "கட்டினேன். பதில் இல்லை.", "", 999),
    row("TN-2026-1004", "2026-12-26", "Phishing", "Demo Victim 4", "9800000004",
        "Message said my KYC expires. Link sbi-kyc-update.test/login . Sender "
        "90000 55667", "", 8000),
    row("TN-2026-1005", "2026-12-26", "Investment Fraud", "Demo Victim 5", "9800000005",
        "Telegram channel t.me/double_money_tn promised double returns. Sent to "
        "account 123456789012 IFSC HDFC0001234", "", 45000),
    row("TN-2026-1006", "2026-12-26", "Online Threat", "Demo Victim 6", "9800000006",
        "Instagram user instagram.com/fake.profile.demo is sending abusive messages. "
        "Mail id abuser.demo@example.com", "", 0),
    row("TN-2026-1007", "2026-12-26", "Job Fraud", "Demo Victim 7", "9800000007",
        "Similar looking page http://careerhub-job.test/ asked for resume. I did not "
        "pay anything. Contact 90000 99001", "", 0),
    row("TN-2026-1008", "2026-12-26", "Cyber Bullying", "Demo Victim 8", "9800000008",
        "Unknown person keeps calling and abusing. No website or number to share.",
        "", 0),
]

BLACKLIST = [
    ["domain", "source", "listed_on", "reason", "status"],
    ["sbi-kyc-update.test", "Sample police block list", "2026-06-05",
     "Bank phishing", "Confirmed Blacklisted"],
    ["easywork-apply.test", "Sample public scam list", "2026-12-20",
     "Reported job scam", "Reported"],
]

GENUINE = [["domain"], ["sbi.co.in"], ["onlinesbi.sbi"], ["nic.in"], ["tn.gov.in"],
           ["careerhub-jobs.example"]]


def write(name, header, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    OUT.mkdir(exist_ok=True)
    write("past_complaints.csv", HEADER, PAST)
    write("today_complaints.csv", HEADER, TODAY)
    write("blacklist.csv", BLACKLIST[0], BLACKLIST[1:])
    write("genuine_domains.csv", GENUINE[0], GENUINE[1:])


if __name__ == "__main__":
    main()
