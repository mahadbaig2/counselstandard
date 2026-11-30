"""
Generates genuine, standards-compliant multi-page PDF files in public/documents/
for the Example Law Firm demonstration scenarios.
"""

from pathlib import Path


def escape_pdf_text(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("—", "-")
        .replace("–", "-")
        .replace("•", "*")
        .replace("£", "GBP ")
    )


def build_pdf(pages_streams: list[str]) -> bytes:
    """Builds a valid PDF-1.4 binary from a list of content stream strings."""
    objects: list[bytes] = []

    def add_obj(body: str | bytes) -> int:
        data = body.encode("latin-1", errors="replace") if isinstance(body, str) else body
        objects.append(data)
        return len(objects)

    # 1: Catalog (placeholder), 2: Pages (placeholder)
    add_obj("")
    add_obj("")

    # 3: Font Helvetica, 4: Font Helvetica-Bold, 5: Font Courier
    f_reg = add_obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    f_bold = add_obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    f_mono = add_obj("<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>")

    page_ids: list[int] = []
    for stream in pages_streams:
        stream_bytes = stream.encode("latin-1", errors="replace")
        s_id = add_obj(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream"
        )
        p_id = add_obj(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 {f_reg} 0 R /F2 {f_bold} 0 R /F3 {f_mono} 0 R >> >> "
            f"/Contents {s_id} 0 R >>"
        )
        page_ids.append(p_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("latin-1")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("latin-1"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


def draw_text(x: float, y: float, text: str, font: str = "F1", size: float = 10.5, gray: float = 0.1) -> str:
    return f"{gray:.2f} g BT /{font} {size} Tf {x:.1f} {y:.1f} Td ({escape_pdf_text(text)}) Tj ET\n"


def draw_rect(x: float, y: float, w: float, h: float, stroke_gray: float = 0.75, fill_gray: float | None = None) -> str:
    cmd = f"{stroke_gray:.2f} G 0.8 w "
    if fill_gray is not None:
        cmd += f"{fill_gray:.2f} g {x:.1f} {y:.1f} {w:.1f} {h:.1f} re B\n"
    else:
        cmd += f"{x:.1f} {y:.1f} {w:.1f} {h:.1f} re S\n"
    return cmd


def generate_shareholders_agreement() -> bytes:
    # Page 1: Cover & Parties
    p1 = []
    p1.append(draw_rect(48, 48, 499, 746, stroke_gray=0.82))
    p1.append(draw_text(72, 748, "DATED 12 MARCH 2021", "F2", 10, 0.35))
    p1.append(draw_text(72, 720, "MANCHESTER CREATIVE LTD", "F2", 16, 0.08))
    p1.append(draw_text(72, 698, "SHAREHOLDERS' AGREEMENT (EXECUTED EXTRACT)", "F2", 12, 0.15))
    p1.append("0.80 G 1 w 72 684 m 523 684 l S\n")
    lines_p1 = [
        ("THIS AGREEMENT is made on 12 March 2021 BETWEEN:", "F2", 10.5),
        ("(1) LIAM GALLAGHER of 14 Deansgate Chambers, Manchester M3 2BW ('Founder A');", "F1", 10),
        ("(2) JULIAN VANCE-STERLING of 88 King Street, Manchester M2 4WQ ('Founder B'); and", "F1", 10),
        ("(3) MANCHESTER CREATIVE LTD, incorporated in England and Wales under", "F1", 10),
        ("    Company Number 11849203 whose registered office is at 14 Deansgate", "F1", 10),
        ("    Chambers, Manchester M3 2BW (the 'Company').", "F1", 10),
        ("", "F1", 10),
        ("BACKGROUND", "F2", 11),
        ("(A) The Company carries on the business of digital brand production and", "F1", 10),
        ("    proprietary design software development.", "F1", 10),
        ("(B) The issued share capital of the Company is GBP 1,000 divided into 1,000", "F1", 10),
        ("    Ordinary Shares of GBP 1.00 each, held 50% by Founder A (500 Ordinary", "F1", 10),
        ("    Shares) and 50% by Founder B (500 Ordinary Shares).", "F1", 10),
        ("(C) The Shareholders have agreed to regulate the governance of the Company,", "F1", 10),
        ("    share transfer pre-emption rights, and intellectual property ownership", "F1", 10),
        ("    upon the terms set out in this Agreement.", "F1", 10),
    ]
    y = 655
    for txt, fnt, sz in lines_p1:
        if txt:
            p1.append(draw_text(72, y, txt, fnt, sz, 0.12))
        y -= 20

    p1.append(draw_rect(72, 220, 451, 95, stroke_gray=0.78, fill_gray=0.97))
    p1.append(draw_text(86, 292, "EXECUTION ATTESTATION (PAGE 1 OF 2)", "F2", 9.5, 0.25))
    p1.append(draw_text(86, 272, "Executed as a Deed by LIAM GALLAGHER in the presence of Witness.", "F3", 9, 0.2))
    p1.append(draw_text(86, 254, "Executed as a Deed by JULIAN VANCE-STERLING in the presence of Witness.", "F3", 9, 0.2))
    p1.append(draw_text(86, 236, "Company Seal Affixed: MANCHESTER CREATIVE LTD (Co. No. 11849203)", "F3", 9, 0.2))
    p1.append(draw_text(72, 72, "Example Law Firm Client Matter File: DEMO-ENQ-0003  |  Page 1 of 2", "F1", 8.5, 0.45))

    # Page 2: Clause 14
    p2 = []
    p2.append(draw_rect(48, 48, 499, 746, stroke_gray=0.82))
    p2.append(draw_text(72, 748, "MANCHESTER CREATIVE LTD — SHAREHOLDERS' AGREEMENT", "F2", 9.5, 0.4))
    p2.append(draw_text(72, 720, "CLAUSE 14: RESTRICTIVE COVENANTS & TRANSFER OF SHARES", "F2", 12.5, 0.08))
    p2.append("0.80 G 1 w 72 706 m 523 706 l S\n")
    lines_p2 = [
        ("14.1 Restriction on Disposal", "F2", 10.5),
        ("No Shareholder shall without prior written unanimous Board consent sell,", "F1", 10),
        ("transfer, charge, encumber, or otherwise dispose of any legal or beneficial", "F1", 10),
        ("interest in any Ordinary Share except in accordance with Clause 14.2.", "F1", 10),
        ("", "F1", 10),
        ("14.2 Compulsory Transfer Notice upon Cessation of Directorship", "F2", 10.5),
        ("Upon a Shareholder ceasing to be a Director or employee of the Company for", "F1", 10),
        ("any reason (the 'Departing Shareholder'), the Departing Shareholder shall", "F1", 10),
        ("be deemed to have served an irrevocable Transfer Notice offering all Option", "F1", 10),
        ("Shares held by them to the Continuing Shareholders pro rata at Fair Market", "F1", 10),
        ("Value certified by the Independent Reporting Accountants within 28 business", "F1", 10),
        ("days of the cessation date.", "F1", 10),
        ("", "F1", 10),
        ("14.3 Exclusive Vesting of Intellectual Property", "F2", 10.5),
        ("All copyright, design rights, registered and unregistered trademarks,", "F1", 10),
        ("source code, and client deliverables created by any Shareholder or Director", "F1", 10),
        ("in the course of the Company's business vest exclusively and irrevocably", "F1", 10),
        ("in Manchester Creative Ltd. Any purported assignment by an individual", "F1", 10),
        ("Director to a third party without unanimous Board resolution is void.", "F1", 10),
        ("", "F1", 10),
        ("14.4 Dividend & Voting Suspension", "F2", 10.5),
        ("Pending completion of a Compulsory Transfer under Clause 14.2, voting", "F1", 10),
        ("rights attached to the Option Shares shall be suspended and any declared", "F1", 10),
        ("dividends shall be held in an escrow reserve account of the Company.", "F1", 10),
    ]
    y = 680
    for txt, fnt, sz in lines_p2:
        if txt:
            p2.append(draw_text(72, y, txt, fnt, sz, 0.12))
        y -= 20

    p2.append(draw_text(72, 72, "Example Law Firm Client Matter File: DEMO-ENQ-0003  |  Page 2 of 2", "F1", 8.5, 0.45))
    return build_pdf(["".join(p1), "".join(p2)])


def generate_blurry_section_146_scan() -> bytes:
    # Page 1: Readable statutory cover notice
    p1 = []
    p1.append(draw_rect(48, 48, 499, 746, stroke_gray=0.80))
    p1.append(draw_text(72, 744, "LAW OF PROPERTY ACT 1925 — SECTION 146 NOTICE", "F2", 13, 0.1))
    p1.append(draw_text(72, 722, "NOTICE BEFORE FORFEITURE OF COMMERCIAL LEASE", "F2", 10.5, 0.25))
    p1.append("0.75 G 1 w 72 708 m 523 708 l S\n")
    lines_p1 = [
        ("TO:       Rostova Design Studio Ltd (Tenant)", "F2", 10),
        ("PREMISES: Unit 4B, Clerkenwell Workshops, London EC1R 5DF", "F2", 10),
        ("LEASE:    Commercial Lease dated 19 May 2022", "F1", 10),
        ("LANDLORD: Clerkenwell Estates Commercial Holdings PLC", "F1", 10),
        ("", "F1", 10),
        ("TAKE NOTICE that:", "F2", 10.5),
        ("1. Under Clause 4.8 and Clause 4.11 of the above-mentioned Lease, the", "F1", 10),
        ("   Tenant covenanted to keep the interior structural partitions, electrical", "F1", 10),
        ("   conduits, and glazed roof lights in good and substantial repair.", "F1", 10),
        ("2. You are in breach of the said covenants to repair. The specific breaches", "F1", 10),
        ("   complained of and the remedial works required are particularised in the", "F1", 10),
        ("   Schedule of Dilapidations annexed on Page 2 of this Notice.", "F1", 10),
        ("3. Pursuant to Section 146(1) of the Law of Property Act 1925, the Landlord", "F1", 10),
        ("   requires you to remedy the breaches set out on Page 2 within 28 days", "F1", 10),
        ("   failing which the Landlord intends to re-enter the Premises and forfeit", "F1", 10),
        ("   the Lease.", "F1", 10),
    ]
    y = 680
    for txt, fnt, sz in lines_p1:
        if txt:
            p1.append(draw_text(72, y, txt, fnt, sz, 0.15))
        y -= 20
    p1.append(draw_text(72, 72, "Uploaded Client Scan: Notice_Section_146_Scan_Blurry.pdf  |  Page 1 of 2", "F1", 8.5, 0.45))

    # Page 2: Imperfect, skewed, low-contrast scan where text is degraded / partially washed out
    p2 = []
    p2.append(draw_rect(48, 48, 499, 746, stroke_gray=0.85, fill_gray=0.95))
    # Skewed scan frame & scan bands
    p2.append("q 0.996 -0.087 0.087 0.996 -30 45 cm\n")
    p2.append(draw_rect(70, 120, 440, 610, stroke_gray=0.82, fill_gray=0.92))
    # Faint ghosted / double-offset text simulating camera motion blur + low-contrast scan
    faint_lines = [
        (95, 685, "SCHEDULE OF DILAPIDATIONS & ALLEGED REPAIR BREACHES (PAGE 2)"),
        (95, 650, "Item 1.01 - Partition glazing panel Unit 4B East Wing [illegible...]"),
        (95, 622, "Item 1.02 - Sub-distribution board inspection certificate [...]"),
        (95, 594, "Item 1.03 - Damp ingress remediation along north party wall [...]"),
        (95, 566, "Item 2.01 - Reinstatement of mezzanine acoustic ceiling grid [...]"),
        (95, 538, "Estimated Remedial Cost Schedule: GBP [..blurred..]"),
        (95, 510, "Required Completion Deadline: [..unreadable scan artifact..]"),
    ]
    for lx, ly, ltxt in faint_lines:
        p2.append(draw_text(lx, ly, ltxt, "F3", 10.5, 0.80))
        p2.append(draw_text(lx + 2.4, ly - 1.5, ltxt, "F3", 10.5, 0.84))
        p2.append(draw_text(lx - 1.8, ly + 1.1, ltxt, "F3", 10.5, 0.86))
    # Horizontal washout streaks across page 2
    for band_y in [645, 615, 585, 555, 525, 495]:
        p2.append(draw_rect(85, band_y, 410, 12, stroke_gray=0.91, fill_gray=0.91))
    p2.append("Q\n")
    p2.append(draw_text(72, 72, "Uploaded Client Scan: Notice_Section_146_Scan_Blurry.pdf  |  Page 2 of 2 (Low Legibility)", "F1", 8.5, 0.5))
    return build_pdf(["".join(p1), "".join(p2)])


def generate_personal_tax_return() -> bytes:
    p1 = []
    p1.append(draw_rect(48, 48, 499, 746, stroke_gray=0.80))
    p1.append(draw_text(72, 744, "HM REVENUE & CUSTOMS — SELF ASSESSMENT (SA100)", "F2", 13, 0.1))
    p1.append(draw_text(72, 722, "INDIVIDUAL PERSONAL TAX RETURN: TAX YEAR 6 APRIL 2024 TO 5 APRIL 2025", "F2", 9.5, 0.3))
    p1.append("0.75 G 1 w 72 708 m 523 708 l S\n")
    lines = [
        ("Taxpayer Full Name:     Robert Edward Hayes", "F2", 10),
        ("Unique Taxpayer Ref:    48291 03948 (Individual Personal Assessment)", "F3", 9.5),
        ("National Insurance No:  QQ 12 34 56 C", "F3", 9.5),
        ("Residential Address:    29 Elm Park Gardens, Chelsea, London SW10 9QE", "F1", 10),
        ("", "F1", 10),
        ("SECTION 1: PERSONAL UK INTEREST & DIVIDENDS", "F2", 10.5),
        ("• Taxed UK bank and building society interest:         GBP 3,840.00", "F1", 10),
        ("• Personal dividend income from UK quoted shares:      GBP 14,250.00", "F1", 10),
        ("", "F1", 10),
        ("SECTION 2: UK RESIDENTIAL PROPERTY INCOME (PRIVATE PORTFOLIO)", "F2", 10.5),
        ("• Gross residential rental receipts (2 flats):         GBP 22,400.00", "F1", 10),
        ("• Allowable letting agent & maintenance expenses:      GBP 4,120.00", "F1", 10),
        ("• Net taxable residential property profit:             GBP 18,280.00", "F1", 10),
        ("", "F1", 10),
        ("TAXPAYER DECLARATION", "F2", 10.5),
        ("This return relates solely to the individual personal income tax affairs of", "F1", 10),
        ("Robert Edward Hayes and does not constitute corporate statutory accounts", "F1", 10),
        ("or Companies House filings for Hayes Logistics Ltd.", "F1", 10),
    ]
    y = 678
    for txt, fnt, sz in lines:
        if txt:
            p1.append(draw_text(72, y, txt, fnt, sz, 0.14))
        y -= 20
    p1.append(draw_text(72, 72, "Uploaded File: Personal_Self_Assessment_Tax_Return_2025.pdf  |  Page 1 of 1", "F1", 8.5, 0.45))
    return build_pdf(["".join(p1)])


def main():
    out_dir = Path(__file__).parent.parent / "public" / "documents"
    out_dir.mkdir(parents=True, exist_ok=True)

    files = {
        "Shareholders_Agreement_Extract_Executed.pdf": generate_shareholders_agreement(),
        "Notice_Section_146_Scan_Blurry.pdf": generate_blurry_section_146_scan(),
        "Personal_Self_Assessment_Tax_Return_2025.pdf": generate_personal_tax_return(),
    }
    for name, content in files.items():
        target = out_dir / name
        target.write_bytes(content)
        print(f"[+] Wrote {target} ({len(content)} bytes)")


if __name__ == "__main__":
    main()

