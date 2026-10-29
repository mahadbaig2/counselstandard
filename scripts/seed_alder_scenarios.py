"""
Alder Legal - Complete Synthetic Seed Dataset (Scenarios A through O + Pagination Test Data)
Populates isolated test database with realistic, compliant, anonymised legal CRM data.
"""

import asyncio
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import select, text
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

async def seed_alder_data():
    async with engine.begin() as conn:
        if engine.dialect.name == "sqlite":
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        print("[+] Clearing existing records for clean deterministic seed...")
        # Clean existing test records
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

        print("[+] Seeding Alder Legal organization and roles...")
        org = Organization(
            id="org-alder-legal-001",
            name="Alder Legal LLP",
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

        print("[+] Seeding synthetic staff identities...")
        users = [
            User(
                id="usr-alder-eleanor",
                name="Eleanor Vance",
                email="eleanor.vance@alderlegal.co.uk",
                role_id="role-management",
                is_active=True,
                is_test=True,
                created_at=days_ago(60)
            ),
            User(
                id="usr-alder-marcus",
                name="Marcus Thorne",
                email="marcus.thorne@alderlegal.co.uk",
                role_id="role-intake",
                is_active=True,
                is_test=True,
                created_at=days_ago(60)
            ),
            User(
                id="usr-alder-sophie",
                name="Sophie Chen",
                email="sophie.chen@alderlegal.co.uk",
                role_id="role-restricted-guest",
                is_active=True,
                is_test=True,
                created_at=days_ago(60)
            ),
            # Backwards compatibility test mappings
            User(
                id="usr-test-kashif-001",
                name="Eleanor Vance (Legacy Alias)",
                email="kashif.test@fictional.saklawchamber.local",
                role_id="role-management",
                is_active=True,
                is_test=True,
                created_at=days_ago(60)
            ),
            User(
                id="usr-test-staff-001",
                name="Marcus Thorne (Legacy Alias)",
                email="amina.test@fictional.saklawchamber.local",
                role_id="role-intake",
                is_active=True,
                is_test=True,
                created_at=days_ago(60)
            ),
            User(
                id="usr-test-restricted-001",
                name="Sophie Chen (Legacy Alias)",
                email="tariq.test@fictional.saklawchamber.local",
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
            # Legacy service code mapping
            Service(
                id="srv-pilot-consult-001",
                code="CONSULT-IMM-01",
                name="General Legal Consultation",
                category="advisory",
                standard_fee=350,
                currency="GBP",
                is_active=True,
                is_test=True
            ),
        ]
        for s in services:
            session.add(s)

        print("[+] Seeding 15 Canonical Scenarios (A to O)...")
        scenarios = [
            {
                "letter": "A",
                "title": "Website continuity",
                "contact_id": "con-ald-0001",
                "display_con": "CON-ALD-0001",
                "name": "David Sterling",
                "phone": "+447700900101",
                "email": "david.sterling@sterlingbrands.example.com",
                "enquiry_id": "enq-ald-0001",
                "display_enq": "ALD-ENQ-0001",
                "service_id": "srv-prop-01",
                "request": "Negotiating a 5-year commercial lease renewal for our retail premises in Covent Garden. The landlord has introduced an onerous break clause and upward-only rent review formula. We need urgent advice before signing.",
                "source": "web_form",
                "stage": "contact_in_progress",
                "owner_id": "usr-alder-marcus",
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
                    {"direction": "outbound", "kind": "text", "body": "Thank you for contacting Alder Legal. Marcus Thorne has been assigned to your commercial lease review.", "created_at": days_ago(2, -1)},
                    {"direction": "inbound", "kind": "text", "body": "Hi Marcus, confirming receipt of the web acknowledgement. Attaching the draft clause here as well.", "created_at": days_ago(1)},
                ]
            },
            {
                "letter": "B",
                "title": "Direct WhatsApp",
                "contact_id": "con-ald-0002",
                "display_con": "CON-ALD-0002",
                "name": "Amara Okafor",
                "phone": "+447700900102",
                "email": "amara.okafor@okaforglobal.example.com",
                "enquiry_id": "enq-ald-0002",
                "display_enq": "ALD-ENQ-0002",
                "service_id": "srv-empl-01",
                "request": "Hello Alder Legal. I was offered an executive director role at a fintech in Mayfair with non-compete covenants spanning 18 months post-termination. Is this enforceable under UK employment law?",
                "source": "whatsapp",
                "stage": "new",
                "owner_id": "usr-alder-marcus",
                "priority": "medium",
                "next_action": "Assess restrictive covenant reasonableness against senior position",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(0, 4),
                "facts": {"position": "Executive Director", "covenant_months": "18", "sector": "Fintech"},
                "has_conversation": True,
                "conv_status": "open",
                "messages": [
                    {"direction": "inbound", "kind": "text", "body": "Hello Alder Legal. I was offered an executive director role at a fintech in Mayfair with non-compete covenants spanning 18 months post-termination. Is this enforceable under UK employment law?", "created_at": days_ago(0, 4)}
                ]
            },
            {
                "letter": "C",
                "title": "Complete readable letter",
                "contact_id": "con-ald-0003",
                "display_con": "CON-ALD-0003",
                "name": "Liam Gallagher",
                "phone": "+447700900103",
                "email": "liam.gallagher@manchestercreative.example.com",
                "enquiry_id": "enq-ald-0003",
                "display_enq": "ALD-ENQ-0003",
                "service_id": "srv-corp-01",
                "request": "Formal dispute between 50/50 shareholders regarding intellectual property rights assignment and dividend distribution following founding director resignation.",
                "source": "staff_entry",
                "stage": "qualification_pending",
                "owner_id": "usr-alder-eleanor",
                "priority": "urgent",
                "next_action": "Conduct preliminary legal assessment of Articles of Association and Shareholder Agreement clause 14",
                "next_action_due": days_ahead(0, 6),
                "first_contact_at": days_ago(3),
                "qualified_at": days_ago(1),
                "created_at": days_ago(4),
                "facts": {"split": "50/50", "subject": "IP assignment and dividend freeze", "document": "Shareholders Agreement"},
                "has_document": True,
                "doc_name": "Shareholders_Agreement_Extract_Executed.pdf",
                "doc_state": "ready",
                "doc_extraction": "ready",
                "doc_filing": "verified",
                "doc_report": "ready",
                "doc_extracted_text": "...CLAUSE 14: RESTRICTIVE COVENANTS AND TRANSFER OF SHARES...\n14.1 No Shareholder shall without prior written consent transfer any legal or beneficial interest in any Share.\n14.2 Upon cessation of directorship, the Departing Shareholder shall offer all Option Shares to Remaining Shareholders at Fair Market Value determined by the Independent Auditor.\n14.3 All intellectual property generated in the course of company business remains vested exclusively in Manchester Creative Ltd.",
                "doc_assessment": "Preliminary Assessment: The pre-emption provisions in Clause 14.2 are enforceable under English company law. The departing director's purported assignment to a third party is null and void absent unanimous board approval.",
                "doc_report": "ADVISORY NOTE: SHAREHOLDER AGREEMENT TRANSFER MECHANISMS\nPrepared by Alder Legal LLP for Liam Gallagher\n\n1. Executive Summary\nThe departing director's notice triggers the compulsory pre-emption mechanism under Clause 14.2.\n2. Recommended Strategy\nServe a formal Counter-Notice exercising the company's first right of refusal within the statutory 28-day response window.",
                "doc_pages": [{"page": 1, "text": "Extract of Shareholders Agreement executed 12 March 2021... Clause 14 Restrictive Covenants"}],
                "has_provider_links": True,
                "asana_task_gid": "120489218201",
                "asana_task_url": "https://app.asana.com/0/120489218200/120489218201",
                "sharepoint_url": "https://alderlegal.sharepoint.com/sites/Matters/ALD-ENQ-0003/Shareholders_Agreement_Extract_Executed.pdf"
            },
            {
                "letter": "D",
                "title": "Unreadable scan",
                "contact_id": "con-ald-0004",
                "display_con": "CON-ALD-0004",
                "name": "Elena Rostova",
                "phone": "+447700900104",
                "email": "elena.rostova@rostovadesign.example.com",
                "enquiry_id": "enq-ald-0004",
                "display_enq": "ALD-ENQ-0004",
                "service_id": "srv-prop-01",
                "request": "Landlord attempting to forfeit our commercial design studio lease citing alleged repair breaches.",
                "source": "web_form",
                "stage": "contact_in_progress",
                "owner_id": "usr-alder-marcus",
                "priority": "high",
                "next_action": "Request high-resolution scan of Section 146 Notice from tenant",
                "next_action_due": days_ahead(0, 3),
                "created_at": days_ago(1),
                "has_document": True,
                "doc_name": "Notice_Section_146_Scan_Blurry.pdf",
                "doc_state": "needs_review",
                "doc_extraction": "failed",
                "doc_filing": "verified",
                "doc_report": "needs_review",
                "doc_last_error": "OCR low confidence score (0.24 < 0.80): resolution below 150 DPI and heavy skewing detected.",
                "doc_extracted_text": "[OCR Incomplete: Text illegible due to motion blur and low resolution. Original document retained in archive.]",
                "doc_assessment": "Unable to verify statutory notice compliance without clear copy of schedule of dilapidations.",
                "doc_report": "PENDING DOCUMENT CLARIFICATION: Please request a clearer scan or photo of page 2.",
                "is_review_item": True,
                "review_reason": "Unreadable document scan: OCR confidence below threshold"
            },
            {
                "letter": "E",
                "title": "Unrelated document",
                "contact_id": "con-ald-0005",
                "display_con": "CON-ALD-0005",
                "name": "Robert Hayes",
                "phone": "+447700900105",
                "email": "robert.hayes@hayeslogistics.example.com",
                "enquiry_id": "enq-ald-0005",
                "display_enq": "ALD-ENQ-0005",
                "service_id": "srv-reg-01",
                "request": "Seeking clarity on corporate record retention and statutory audit requirements.",
                "source": "web_form",
                "stage": "contact_in_progress",
                "owner_id": "usr-alder-marcus",
                "priority": "low",
                "next_action": "Clarify whether inquiry relates to HMRC direct tax or Companies House corporate governance",
                "next_action_due": days_ahead(3),
                "created_at": days_ago(2),
                "has_document": True,
                "doc_name": "Personal_Self_Assessment_Tax_Return_2025.pdf",
                "doc_state": "needs_review",
                "doc_extraction": "ready",
                "doc_filing": "verified",
                "doc_report": "needs_review",
                "doc_extracted_text": "HM Revenue & Customs Self Assessment Return - Individual Tax Return 2024-2025. Taxpayer Name: Robert Hayes...",
                "doc_assessment": "Non-germane submission: Document is an individual personal tax return. Alder Legal does not advise on individual income tax matters. Clarification request logged.",
                "doc_report": "SCOPE NOTICE: Uploaded document relates to personal income tax. Our practice is limited to commercial governance and corporate regulatory matters.",
                "is_review_item": True,
                "review_reason": "Non-germane submission: Individual tax return uploaded for corporate governance inquiry"
            },
            {
                "letter": "F",
                "title": "Unsupported question",
                "contact_id": "con-ald-0006",
                "display_con": "CON-ALD-0006",
                "name": "Zainab Malik",
                "phone": "+447700900106",
                "email": "zainab.malik@malikshipping.example.com",
                "enquiry_id": "enq-ald-0006",
                "display_enq": "ALD-ENQ-0006",
                "service_id": "srv-corp-01",
                "request": "Can Alder Legal represent an executive in an ongoing criminal fraud investigation initiated by the Serious Fraud Office?",
                "source": "web_form",
                "stage": "qualification_pending",
                "owner_id": "usr-alder-eleanor",
                "priority": "high",
                "next_action": "Provide referral to specialist criminal defence counsel and formally decline representation",
                "next_action_due": days_ahead(0, 4),
                "created_at": days_ago(1),
                "facts": {"area": "Criminal Fraud", "agency": "SFO", "status": "Out of scope"}
            },
            {
                "letter": "G",
                "title": "Staff takeover",
                "contact_id": "con-ald-0007",
                "display_con": "CON-ALD-0007",
                "name": "Arthur Pendelton",
                "phone": "+447700900107",
                "email": "arthur.p@pendeltoncapital.example.com",
                "enquiry_id": "enq-ald-0007",
                "display_enq": "ALD-ENQ-0007",
                "service_id": "srv-corp-01",
                "request": "Confidential management buyout of minority shareholder bloc with cross-guarantee release.",
                "source": "whatsapp",
                "stage": "contact_in_progress",
                "owner_id": "usr-alder-eleanor",
                "priority": "urgent",
                "next_action": "Draft non-disclosure agreement and schedule confidential partner conference",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(2),
                "has_conversation": True,
                "conv_status": "human",
                "conv_assigned": "usr-alder-eleanor",
                "messages": [
                    {"direction": "inbound", "kind": "text", "body": "We need immediate partner engagement on an MBO with cross-guarantee releases. Very sensitive.", "created_at": days_ago(2)},
                    {"direction": "outbound", "kind": "text", "body": "Arthur, Eleanor Vance here. I have taken over this thread personally to preserve full confidentiality. Reviewing your terms now.", "created_at": days_ago(2, -1)},
                    {"direction": "inbound", "kind": "text", "body": "Thank you Eleanor. Looking forward to your call.", "created_at": days_ago(1)},
                ]
            },
            {
                "letter": "H",
                "title": "Overdue",
                "contact_id": "con-ald-0008",
                "display_con": "CON-ALD-0008",
                "name": "Nadia Petrova",
                "phone": "+447700900108",
                "email": "nadia.petrova@petrovalabs.example.com",
                "enquiry_id": "enq-ald-0008",
                "display_enq": "ALD-ENQ-0008",
                "service_id": "srv-reg-01",
                "request": "Urgent cross-border data transfer impact assessment following UK-US adequacy framework updates.",
                "source": "web_form",
                "stage": "contact_in_progress",
                "owner_id": "usr-alder-marcus",
                "priority": "high",
                "next_action": "Follow up on signed Standard Contractual Clauses draft",
                "next_action_due": days_ago(1, 4), # CLEARLY OVERDUE
                "first_contact_at": days_ago(4),
                "created_at": days_ago(5),
            },
            {
                "letter": "I",
                "title": "Unassigned",
                "contact_id": "con-ald-0009",
                "display_con": "CON-ALD-0009",
                "name": "Julian Mercer",
                "phone": "+447700900109",
                "email": "julian.mercer@mercertech.example.com",
                "enquiry_id": "enq-ald-0009",
                "display_enq": "ALD-ENQ-0009",
                "service_id": "srv-ip-01",
                "request": "Competitor registered an identical trademark for Class 42 SaaS software in the UK Intellectual Property Office. We require a formal Cease & Desist notice.",
                "source": "web_form",
                "stage": "new",
                "owner_id": None, # UNASSIGNED
                "priority": "urgent",
                "next_action": "Assign IP specialist to conduct UK IPO trademark conflict check",
                "next_action_due": days_ahead(0, 2),
                "created_at": days_ago(0, 3),
            },
            {
                "letter": "J",
                "title": "Meeting preference",
                "contact_id": "con-ald-0010",
                "display_con": "CON-ALD-0010",
                "name": "Claire Dupont",
                "phone": "+447700900110",
                "email": "claire.dupont@dupontpharma.example.com",
                "enquiry_id": "enq-ald-0010",
                "display_enq": "ALD-ENQ-0010",
                "service_id": "srv-ip-01",
                "request": "Exclusive patent licensing agreement for European pharmaceutical distribution rights.",
                "source": "web_form",
                "stage": "qualified_ready_for_meeting",
                "owner_id": "usr-alder-eleanor",
                "priority": "medium",
                "qualification_summary": "Qualified prospect. Budget approved. Preference stated: Thursday 3:00 PM London time. Pending partner calendar confirmation.",
                "next_action": "Confirm partner availability and send formal calendar invite",
                "next_action_due": days_ahead(1),
                "first_contact_at": days_ago(3),
                "qualified_at": days_ago(1),
                "created_at": days_ago(3),
            },
            {
                "letter": "K",
                "title": "Meeting outcome",
                "contact_id": "con-ald-0011",
                "display_con": "CON-ALD-0011",
                "name": "Lucas Vance",
                "phone": "+447700900111",
                "email": "lucas.vance@vancemedical.example.com",
                "enquiry_id": "enq-ald-0011",
                "display_enq": "ALD-ENQ-0011",
                "service_id": "srv-corp-01",
                "request": "Partnership dissolution and asset partition for medical diagnostic group.",
                "source": "staff_entry",
                "stage": "meeting_completed",
                "owner_id": "usr-alder-eleanor",
                "priority": "high",
                "meeting_at": days_ago(1),
                "meeting_completed_at": days_ago(1),
                "meeting_outcome": "Consultation held with Managing Partner. Partner asset valuation agreed at £2.4M. Both sides prefer structured mediation over court litigation.",
                "next_action": "Prepare formal Terms of Engagement and Scope of Advisory",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(6),
            },
            {
                "letter": "L",
                "title": "Approved proposal",
                "contact_id": "con-ald-0012",
                "display_con": "CON-ALD-0012",
                "name": "Miriam Al-Mansoor",
                "phone": "+447700900112",
                "email": "miriam.m@almansoorgroup.example.com",
                "enquiry_id": "enq-ald-0012",
                "display_enq": "ALD-ENQ-0012",
                "service_id": "srv-prop-01",
                "request": "Acquisition of £14M freehold commercial office park in Shoreditch.",
                "source": "web_form",
                "stage": "decision_engagement",
                "owner_id": "usr-alder-eleanor",
                "priority": "urgent",
                "management_decision": "Approved by Eleanor Vance on 28 Oct 2026. Fixed advisory fee £28,000 + disbursements.",
                "decision_outcome": "approved",
                "next_action": "Deliver engagement pack via encrypted email portal",
                "next_action_due": days_ahead(1),
                "first_contact_at": days_ago(7),
                "qualified_at": days_ago(5),
                "meeting_completed_at": days_ago(3),
                "created_at": days_ago(8),
            },
            {
                "letter": "M",
                "title": "Closed converted",
                "contact_id": "con-ald-0013",
                "display_con": "CON-ALD-0013",
                "name": "Thomas Bradley",
                "phone": "+447700900113",
                "email": "thomas.bradley@bradleyhospitality.example.com",
                "enquiry_id": "enq-ald-0013",
                "display_enq": "ALD-ENQ-0013",
                "service_id": "srv-corp-01",
                "request": "National franchise master agreement and disclosure documentation review.",
                "source": "web_form",
                "stage": "closed",
                "disposition": "converted",
                "closure_reason": "Engagement letter executed and retainer deposit received. Matter successfully onboarded to Practice Management.",
                "owner_id": "usr-alder-eleanor",
                "priority": "medium",
                "first_contact_at": days_ago(14),
                "qualified_at": days_ago(12),
                "meeting_completed_at": days_ago(10),
                "closed_at": days_ago(2),
                "created_at": days_ago(16),
            },
            {
                "letter": "N",
                "title": "Provider failure",
                "contact_id": "con-ald-0014",
                "display_con": "CON-ALD-0014",
                "name": "Fiona Campbell",
                "phone": "+447700900114",
                "email": "fiona.campbell@campbellrenewables.example.com",
                "enquiry_id": "enq-ald-0014",
                "display_enq": "ALD-ENQ-0014",
                "service_id": "srv-reg-01",
                "request": "Environmental agency regulatory audit compliance review.",
                "source": "web_form",
                "stage": "qualification_pending",
                "owner_id": "usr-alder-marcus",
                "priority": "medium",
                "next_action": "Retry SharePoint archive sync following transient timeout",
                "next_action_due": days_ahead(0, 1),
                "created_at": days_ago(2),
                "has_provider_failure": True,
                "is_review_item": True,
                "review_reason": "SharePoint Graph API: 504 Gateway Timeout while streaming document chunk (attempt 1/3)"
            },
            {
                "letter": "O",
                "title": "Identity ambiguity",
                "contact_id": "con-ald-0015",
                "display_con": "CON-ALD-0015",
                "name": "Michael Brown",
                "phone": "+447700900115",
                "email": "michael.brown.consulting@example.com",
                "enquiry_id": "enq-ald-0015",
                "display_enq": "ALD-ENQ-0015",
                "service_id": "srv-prop-01",
                "request": "Commercial subletting rights review.",
                "source": "web_form",
                "stage": "new",
                "owner_id": "usr-alder-marcus",
                "priority": "medium",
                "next_action": "Perform identity verification: contact phone does not match registered client record for 'Michael Brown'",
                "next_action_due": days_ahead(1),
                "created_at": days_ago(0, 2),
                "is_review_item": True,
                "review_reason": "Ambiguous identity match: Existing client 'Michael Brown' has phone +447700900999 and email mbrown@ukholdings.example.com"
            }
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
                relationship_type="client" if s["stage"] == "closed" else "prospect",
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
                    source_provider="local_synthetic",
                    source_id=f"src-{s['enquiry_id']}",
                    file_name=s["doc_name"],
                    file_size_bytes=s.get("doc_size", 420000),
                    mime_type="application/pdf",
                    sha256=hashlib.sha256(s["doc_name"].encode()).hexdigest(),
                    state=s["doc_state"],
                    extraction_state=s.get("doc_extraction", "ready"),
                    filing_state=s.get("doc_filing", "waiting"),
                    report_state=s.get("doc_report", "ready"),
                    extracted_text=s.get("doc_extracted_text"),
                    assessment_text=s.get("doc_assessment"),
                    report_text=s.get("doc_report"),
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
                        provider_message_id=f"wamid.test.{s['enquiry_id']}.{idx+1}",
                        direction=m["direction"],
                        kind=m["kind"],
                        body=m["body"],
                        state="delivered",
                        created_at=m["created_at"],
                        sent_at=m["created_at"]
                    ))

            # 5. Provider links / jobs
            if s.get("has_provider_links"):
                session.add(ProviderLink(
                    id=f"pl-asana-{s['enquiry_id']}",
                    enquiry_id=e.id,
                    provider="asana",
                    resource_type="task",
                    external_id=s["asana_task_gid"],
                    web_url=s["asana_task_url"],
                    sync_state="synced",
                    snapshot={"name": f"{s['name']} - {s['title']}", "completed": False},
                    last_synced_at=days_ago(0, 2),
                    created_at=s["created_at"]
                ))
                session.add(ProviderLink(
                    id=f"pl-sharepoint-{s['enquiry_id']}",
                    enquiry_id=e.id,
                    provider="sharepoint",
                    resource_type="drive_item",
                    external_id=f"sp-item-{s['enquiry_id']}",
                    web_url=s["sharepoint_url"],
                    sync_state="synced",
                    snapshot={"file_name": s["doc_name"]},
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
                    payload={"file_name": "Audit_Submission_Draft.pdf"},
                    state="failed",
                    attempts=1,
                    last_error=s["review_reason"],
                    created_at=s["created_at"]
                ))

            # 6. Audit trail
            session.add(AuditEvent(
                id=f"aud-{s['enquiry_id']}-init",
                actor_id=s["owner_id"] or "usr-alder-marcus",
                actor_name="Marcus Thorne" if s["owner_id"] == "usr-alder-marcus" else "Eleanor Vance",
                client_surface="ui" if s["source"] == "staff_entry" else "api",
                operation="create_enquiry",
                entity_type="enquiry",
                entity_id=e.id,
                before_state=None,
                after_state={"stage": s["stage"], "next_action": s.get("next_action")},
                correlation_id=f"corr-{s['enquiry_id']}",
                timestamp=s["created_at"]
            ))

        print("[+] Seeding 105 pagination test records for >100 records requirement...")
        # Generate 105 pagination records
        pag_stages = ["new", "contact_in_progress", "qualification_pending", "qualified_ready_for_meeting", "meeting_booked", "closed"]
        pag_owners = ["usr-alder-marcus", "usr-alder-eleanor", "usr-alder-sophie", None]
        for i in range(1, 106):
            pad = f"{i:04d}"
            c_id = f"con-pag-{pad}"
            e_id = f"enq-pag-{pad}"
            p_stage = pag_stages[i % len(pag_stages)]
            p_owner = pag_owners[i % len(pag_owners)]
            p_srv = f"srv-{['corp', 'prop', 'empl', 'reg', 'ip'][i % 5]}-01"
            
            c = Contact(
                id=c_id,
                display_id=f"CON-PAG-{pad}",
                full_name=f"Client Sample {pad}",
                primary_phone=f"+4477009{i:05d}",
                primary_email=f"client.{pad}@paginationsample.example.com",
                preferred_language="en",
                relationship_type="client" if p_stage == "closed" else "prospect",
                is_test=True,
                created_at=days_ago(i % 30, i % 24)
            )
            session.add(c)
            session.add(ContactChannel(contact_id=c.id, channel_type="phone", value=c.primary_phone, is_primary=True))
            session.add(ContactChannel(contact_id=c.id, channel_type="email", value=c.primary_email, is_primary=False))

            e = Enquiry(
                id=e_id,
                display_id=f"ALD-PAG-{pad}",
                contact_id=c.id,
                service_id=p_srv,
                source_channel="web_form" if i % 2 == 0 else "whatsapp",
                original_request=f"Routine commercial advisory inquiry #{pad} regarding regulatory and contract terms.",
                stage=p_stage,
                owner_id=p_owner,
                priority="high" if i % 7 == 0 else ("urgent" if i % 15 == 0 else "medium"),
                next_action=f"Scheduled workflow action for record #{pad}",
                next_action_due=days_ahead((i % 5) - 2), # Some overdue
                version=1,
                is_test=True,
                created_at=days_ago(i % 30, i % 24),
                updated_at=days_ago(i % 30, i % 24)
            )
            session.add(e)

        print("[+] Seeding Approved Knowledge base sources...")
        knowledge_sources = [
            {
                "id": "kno-ald-001",
                "title": "Alder Legal Commercial Engagement Guidelines 2026",
                "path": "sites/AlderLegal/Knowledge/Commercial_Engagement_Guidelines_2026.docx",
                "state": "approved",
                "content": """ALDER LEGAL LLP - COMMERCIAL ENGAGEMENT POLICY
1. Client Due Diligence & KYC
Every prospective corporate client must supply Certificate of Incorporation, Register of Directors, and proof of identity for Beneficial Owners holding >25% equity prior to formal instruction.
2. Hourly Rates and Retainers
Senior Partner: £450/hour. Managing Associate: £320/hour. Junior Associate: £210/hour. Standard contentious retainer: £5,000 held in client account.
3. Conflict of Interest Checks
Direct searches against all current litigation parties and counter-parties in the Alder Legal CRM must occur prior to sending engagement letters."""
            },
            {
                "id": "kno-ald-002",
                "title": "Standard Commercial Lease Review Checklist (RICS Aligned)",
                "path": "sites/AlderLegal/Knowledge/Commercial_Lease_Checklist_RICS.docx",
                "state": "approved",
                "content": """COMMERCIAL LEASE REVIEW CHECKLIST
1. Term & Break Clauses: Must require no more than 6 months notice. Pre-conditions must be limited to vacant possession and basic rent payment (no absolute repair covenants as pre-conditions).
2. Rent Review: Review formula must clearly define open market assumptions; cap upwards-only clauses where tenant leverage permits.
3. Alienation & Subletting: Landlord consent must not be unreasonably withheld or delayed."""
            },
            {
                "id": "kno-ald-003",
                "title": "Draft - Cross-Border GDPR & Data Protection Standard Terms",
                "path": "sites/AlderLegal/Knowledge/Draft_GDPR_Cross_Border_Terms.docx",
                "state": "draft",
                "content": """DRAFT GUIDANCE: UK GDPR POST-ADEQUACY TRANSFERS
This draft outlines transfer impact assessments (TIAs) required for US cloud service providers following recent regulatory clarifications. Pending management review."""
            },
            {
                "id": "kno-ald-004",
                "title": "Retired - 2023 Legacy Fee Schedule (Superceded)",
                "path": "sites/AlderLegal/Knowledge/Legacy_Fee_Schedule_2023.docx",
                "state": "retired",
                "content": """SUPERSEDED FEE SCHEDULE - FOR HISTORICAL AUDIT REFERENCE ONLY. DO NOT QUOTE TO NEW CLIENTS."""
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
                approved_by="usr-alder-eleanor" if k["state"] == "approved" else None,
                approved_at=days_ago(15) if k["state"] == "approved" else None,
                synced_at=days_ago(20),
                created_at=days_ago(20),
                updated_at=days_ago(15)
            ))

        await session.commit()
        print("[SUCCESS] Successfully seeded Alder Legal dataset: 120+ Enquiries, 15 Canonical Scenarios, Knowledge Base, and Staff Accounts!")

if __name__ == "__main__":
    asyncio.run(seed_alder_data())
