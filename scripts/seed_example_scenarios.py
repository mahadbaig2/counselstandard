"""
Example Law Firm - Complete Synthetic Seed Dataset (Scenarios A through T)
Populates isolated local database with coherent, anonymised commercial legal CRM data.
"""

import asyncio
import datetime
import hashlib
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import text
from apps.api.db.session import AsyncSessionLocal, Base, engine
from apps.api.db.models import (
    Organization, Role, User, StaffAccount, Service, Contact, ContactChannel,
    Enquiry, EnquiryDocument, ContactAttempt, Conversation, ConversationMessage,
    ConversationRead, ProviderEvent, ProviderLink, ProviderJob, AgentRun,
    AgentApproval, ApprovedKnowledge, AuditEvent
)


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def days_ago(d: int, hours: int = 0):
    return utcnow() - datetime.timedelta(days=d, hours=hours)


def days_ahead(d: int, hours: int = 0):
    return utcnow() + datetime.timedelta(days=d, hours=hours)


async def seed_example_data():
    async with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        print("[+] Clearing existing records for clean deterministic seed...")
        for model in [
            AuditEvent, AgentApproval, AgentRun, ConversationRead,
            ConversationMessage, Conversation, EnquiryDocument, ContactAttempt,
            ProviderJob, ProviderLink, ProviderEvent, ApprovedKnowledge,
            Enquiry, ContactChannel, Contact, Service, StaffAccount, User, Role, Organization
        ]:
            try:
                await session.execute(text(f"DELETE FROM {model.__tablename__}"))
            except Exception as e:
                print(f"[-] Note on {model.__tablename__}: {e}")
        await session.commit()

        print("[+] Seeding Example Law Firm organization and roles...")
        org = Organization(
            id="org-example-firm-001",
            name="Example Law Firm",
            jurisdiction="UK",
            currency="GBP",
            is_test=True,
            created_at=days_ago(60)
        )
        session.add(org)

        roles = [
            Role(
                id="role-management",
                name="Management",
                permissions=[
                    "enquiries:read", "enquiries:write", "enquiries:assign",
                    "proposals:approve", "metrics:read", "contacts:read",
                    "contacts:write", "users:manage"
                ]
            ),
            Role(
                id="role-intake",
                name="Intake & Client Services",
                permissions=[
                    "enquiries:read", "enquiries:write", "enquiries:assign",
                    "contacts:read", "contacts:write", "metrics:read"
                ]
            ),
            Role(
                id="role-restricted-guest",
                name="Associate (Restricted)",
                permissions=["enquiries:read"]
            )
        ]
        for r in roles:
            session.add(r)

        print("[+] Seeding staff identities...")
        users = [
            User(
                id="usr-demo-manager",
                name="Eleanor Vance",
                email="eleanor.vance@example.invalid",
                role_id="role-management",
                is_active=True,
                is_test=True,
                created_at=days_ago(60)
            ),
            User(
                id="usr-demo-solicitor",
                name="Marcus Thorne",
                email="marcus.thorne@example.invalid",
                role_id="role-intake",
                is_active=True,
                is_test=True,
                created_at=days_ago(60)
            ),
            User(
                id="usr-demo-reviewer",
                name="Sophie Chen",
                email="sophie.chen@example.invalid",
                role_id="role-restricted-guest",
                is_active=True,
                is_test=True,
                created_at=days_ago(60)
            ),
        ]
        for u in users:
            session.add(u)
            session.add(StaffAccount(
                user_id=u.id,
                auth_user_id=f"auth-{u.id}",
                normalized_email=u.email.lower(),
                status="ready",
                timezone="Europe/London",
                onboarded_at=days_ago(50),
                created_at=days_ago(60)
            ))

        print("[+] Seeding commercial legal service catalogue...")
        services = [
            Service(
                id="srv-corp-01",
                code="SRV-CORP-01",
                name="Corporate & Commercial Advisory",
                category="corporate_law",
                standard_fee=450,
                currency="GBP",
                is_active=True,
                is_test=True
            ),
            Service(
                id="srv-prop-01",
                code="SRV-PROP-01",
                name="Commercial Property & Lease Review",
                category="real_estate",
                standard_fee=1200,
                currency="GBP",
                is_active=True,
                is_test=True
            ),
            Service(
                id="srv-empl-01",
                code="SRV-EMPL-01",
                name="Employment Law & Executive Contracts",
                category="employment_law",
                standard_fee=850,
                currency="GBP",
                is_active=True,
                is_test=True
            ),
            Service(
                id="srv-reg-01",
                code="SRV-REG-01",
                name="Regulatory & GDPR Compliance",
                category="regulatory_compliance",
                standard_fee=1500,
                currency="GBP",
                is_active=True,
                is_test=True
            ),
            Service(
                id="srv-ip-01",
                code="SRV-IP-01",
                name="Intellectual Property & Trademarks",
                category="intellectual_property",
                standard_fee=950,
                currency="GBP",
                is_active=True,
                is_test=True
            ),
        ]
        for s in services:
            session.add(s)

        print("[+] Seeding 20 Coherent Commercial Scenarios (DEMO-ENQ-0001 to DEMO-ENQ-0020)...")
        scenarios = [
            {
                "letter": "A",
                "title": "Covent Garden Lease Renewal",
                "contact_id": "con-demo-0001",
                "display_con": "DEMO-CON-0001",
                "name": "David Sterling",
                "phone": "+447700900101",
                "email": "david.sterling@sterlingbrands.example.com",
                "enquiry_id": "enq-demo-0001",
                "display_enq": "DEMO-ENQ-0001",
                "service_id": "srv-prop-01",
                "request": "Negotiating a 5-year commercial lease renewal for our retail premises in Covent Garden. The landlord has introduced an onerous break clause and upward-only rent review formula. We need urgent advice before signing.",
                "source": "web_form",
                "stage": "contact_in_progress",
                "owner_id": "usr-demo-solicitor",
                "priority": "high",
                "next_action": "Review draft lease terms and compare with standard RICS commercial covenants",
                "next_action_due": days_ahead(2),
                "first_contact_at": days_ago(1),
                "created_at": days_ago(2),
                "facts": {"premise": "Covent Garden Retail", "term": "5 years", "issue": "Onerous break clause"},
                "has_conversation": True,
                "conv_status": "open",
                "messages": [
                    {"direction": "inbound", "kind": "text", "body": "Web enquiry submitted: Negotiating commercial lease renewal for Covent Garden premises.", "created_at": days_ago(2)},
                    {"direction": "outbound", "kind": "text", "body": "Thank you for contacting Example Law Firm. Marcus Thorne has been assigned to your commercial lease review.", "created_at": days_ago(2, -1)},
                    {"direction": "inbound", "kind": "text", "body": "Hi Marcus, confirming receipt of the web acknowledgement. Attaching the draft clause here as well.", "created_at": days_ago(1)},
                ],
                "has_provider_links": True,
                "asana_task_gid": "120489218101",
                "asana_task_url": "https://app.asana.com/0/120489218200/120489218101",
            },
            {
                "letter": "B",
                "title": "Executive Non-Compete Review",
                "contact_id": "con-demo-0002",
                "display_con": "DEMO-CON-0002",
                "name": "Amara Okafor",
                "phone": "+447700900102",
                "email": "amara.okafor@okaforglobal.example.com",
                "enquiry_id": "enq-demo-0002",
                "display_enq": "DEMO-ENQ-0002",
                "service_id": "srv-empl-01",
                "request": "Hello Example Law Firm. I was offered an executive director role at a fintech in Mayfair with non-compete covenants spanning 18 months post-termination. Is this enforceable under UK employment law?",
                "source": "whatsapp",
                "stage": "new",
                "owner_id": "usr-demo-solicitor",
                "priority": "medium",
                "next_action": "Assess restrictive covenant reasonableness against senior executive scope",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(0, 4),
                "facts": {"position": "Executive Director", "covenant_months": "18", "sector": "Fintech"},
                "has_conversation": True,
                "conv_status": "open",
                "messages": [
                    {"direction": "inbound", "kind": "text", "body": "Hello Example Law Firm. I was offered an executive director role at a fintech in Mayfair with non-compete covenants spanning 18 months post-termination. Is this enforceable under UK employment law?", "created_at": days_ago(0, 4)}
                ]
            },
            {
                "letter": "C",
                "title": "Shareholder Pre-Emption Dispute",
                "contact_id": "con-demo-0003",
                "display_con": "DEMO-CON-0003",
                "name": "Liam Gallagher",
                "phone": "+447700900103",
                "email": "liam.gallagher@manchestercreative.example.com",
                "enquiry_id": "enq-demo-0003",
                "display_enq": "DEMO-ENQ-0003",
                "service_id": "srv-corp-01",
                "request": "Formal dispute between 50/50 shareholders regarding intellectual property rights assignment and dividend distribution following founding director resignation.",
                "source": "staff_entry",
                "stage": "qualification_pending",
                "owner_id": "usr-demo-manager",
                "priority": "urgent",
                "next_action": "Complete review of Articles of Association and Shareholder Agreement Clause 14",
                "next_action_due": days_ahead(0, 6),
                "first_contact_at": days_ago(3),
                "qualified_at": days_ago(1),
                "created_at": days_ago(4),
                "facts": {"split": "50/50", "subject": "IP assignment and dividend freeze", "document": "Shareholders Agreement"},
                "has_document": True,
                "doc_name": "Shareholders_Agreement_Extract_Executed.pdf",
                "doc_state": "verified",
                "doc_extraction": "ready",
                "doc_filing": "verified",
                "doc_report_state": "ready",
                "doc_extracted_text": (
                    "DATED 12 MARCH 2021\n"
                    "MANCHESTER CREATIVE LTD — SHAREHOLDERS' AGREEMENT (EXECUTED EXTRACT)\n\n"
                    "CLAUSE 14: RESTRICTIVE COVENANTS, GOOD LEAVER / BAD LEAVER & TRANSFER OF SHARES\n"
                    "14.1 No Shareholder shall without prior written unanimous board consent transfer, charge, or assign any legal or beneficial interest in any Ordinary Share.\n"
                    "14.2 Compulsory Transfer Notice: Upon cessation of directorship for any reason, the Departing Shareholder shall be deemed to have served a Transfer Notice offering all Option Shares to the Continuing Shareholders pro rata at Fair Market Value certified by the Independent Reporting Accountants within 28 business days.\n"
                    "14.3 Intellectual Property Vesting: All copyright, design rights, source code, and brand assets created by any Founder or Director in the course of company business vest exclusively and irrevocably in Manchester Creative Ltd.\n"
                    "14.4 Dividend Suspension: Pending completion of a Compulsory Transfer under Clause 14.2, voting rights attached to Option Shares shall be suspended and dividends accrued into an escrow reserve."
                ),
                "doc_assessment": (
                    "The pre-emption and compulsory transfer provisions in Clause 14.2 are clear and enforceable under English company law. "
                    "The departing director's purported third-party IP assignment contravenes Clause 14.3 and is void without unanimous board consent."
                ),
                "doc_report_text": (
                    "PRELIMINARY ADVISORY NOTE: SHAREHOLDER TRANSFER & IP VESTING\n"
                    "Prepared by: Eleanor Vance, Managing Partner · Example Law Firm\n"
                    "Client: Liam Gallagher (Manchester Creative Ltd) · Reference: DEMO-ENQ-0003\n\n"
                    "1. Executive Summary\n"
                    "The resignation of the co-founding director on 18 October automatically triggered a Deemed Transfer Notice under Clause 14.2 of the Executed Shareholders' Agreement dated 12 March 2021.\n\n"
                    "2. Key Findings from Executed Instrument\n"
                    "• Share Transfer Restriction (Clause 14.1): Any external transfer without prior written consent is ineffective for registration.\n"
                    "• Valuation Window (Clause 14.2): The company has 28 business days to instruct the Independent Reporting Accountants to certify Fair Market Value.\n"
                    "• Intellectual Property (Clause 14.3): All studio deliverables and underlying IP remain vested solely in the company.\n\n"
                    "3. Recommended Next Steps\n"
                    "Serve a formal Board Counter-Notice exercising pre-emption rights before 14 November and notify the company's registrars not to record any third-party transfer."
                ),
                "doc_pages": [
                    {
                        "page": 1,
                        "title": "Executed Cover & Parties Schedule",
                        "text": "DATED 12 MARCH 2021 — SHAREHOLDERS' AGREEMENT relating to Manchester Creative Ltd (Company No. 11849203). Parties: (1) Liam Gallagher, (2) Julian Vance-Sterling, (3) Manchester Creative Ltd."
                    },
                    {
                        "page": 2,
                        "title": "Clause 14 — Transfer of Shares & IP Vesting",
                        "text": "14.1 Restriction on disposal. 14.2 Deemed Transfer Notice upon cessation of office. 14.3 Exclusive company ownership of Foreground & Background Intellectual Property."
                    }
                ],
                "has_provider_links": True,
                "asana_task_gid": "120489218201",
                "asana_task_url": "https://app.asana.com/0/120489218200/120489218201",
                "sharepoint_url": "https://example.sharepoint.com/sites/Matters/DEMO-ENQ-0003/Shareholders_Agreement_Extract_Executed.pdf"
            },
            {
                "letter": "D",
                "title": "Section 146 Lease Forfeiture Notice",
                "contact_id": "con-demo-0004",
                "display_con": "DEMO-CON-0004",
                "name": "Elena Rostova",
                "phone": "+447700900104",
                "email": "elena.rostova@rostovadesign.example.com",
                "enquiry_id": "enq-demo-0004",
                "display_enq": "DEMO-ENQ-0004",
                "service_id": "srv-prop-01",
                "request": "Landlord attempting to forfeit our commercial design studio lease in Clerkenwell citing alleged repair breaches under a Section 146 notice.",
                "source": "web_form",
                "stage": "contact_in_progress",
                "owner_id": "usr-demo-solicitor",
                "priority": "high",
                "next_action": "Request clearer copy of page 2 of the Section 146 notice from client",
                "next_action_due": days_ago(0, 5),  # Overdue today
                "first_contact_at": days_ago(1),
                "created_at": days_ago(1, 6),
                "facts": {"premise": "Clerkenwell Studio", "notice": "Section 146 LPA 1925", "issue": "Page 2 scan illegible"},
                "has_document": True,
                "doc_name": "Notice_Section_146_Scan_Blurry.pdf",
                "doc_state": "needs_review",
                "doc_extraction": "failed",
                "doc_filing": "verified",
                "doc_report_state": "blocked",
                "doc_last_error": "Page 2 is difficult to read. Request a clearer copy.||OCR low confidence score (0.24 < 0.80): resolution below 150 DPI and heavy skewing detected on page 2.",
                "doc_extracted_text": None,
                "doc_assessment": None,
                "doc_report_text": None,
                "doc_pages": [
                    {
                        "page": 1,
                        "title": "Page 1 — Statutory Notice Header (Readable)",
                        "text": "LAW OF PROPERTY ACT 1925, SECTION 146 — NOTICE BEFORE FORFEITURE OF LEASE. To: Rostova Design Studio Ltd, Unit 4B Clerkenwell Workshops, London EC1R 5DF. Take notice that the Landlord alleges breaches of the repairing covenants listed in the Schedule on Page 2."
                    },
                    {
                        "page": 2,
                        "title": "Page 2 — Schedule of Alleged Dilapidations (Low Legibility Scan)",
                        "text": ""
                    }
                ],
                "sharepoint_url": "https://example.sharepoint.com/sites/Matters/DEMO-ENQ-0004/Notice_Section_146_Scan_Blurry.pdf",
                "is_review_item": True,
                "review_reason": "Page 2 is difficult to read. Request a clearer copy."
            },
            {
                "letter": "E",
                "title": "Corporate Record Retention Scope Check",
                "contact_id": "con-demo-0005",
                "display_con": "DEMO-CON-0005",
                "name": "Robert Hayes",
                "phone": "+447700900105",
                "email": "robert.hayes@hayeslogistics.example.com",
                "enquiry_id": "enq-demo-0005",
                "display_enq": "DEMO-ENQ-0005",
                "service_id": "srv-reg-01",
                "request": "Seeking clarity on corporate record retention and statutory audit requirements for our logistics subsidiary.",
                "source": "web_form",
                "stage": "contact_in_progress",
                "owner_id": "usr-demo-solicitor",
                "priority": "low",
                "next_action": "Confirm whether client intended to upload corporate statutory books instead of personal tax return",
                "next_action_due": days_ahead(3),
                "first_contact_at": days_ago(1),
                "created_at": days_ago(2),
                "facts": {"entity": "Hayes Logistics Ltd", "document_uploaded": "Personal SA100 Tax Return"},
                "has_document": True,
                "doc_name": "Personal_Self_Assessment_Tax_Return_2025.pdf",
                "doc_state": "needs_review",
                "doc_extraction": "ready",
                "doc_filing": "waiting",
                "doc_report_state": "blocked",
                "doc_last_error": "Document may be unrelated to this corporate enquiry.||Scope classifier flagged personal tax return (SA100) uploaded under Corporate & Regulatory service line.",
                "doc_extracted_text": (
                    "HM REVENUE & CUSTOMS — SELF ASSESSMENT TAX RETURN (SA100) 2024–2025\n"
                    "Taxpayer Name: Robert Edward Hayes · UTR: 48291 03948\n"
                    "Section 1: UK Interest and Personal Dividends Received (£14,250.00)\n"
                    "Section 2: Residential Property Rental Income — Private Portfolio (£22,400.00)\n"
                    "Declaration: Individual personal tax calculation for the year ended 5 April 2025."
                ),
                "doc_assessment": (
                    "Document may be unrelated: The uploaded file is an individual personal Self Assessment tax return (SA100). "
                    "Example Law Firm advises on corporate governance and commercial law rather than personal income tax. Confirm if the client meant to upload the subsidiary's statutory books."
                ),
                "doc_report_text": None,
                "doc_pages": [
                    {
                        "page": 1,
                        "title": "HMRC SA100 Personal Tax Summary (2024–25)",
                        "text": "HM Revenue & Customs Individual Self Assessment Return for Robert Edward Hayes. Residential rental and personal dividend schedule."
                    }
                ],
                "is_review_item": True,
                "review_reason": "Document may be unrelated"
            },
            {
                "letter": "F",
                "title": "Out-of-Scope Criminal Investigation Referral",
                "contact_id": "con-demo-0006",
                "display_con": "DEMO-CON-0006",
                "name": "Zainab Malik",
                "phone": "+447700900106",
                "email": "zainab.malik@malikshipping.example.com",
                "enquiry_id": "enq-demo-0006",
                "display_enq": "DEMO-ENQ-0006",
                "service_id": "srv-corp-01",
                "request": "Can Example Law Firm represent an executive in an ongoing criminal fraud investigation initiated by the Serious Fraud Office?",
                "source": "web_form",
                "stage": "qualification_pending",
                "owner_id": "usr-demo-manager",
                "priority": "high",
                "next_action": "Send specialist regulatory defence referral list and decline instruction",
                "next_action_due": days_ago(0, 3),  # Overdue today
                "first_contact_at": days_ago(1),
                "created_at": days_ago(1, 8),
                "facts": {"area": "Criminal Fraud", "agency": "SFO", "status": "Out of scope"}
            },
            {
                "letter": "G",
                "title": "Management Buyout & Cross-Guarantee Release",
                "contact_id": "con-demo-0007",
                "display_con": "DEMO-CON-0007",
                "name": "Arthur Pendelton",
                "phone": "+447700900107",
                "email": "arthur.p@pendeltoncapital.example.com",
                "enquiry_id": "enq-demo-0007",
                "display_enq": "DEMO-ENQ-0007",
                "service_id": "srv-corp-01",
                "request": "Confidential management buyout of minority shareholder bloc with bank cross-guarantee release.",
                "source": "whatsapp",
                "stage": "contact_in_progress",
                "owner_id": "usr-demo-manager",
                "priority": "urgent",
                "next_action": "Draft mutual non-disclosure agreement and schedule partner call",
                "next_action_due": days_ahead(1),
                "first_contact_at": days_ago(2),
                "created_at": days_ago(2),
                "facts": {"transaction": "Management Buyout", "facility": "Cross-guarantee release"},
                "has_conversation": True,
                "conv_status": "human",
                "conv_assigned": "usr-demo-manager",
                "messages": [
                    {"direction": "inbound", "kind": "text", "body": "We need immediate partner engagement on an MBO with cross-guarantee releases. Very sensitive.", "created_at": days_ago(2)},
                    {"direction": "outbound", "kind": "text", "body": "Arthur, Eleanor Vance here. I have taken over this thread personally to preserve full confidentiality. Reviewing your terms now.", "created_at": days_ago(2, -1)},
                    {"direction": "inbound", "kind": "text", "body": "Thank you Eleanor. Looking forward to your call.", "created_at": days_ago(1)},
                ]
            },
            {
                "letter": "H",
                "title": "UK-US Data Transfer Impact Assessment",
                "contact_id": "con-demo-0008",
                "display_con": "DEMO-CON-0008",
                "name": "Nadia Petrova",
                "phone": "+447700900108",
                "email": "nadia.petrova@petrovalabs.example.com",
                "enquiry_id": "enq-demo-0008",
                "display_enq": "DEMO-ENQ-0008",
                "service_id": "srv-reg-01",
                "request": "Urgent cross-border data transfer impact assessment following UK-US data bridge updates for clinical SaaS platform.",
                "source": "web_form",
                "stage": "contact_in_progress",
                "owner_id": "usr-demo-solicitor",
                "priority": "high",
                "next_action": "Follow up on signed UK Addendum to Standard Contractual Clauses",
                "next_action_due": days_ago(1, 4),  # Overdue
                "first_contact_at": days_ago(4),
                "created_at": days_ago(5),
            },
            {
                "letter": "I",
                "title": "UK IPO Class 42 Trademark Conflict",
                "contact_id": "con-demo-0009",
                "display_con": "DEMO-CON-0009",
                "name": "Julian Mercer",
                "phone": "+447700900109",
                "email": "julian.mercer@mercertech.example.com",
                "enquiry_id": "enq-demo-0009",
                "display_enq": "DEMO-ENQ-0009",
                "service_id": "srv-ip-01",
                "request": "Competitor registered an identical trademark for Class 42 SaaS software in the UK Intellectual Property Office. We require a formal Cease & Desist notice.",
                "source": "web_form",
                "stage": "new",
                "owner_id": None,  # Unassigned
                "priority": "urgent",
                "next_action": "Assign IP specialist to conduct UK IPO trademark conflict check",
                "next_action_due": days_ahead(0, 3),
                "created_at": days_ago(0, 3),
            },
            {
                "letter": "J",
                "title": "European Pharmaceutical Patent Licensing",
                "contact_id": "con-demo-0010",
                "display_con": "DEMO-CON-0010",
                "name": "Claire Dupont",
                "phone": "+447700900110",
                "email": "claire.dupont@dupontpharma.example.com",
                "enquiry_id": "enq-demo-0010",
                "display_enq": "DEMO-ENQ-0010",
                "service_id": "srv-ip-01",
                "request": "Exclusive patent licensing agreement for European pharmaceutical distribution rights.",
                "source": "web_form",
                "stage": "qualified_ready_for_meeting",
                "owner_id": "usr-demo-manager",
                "priority": "medium",
                "qualification_summary": "Qualified corporate prospect. Budget approved. Preference stated: Thursday 3:00 PM London time. Pending partner calendar confirmation.",
                "next_action": "Confirm partner availability and send calendar invitation",
                "next_action_due": days_ahead(1),
                "first_contact_at": days_ago(3),
                "qualified_at": days_ago(1),
                "created_at": days_ago(3),
            },
            {
                "letter": "K",
                "title": "Medical Group Partnership Partition",
                "contact_id": "con-demo-0011",
                "display_con": "DEMO-CON-0011",
                "name": "Lucas Vance",
                "phone": "+447700900111",
                "email": "lucas.vance@vancemedical.example.com",
                "enquiry_id": "enq-demo-0011",
                "display_enq": "DEMO-ENQ-0011",
                "service_id": "srv-corp-01",
                "request": "Partnership dissolution and asset partition for medical diagnostic group.",
                "source": "staff_entry",
                "stage": "meeting_completed",
                "owner_id": "usr-demo-manager",
                "priority": "high",
                "first_contact_at": days_ago(5),
                "qualified_at": days_ago(3),
                "meeting_at": days_ago(1),
                "meeting_completed_at": days_ago(1),
                "meeting_outcome": "Consultation held with Managing Partner. Partner asset valuation agreed at £2.4M. Both sides prefer structured mediation over court litigation.",
                "next_action": "Prepare formal Terms of Engagement and Scope of Advisory",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(6),
            },
            {
                "letter": "L",
                "title": "Shoreditch Freehold Office Park Acquisition",
                "contact_id": "con-demo-0012",
                "display_con": "DEMO-CON-0012",
                "name": "Miriam Al-Mansoor",
                "phone": "+447700900112",
                "email": "miriam.m@almansoorgroup.example.com",
                "enquiry_id": "enq-demo-0012",
                "display_enq": "DEMO-ENQ-0012",
                "service_id": "srv-prop-01",
                "request": "Acquisition of £14M freehold commercial office park in Shoreditch.",
                "source": "web_form",
                "stage": "decision_engagement",
                "owner_id": "usr-demo-manager",
                "priority": "urgent",
                "management_decision": "Approved by Eleanor Vance on 28 Oct 2026. Fixed advisory fee £28,000 + disbursements.",
                "decision_outcome": "approved",
                "next_action": "Send engagement pack for electronic signature",
                "next_action_due": days_ahead(1),
                "first_contact_at": days_ago(7),
                "qualified_at": days_ago(5),
                "meeting_at": days_ago(3),
                "meeting_completed_at": days_ago(3),
                "created_at": days_ago(8),
                "has_provider_links": True,
                "asana_task_gid": "120489218212",
                "asana_task_url": "https://app.asana.com/0/120489218200/120489218212",
            },
            {
                "letter": "M",
                "title": "National Hospitality Franchise Master Agreement",
                "contact_id": "con-demo-0013",
                "display_con": "DEMO-CON-0013",
                "name": "Thomas Bradley",
                "phone": "+447700900113",
                "email": "thomas.bradley@bradleyhospitality.example.com",
                "enquiry_id": "enq-demo-0013",
                "display_enq": "DEMO-ENQ-0013",
                "service_id": "srv-corp-01",
                "request": "National franchise master agreement and disclosure documentation review.",
                "source": "web_form",
                "stage": "closed",
                "disposition": "converted",
                "closure_reason": "Engagement letter executed and retainer deposit received. Matter onboarded to Practice Management.",
                "owner_id": "usr-demo-manager",
                "priority": "medium",
                "first_contact_at": days_ago(14),
                "qualified_at": days_ago(12),
                "meeting_at": days_ago(10),
                "meeting_completed_at": days_ago(10),
                "closed_at": days_ago(2),
                "created_at": days_ago(16),
            },
            {
                "letter": "N",
                "title": "Environmental Agency Compliance Audit",
                "contact_id": "con-demo-0014",
                "display_con": "DEMO-CON-0014",
                "name": "Fiona Campbell",
                "phone": "+447700900114",
                "email": "fiona.campbell@campbellrenewables.example.com",
                "enquiry_id": "enq-demo-0014",
                "display_enq": "DEMO-ENQ-0014",
                "service_id": "srv-reg-01",
                "request": "Environmental agency regulatory audit compliance review for Scottish wind farm subsidiary.",
                "source": "web_form",
                "stage": "qualification_pending",
                "owner_id": "usr-demo-solicitor",
                "priority": "medium",
                "next_action": "Retry SharePoint upload for environmental audit bundle",
                "next_action_due": days_ahead(0, 2),
                "first_contact_at": days_ago(1),
                "created_at": days_ago(2),
                "has_provider_failure": True,
                "is_review_item": True,
                "review_reason": "Upload interrupted. Ready to retry.||SharePoint Graph API: 504 Gateway Timeout while streaming document chunk (attempt 1/3)"
            },
            {
                "letter": "O",
                "title": "Commercial Subletting Consent Review",
                "contact_id": "con-demo-0015",
                "display_con": "DEMO-CON-0015",
                "name": "Michael Brown",
                "phone": "+447700900115",
                "email": "michael.brown@brownholdings.example.com",
                "enquiry_id": "enq-demo-0015",
                "display_enq": "DEMO-ENQ-0015",
                "service_id": "srv-prop-01",
                "request": "Commercial subletting rights review for Canary Wharf floor plate under existing headlease.",
                "source": "web_form",
                "stage": "new",
                "owner_id": "usr-demo-solicitor",
                "priority": "medium",
                "next_action": "Confirm registered company number before merging with existing contact record",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(0, 2),
            },
            {
                "letter": "P",
                "title": "Series B Preferred Share Subscription",
                "contact_id": "con-demo-0016",
                "display_con": "DEMO-CON-0016",
                "name": "Victoria Sterling-Hayes",
                "phone": "+447700900116",
                "email": "v.hayes@kensingtonventures.example.com",
                "enquiry_id": "enq-demo-0016",
                "display_enq": "DEMO-ENQ-0016",
                "service_id": "srv-corp-01",
                "request": "Lead investor counsel for £6.5M Series B preferred share subscription and amended articles of association.",
                "source": "staff_entry",
                "stage": "closed",
                "disposition": "converted",
                "closure_reason": "Client care letter counter-signed and KYC verification completed. Matter opened.",
                "owner_id": "usr-demo-manager",
                "priority": "high",
                "first_contact_at": days_ago(18),
                "qualified_at": days_ago(15),
                "meeting_at": days_ago(12),
                "meeting_completed_at": days_ago(12),
                "closed_at": days_ago(4),
                "created_at": days_ago(20),
            },
            {
                "letter": "Q",
                "title": "Software Escrow & SaaS Master Services Agreement",
                "contact_id": "con-demo-0017",
                "display_con": "DEMO-CON-0017",
                "name": "Henrik Lindqvist",
                "phone": "+447700900117",
                "email": "henrik.lindqvist@nordiccloud.example.com",
                "enquiry_id": "enq-demo-0017",
                "display_enq": "DEMO-ENQ-0017",
                "service_id": "srv-ip-01",
                "request": "Tri-party source code escrow agreement and enterprise SaaS SLA liability cap negotiation with UK banking client.",
                "source": "web_form",
                "stage": "new",
                "owner_id": None,  # Unassigned
                "priority": "high",
                "next_action": "Allocate commercial technology specialist and review liability cap schedule",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(0, 5),
            },
            {
                "letter": "R",
                "title": "Senior Partner Team Move & Garden Leave Advisory",
                "contact_id": "con-demo-0018",
                "display_con": "DEMO-CON-0018",
                "name": "oliver.grant@grantadvisory.example.com",
                "name": "Oliver Grant",
                "phone": "+447700900118",
                "email": "oliver.grant@grantadvisory.example.com",
                "enquiry_id": "enq-demo-0018",
                "display_enq": "DEMO-ENQ-0018",
                "service_id": "srv-empl-01",
                "request": "Advisory on garden leave obligations and non-solicitation clauses for three lateral hires joining our London practice.",
                "source": "staff_entry",
                "stage": "meeting_booked",
                "owner_id": "usr-demo-manager",
                "priority": "high",
                "qualification_summary": "Qualified employment advisory instruction. Consultation scheduled with Eleanor Vance.",
                "first_contact_at": days_ago(4),
                "qualified_at": days_ago(2),
                "meeting_at": days_ahead(1, 2),
                "next_action": "Prepare partner briefing bundle ahead of scheduled consultation",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(5),
            },
            {
                "letter": "S",
                "title": "Series A Warrant Instrument Review",
                "contact_id": "con-demo-0019",
                "display_con": "DEMO-CON-0019",
                "name": "Priya Nair",
                "phone": "+447700900119",
                "email": "priya.nair@thamesbiotech.example.com",
                "enquiry_id": "enq-demo-0019",
                "display_enq": "DEMO-ENQ-0019",
                "service_id": "srv-corp-01",
                "request": "Review of convertible loan note and warrant instrument terms for Cambridge life sciences spin-out.",
                "source": "web_form",
                "stage": "qualified_ready_for_meeting",
                "owner_id": "usr-demo-solicitor",
                "priority": "medium",
                "qualification_summary": "Cleared conflict check. Client requested introductory partner call next Tuesday.",
                "first_contact_at": days_ago(3),
                "qualified_at": days_ago(1),
                "next_action": "Issue calendar invitation for introductory corporate partner call",
                "next_action_due": days_ahead(2),
                "created_at": days_ago(4),
            },
            {
                "letter": "T",
                "title": "Residential Conveyancing Enquiry (Referred Out)",
                "contact_id": "con-demo-0020",
                "display_con": "DEMO-CON-0020",
                "name": "charlotte.webb@example.com",
                "name": "Charlotte Webb",
                "phone": "+447700900120",
                "email": "charlotte.webb@webbconsulting.example.com",
                "enquiry_id": "enq-demo-0020",
                "display_enq": "DEMO-ENQ-0020",
                "service_id": "srv-prop-01",
                "request": "Seeking conveyancing quote for a private residential flat purchase in Richmond.",
                "source": "web_form",
                "stage": "closed",
                "disposition": "closed_unqualified",
                "closure_reason": "Example Law Firm exclusively handles commercial real estate; referred prospect to panel residential conveyancers.",
                "owner_id": "usr-demo-solicitor",
                "priority": "low",
                "first_contact_at": days_ago(6),
                "closed_at": days_ago(5),
                "created_at": days_ago(7),
            },
        ]

        for s in scenarios:
            # 1. Contact
            c = Contact(
                id=s["contact_id"],
                display_id=s["display_con"],
                full_name=s["name"],
                primary_phone=s["phone"],
                primary_email=s["email"],
                preferred_language="en",
                relationship_type="client" if s.get("disposition") == "converted" else "prospect",
                is_test=True,
                created_at=s["created_at"]
            )
            session.add(c)
            session.add(ContactChannel(contact_id=c.id, channel_type="phone", value=s["phone"], is_primary=True))
            session.add(ContactChannel(contact_id=c.id, channel_type="email", value=s["email"], is_primary=False))

            # 2. Enquiry
            e = Enquiry(
                id=s["enquiry_id"],
                display_id=s["display_enq"],
                contact_id=c.id,
                service_id=s["service_id"],
                source_channel=s["source"],
                original_request=s["request"],
                extracted_summary=s.get("request"),
                confirmed_facts=s.get("facts", {}),
                stage=s["stage"],
                disposition=s.get("disposition"),
                closure_reason=s.get("closure_reason"),
                qualification_summary=s.get("qualification_summary"),
                meeting_at=s.get("meeting_at"),
                meeting_outcome=s.get("meeting_outcome"),
                management_decision=s.get("management_decision"),
                decision_outcome=s.get("decision_outcome"),
                first_contact_at=s.get("first_contact_at"),
                qualified_at=s.get("qualified_at"),
                meeting_completed_at=s.get("meeting_completed_at"),
                closed_at=s.get("closed_at"),
                priority=s["priority"],
                owner_id=s["owner_id"],
                next_action=s.get("next_action"),
                next_action_due=s.get("next_action_due"),
                version=1,
                is_test=True,
                created_at=s["created_at"],
                updated_at=s["created_at"]
            )
            session.add(e)

            # 3. Document if applicable
            if s.get("has_document"):
                doc = EnquiryDocument(
                    id=f"doc-{s['enquiry_id']}",
                    enquiry_id=e.id,
                    source_provider="sharepoint" if s.get("sharepoint_url") else "web_upload",
                    source_id=f"src-{s['enquiry_id']}",
                    file_name=s["doc_name"],
                    file_size_bytes=s.get("doc_size", 420000),
                    mime_type="application/pdf",
                    sha256=hashlib.sha256(s["doc_name"].encode()).hexdigest(),
                    state=s["doc_state"],
                    extraction_state=s.get("doc_extraction", "ready"),
                    filing_state=s.get("doc_filing", "waiting"),
                    report_state=s.get("doc_report_state", "ready"),
                    extracted_text=s.get("doc_extracted_text"),
                    assessment_text=s.get("doc_assessment"),
                    report_text=s.get("doc_report_text"),
                    pages_data=s.get("doc_pages", []),
                    sharepoint_web_url=s.get("sharepoint_url"),
                    last_error=s.get("doc_last_error"),
                    created_at=s["created_at"],
                    updated_at=s["created_at"]
                )
                session.add(doc)

            # 4. Conversation if applicable
            if s.get("has_conversation"):
                conv = Conversation(
                    id=f"conv-{s['enquiry_id']}",
                    contact_id=c.id,
                    enquiry_id=e.id,
                    phone_number_id="447700900000",
                    wa_id=s["phone"].replace("+", ""),
                    status=s.get("conv_status", "open"),
                    assigned_user_id=s.get("conv_assigned"),
                    intake_data=s.get("facts", {}),
                    is_test=True,
                    created_at=s["created_at"],
                    updated_at=s["created_at"]
                )
                session.add(conv)
                for idx, m in enumerate(s.get("messages", [])):
                    session.add(ConversationMessage(
                        id=f"msg-{s['enquiry_id']}-{idx+1}",
                        conversation_id=conv.id,
                        provider_message_id=f"wamid.demo.{s['enquiry_id']}.{idx+1}",
                        direction=m["direction"],
                        kind=m["kind"],
                        body=m["body"],
                        state="delivered",
                        created_at=m["created_at"],
                        sent_at=m["created_at"]
                    ))

            # 5. Provider links / jobs
            if s.get("has_provider_links"):
                if s.get("asana_task_gid"):
                    session.add(ProviderLink(
                        id=f"pl-asana-{s['enquiry_id']}",
                        enquiry_id=e.id,
                        provider="asana",
                        resource_type="task",
                        external_id=s["asana_task_gid"],
                        web_url=s["asana_task_url"],
                        sync_state="synced",
                        snapshot={"name": f"{s['display_enq']} · {s['name']} — {s['title']}", "completed": False},
                        last_synced_at=days_ago(0, 2),
                        created_at=s["created_at"]
                    ))
                if s.get("sharepoint_url"):
                    session.add(ProviderLink(
                        id=f"pl-sharepoint-{s['enquiry_id']}",
                        enquiry_id=e.id,
                        provider="sharepoint",
                        resource_type="drive_item",
                        external_id=f"sp-item-{s['enquiry_id']}",
                        web_url=s["sharepoint_url"],
                        sync_state="synced",
                        snapshot={"file_name": s.get("doc_name", "Matter_Folder")},
                        last_synced_at=days_ago(0, 2),
                        created_at=s["created_at"]
                    ))

            if s.get("has_provider_failure"):
                session.add(ProviderJob(
                    id=f"pj-failed-{s['enquiry_id']}",
                    job_key=f"job-sp-sync-{s['enquiry_id']}",
                    provider="sharepoint",
                    operation="upload_file",
                    enquiry_id=e.id,
                    payload={"file_name": "Environmental_Audit_Submission_Bundle.pdf"},
                    state="failed",
                    attempts=1,
                    last_error=s["review_reason"],
                    created_at=s["created_at"]
                ))

            # 6. Audit trail
            session.add(AuditEvent(
                id=f"aud-{s['enquiry_id']}-init",
                actor_id=s["owner_id"] or "usr-demo-solicitor",
                actor_name="Marcus Thorne" if s["owner_id"] == "usr-demo-solicitor" else "Eleanor Vance",
                client_surface="ui" if s["source"] == "staff_entry" else "api",
                operation="create_enquiry",
                entity_type="enquiry",
                entity_id=e.id,
                before_state=None,
                after_state={"stage": s["stage"], "next_action": s.get("next_action")},
                correlation_id=f"corr-{s['enquiry_id']}",
                timestamp=s["created_at"]
            ))

        print("[+] Seeding Approved Knowledge base sources...")
        knowledge_sources = [
            {
                "id": "kno-demo-001",
                "title": "Example Law Firm Commercial Engagement Guidelines 2026",
                "path": "sites/ExampleFirm/Knowledge/Commercial_Engagement_Guidelines_2026.docx",
                "state": "approved",
                "content": """EXAMPLE LAW FIRM - COMMERCIAL ENGAGEMENT POLICY
1. Client Due Diligence & KYC
Every prospective corporate client must supply Certificate of Incorporation, Register of Directors, and proof of identity for Beneficial Owners holding >25% equity prior to formal instruction.
2. Hourly Rates and Retainers
Senior Partner: £450/hour. Managing Associate: £320/hour. Associate: £210/hour. Standard contentious retainer: £5,000 held in client account.
3. Conflict of Interest Checks
Direct searches against all current matters and counter-parties in the Example Law Firm CRM must occur prior to sending engagement letters."""
            },
            {
                "id": "kno-demo-002",
                "title": "Standard Commercial Lease Review Checklist (RICS Aligned)",
                "path": "sites/ExampleFirm/Knowledge/Commercial_Lease_Checklist_RICS.docx",
                "state": "approved",
                "content": """COMMERCIAL LEASE REVIEW CHECKLIST
1. Term & Break Clauses: Must require no more than 6 months notice. Pre-conditions must be limited to vacant possession and basic rent payment (no absolute repair covenants as pre-conditions).
2. Rent Review: Review formula must clearly define open market assumptions; cap upwards-only clauses where tenant leverage permits.
3. Alienation & Subletting: Landlord consent must not be unreasonably withheld or delayed."""
            },
            {
                "id": "kno-demo-003",
                "title": "Draft — Cross-Border GDPR & Data Protection Standard Terms",
                "path": "sites/ExampleFirm/Knowledge/Draft_GDPR_Cross_Border_Terms.docx",
                "state": "draft",
                "content": """DRAFT GUIDANCE: UK GDPR POST-ADEQUACY TRANSFERS
This draft outlines transfer impact assessments (TIAs) required for US cloud service providers following recent regulatory clarifications. Pending management review."""
            },
            {
                "id": "kno-demo-004",
                "title": "Retired — 2023 Legacy Fee Schedule (Superseded)",
                "path": "sites/ExampleFirm/Knowledge/Legacy_Fee_Schedule_2023.docx",
                "state": "retired",
                "content": """SUPERSEDED FEE SCHEDULE — FOR HISTORICAL AUDIT REFERENCE ONLY. DO NOT QUOTE TO NEW CLIENTS."""
            }
        ]

        for k in knowledge_sources:
            session.add(ApprovedKnowledge(
                id=k["id"],
                title=k["title"],
                source_path=k["path"],
                content=k["content"],
                content_sha256=hashlib.sha256(k["content"].encode()).hexdigest(),
                state=k["state"],
                approved_by="usr-demo-manager" if k["state"] == "approved" else None,
                approved_at=days_ago(15) if k["state"] == "approved" else None,
                synced_at=days_ago(20),
                created_at=days_ago(20),
                updated_at=days_ago(15)
            ))

        await session.commit()
        print("[SUCCESS] Successfully seeded Example Law Firm dataset: 20 Coherent Commercial Enquiries, Knowledge Base, and Staff Accounts!")


if __name__ == "__main__":
    asyncio.run(seed_example_data())
