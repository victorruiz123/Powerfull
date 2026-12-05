# HIPE i appens format

Den här filen är en anteckning och ska inte laddas upp.

## Källa och licens

High-resolution Industrial Production Energy (HIPE) av Simon Bischof, Holger Trittenbach, Michael Vollmer, Dominik Werle, Thomas Blank och Klemens Böhm, licensierad under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/).
Vetenskaplig referens: Bischof et al., "HIPE – an Energy-Status-Data Set from Industrial Production", ACM e-Energy 2018, DOI 10.1145/3208903.3210278.

- Dataset: https://www.energystatusdata.kit.edu/hipe.php
- Timaggregerad version (underlaget här): https://www.energystatusdata.kit.edu/hipe-features.php
- KIT:s kod för aggregeringen: https://github.com/energystatusdata/hipe-features
- Ursprungligt arkiv: `hipe_cleaned_v1.0.1_geq_2017-10-01_lt_2018-01-01_features_v1.0.0_all_1hour-agg.zip`
  (SHA-256 `64fd25db59349801b0e5b011474a1a19aa5692d4d16e3115ca9ba294e47c846c`)

## Ändringar jämfört med källan

- Av 254 kolumner används bara `id` (tidpunkt) och `P_kW__mean` (medelvärde av total aktiv effekt, kW).
- `kWh = P_kW__mean × 1 h`. Värdena är skrivna med nio decimaler och decimalkomma.
- Tidpunkten är **timmens början**, lokal tid med tidsförskjutning (`+02:00` sommartid, `+01:00` vintertid).
  Att den anger början framgår av KIT:s kod, som klipper bort minuter och sekunder.
- Raderna är sorterade i tidsordning. Timmen 02:00 den 29 oktober finns två gånger (klockan ställdes tillbaka).
- Inga värden har fyllts i, rättats eller summerats mellan mätare.

## Filer

- `HIPE_MainTerminal_huvudmatare.csv`: huvudmätaren. Det är anläggningens förbrukning.
- `maskiner/`: tio filer, en per maskin. De ingår i huvudmätarens förbrukning och ska aldrig läggas ovanpå den.

Period: 2017-10-01 00:00 till 2017-12-31 23:00 (2 209 timmar).
Huvudmätaren: 30 843,7 kWh, högsta timmedel 44,5 kW (2017-11-08 12:00).

## Begränsningar

- **Timvärden.** Kortare toppar syns inte. Inom en timme har huvudmätaren som mest visat 77,4 kW momentant.
- Ett timvärde är medelvärdet av de råmätningar som fanns den timmen (normalt omkring 650, en var femte till sjätte sekund). Mindre avbrott inom en timme syns inte.
- **VacuumOven saknar 20 timmar** (14–15 december). Raderna är utelämnade. Två timmar intill luckan bygger på delvis täckning
  (2017-12-14 13:00 på 437 mätningar och 2017-12-15 10:00 på 83), båda med värdet 0.
- **Små negativa värden** finns i källan och är kvar: PickAndPlaceUnit (1 968 timmar, ned till −0,010 kW),
  HighTemperatureOven (203 timmar, ned till −0,056 kW), WashingMachine och VacuumOven (enstaka, i praktiken noll).
- De tio maskinerna står tillsammans för **4 % av huvudmätarens energi**, men 15,2 av 44,5 kW under den högsta timmen.
  Resten är förbrukning utan egen mätare i datasetet.
- Anläggningen ligger i Tyskland och data är från 2017. Kronbelopp i appen blir därför räkneexempel.
