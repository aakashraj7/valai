# VALAI: the idea

A locally deployable Agentic AI application that investigates scam websites and links cybercrime complaints.
TN Police Hackathon, "Agentic AI for Cyber Patrolling & Digital Intelligence". Team Syntax Terror, Chennai Institute of Technology.

This document describes the full design that we intend to build.

## The problem

Officers read complaints, open websites, look up domains, take screenshots and write notices by hand. Time is lost, scam sites change before the proof is saved, and complaints that share a phone number or UPI ID can look unrelated.

**Example:** three people lose money on three different "job offer" websites. The money goes to one UPI ID. Read one by one, these are three small cases. VALAI shows them as one operation.

## What VALAI does

1. **Read:** takes the daily NCRP file and keeps every complaint, of every crime type.
2. **Extract:** finds links, domains, social media IDs, emails, phones, UPI IDs and bank accounts in English, Tamil and Tanglish.
3. **Check history:** searches each clue in a local knowledge base and in blacklists.
4. **Investigate:** AI agents open suspicious sites in an isolated browser, follow buttons, redirects and QR codes to the payment details, and save evidence.
5. **Score and link:** gives website type, payment risk and overall risk, with a reason for each, and proposes linked cases.
6. **Verify:** an officer accepts, rejects or changes every result.
7. **Act and watch:** drafts the Section 79(3)(b) notice and monitors the site for changes.

## The two agents

- **Case agent:** decides which clue to follow next.
- **Browser agent:** decides what to click on each screen.

Both work within fixed limits. They cannot type, log in, submit, pay, download or solve a CAPTCHA.

## What makes it different

- It remembers every complaint, so links appear across crime types and over time.
- Every action has a "Why?": the reason, the proof and who decided.
- A link between cases needs two independent clues, one of them strong.
- Text on a web page or in a complaint is treated as evidence, never as an instruction.
- Today, Pending and Global views, and search by chat in Tamil or English.

## How it is deployed

The AI model and all case data stay on police machines. One server holds the data and has no internet. A separate browser machine visits websites and holds no case data.

**Planned tools:** Python and FastAPI, React, PostgreSQL, a local Qwen model, Playwright in containers, OpenCV and Tesseract.

## Safety

The risk score is calculated by fixed rules, not guessed by the AI. A blacklist match is a warning, not a finding. Nothing is sent without an authorised officer.
