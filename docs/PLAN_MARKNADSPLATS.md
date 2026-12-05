# Plan: marknadsplats för effekt

Läget 2026-12-05. Förslag, inget av det är byggt. Regelavsnittet är en genomläsning av källorna längst ned, inte juridisk rådgivning.

## Kort sagt

- Idén går att bygga, men en sak måste ändras: företag kan inte på egen hand låna ut el eller effekt till varandra. **Nätbolaget måste vara med**, antingen som köpare eller genom att godkänna ett gemensamt tak för gruppen.
- Nästan precis er idé finns som avtalsform i Nederländerna (gruppavtal). Någon svensk motsvarighet hittades inte.
- Bygg först en **skuggmarknad**: AI:n handlar på låtsas med riktig mätdata, och vi mäter om löftena hade hållit. Det är både demon och det vi visar för nätbolaget.

## Fyra ord

| Ord | Betyder |
|---|---|
| Effekt (kW) | Hur mycket el man drar just nu. Det är effekten som tränger ihop sig i nätet. |
| Tak (abonnerad effekt) | Så mycket effekt företaget får dra enligt avtalet med nätbolaget. |
| Flexibilitet | Att dra mindre, eller vid en annan tid, när det behövs. |
| Aggregator | Ett företag som samlar flera kunders flexibilitet och säljer den tillsammans. |

## Så går det till i verkligheten

Ingen el skickas från ett företag till ett annat. Om A drar mindre klockan 8 finns det mer plats i ledningen. Men B:s avtal gäller fortfarande: går B över sitt tak får B betala, oavsett vad A gjorde. Därför måste nätbolaget gå med på att utrymmet delas.

Företagen måste dessutom sitta bakom **samma flaskhals** (samma station eller ledning). Att ha samma nätbolag räcker inte.

## Vad reglerna tillåter

| Väg | Läget | För oss |
|---|---|---|
| Sälja ledig effekt direkt till grannen | Rätten att ta ut el följer det egna avtalet med nätbolaget. Ingen rätt att överlåta en del av den hittades. Att leverera el till andra gör dessutom företaget till elleverantör, med de skyldigheter det innebär. | Nej |
| Sälja flexibilitet till nätbolaget | Finns på vissa orter: E.ON (SWITCH), Effekthandel Väst (Göteborg och Mölndal), Götene Flex. sthlmflex är stängd. | **Först** |
| Gemensamt tak för en grupp | Nederländerna har gruppavtal, och nätbolagen där måste erbjuda dem från 1 januari 2027. Inget svenskt hittades. | **Er vision.** Kräver en pilot med ett nätbolag |
| Sälja till Svenska kraftnät | Minsta bud 1 MW på reservmarknaden mFRR. Handlar om balansen i hela elsystemet, inte det lokala nätet. | Senare, via aggregator |
| Energidelning (från 1 januari 2027) | Delar förnybara kilowattimmar i bokföringen inom samma elområde, inte effekt. Företag med över 250 anställda och stor omsättning eller balansräkning får inte delta om anläggningarna som används är över 6 MW. | Inte kärnan |

Den nya elmarknadslagen (2027) ger också en elanvändare rätt att sälja tjänster som flexibilitet utan elleverantörens godkännande, till exempel genom en aggregator. Någon måste då ha balansansvaret, alltså det ekonomiska ansvaret när verklig förbrukning avviker från planen.

## Produkten

```
Företag A ─┐
Företag B ─┼── Plattformen: prognos och handel ──── Nätbolaget: tak, behov, godkännande, betalning
Företag C ─┘
```

Två saker kan säljas:

1. **Ledigt utrymme:** prognosen säger att A inte kommer att använda hela sitt tak. Har bara ett värde inom ett gruppavtal, och när gruppen är nära sitt gemensamma tak.
2. **Flexibilitet:** A drar aktivt ned eller flyttar en last. Kan säljas till nätbolaget eller inom gruppen.

**En timme som exempel (påhittade siffror).** A och B har 500 kW var, tillsammans 1 000 kW. I morgon klockan 8 väntas A dra 300 kW, och med god säkerhet högst 340 kW. B behöver 620 kW. A kan erbjuda 500 − 340 − 30 (säkerhetsmarginal) = 130 kW. B köper 120 kW. Värsta fallet för gruppen är 340 + 620 = 960 kW, under taket.

Utan gruppen har varje företag fortfarande nytta av appen, genom att kapa sina egna toppar. Marknaden ska inte vara ett krav för att få värde.

## Hur AI:n sköter handeln

| Uppgift | Görs av |
|---|---|
| Förutsäga förbrukningen | En statistisk modell i koden |
| Räkna ut hur mycket som kan erbjudas | Koden: tak − högt prognosvärde − marginal |
| Matcha säljare och köpare, kontrollera taken | Koden |
| Översätta företagets egna ord till regler, förklara affärer | Språkmodellen. Företaget godkänner reglerna |
| Ändra något i fabriken | En människa, till att börja med |

**Företaget bestämmer ramarna:** högst så många kW, vilka tider, lägsta pris, laster som aldrig får röras, och en stoppknapp. Inom ramarna handlar AI:n själv.

**Belägg före löfte:** modellen testas på dagar den inte har sett. Varje erbjudande visar hur ofta ett sådant löfte hade spruckit. Förslag på gräns: högst 1 gång av 20, slutligt värde bestäms med nätbolaget.

**Säkerhet:** saknas färska mätvärden läggs inga erbjudanden och var och en går tillbaka till sitt eget tak. Varje affär sparas med sitt underlag.

## Byggplan

### Etapp 1: Företagsprofiler och sparade rapporter (liten)

- En mapp per företag. `Project` i `backend/energy/project.py` tar redan en mapp som argument; webb-API:t och gränssnittet behöver kunna välja företag.
- Spara varje analys som en daterad rapport. Nya mätfiler läggs till de gamla.
- Läsa ut taket ur fakturan (ny uppgift i `documents.py`), plus nätbolag och anläggnings-ID.
- Rapporten måste innehålla **tim- eller kvartsvärden**. En PDF med månadssummor räcker inte för prognos eller handel.
- **Klart när:** två företag kan sparas bredvid varandra, finns kvar efter omstart och inte kan se varandras data.

### Etapp 2: Gruppen (liten till medel)

- Skapa en grupp för ett nätområde. Varje företag går med genom ett eget godkännande.
- Först måste tiderna sparas i UTC. I dag sparas svensk lokaltid utan tidszon (`timeline.py`), vilket ger fel när man lägger ihop företag vid övergången mellan sommar- och vintertid.
- Visa gruppens gemensamma kurva och hur mycket lägre den gemensamma toppen är än summan av allas toppar. Det är utrymmet som finns att handla med.
- Bara överlappande perioder räknas. Andra företag ser bara summor.
- **Klart när:** vi kan säga för en grupp om topparna inträffar samtidigt eller inte.

### Etapp 3: Prognos (medel)

- Börja enkelt: samma timme och veckodag tidigare veckor.
- Lägg till kalender, väder och företagets produktionsplan. Behåll tillägget bara om det slår den enkla prognosen.
- Resultat per timme: väntat värde och högt värde.
- Räkna med minst 3 månaders data för att börja och helst 12, så att alla årstider finns med (vår bedömning).
- **Klart när:** varje företag har en siffra på hur ofta prognosen hade gett ett brutet löfte.

### Etapp 4: Skuggmarknad (medel), demon

- Ny modul `market.py`: företagens ramar, erbjudanden, behov, matchning per timme, takkontroll, logg.
- Spela upp historiken dag för dag. Modellen får bara se det som hade varit känt då.
- Visa gruppens topp före och efter, antal brutna löften och köpta kW. Priser är ett antagande och kronor märks som räkneexempel.
- **Klart när:** körningen kan upprepas med samma resultat och varje affär går att förklara.

### Etapp 5: Pilot med ett nätbolag, utan pengar (stor)

- Löpande kvartsvärden, via nätbolaget eller egen mätare.
- Besked dagen före, en människa genomför, vi jämför löfte och utfall.
- Kräver server, inloggning, behörigheter, kryptering, radering av data, avtal och juridisk granskning (konkurrensregler för informationsutbyte, ansvar när ett löfte spricker).

### Etapp 6: Riktiga pengar (stor)

1. Sälja flexibilitet till nätbolaget.
2. Gruppavtal med gemensamt tak och handel inom gruppen.
3. Eventuellt automatisk styrning och reservmarknader. Det är egna beslut.

Etapp 1 till 4 bygger på varandra. **Kontakten med nätbolag bör börja nu**, parallellt, eftersom den tar längst tid.

## Hackathondemon

Etapp 1, 2 och 4, med den enkla prognosen från etapp 3.

**Datan är den svåra delen.** Vi har en irländsk fabrik och ett stålverk (UCI), inte flera företag i samma nät. Antingen får vi data från två eller tre riktiga företag, eller så visar vi påhittade företag som tydligt märks som påhittade.

## Det som kan fälla idén

- Det finns ingen flaskhals där företagen sitter. Då finns ingen köpare.
- Alla har sina toppar samtidigt. Då finns inget att handla med.
- Företagen kan inte flytta någon last utan att störa produktionen.
- Prognosen är så osäker att nästan inget kan erbjudas.
- Nätbolaget säger nej till ett gemensamt tak.

Regeringen stoppade dessutom i mars 2026 kravet på att alla nätbolag ska ha effektavgift. Bygg därför inte hela affären på effektavgiften. Appens exempelpris (Ellevio L04L 2027) bör kontrolleras.

## Frågor till ett nätbolag

1. Var i ert nät är det trångt, vilka månader och timmar?
2. Köper ni flexibilitet? Hur stora bud, hur mäts leveransen, vad betalar ni?
3. Kan flera kunder dela ett tak, till exempel i en pilot med villkorade anslutningsavtal?
4. Kan vi få kvartsvärden löpande när kunden godkänner det?
5. Vad händer om ett löfte spricker?

## Beslut innan bygget

1. Vilken väg först? Förslag: bygg skuggmarknaden för ett gruppavtal, och sälj in flexibilitet till nätbolaget som första riktiga steg.
2. Finns det ett nätbolag, ett industriområde eller företag vi kan prata med?
3. Projektets regel att mätfiler aldrig summeras till en total behöver ett undantag: godkända huvudmätare från **olika** företag får läggas ihop i gruppvyn. Inom ett företag gäller regeln som förut.
4. När ska demon vara klar?

## Källor

- [Proposition 2025/26:240, nya lagar om elsystemet](https://www.riksdagen.se/sv/dokument-och-lagar/dokument/proposition/nya-lagar-om-elsystemet_hd03240/html/): energidelning (14 kap.), aggregatorer och balansansvar (11 och 13 kap.). Lästes inte i sin helhet.
- [ACM: gruppavtal i Nederländerna](https://www.acm.nl/en/publications/acm-energy-hubs-can-file-requests-group-transport-agreements-their-system-operators)
- [Flexnavet: svenska flexibilitetsmarknader](https://flexnavet.se/wiki/swedish-flexibility-market-landscape/) (inte en myndighetskälla)
- [Regeringen: kravet på effektavgifter stoppas](https://www.regeringen.se/pressmeddelanden/2026/03/krav-pa-inforande-av-effektavgifter-stoppas/)
- [Svenska kraftnät: mFRR](https://www.svk.se/aktorsportalen/bidra-med-reserver/om-olika-reserver/mfrr/)
- [Ei: villkorade anslutningsavtal](https://ei.se/om-oss/nyheter/2026/2026-07-02-stallningstagande-om-villkorade-anslutningsavtal-har-uppdaterats)
