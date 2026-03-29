---
name: PDF vs Expected Route — Cross-Reference Plan
description: How the future system will compare PDF-imported delivery data against the expected route
type: project
---

The goal is to compare what the depot says was delivered (from the PDF) against what we expect to deliver (from the route + subscriptions), and quickly spot differences.

**Matching customers:**
PDF name → check against `A1_Klanten.Naam` + all `A4_Alias` entries for that customer → this is why aliases exist

**Matching newspapers:**
PDF uses shorthand (e.g. "HLN K-I") → match against `A2_Kranten.BD Afkorting` → resolves to full newspaper name

**The comparison logic:**
- Take expected route for that day (C1 weekday or C2 Saturday)
- Filter to customers with an active subscription for that day in `B2_Kranten_Klanten` (correct day flag = 1, Pauze = 0)
- Cross-reference against `D1_PDF_Scan` entries for that date
- Differences = extra entries in PDF not in expected, or expected entries missing from PDF

**What makes it complex:**
- One customer may appear multiple times in the PDF (one entry per newspaper), so matching is per customer per newspaper, not 1:1
- Paused customers (Pauze = 1) should not appear in the expected list but might still show up in the PDF
- Daily delivery count varies by ±1-2 — the goal is a clear diff view, not just a total count

**Why:** The depot gives a different route list every day and the count always shifts slightly. This system lets the user quickly verify who is missing or unexpected before/after the route.

**How to apply:** When the user asks about setting up the PDF comparison or cross-reference feature, refer to this plan. The database schema is already complete — the complexity is in the matching logic.
