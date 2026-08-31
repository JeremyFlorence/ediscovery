"""Populate the database with a realistic demo matter.

    python manage.py seed_demo

Idempotent-ish: it bails if the demo matter already exists unless --reset is given.
"""

import datetime as dt
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Role, User
from documents.services import ingest_file
from holds.models import HoldNotice, LegalHold
from matters.models import Custodian, Matter, MatterMembership
from productions.models import Production
from productions.services import build_production, eligible_documents
from review.models import (
    Confidentiality,
    DocumentReview,
    DocumentTag,
    Privilege,
    Responsiveness,
    ReviewAssignment,
    Tag,
)

DEMO_NUMBER = "2026-0142"

SAMPLE_DOCS = [
    ("email_wire_transfer.eml",
     b"From: cfo@northwind.example\r\nTo: treasury@northwind.example\r\n"
     b"Subject: Re: Q3 wire transfer approval\r\nDate: Mon, 14 Apr 2025 09:12:00 -0400\r\n\r\n"
     b"Please proceed with the $2.4M wire transfer to the Cayman account as discussed. "
     b"Loop in outside counsel before finalizing the disclosure language.\r\n"),
    ("email_board_notes.eml",
     b"From: gc@northwind.example\r\nTo: board@northwind.example\r\n"
     b"Subject: Privileged & Confidential - Board briefing\r\nDate: Tue, 22 Apr 2025 16:40:00 -0400\r\n\r\n"
     b"Attorney-client privileged. Our assessment of litigation exposure follows. "
     b"Do not forward outside the board.\r\n"),
    ("invoice_38812.txt",
     b"NORTHWIND TRADING CO\nInvoice #38812\nDate: 2025-03-02\n"
     b"Consulting services rendered Q1 2025 ......... $180,000\n"
     b"Wire instructions attached separately.\n"),
    ("meeting_minutes_2025-02-11.txt",
     b"Operations committee minutes, 2025-02-11.\n"
     b"Discussed vendor onboarding, the Cayman banking relationship, and revenue recognition timing. "
     b"Action: legal to review contract language.\n"),
    ("marketing_plan.txt",
     b"2025 marketing plan draft. Channel mix, budget, and campaign calendar. "
     b"No legal or financial sensitivity.\n"),
    ("hr_policy.txt",
     b"Employee handbook excerpt: remote work policy and expense reimbursement. Not responsive to requests.\n"),
    ("contract_northwind_acme.txt",
     b"MASTER SERVICES AGREEMENT between Northwind Trading Co and Acme Analytics. "
     b"Term: 24 months. Governing law: New York. Confidential.\n"),
    ("spreadsheet_export.csv",
     b"date,counterparty,amount,memo\n2025-03-02,Cayman Holdings,2400000,Q3 transfer\n"
     b"2025-01-15,Acme Analytics,45000,consulting\n"),
]


class Command(BaseCommand):
    help = "Create a demo matter with users, documents, holds and a production."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the existing demo matter first.")

    @transaction.atomic
    def handle(self, *args, **options):
        existing = Matter.objects.filter(number=DEMO_NUMBER).first()
        if existing:
            if not options["reset"]:
                self.stdout.write(self.style.WARNING("Demo matter already exists. Use --reset to rebuild."))
                return
            existing.delete()

        users = self._users()
        self.stdout.write("Users ready (password for all demo users: demo12345).")

        matter = Matter.objects.create(
            number=DEMO_NUMBER,
            name="Northwind Trading — SEC inquiry",
            client_name="Northwind Trading Co.",
            description="Response to SEC document requests regarding Q1–Q3 2025 transactions.",
            status=Matter.Status.ACTIVE,
            lead=users["attorney"],
            created_by=users["admin"],
            date_opened=dt.date(2026, 1, 12),
        )
        for key, level in [
            ("attorney", MatterMembership.AccessLevel.LEAD),
            ("reviewer", MatterMembership.AccessLevel.REVIEWER),
            ("paralegal", MatterMembership.AccessLevel.REVIEWER),
        ]:
            MatterMembership.objects.create(matter=matter, user=users[key], access_level=level)

        custodians = {
            name: Custodian.objects.create(
                matter=matter, name=name, email=email, title=title, department=dept
            )
            for name, email, title, dept in [
                ("Dana Cross", "cfo@northwind.example", "Chief Financial Officer", "Finance"),
                ("Miguel Santos", "gc@northwind.example", "General Counsel", "Legal"),
                ("Priya Nair", "treasury@northwind.example", "Treasury Manager", "Finance"),
            ]
        }

        tags = {
            "Wire transfers": Tag.objects.create(matter=matter, name="Wire transfers", color="#b4231f"),
            "Cayman account": Tag.objects.create(matter=matter, name="Cayman account", color="#1f4e79"),
            "Hot doc": Tag.objects.create(matter=matter, name="Hot doc", kind=Tag.Kind.GENERAL, color="#b26a00"),
        }

        cust_cycle = list(custodians.values())
        docs = []
        for i, (name, content) in enumerate(SAMPLE_DOCS):
            f = SimpleUploadedFile(name, content)
            doc = ingest_file(
                matter=matter,
                uploaded_file=f,
                uploaded_by=users["paralegal"],
                custodian=cust_cycle[i % len(cust_cycle)],
            )
            docs.append(doc)
        self.stdout.write(f"Ingested {len(docs)} documents.")

        # Code a subset.
        coding = {
            "email_wire_transfer.eml": (Responsiveness.RESPONSIVE, Privilege.NOT_PRIVILEGED, Confidentiality.CONFIDENTIAL, True),
            "email_board_notes.eml": (Responsiveness.RESPONSIVE, Privilege.PRIVILEGED, Confidentiality.AEO, False),
            "invoice_38812.txt": (Responsiveness.RESPONSIVE, Privilege.NOT_PRIVILEGED, Confidentiality.CONFIDENTIAL, False),
            "meeting_minutes_2025-02-11.txt": (Responsiveness.RESPONSIVE, Privilege.PARTIAL, Confidentiality.CONFIDENTIAL, True),
            "marketing_plan.txt": (Responsiveness.NON_RESPONSIVE, Privilege.NOT_PRIVILEGED, Confidentiality.NONE, False),
            "hr_policy.txt": (Responsiveness.NON_RESPONSIVE, Privilege.NOT_PRIVILEGED, Confidentiality.NONE, False),
            "contract_northwind_acme.txt": (Responsiveness.RESPONSIVE, Privilege.NOT_PRIVILEGED, Confidentiality.CONFIDENTIAL, False),
            "spreadsheet_export.csv": (Responsiveness.RESPONSIVE, Privilege.NOT_PRIVILEGED, Confidentiality.CONFIDENTIAL, True),
        }
        for doc in docs:
            resp, priv, conf, key = coding.get(
                doc.original_filename, (Responsiveness.UNREVIEWED, Privilege.NOT_PRIVILEGED, Confidentiality.NONE, False)
            )
            review, _ = DocumentReview.objects.get_or_create(document=doc)
            review.responsiveness = resp
            review.privilege = priv
            review.confidentiality = conf
            review.key_document = key
            review.reviewed_by = users["reviewer"]
            review.reviewed_at = dt.datetime(2026, 2, 1, tzinfo=dt.timezone.utc)
            if priv != Privilege.NOT_PRIVILEGED:
                review.privilege_basis = "Attorney-client"
            review.save()
            if "wire" in doc.original_filename or "spreadsheet" in doc.original_filename:
                DocumentTag.objects.get_or_create(document=doc, tag=tags["Wire transfers"], defaults={"applied_by": users["reviewer"]})
                DocumentTag.objects.get_or_create(document=doc, tag=tags["Cayman account"], defaults={"applied_by": users["reviewer"]})

        # Assignment
        assignment = ReviewAssignment.objects.create(
            matter=matter, name="First-pass review — Finance custodians",
            assignee=users["reviewer"], created_by=users["attorney"],
            note="Code responsiveness and flag privilege for Dana Cross and Priya Nair.",
        )
        assignment.documents.add(*docs[:5])

        # Legal hold
        hold = LegalHold.objects.create(
            matter=matter,
            name="Preservation notice — Northwind SEC inquiry",
            scope="All email, messaging, financial records and board materials from 2024-06-01 to present "
                  "relating to wire transfers, the Cayman banking relationship, and revenue recognition.",
            instructions="Do not delete or modify any responsive materials. Suspend auto-deletion. "
                         "Contact the legal team with questions.",
        )
        for c in custodians.values():
            HoldNotice.objects.create(legal_hold=hold, custodian=c)
        hold.activate(users["attorney"])
        for notice in hold.notices.all():
            notice.sent_at = dt.datetime(2026, 1, 20, tzinfo=dt.timezone.utc)
            notice.save(update_fields=["sent_at"])
        first_notice = hold.notices.first()
        first_notice.acknowledge("Dana Cross")

        # Production
        production = Production.objects.create(
            matter=matter, name="Production Volume 001", bates_prefix="NWT",
            recipient="U.S. Securities and Exchange Commission",
            confidentiality_note="Confidential — FOIA treatment requested",
            created_by=users["attorney"],
        )
        build_production(production, eligible_documents(matter))

        self.stdout.write(self.style.SUCCESS(
            f"Demo ready. Matter {matter.number} · "
            f"{eligible_documents(matter).count()} eligible docs · production {production.bates_range}."
        ))
        self.stdout.write("Log in as  admin / demo12345  (also: attorney, reviewer, paralegal).")

    def _users(self) -> dict:
        specs = [
            ("admin", Role.ADMIN, "Alex", "Reed", True, True),
            ("attorney", Role.ATTORNEY, "Jordan", "Blake", False, False),
            ("reviewer", Role.REVIEWER, "Sam", "Okafor", False, False),
            ("paralegal", Role.REVIEWER, "Robin", "Diaz", False, False),
        ]
        out = {}
        for username, role, first, last, staff, superuser in specs:
            user, created = User.objects.get_or_create(
                username=username,
                defaults=dict(
                    role=role, first_name=first, last_name=last,
                    email=f"{username}@firm.example", is_staff=staff, is_superuser=superuser,
                ),
            )
            if created:
                user.set_password("demo12345")
                user.save()
            out[username] = user
        return out
