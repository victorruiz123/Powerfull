# Kapa effekttoppen

Hjälper ett företag att sänka sin **effektavgift** genom att hitta hur effekttopparna kan kapas. Byggd för Norrsken Fixathon 2026.

Tre steg:

1. **Er data:** ladda upp vad ni har (mätfiler, fakturor, listor, scheman, bilder, zip), låt AI:n läsa dokumenten och **godkänn hur underlaget har tolkats**. Inget räknas före det.
2. **Frågor:** AI:n frågar bara om det som inte framgår av underlaget. Behövs inga frågor går ni direkt vidare.
3. **Förslag:** åtgärder med uträknad, uppskattad besparing, och vad varje åtgärd bygger på.

## Starta

Dubbelklicka på `starta.cmd`. Webbläsaren öppnas på http://127.0.0.1:8000. Fönstret ska vara öppet så länge appen används.

Första gången på en ny dator installeras det som behövs. Det kräver Python 3.12, Node 24 och internet.

## AI-nyckel

Skapa en nyckel på https://aistudio.google.com/apikey, lägg den i filen `.env` i projektmappen (kopiera `.env.example` om filen saknas) och starta om:

```
GEMINI_API_KEY=er-nyckel
```

Klistra aldrig in nyckeln i en chatt. `.env` följer inte med i Git.

Utan nyckel går det att ladda upp data och se analysen, men dokument kan inte läsas, frågorna är standardfrågor och inga förslag görs.

**Läs Googles villkor innan andra använder appen** ([länk](https://aistudio.google.com/docs/terms), kontrollerade 2026-12-04): bara betaltjänsten (konto med fakturering) får användas när en app görs tillgänglig för användare i EU/EES. Inom EU/EES gäller betaltjänstens dataregler även gratiskvoten. Skicka inte ett företags data utan att företaget godkänt det.

## Filerna

Flera filer går bra, även i en zip. Högst 200 MB per fil.

| Sort | Format | Vad som händer |
|---|---|---|
| Mätdata | CSV, TSV, TXT, Excel (.xlsx, .xls), ODS, JSON, XML, Parquet | Läses av programmet till effekt över tid |
| Dokument | PDF, Word, PowerPoint, OpenDocument, HTML, e-post (.eml), RTF, text, tabeller utan tim- eller kvartsvärden | AI:n läser dem när ni trycker på knappen |
| Bilder | PNG, JPG, WEBP, HEIC, TIFF med flera, och skannade PDF:er | Som dokument, men varje uppgift måste kryssas i för hand |
| Övrigt | .doc, .ppt, .msg, programfiler med mera | Listas med orsaken, stoppar inget |

Minst 7 dagars tim- eller kvartsvärden krävs, helst 12 månader. Dygns- och månadsvärden används bara som underlag, eftersom topparna inte syns i dem.

En mätfil har en kolumn med datum och tid (eller en för datum och en för klockslag) och en med förbrukning, eller en rad per mätare och tidpunkt.

```
Tidpunkt;Total förbrukning (kWh);Kompressor (kWh)
2025-01-07 06:00;182,4;21,0
2025-01-07 07:00;305,9;44,5
```

### Flera mätfiler

Varje fil får en roll som ni kan ändra: **hela anläggningen**, **egen mätare på en del** eller **används inte**. Perioder av samma mätare sätts ihop och överlapp räknas en gång. Filer summeras aldrig ihop till en total. Visar filerna inte själva hur de hör ihop får ni välja.

### Uppgifter ur dokumenten

AI:n plockar ut utrustning och effekt, drifttider, krav, effektavgift och plats, med ett ordagrant citat. Programmet kontrollerar att citatet och siffrorna finns i filen. Det som inte går att bekräfta (till exempel ur en bild) är omarkerat tills ni kryssar i det. Allmän litteratur ger inga uppgifter om företaget. Effektavgiften fylls i automatiskt bara när den står i företagets egen faktura eller avtal.

### Så tolkas filen

- **Kolumnen väljs efter vad den heter** (svenska och engelska namn), aldrig efter hur stora siffrorna är. Går det inte att avgöra får användaren välja.
- **Enheten** (Wh, kWh, MWh, W, kW, MW) läses ur kolumnnamnet, en enhetsrad eller en rad som ”Enhet: kWh”. Saknas den måste användaren välja. Den gissas aldrig.
- **Energi per mätperiod** räknas om till effekt med periodens egen längd: kW = kWh × 60 / minuter.
- **Mätperioden** läses ur tidsstämplarna, dag för dag. Det gör också att man ser om tiden anger periodens början eller slut.
- **Timvärden** är energin under timmen delad med uppmätt tid. En timme räknas om minst halva är uppmätt.
- **Utesluts:** tidräknare (till exempel NSM), mätarställningar, reaktiv och skenbar effekt, effektfaktor, CO2, temperatur, pris, solproduktion och export, med flera.
- **Kontroller:** saknade värden och luckor, dubbla tidsstämplar, negativa eller orimliga värden, mätare som stått still, maskiner som drar mer än totalen. Fel stoppar analysen, varningar visas.
- **Godkännande:** användaren ser de första raderna omräknade, nyckeltalen och alla kolumner, kan rätta valen och anger var anläggningen ligger.

### Claude (valfritt)

Finns `ANTHROPIC_API_KEY` i `.env` (eller en inloggning med `ant auth login`) visas knappen ”Be Claude tolka kolumnerna”. Då skickas kolumnnamn och några exempelvärden till Anthropic. Claude föreslår kolumn och enhet, räknar ingenting, och inget ändras förrän användaren godkänner förslaget. **Det här är bara testat mot en låtsasserver, inte mot Claude på riktigt.**

## Vem gör vad

- **Koden räknar all effekt och alla pengar.** AI:n räknar inte.
- **AI:n** läser dokumenten, frågar om det som saknas och föreslår vilken last som kan flyttas eller minskas, och när.
- En åtgärd räknas bara om effekten finns i mätdatan, i ett dokument ni har laddat upp (kontrollerat citat eller ikryssat av er) eller i era egna svar. Annars visas den som råd utan belopp.
- En åtgärd som inte kan peka på något i underlaget tas bort.
- Valda åtgärder räknas tillsammans, så att samma besparing inte räknas två gånger.
- Att **flytta** förbrukning sänker effektavgiften men inte antalet kilowattimmar.

**Vad som skickas till Google:** en sammanfattning av förbrukningen (toppar, medelvärden, maskinnamn), uppgifterna ur underlaget och era svar. Dokument och bilder skickas i sin helhet, och rubrikrader och extrablad ur mätfilerna, men **först när ni trycker på ”Läs med AI”**. Mätvärdena i tidsserierna skickas inte. Tabeller utan tidsserie räknas som dokument. Filerna sparas på datorn i `data/customers/` (inte i Git). ”Börja om” tar bort dem.

## Begränsningar

- Beloppen är uppskattningar. Ingen besparing är uppmätt i verkligheten.
- Kronbelopp märks som räkneexempel om anläggningen inte ligger i Sverige eller om effektavgiften inte kommer från företagets egen faktura.
- Effektavgiften är förenklad: ett pris per kW och månad, på högsta timmen eller snittet av de tre högsta dagarna. Beräkningen är inte jämförd med en riktig faktura.
- Effektavgiften och åtgärderna räknas på timvärden, även när filen har kvartsvärden. Högsta kvarten visas separat.
- Har datan färre än 12 månader räknas årssiffror upp utan hänsyn till säsong.
- AI:ns förslag varierar mellan körningar. AI:n kan missa uppgifter i ett dokument; titta igenom listan.
- En effekt ur en maskinlista eller märkskylt är märkeffekten. Verklig förbrukning är ofta lägre, så besparingen kan bli överskattad.
- Gamla .doc och .ppt, Outlook-filer, ljud och video läses inte.
- Ett företag i taget, ingen inloggning, bara på den egna datorn.

## För utvecklare

```bash
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt
cd frontend && npm install && npm run build     # npm run dev för utveckling (port 5173)
cd ../backend && ../.venv/Scripts/python -m energy.cli serve
cd .. && .venv/Scripts/python -m pytest         # inga nätverksanrop
```

| Fil i `backend/energy/` | Innehåll |
|---|---|
| `tables.py`, `timeline.py`, `columns.py`, `quality.py` | Läser filen: tabell, tidsstämplar, kolumner och enheter, datakontroller |
| `intake.py` | Tar emot alla filer: packar upp arkiv, sorterar, läser text ur dokument |
| `importer.py`, `longformat.py` | Sätter ihop tolkningen av en mätfil och räknar om till kW |
| `combine.py` | Sätter ihop flera mätfiler |
| `documents.py` | AI-läsningen av dokument och kontrollen av varje uppgift |
| `interpret.py` | Claudes förslag på tolkning (valfritt) |
| `analysis.py` | Toppar, effektavgift, uträkning av åtgärder |
| `ai.py` | Frågor och förslag från Gemini, och kontroll av svaren |
| `project.py`, `api.py` | Sparar projektet, webb-API |

Regressionstestet mot UCI:s stålverksdata hoppas över om filen saknas. Hämta [zip-filen](https://archive.ics.uci.edu/static/public/851/steel+industry+energy+consumption.zip) (CC BY 4.0, [om datasetet](https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption)) och packa upp `Steel_industry_data.csv` i `data/raw/uci_steel/`.

Exempeldatan är verklig öppen mätdata (CC BY 4.0), se [data/sample/KALLA.md](data/sample/KALLA.md). Ursprunglig uppgiftsbeskrivning: [docs/MASTER_BRIEF.md](docs/MASTER_BRIEF.md). Dokumentation för den tidigare, större versionen: [docs/v1/](docs/v1/LASMIG.md).

Ingen licens är vald för koden.
