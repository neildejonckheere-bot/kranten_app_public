---
name: Kranten App — Project Overview
description: Full context on what the kranten newspaper delivery app is, its purpose, database design, and build status
type: project
---

## What it is
A newspaper delivery route management app (Flask + MySQL/MariaDB) built by the user, who physically delivers newspapers in Ieper, Belgium.

**Core problem:** The employer's system gives a different, often inverted or chaotic route order each day. The user wants to drive a fixed, memorized order to reduce mistakes.

## Database tables

- `A1_Klanten` — master customer list: ID, Naam, Straat, Huisnummer, Postcode (default 8900), Stad (default 'Ieper')
- `A2_Kranten` — newspaper/magazine catalog: ID, Krant, BD Afkorting, Mijn afkorting, Kleur, Beschikbaar_maandag–zaterdag
- `A3_Groepen` — customer groups (e.g. retirement homes): ID, Naam, Kleur
- `A4_Alias` — customer name aliases: ID, Klant ID (FK), Alias. Used for customers who appear under different names in the employer's PDF.
- `B1_Groepen_Klanten` — customer-group link: ID, Klant ID (FK), Groep ID (FK)
- `B2_Kranten_Klanten` — customer-newspaper link table: ID, Klant ID (FK), Krant ID (FK), maandag–zaterdag (tinyint), Pauze (tinyint), Pauze_Reden (varchar 100). Pauze used for vacations.
- `C1_Verwachte_Ronde_Weekdagen` — ordered weekday route: ID, klant ID (FK), Volgorde (int)
- `C2_Verwachte_Ronde_Zaterdag` — ordered Saturday route: ID, klant ID (FK), Volgorde (int)
- `D1_PDF_Scan` — parsed PDF lines: ID, Date, Name, Street, House number, Postal code, City, Data_error (bool), Number (BD number), Newspaper
- `E1_Hoeveelheid_Kranten_Geleverd` — daily delivery log: ID, Date, Amount_Delivered, Helped_Depot (bool)
- `E2_Geld_Per_Krant` — rate history: ID, Date, Rate. Most recent entry = current rate.

## PDF scan purpose
Employer sends daily PDF delivery manifests. Parsed into D1_PDF_Scan to cross-reference against expected route to detect missing/extra customers. Street names cross-referenced against A1_Klanten. Data_error flagged when street not found.

## Route structure
- Mon–Fri: mostly same route, ~12 small differences across days
- Saturday: very different — different start point, reload stop, ~100 extra customers
- Customer-newspaper link has day flags + pause toggle for vacations

## Money tracking
Flat rate per newspaper (same for all papers). Rate stored in E2 with date history. Weekly earnings = Amount_Delivered × latest applicable Rate. Depot help = +40 × Rate per occurrence.
PDF scan intended as future data source for money tracking (instead of manual entry), but manual entry kept as fallback since PDFs aren't always received.

## Pages & routes (as of 2026-03-29)

| Page | Route | Status |
|---|---|---|
| Home | `/` | Done |
| Geld (money overview) | `/Geld` | Done |
| Geld Edit (30-day editable table) | `/Geld/Edit` | Done |
| Lijst Klanten | `/Lijst_Klanten` | Done |
| Klant Edit (details, subscriptions, groups, aliases) | `/Klant/Edit/<id>` | Done |
| Lijst Kranten | `/Lijst_Kranten` | Done (inline edit, delete, add) |
| PDF Scan | `/PDF_Scan` | Done (parse + show errors only, DB import still TODO) |
| Ronde Weekdag (drag-drop order) | `/Ronde/Weekdag` | Done |
| Ronde Zaterdag (drag-drop order) | `/Ronde/Zaterdag` | Done |

## Removed pages
- `Klant_Toevoegen` — removed, no DB write was ever implemented
- `zzzhtml_Test_Pagina` — removed

## TODOs remaining
- `D1_PDF_Scan` import (write PDF scan results to DB + archive PDFs) — stub exists, intentionally not implemented yet to avoid junk data during dev
- `A1_Klanten` customer list is incomplete — Saturday customers not all added yet
- Expected route tables (`C1`, `C2`) not fully populated yet
- Cross-reference PDF scan against expected route (future feature, see pdf_crossref_plan.md)
- Mobile UI for route guidance (future goal)
