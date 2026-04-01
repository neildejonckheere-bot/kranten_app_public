#dit is on gevoelige info niet te delen in dit document
from config import DB_HOST, DB_USER, DB_PASSWORD, DB_NAME

#mysql is nodig om de verwinding tussen DB en app.py te kunnen bewerksetelligen
import mysql.connector

#flask is een LIB voor py om websites te maken
from flask import Flask, render_template, request, redirect
from werkzeug.utils import secure_filename
import os
from datetime import date, timedelta

#PDF blumber kan pdf omvormen in bruikbare data
import pdfplumber

#re is nodig om met reguliere expressies te werken (patroonherkenning in tekst)
import re

app = Flask(__name__)



#seting up a function to callback when we want to connect to DB
def connect_to_database():
    connection = mysql.connector.connect(
    host= DB_HOST,
    user= DB_USER,
    password= DB_PASSWORD,
    database= DB_NAME
    )
    return connection












@app.route('/')
def index():
    return render_template('index.html')

@app.route('/Geld')
def Geld():
    today = date.today()
    current_monday = today - timedelta(days=today.weekday())

    connection = connect_to_database()
    cursor = connection.cursor()

    weeks = []
    for i in range(6):
        week_start = current_monday - timedelta(weeks=i)
        week_end = week_start + timedelta(days=6)
        iso_week = week_start.isocalendar()[1]
        iso_year = week_start.isocalendar()[0]

        query = """
            SELECT nd.Date, nd.Amount_Delivered, nd.Helped_Depot, r.Rate
            FROM E1_Hoeveelheid_Kranten_Geleverd nd
            JOIN E2_Geld_Per_Krant r ON r.Date = (
                SELECT MAX(r2.Date)
                FROM E2_Geld_Per_Krant r2
                WHERE r2.Date <= nd.Date
            )
            WHERE nd.Date BETWEEN %s AND %s
        """
        cursor.execute(query, (week_start, week_end))
        rows = cursor.fetchall()

        newspapers_earned = 0
        depot_earned = 0
        Amount_Delivered = 0

        for row in rows:
            rate = float(row[3])
            newspapers_earned += row[1] * rate
            Amount_Delivered += row[1]
            if row[2]:
                depot_earned += 40 * rate


        weeks.append({
            'iso_week': iso_week,
            'iso_year': iso_year,
            'Amount_Delivered' : Amount_Delivered,
            'newspapers_earned': round(newspapers_earned, 2),
            'depot_earned': round(depot_earned, 2),
            'total': round(newspapers_earned + depot_earned, 2)
        })

    cursor.execute("SELECT Rate FROM E2_Geld_Per_Krant ORDER BY Date DESC LIMIT 1")
    row = cursor.fetchone()
    huidig_tarief = float(row[0]) if row else None

    cursor.close()
    connection.close()

    return render_template('Geld.html', vandaag=today, wekelijkse_data=weeks, huidig_tarief=huidig_tarief)


@app.route('/Geld/Edit')
def Geld_Edit():
    today = date.today()
    dertig_dagen_geleden = today - timedelta(days=30)

    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT ID, Date, Amount_Delivered, Helped_Depot
        FROM E1_Hoeveelheid_Kranten_Geleverd
        WHERE Date >= %s
    """, (dertig_dagen_geleden,))
    rows = cursor.fetchall()
    cursor.close()
    connection.close()

    DAGEN = ['Maandag', 'Dinsdag', 'Woensdag', 'Donderdag', 'Vrijdag', 'Zaterdag', 'Zondag']

    # map database entries by date for quick lookup
    entries_per_dag = {row[1]: row for row in rows}

    # build a full list of all 31 days, with or without a database entry
    alle_dagen = []
    for i in range(31):
        dag = dertig_dagen_geleden + timedelta(days=i)
        entry = entries_per_dag.get(dag)
        alle_dagen.append({
            'datum': dag,
            'dagnaam': DAGEN[dag.weekday()],
            'iso_week': dag.isocalendar()[1],
            'iso_year': dag.isocalendar()[0],
            'id': entry[0] if entry else None,
            'aantal': entry[2] if entry else None,
            'depot': entry[3] if entry else None,
        })

    # group days into weeks
    weken = []
    current_week = None
    for dag in alle_dagen:
        week_key = (dag['iso_year'], dag['iso_week'])
        if current_week is None or current_week['key'] != week_key:
            current_week = {'key': week_key, 'iso_year': dag['iso_year'], 'iso_week': dag['iso_week'], 'dagen': []}
            weken.append(current_week)
        current_week['dagen'].append(dag)

    weken.reverse()

    return render_template('Geld_Edit.html', weken=weken)


#de functie die loopt als er op "opslaan" wordt gedrukt onder Levering Invoeren methods=['POST'] betekend dat het geen pagina is maar gewoon een functie op de achtergrond
@app.route('/Geld/Edit/Opslaan', methods=['POST'])
def Geld_Edit_Opslaan():
    connection = connect_to_database()
    cursor = connection.cursor()

    # loop through all submitted IDs and update each row
    for key in request.form:
        if key.startswith('id_'):
            row_id = int(request.form[key])
            aantal = request.form.get(f'aantal_{row_id}', 0)
            depot = 1 if request.form.get(f'depot_{row_id}') else 0
            cursor.execute("""
                UPDATE E1_Hoeveelheid_Kranten_Geleverd
                SET Amount_Delivered = %s, Helped_Depot = %s
                WHERE ID = %s
            """, (aantal, depot, row_id))

    connection.commit()
    cursor.close()
    connection.close()

    return redirect('/Geld')


@app.route('/levering-toevoegen', methods=['POST'])
def levering_toevoegen():
    datum = request.form['datum']
    aantal = request.form['aantal']
    helped_depot = 'helped_depot' in request.form

    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("INSERT INTO E1_Hoeveelheid_Kranten_Geleverd (Date, Amount_Delivered, Helped_Depot) VALUES (%s, %s, %s)", (datum, aantal, helped_depot))
    connection.commit()
    cursor.close()
    connection.close()

    return redirect('/Geld')        #dit gaat hand in hand met de "methods=['POST']" omdat je op deze manier de (in dit geval) /index funtie opniew laat lopen


#de functie die loopt als er op "opslaan" wordt gedrukt onder €/krant
@app.route('/rate-toevoegen', methods=['POST'])
def rate_toevoegen():
    datum = request.form['datum']
    hoeveelheid = float(request.form['hoeveelheid'])

    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("INSERT INTO E2_Geld_Per_Krant (Date, Rate) VALUES (%s, %s)", (datum, hoeveelheid))
    connection.commit()
    cursor.close()
    connection.close()

    return redirect('/Geld')



@app.route('/Lijst_Klanten')
def Lijst_Klanten():
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM A1_Klanten ORDER BY Naam ASC")
    klanten = cursor.fetchall()
    connection.close()
    return render_template('Lijst_Klanten.html', klanten=klanten)


@app.route('/Klant/Edit/<int:klant_id>')
def Klant_Edit(klant_id):
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM A1_Klanten WHERE ID = %s", (klant_id,))
    klant = cursor.fetchone()

    cursor.execute("SELECT * FROM A2_Kranten ORDER BY Krant ASC")
    alle_kranten = cursor.fetchall()

    cursor.execute("SELECT * FROM B2_Kranten_Klanten WHERE `Klant ID` = %s", (klant_id,))
    links = cursor.fetchall()
    links_per_krant = {row[2]: row for row in links}  # krant_id -> full row

    kranten_met_links = []
    for k in alle_kranten:
        link = links_per_krant.get(k[0])
        kranten_met_links.append({
            'id': k[0],
            'naam': k[1],
            'beschikbaar': [k[5], k[6], k[7], k[8], k[9], k[10]],  # ma-za
            'dagen': [link[3], link[4], link[5], link[6], link[7], link[8]] if link else [0,0,0,0,0,0],
            'pauze': link[9] if link else 0,
            'pauze_reden': link[10] if link else '',
        })

    cursor.execute("SELECT * FROM A3_Groepen ORDER BY Naam ASC")
    alle_groepen = cursor.fetchall()

    cursor.execute("SELECT `Groep ID` FROM B1_Groepen_Klanten WHERE `Klant ID` = %s", (klant_id,))
    klant_groep_ids = {row[0] for row in cursor.fetchall()}

    groepen_met_links = []
    for g in alle_groepen:
        groepen_met_links.append({
            'id': g[0],
            'naam': g[1],
            'kleur': g[2],
            'lid': g[0] in klant_groep_ids,
        })

    cursor.execute("SELECT * FROM A4_Alias WHERE `Klant ID` = %s", (klant_id,))
    aliassen = cursor.fetchall()

    cursor.close()
    connection.close()
    return render_template('Klant_Edit.html', klant=klant, kranten_met_links=kranten_met_links, groepen_met_links=groepen_met_links, aliassen=aliassen)


@app.route('/Klant/Opslaan', methods=['POST'])
def Klant_Opslaan():
    klant_id = request.form.get('id')
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("""
        UPDATE A1_Klanten
        SET Naam = %s, Straat = %s, Huisnummer = %s, Postcode = %s, Stad = %s
        WHERE ID = %s
    """, (
        request.form.get('naam'),
        request.form.get('straat'),
        request.form.get('huisnummer'),
        request.form.get('postcode'),
        request.form.get('stad'),
        klant_id,
    ))
    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Lijst_Klanten')


@app.route('/Klant/Kranten/Opslaan', methods=['POST'])
def Klant_Kranten_Opslaan():
    klant_id = int(request.form.get('klant_id'))

    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("SELECT ID FROM A2_Kranten")
    alle_krant_ids = [row[0] for row in cursor.fetchall()]

    cursor.execute("SELECT ID, `Krant ID` FROM B2_Kranten_Klanten WHERE `Klant ID` = %s", (klant_id,))
    bestaande_links = {row[1]: row[0] for row in cursor.fetchall()}  # krant_id -> link_id

    for krant_id in alle_krant_ids:
        ma = 1 if request.form.get(f'ma_{krant_id}') else 0
        di = 1 if request.form.get(f'di_{krant_id}') else 0
        wo = 1 if request.form.get(f'wo_{krant_id}') else 0
        do = 1 if request.form.get(f'do_{krant_id}') else 0
        vr = 1 if request.form.get(f'vr_{krant_id}') else 0
        za = 1 if request.form.get(f'za_{krant_id}') else 0
        pauze = 1 if request.form.get(f'pauze_{krant_id}') else 0
        reden = request.form.get(f'reden_{krant_id}') or None
        any_day = ma or di or wo or do or vr or za

        if krant_id in bestaande_links:
            link_id = bestaande_links[krant_id]
            if any_day:
                cursor.execute("""
                    UPDATE B2_Kranten_Klanten
                    SET maandag=%s, dinsdag=%s, woensdag=%s, donderdag=%s, vrijdag=%s, zaterdag=%s, Pauze=%s, Pauze_Reden=%s
                    WHERE ID=%s
                """, (ma, di, wo, do, vr, za, pauze, reden, link_id))
            else:
                cursor.execute("DELETE FROM B2_Kranten_Klanten WHERE ID=%s", (link_id,))
        else:
            if any_day:
                cursor.execute("""
                    INSERT INTO B2_Kranten_Klanten (`Klant ID`, `Krant ID`, maandag, dinsdag, woensdag, donderdag, vrijdag, zaterdag, Pauze, Pauze_Reden)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (klant_id, krant_id, ma, di, wo, do, vr, za, pauze, reden))

    connection.commit()
    cursor.close()
    connection.close()
    return redirect(f'/Klant/Edit/{klant_id}')


@app.route('/Klant/Groepen/Opslaan', methods=['POST'])
def Klant_Groepen_Opslaan():
    klant_id = int(request.form.get('klant_id'))

    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("SELECT ID FROM A3_Groepen")
    alle_groep_ids = [row[0] for row in cursor.fetchall()]

    cursor.execute("SELECT `Groep ID` FROM B1_Groepen_Klanten WHERE `Klant ID` = %s", (klant_id,))
    bestaande_groep_ids = {row[0] for row in cursor.fetchall()}

    for groep_id in alle_groep_ids:
        is_lid = bool(request.form.get(f'groep_{groep_id}'))
        if is_lid and groep_id not in bestaande_groep_ids:
            cursor.execute("INSERT INTO B1_Groepen_Klanten (`Klant ID`, `Groep ID`) VALUES (%s, %s)", (klant_id, groep_id))
        elif not is_lid and groep_id in bestaande_groep_ids:
            cursor.execute("DELETE FROM B1_Groepen_Klanten WHERE `Klant ID` = %s AND `Groep ID` = %s", (klant_id, groep_id))

    connection.commit()
    cursor.close()
    connection.close()
    return redirect(f'/Klant/Edit/{klant_id}')


@app.route('/Klant/Alias/Toevoegen', methods=['POST'])
def Klant_Alias_Toevoegen():
    klant_id = int(request.form.get('klant_id'))
    alias = request.form.get('alias', '').strip()
    if alias:
        connection = connect_to_database()
        cursor = connection.cursor()
        cursor.execute("INSERT INTO A4_Alias (`Klant ID`, Alias) VALUES (%s, %s)", (klant_id, alias))
        connection.commit()
        cursor.close()
        connection.close()
    return redirect(f'/Klant/Edit/{klant_id}')


@app.route('/Klant/Alias/Verwijderen', methods=['POST'])
def Klant_Alias_Verwijderen():
    alias_id = int(request.form.get('alias_id'))
    klant_id = int(request.form.get('klant_id'))
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("DELETE FROM A4_Alias WHERE ID = %s", (alias_id,))
    connection.commit()
    cursor.close()
    connection.close()
    return redirect(f'/Klant/Edit/{klant_id}')


@app.route('/Klant/Verwijderen', methods=['POST'])
def Klant_Verwijderen():
    klant_id = int(request.form.get('id'))
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("DELETE FROM A1_Klanten WHERE ID = %s", (klant_id,))
    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Lijst_Klanten')


@app.route('/Ronde/Weekdag')
def Ronde_Weekdag():
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT c.ID, c.Volgorde, k.ID, k.Naam, k.Straat, k.Huisnummer
        FROM C1_Verwachte_Ronde_Weekdagen c
        JOIN A1_Klanten k ON k.ID = c.`klant ID`
        ORDER BY c.Volgorde ASC
    """)
    ronde = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template('Ronde_Weekdag.html', ronde=ronde)


@app.route('/Ronde/Zaterdag')
def Ronde_Zaterdag():
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT c.ID, c.Volgorde, k.ID, k.Naam, k.Straat, k.Huisnummer
        FROM C2_Verwachte_Ronde_Zaterdag c
        JOIN A1_Klanten k ON k.ID = c.`klant ID`
        ORDER BY c.Volgorde ASC
    """)
    ronde = cursor.fetchall()
    cursor.close()
    connection.close()
    return render_template('Ronde_Zaterdag.html', ronde=ronde)


@app.route('/Ronde/Zaterdag/Opslaan', methods=['POST'])
def Ronde_Zaterdag_Opslaan():
    volgorde = request.form.get('volgorde', '')
    ids = [int(i) for i in volgorde.split(',') if i.strip()]

    connection = connect_to_database()
    cursor = connection.cursor()
    for positie, row_id in enumerate(ids, start=1):
        cursor.execute("""
            UPDATE C2_Verwachte_Ronde_Zaterdag
            SET Volgorde = %s
            WHERE ID = %s
        """, (positie, row_id))
    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Ronde/Zaterdag')


@app.route('/Ronde/Weekdag/Opslaan', methods=['POST'])
def Ronde_Weekdag_Opslaan():
    volgorde = request.form.get('volgorde', '')
    ids = [int(i) for i in volgorde.split(',') if i.strip()]

    connection = connect_to_database()
    cursor = connection.cursor()
    for positie, row_id in enumerate(ids, start=1):
        cursor.execute("""
            UPDATE C1_Verwachte_Ronde_Weekdagen
            SET Volgorde = %s
            WHERE ID = %s
        """, (positie, row_id))
    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Ronde/Weekdag')


@app.route('/Ronde/Weekdag/Sync', methods=['POST'])
def Ronde_Weekdag_Sync():
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT DISTINCT `Klant ID` FROM B2_Kranten_Klanten
        WHERE (maandag = 1 OR dinsdag = 1 OR woensdag = 1 OR donderdag = 1 OR vrijdag = 1)
    """)
    weekdag_klanten = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT `klant ID` FROM C1_Verwachte_Ronde_Weekdagen")
    al_in_route = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT MAX(Volgorde) FROM C1_Verwachte_Ronde_Weekdagen")
    max_volgorde = cursor.fetchone()[0] or 0

    for klant_id in weekdag_klanten - al_in_route:
        max_volgorde += 1
        cursor.execute("INSERT INTO C1_Verwachte_Ronde_Weekdagen (`klant ID`, Volgorde) VALUES (%s, %s)", (klant_id, max_volgorde))

    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Ronde/Weekdag')


@app.route('/Ronde/Zaterdag/Sync', methods=['POST'])
def Ronde_Zaterdag_Sync():
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("SELECT DISTINCT `Klant ID` FROM B2_Kranten_Klanten WHERE zaterdag = 1")
    zaterdag_klanten = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT `klant ID` FROM C2_Verwachte_Ronde_Zaterdag")
    al_in_route = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT MAX(Volgorde) FROM C2_Verwachte_Ronde_Zaterdag")
    max_volgorde = cursor.fetchone()[0] or 0

    for klant_id in zaterdag_klanten - al_in_route:
        max_volgorde += 1
        cursor.execute("INSERT INTO C2_Verwachte_Ronde_Zaterdag (`klant ID`, Volgorde) VALUES (%s, %s)", (klant_id, max_volgorde))

    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Ronde/Zaterdag')


@app.route('/Ronde/Weekdag/Opruimen', methods=['POST'])
def Ronde_Weekdag_Opruimen():
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT DISTINCT `Klant ID` FROM B2_Kranten_Klanten
        WHERE (maandag = 1 OR dinsdag = 1 OR woensdag = 1 OR donderdag = 1 OR vrijdag = 1)
    """)
    weekdag_klanten = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT ID, `klant ID` FROM C1_Verwachte_Ronde_Weekdagen")
    in_route = cursor.fetchall()

    for row in in_route:
        if row[1] not in weekdag_klanten:
            cursor.execute("DELETE FROM C1_Verwachte_Ronde_Weekdagen WHERE ID = %s", (row[0],))

    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Ronde/Weekdag')


@app.route('/Ronde/Zaterdag/Opruimen', methods=['POST'])
def Ronde_Zaterdag_Opruimen():
    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("SELECT DISTINCT `Klant ID` FROM B2_Kranten_Klanten WHERE zaterdag = 1")
    zaterdag_klanten = {row[0] for row in cursor.fetchall()}

    cursor.execute("SELECT ID, `klant ID` FROM C2_Verwachte_Ronde_Zaterdag")
    in_route = cursor.fetchall()

    for row in in_route:
        if row[1] not in zaterdag_klanten:
            cursor.execute("DELETE FROM C2_Verwachte_Ronde_Zaterdag WHERE ID = %s", (row[0],))

    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Ronde/Zaterdag')


@app.route('/Lijst_Kranten')
def Lijst_Kranten():
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("SELECT * FROM A2_Kranten")
    kranten = cursor.fetchall()
    connection.close()
    return render_template('Lijst_Kranten.html', kranten=kranten)


@app.route('/Lijst_Kranten/Toevoegen', methods=['POST'])
def Lijst_Kranten_Toevoegen():
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("""
        INSERT INTO A2_Kranten
            (Krant, `BD Afkorting`, `Mijn afkorting`, Kleur,
            Beschikbaar_maandag, Beschikbaar_dinsdag, Beschikbaar_woensdag,
            Beschikbaar_donderdag, Beschikbaar_vrijdag, Beschikbaar_zaterdag)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        request.form.get('krant'),
        request.form.get('bd_afkorting'),
        request.form.get('mijn_afkorting') or None,
        request.form.get('kleur'),
        1 if request.form.get('maandag') else 0,
        1 if request.form.get('dinsdag') else 0,
        1 if request.form.get('woensdag') else 0,
        1 if request.form.get('donderdag') else 0,
        1 if request.form.get('vrijdag') else 0,
        1 if request.form.get('zaterdag') else 0,
    ))
    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Lijst_Kranten')


@app.route('/Lijst_Kranten/Opslaan', methods=['POST'])
def Lijst_Kranten_Opslaan():
    connection = connect_to_database()
    cursor = connection.cursor()

    for key in request.form:
        if key.startswith('id_'):
            row_id = int(request.form[key])
            cursor.execute("""
                UPDATE A2_Kranten
                SET Krant = %s, `BD Afkorting` = %s, `Mijn afkorting` = %s, Kleur = %s,
                    Beschikbaar_maandag = %s, Beschikbaar_dinsdag = %s, Beschikbaar_woensdag = %s,
                    Beschikbaar_donderdag = %s, Beschikbaar_vrijdag = %s, Beschikbaar_zaterdag = %s
                WHERE ID = %s
            """, (
                request.form.get(f'krant_{row_id}'),
                request.form.get(f'bd_{row_id}'),
                request.form.get(f'mijn_{row_id}') or None,
                request.form.get(f'kleur_{row_id}'),
                1 if request.form.get(f'ma_{row_id}') else 0,
                1 if request.form.get(f'di_{row_id}') else 0,
                1 if request.form.get(f'wo_{row_id}') else 0,
                1 if request.form.get(f'do_{row_id}') else 0,
                1 if request.form.get(f'vr_{row_id}') else 0,
                1 if request.form.get(f'za_{row_id}') else 0,
                row_id,
            ))

    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Lijst_Kranten')


@app.route('/Lijst_Kranten/Verwijderen', methods=['POST'])
def Lijst_Kranten_Verwijderen():
    row_id = int(request.form.get('id'))
    connection = connect_to_database()
    cursor = connection.cursor()
    cursor.execute("DELETE FROM A2_Kranten WHERE ID = %s", (row_id,))
    connection.commit()
    cursor.close()
    connection.close()
    return redirect('/Lijst_Kranten')


@app.route('/PDF_Scan', methods=['GET', 'POST'])
def PDF_Scan():
    overzicht = []
    alle_resultaten = []

    if request.method == 'POST' and 'bestanden' in request.files:
        bestanden = request.files.getlist('bestanden')
        for bestand in bestanden:
            if bestand.filename.endswith('.pdf'):
                bestandsnaam = secure_filename(bestand.filename)
                bestand.save(os.path.join(PDF_UPLOAD_MAP, bestandsnaam))

    os.makedirs(PDF_UPLOAD_MAP, exist_ok=True)
    gevonden_pdfs = [f for f in os.listdir(PDF_UPLOAD_MAP) if f.endswith('.pdf')]

    if gevonden_pdfs:
        connection = connect_to_database()
        cursor = connection.cursor()
        cursor.execute("SELECT DISTINCT Straat FROM A1_Klanten WHERE Straat IS NOT NULL")
        straten = [row[0] for row in cursor.fetchall()]
        connection.close()

        for bestandsnaam in sorted(gevonden_pdfs):
            pad = os.path.join(PDF_UPLOAD_MAP, bestandsnaam)
            resultaten, datum = parse_pdf(pad, straten)
            fouten = sum(1 for r in resultaten if r['data_error'])
            overzicht.append({
                'naam': bestandsnaam,
                'datum': datum,
                'aantal': len(resultaten),
                'fouten': fouten,
            })
            alle_resultaten.extend(resultaten)

    return render_template('PDF_Scan.html', resultaten=alle_resultaten, overzicht=overzicht)


def parse_pdf(pdf_path, straten):
    alle_lijnen = []
    datum = None

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for line in page.extract_text_lines():
                tekst = line['text'].strip()
                if not tekst:
                    continue
                # haal de datum uit de kopregel voor we hem overslaan
                if re.match(r'^Ieper Rit', tekst):
                    datum_match = re.search(r'\((\d{2})-(\d{2})-(\d{4})\)', tekst)
                    if datum_match:
                        datum = f"{datum_match.group(3)}-{datum_match.group(2)}-{datum_match.group(1)}"
                    continue
                if re.match(r'^Pagina', tekst):
                    continue
                alle_lijnen.append(tekst)

    resultaten = []
    i = 0
    while i < len(alle_lijnen) - 1:
        klant_lijn = alle_lijnen[i]
        krant_lijn = alle_lijnen[i + 1]
        i += 2

        # klantregel moet beginnen met [nummer]
        bd_match = re.match(r'^\[(\d+)\]', klant_lijn)
        if not bd_match:
            continue
        bd_nummer = int(bd_match.group(1))

        # verwijder het [nummer] vooraan en ", 8900 Ieper" achteraan
        rest = klant_lijn[bd_match.end():].strip()
        rest = re.sub(r',\s*\d{4}\s+\w+\s*$', '', rest).strip()

        # zoek de straatnaam via crossreferentie met A1_Klanten
        # langste straatnamen eerst zoeken voorkomt gedeeltelijke matches
        naam = None
        straat = None
        huisnummer = None
        data_error = 0

        for straat_naam in sorted(straten, key=len, reverse=True):
            idx = rest.find(straat_naam)
            if idx > 0:
                naam = rest[:idx].strip()
                huisnummer = rest[idx + len(straat_naam):].strip()
                straat = straat_naam
                break

        if naam is None:
            # straat niet gevonden in de database, markeer als fout
            data_error = 1
            naam = rest

        # krantregel: "1 x HLN Kortrijk-Ieper" -> "HLN Kortrijk-Ieper"
        krant_match = re.match(r'\d+\s+x\s+(.+)', krant_lijn)
        krant = krant_match.group(1).strip() if krant_match else krant_lijn

        resultaten.append({
            'bd_nummer': bd_nummer,
            'naam': naam,
            'straat': straat,
            'huisnummer': huisnummer,
            'krant': krant,
            'data_error': data_error,
            'raw': klant_lijn
        })

    return resultaten, datum


PDF_UPLOAD_MAP = 'PDF_VOOR_SCAN'



@app.route('/html_Reset', methods=['POST'])
def html_Reset():
    # verwijder alle PDFs uit de uploadmap en start de pagina opnieuw
    for bestandsnaam in os.listdir(PDF_UPLOAD_MAP):
        if bestandsnaam.endswith('.pdf'):
            os.remove(os.path.join(PDF_UPLOAD_MAP, bestandsnaam))
    return redirect('/PDF_Scan')


@app.route('/html_Importeer', methods=['POST'])
def html_Importeer():
    os.makedirs(PDF_UPLOAD_MAP, exist_ok=True)
    gevonden_pdfs = [f for f in os.listdir(PDF_UPLOAD_MAP) if f.endswith('.pdf')]

    if not gevonden_pdfs:
        return redirect('/PDF_Scan')

    connection = connect_to_database()
    cursor = connection.cursor()

    cursor.execute("SELECT DISTINCT Straat FROM A1_Klanten WHERE Straat IS NOT NULL")
    straten = [row[0] for row in cursor.fetchall()]

    for bestandsnaam in sorted(gevonden_pdfs):
        pad = os.path.join(PDF_UPLOAD_MAP, bestandsnaam)
        resultaten, datum = parse_pdf(pad, straten)

        if datum is None:
            continue

        # verwijder bestaande rijen voor deze datum zodat herimporten veilig zijn
        cursor.execute("DELETE FROM D1_PDF_Scan WHERE Datum = %s", (datum,))

        for r in resultaten:
            cursor.execute("""
                INSERT INTO D1_PDF_Scan (Datum, Naam, Straat, Huisnummer, Postcode, Stad, Data_Error, BD_Nummer_PDF, Krant)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                datum,
                r['naam'],
                r['straat'] if r['straat'] else '',
                r['huisnummer'] if r['huisnummer'] else '',
                '8900',
                'Ieper',
                r['data_error'],
                r['bd_nummer'],
                r['krant'],
            ))

        connection.commit()
        os.remove(pad)

    connection.close()
    return redirect('/PDF_Scan')












if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')