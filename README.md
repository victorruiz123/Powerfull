# Effektplan

Ett företag laddar upp sina elmätvärden, får en rapport om förbrukningen med åtgärder som sänker effekttopparna, och kan handla ledig effekt med andra företag på samma lokala nät. Byggd för Norrsken Fixathon 2026. Allt i appen är på engelska.

Tre steg, samma som menyn överst:

1. **Your data:** ladda upp vad ni har (mätfiler, fakturor, listor, scheman, bilder, zip), låt AI:n läsa dokumenten och **godkänn hur underlaget har tolkats**. Inget räknas före det.
2. **Report:** först några frågor om det som inte framgår av underlaget, sedan rapporten: vad ni kan spara, hur ni använder el, vad ni bör göra, och vad det betyder för det lokala nätet. Kan skrivas ut eller sparas som PDF.
3. **Marketplace:** er agent föreslår för nästa arbetsdag när ni ska köpa eller sälja effekt, till vem, för hur mycket och varför. Ni godkänner eller nekar varje förslag. Se nedan.

Saknas något för att kunna räkna säger appen vad (**Add more, and we can calculate more**): mätvärden per maskin, effektavgiften eller ett helt år. Svaren sparas när filer läggs till. Saknas bara effekten för en åtgärd kan den skrivas in direkt; den räknas då som om lasten går hela tidsfönstret och visas som ”Up to about”. Är ingen åtgärd uträknad visas vad en 10 % lägre topp är värd.

## Starta

Dubbelklicka på `starta.cmd`. Webbläsaren öppnas på http://127.0.0.1:8000. Fönstret ska vara öppet så länge appen används.

Första gången på en ny dator installeras det som behövs. Det kräver Python 3.12, Node 24 och internet.

## Testa med ett påhittat företag

Sandbox-företaget **VoltEdge Components AB** finns inte. Det har ett års kvartsvärden för huvudmätaren, timvärden för sju delmätare, en elnätsfaktura (PDF), en maskinlista (Excel), verksamhet och krav (Word) och ett mejl.

1. Starta appen och öppna **Your data**.
2. Ligger det redan något där: **Start over**. Det tar bort appens kopia av uppladdade filer, svar och rapport.
3. Tryck **Try the example company**.
4. Tryck **Read with AI**.
5. Kontrollera att platsen är **Sweden** och tryck **Looks right, show my analysis**.
6. Tryck **Next: answer a few questions**. Har AI:n inga frågor tas rapporten fram direkt, annars trycker ni **Create the report**.
7. Öppna **Marketplace** och godkänn eller neka förslagen.

Vill ni testa själva uppladdningen: dra `data/sandbox_foretag/voltedge_files.zip` till rutan i stället för steg 3. Vad som är inbyggt i datan (facit) står i [data/sandbox_foretag/ANSWER_KEY.md](data/sandbox_foretag/ANSWER_KEY.md). Ladda inte upp den filen. Filerna skapas om med `.venv\Scripts\python -X utf8 scripts/make_sandbox_company.py`.

Ett helt varv är ungefär nio anrop till Gemini: sex för rapporten och ett för marknadsplatsen. Tänk på kvoten inför en visning.

Sandbox-datan visar bästa fallet: mönstren är inlagda i den och underlaget är komplett. Den säger inget om hur mycket ett verkligt företag kan spara.

## Det lokala nätet och marknadsplatsen

Företaget som använder appen delar ett lokalt nät med tre **påhittade grannar** ur teamets syntetiska sandbox ([data/sandbox](data/sandbox/README.md), ledningen F-01): Northline Foods, Bergström Cold Storage och Mälardal Packaging. Sandboxen har en dag, som får vara deras ”i morgon” varje gång.

**Så räknas förslagen** (allt i `localgrid.py`, inga AI-siffror):

- Er morgondag prognosticeras ur era arbetsdagar de senaste fyra veckorna i datan: vad varje timme brukar dra, och vad den håller sig under 19 dagar av 20.
- Varje företag har en **effektgräns**. Går ni över er i någon timme: köp av den granne som har mest ledigt till lägst pris. Har ni utrymme över när en granne saknar: sälj.
- Högst sex förslag visas, de största. Under 5 kW föreslås inget.
- Timmar då nätet är mest belastat markeras.

**AI-agenten** tittar sedan på förslagen, säger för varje om ni bör godkänna det och varför (”Because …”). Meningar med siffror som inte finns i underlaget tas bort. Har rapporten gjorts med AI sker det automatiskt när sidan öppnas, annars först när ni trycker **Ask your AI agent**. Utan nyckel eller vid fel skriver fasta regler förklaringen, och det står utskrivet.

**Rapporten hänger ihop med nätet:** varje åtgärd visar hur många kW den tar bort när nätet är mest belastat, ett diagram visar er och grannarna timme för timme med och utan åtgärderna, och AI:n som föreslår åtgärder får veta vilka timmar som är fulla.

**Våra antaganden**, eftersom sandboxen saknar dem:

| Företag | Effektgräns | Pris per kW och timme |
|---|---|---|
| Northline Foods | 250 kW | 1,00 kr |
| Bergström Cold Storage | 380 kW | 0,60 kr |
| Mälardal Packaging | 260 kW | 0,80 kr |
| Ni | 90 % av er vanliga månadstopp (går att ändra på sidan) | motpartens |

För exempelföretaget blir det fyra förslag (till exempel köp 48 kW från Bergström kl. 07–08). Beloppen är små, omkring hundra kronor för en dag.

Det som handlas är **tillåten effekt (kW)**, inte elenergi. Ingen el skickas mellan företagen, inget styrs, inga pengar flyttas, och en sådan delning förutsätter att elnätsbolaget går med på det.

## Rapporten och AI-agenterna

| Agent | Gör |
|---|---|
| Peak analyst | När och varför topparna uppstår |
| Contract adviser | Effektavgiften, abonnerad effekt och överuttag |
| Operations analyst | Förbrukning nätter och helger, och vad styrning eller batteri skulle behöva klara |
| Action engineer | Vad som kan flyttas eller begränsas, och när |
| Safety reviewer | Prövar varje åtgärd mot företagets krav och svar |
| Report editor | Sammanfattning, ordningen Do now / Plan / Look into first, och uppföljning |

De fyra första arbetar samtidigt, därefter granskaren och sist redaktören. Varje agent är ett eget anrop till Gemini med egna instruktioner. De pratar inte fritt med varandra.

Programmet håller dem i schack:

- Alla kW och kronor räknas av koden.
- En slutsats måste peka på något i underlaget, annars tas den bort.
- I sammanfattningen, slutsatserna, motiveringarna och uppföljningen tas meningar bort om de har belopp som inte finns i underlaget. Stegen under ”How to do it” och ”Check first”, och påståenden utan siffror, kontrolleras inte.
- Granskaren kan bara stryka en åtgärd genom att peka på ett krav, en driftuppgift eller ett svar. Annars blir det en anmärkning vid åtgärden.
- Råd som inte går att räkna på hamnar under Look into first.
- Svarar inte en agent visas det i rapporten och resten tas fram ändå. Utan åtgärdsingenjören blir det inga åtgärder.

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

Finns `ANTHROPIC_API_KEY` i `.env` (eller en inloggning med `ant auth login`) visas knappen ”Ask Claude to read the columns”. Då skickas kolumnnamn och några exempelvärden till Anthropic. Claude föreslår kolumn och enhet, räknar ingenting, och inget ändras förrän användaren godkänner förslaget. **Det här är bara testat mot en låtsasserver, inte mot Claude på riktigt.**

## Vem gör vad

- **Koden räknar all effekt och alla pengar.** AI:n räknar inte.
- **AI:n** läser dokumenten, frågar om det som saknas, föreslår vilken last som kan flyttas eller minskas, och när, och skriver rapportens slutsatser.
- En åtgärd räknas bara om effekten finns i mätdatan, i ett dokument ni har laddat upp (kontrollerat citat eller ikryssat av er) eller i era egna svar. Annars visas den som råd utan belopp.
- En åtgärd som inte kan peka på något i underlaget tas bort.
- Valda åtgärder räknas tillsammans, så att samma besparing inte räknas två gånger.
- Att **flytta** förbrukning sänker effektavgiften men inte antalet kilowattimmar.

**Vad som skickas till Google:** en sammanfattning av förbrukningen (toppar, medelvärden, maskinnamn), uppgifterna ur underlaget och era svar. Dokument och bilder skickas i sin helhet, och rubrikrader och extrablad ur mätfilerna, men **först när ni trycker på ”Read with AI”**. Mätvärdena i tidsserierna skickas inte. Tabeller utan tidsserie räknas som dokument. Filerna sparas på datorn i `data/customers/` (inte i Git). ”Start over” tar bort dem.

På marknadsplatsen skickas till agenten: er effektgräns, de högsta förväntade värdena i de timmar som ett förslag gäller, och förslagen (motpart, kW, tider). Se ovan när det sker.

## Begränsningar

- Beloppen är uppskattningar. Ingen besparing är uppmätt i verkligheten.
- Kronbelopp märks som räkneexempel om anläggningen inte ligger i Sverige eller om effektavgiften inte kommer från företagets egen faktura.
- Effektavgiften är förenklad: ett pris per kW och månad, på högsta timmen eller snittet av de tre högsta dagarna. Beräkningen är inte jämförd med en riktig faktura.
- Effektavgiften och åtgärderna räknas på timvärden, även när filen har kvartsvärden. Högsta kvarten visas separat.
- Har datan färre än 12 månader räknas årssiffror upp utan hänsyn till säsong.
- AI:ns förslag varierar mellan körningar. AI:n kan missa uppgifter i ett dokument; titta igenom listan.
- Rapporten saknar investeringskostnad och återbetalningstid, energikostnaden (kr per kWh), väder och prognos, toppar kortare än en timme och mätt uppföljning efter genomförandet.
- Besparingen räknas som om åtgärden görs alla dagar den gäller. Rapporten visar vad en missad dag i månaden kostar.
- AI:n väljer tidsfönster och gränser för åtgärderna. Kontrollera dem mot verksamheten.
- En effekt ur en maskinlista eller märkskylt är märkeffekten. Verklig förbrukning är ofta lägre, så besparingen kan bli överskattad.
- Gamla .doc och .ppt, Outlook-filer, ljud och video läses inte.
- Ett företag i taget, ingen inloggning, bara på den egna datorn.
- Marknadsplatsen är en demonstration: grannarna, deras dag, gränserna och priserna är påhittade, motparten svarar inte, och det finns ingen historik. Prognosen tar inte hänsyn till väder eller helgdagar.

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
| `agents.py` | Agentlaget som skriver rapporten, och kontrollen av vad de säger |
| `insights.py` | Siffrorna i rapporten: vad som drar vid toppen, veckomönster, nätter och helger, abonnerad effekt |
| `needs.py` | Vad företaget kan lägga till för att mer ska gå att räkna |
| `project.py`, `api.py` | Sparar projektet, webb-API |
| `localgrid.py` | Det lokala nätet: grannarna, er morgondag, vad som kan handlas och vad åtgärderna betyder för nätet |
| `grid_agent.py` | AI-agenten som bedömer och förklarar förslagen |
| `market_api.py` | Marknadsplatsens webb-API: förslagen och era ja och nej |

Regressionstestet mot UCI:s stålverksdata hoppas över om filen saknas. Hämta [zip-filen](https://archive.ics.uci.edu/static/public/851/steel+industry+energy+consumption.zip) (CC BY 4.0, [om datasetet](https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption)) och packa upp `Steel_industry_data.csv` i `data/raw/uci_steel/`.

Exempeldatan är verklig öppen mätdata (CC BY 4.0), se [data/sample/KALLA.md](data/sample/KALLA.md). Ursprunglig uppgiftsbeskrivning: [docs/MASTER_BRIEF.md](docs/MASTER_BRIEF.md). Dokumentation för den tidigare, större versionen: [docs/v1/](docs/v1/LASMIG.md).

Ingen licens är vald för koden.
