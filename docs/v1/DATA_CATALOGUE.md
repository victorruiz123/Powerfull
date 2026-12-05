# Data catalogue

Reviewed 2026-12-04. Generated from `data/knowledge/catalogue.json`: edit that file, then run
`python scripts/render_catalogue.py`.

Verification status:

- **verified**: Retrieved and its contents checked by us
- **partly_verified**: Retrieved or read; some facts still unconfirmed
- **not_retrieved**: Identified only; nothing from it is used

| Source | Status | Licence |
|---|---|---|
| Industrial Asset-Level Electrical Energy Dataset (15-minute aggregates) | verified | CC BY 4.0 (Flynn et al., Data 2026, 11, 101) |
| Industrial Assessment Centers (IAC / ITAC) database | partly_verified | No explicit licence checked. Confirm terms before redistributing records or using commercially |
| Rebase Grid API: SE3 day-ahead prices (ENTSO-E data) | verified | ENTSO-E Transparency Platform Terms of Use; mention the platform as source |
| ECB euro reference exchange rate, SEK | partly_verified | Free reuse with attribution to the ECB |
| Ellevio demand tariffs for large local-grid customers (2026 and 2027) | partly_verified | Published price information; not an open data licence |
| Swedish energy tax on electricity | partly_verified | Public information |
| Open-Meteo historical weather | verified | Data CC BY 4.0; free API non-commercial (terms checked 2026-12-04) |
| DOE sourcebook: Improving Compressed Air System Performance | partly_verified | US government publication; confirm third-party content before redistribution |
| DOE sourcebook: Improving Fan System Performance | partly_verified | Co-published with AMCA; confirm reuse terms before redistribution |
| Energimyndigheten: how to write an energy audit report | partly_verified | Public authority publication; terms not checked |
| Region Örebro län: compressed air fact sheet | partly_verified | Terms not checked |
| UCI Steel Industry Energy Consumption (dataset 851) | not_retrieved | CC BY 4.0 (from search summary of the UCI page) |
| HIPE: High-resolution Industrial Production Energy dataset | not_retrieved | Not checked |
| Engrate tariff and energy market APIs | not_retrieved | Not checked |
| Fixathon 2026 data source register and verified dataset list (v03) | partly_verified | Not stated |
| Fixathon starter demo: steel plant load profile | partly_verified | CC BY 4.0 (stated on the page) |
| Other sources named in the brief, not yet reviewed | not_retrieved | Not checked |

## Industrial Asset-Level Electrical Energy Dataset (15-minute aggregates)

Status: **verified**

- Original URL: https://zenodo.org/records/19180972
- Access method: Open download. We use the star-schema copy at https://huggingface.co/datasets/renumics/industrial-asset-level-electrical-energy-dataset
- Description: Sub-metered electricity of one anonymised Irish manufacturer: 43 monitored assets (grid, solar, presses, compressors, mixers, extraction, heat pumps).
- Geography: Ireland (exact location not disclosed)
- Temporal coverage: 2024-12-31 to 2025-12-31; assets commissioned in stages. Grid meter from 2025-05-22
- Intervals: 15 minutes
- Units: kWh per interval (converted to average kW); power, quality flags
- Data fields: asset_id, signal_id, time, value_float, coverage and reliability profiles, documented fault events
- Licence and reuse: CC BY 4.0 (Flynn et al., Data 2026, 11, 101)
- Known limitations: Four RS-485 meters read about 1000x low (our inference). Frozen readings are not flagged by the publisher. No January-March grid data. No production log, temperatures or reactive power. Industry sector not stated.
- Use in the product: All consumption analysis, findings and simulations
- Local files (git-ignored where raw or processed): `data/raw/industrial_hf/fact/fact_energy_15m.parquet`, `data/processed/industrial/power_kw.parquet`

## Industrial Assessment Centers (IAC / ITAC) database

Status: **partly_verified**

- Original URL: https://itac.university/download
- Access method: Open download of a zipped Excel workbook
- Description: Energy assessments of US small and medium manufacturers and the measures auditors recommended, with implementation status.
- Geography: United States
- Temporal coverage: Fiscal years 1981 to 2027 (23,103 assessments, 171,264 recommendations in the copy of 2026-12-04)
- Intervals: One record per assessment and per recommendation
- Units: USD, kWh, kW-months, years
- Data fields: NAICS code, plant energy use and cost, recommendation code (ARC), status, implementation cost, savings by resource
- Licence and reuse: No explicit licence checked. Confirm terms before redistributing records or using commercially
- Known limitations: Savings are assessor estimates, not measurements. 'Implemented' includes firmly planned. US prices. 7,432 recommendations have codes without a title in ARC list V21.1.
- Use in the product: Evidence on which measures are usually adopted and typical payback. Never used to price this site
- Local files (git-ignored where raw or processed): `data/raw/iac/ITAC_Database.zip`, `data/processed/knowledge/iac.sqlite`

## Rebase Grid API: SE3 day-ahead prices (ENTSO-E data)

Status: **verified**

- Original URL: https://grid.rebase.energy/docs/v1
- Access method: REST. Works without a key at 20 series requests per minute; a free key raises the limit
- Description: Day-ahead auction prices for Swedish bidding zone SE3.
- Geography: Sweden, SE3
- Temporal coverage: Snapshot 2025-05-01 to 2025-12-31 for scenarios; next days on demand
- Intervals: Hourly and 15 minutes (hourly values repeated across quarters)
- Units: EUR/MWh
- Data fields: valid_time, value
- Licence and reuse: ENTSO-E Transparency Platform Terms of Use; mention the platform as source
- Known limitations: Past prices do not predict future prices. Other Rebase series (load, wind, solar) are not used yet.
- Use in the product: Electricity supply cost in the Swedish scenario
- Local files (git-ignored where raw or processed): `data/processed/market/se3_prices_2025.parquet`

## ECB euro reference exchange rate, SEK

Status: **partly_verified**

- Original URL: https://data-api.ecb.europa.eu/service/data/EXR/D.SEK.EUR.SP00.A
- Access method: Open API
- Description: Daily SEK per EUR reference rate.
- Geography: Euro area
- Temporal coverage: 2025-01-01 to 2026-01-05 retrieved
- Intervals: Business days (forward-filled)
- Units: SEK per EUR
- Data fields: TIME_PERIOD, OBS_VALUE
- Licence and reuse: Free reuse with attribution to the ECB
- Known limitations: Reference rate, not a trading rate.
- Use in the product: Convert day-ahead prices to SEK

## Ellevio demand tariffs for large local-grid customers (2026 and 2027)

Status: **partly_verified**

- Original URL: https://www.ellevio.se/abonnemang/
- Access method: Public price list PDFs and terms
- Description: Subscriptions L04L, L04S, L10L, L10S: fixed, power and transfer fees and the high-load window.
- Geography: Ellevio local grid areas, Sweden
- Temporal coverage: Valid 2026 and 2027
- Intervals: Hourly billing
- Units: SEK/month, SEK/kW, SEK/kWh, excluding VAT
- Data fields: Transcribed to data/tariffs/*.json with source links
- Licence and reuse: Published price information; not an open data licence
- Known limitations: Transcribed by hand from PDFs and the scanned 2024 terms. Reactive power fee not modelled. Applies only to Ellevio customers meeting the stated conditions.
- Use in the product: Grid cost in the Swedish scenario
- Local files (git-ignored where raw or processed): `data/tariffs/ellevio-l04l-2027.json`

## Swedish energy tax on electricity

Status: **partly_verified**

- Original URL: https://www.skatteverket.se/foretag/skatterochavdrag/punktskatter/energiskatter/skattpael
- Access method: Public web pages (Skatteverket; Lag 1994:1776)
- Description: Standard rate and the reduced rate for industrial manufacturing processes.
- Geography: Sweden
- Temporal coverage: 2026 rates
- Intervals: Annual rate
- Units: SEK/kWh
- Data fields: Rate and condition in data/tariffs/se_energy_tax.json
- Licence and reuse: Public information
- Known limitations: Eligibility for the industrial rate must be confirmed per customer. 2027 rate assumed unchanged from the stored 2026 values.
- Use in the product: Tax component of the cost scenario
- Local files (git-ignored where raw or processed): `data/tariffs/se_energy_tax.json`

## Open-Meteo historical weather

Status: **verified**

- Original URL: https://open-meteo.com/
- Access method: Open API. Free tier is for non-commercial use only; commercial use needs a paid plan
- Description: Solar radiation and temperature at three proxy points in Ireland.
- Geography: Cork, Dublin, Galway (proxies; the site location is unknown)
- Temporal coverage: 2025
- Intervals: Hourly and daily
- Units: W/m2, MJ/m2, degrees C
- Data fields: shortwave_radiation, temperature_2m
- Licence and reuse: Data CC BY 4.0; free API non-commercial (terms checked 2026-12-04)
- Known limitations: Reanalysis weather at proxy locations. Must be replaced or paid for before commercial use.
- Use in the product: Expected solar output and the size of the solar stoppage

## DOE sourcebook: Improving Compressed Air System Performance

Status: **partly_verified**

- Original URL: https://www.energy.gov/sites/prod/files/2016/03/f30/Improving%20Compressed%20Air%20Sourcebook%20version%203.pdf
- Access method: Open PDF
- Description: Engineering guidance on compressed air efficiency and leak testing.
- Geography: United States
- Temporal coverage: 3rd edition
- Intervals: Not applicable
- Units: Not applicable
- Data fields: Text passages with page numbers
- Licence and reuse: US government publication; confirm third-party content before redistribution
- Known limitations: General guidance, not site-specific.
- Use in the product: Cited excerpts for compressed air findings
- Local files (git-ignored where raw or processed): `data/raw/guidance/doe_compressed_air_sourcebook.pdf`

## DOE sourcebook: Improving Fan System Performance

Status: **partly_verified**

- Original URL: https://www.energy.gov/sites/prod/files/2014/05/f16/fan_sourcebook.pdf
- Access method: Open PDF
- Description: Engineering guidance on fan systems and speed control.
- Geography: United States
- Temporal coverage: Published with AMCA
- Intervals: Not applicable
- Units: Not applicable
- Data fields: Text passages with page numbers
- Licence and reuse: Co-published with AMCA; confirm reuse terms before redistribution
- Known limitations: General guidance, not site-specific.
- Use in the product: Cited excerpts for the extraction fan finding
- Local files (git-ignored where raw or processed): `data/raw/guidance/doe_fan_sourcebook.pdf`

## Energimyndigheten: how to write an energy audit report

Status: **partly_verified**

- Original URL: https://www.energimyndigheten.se/globalassets/energieffektivisering/stod-att-soka/energikartlaggningsstodet/sa-skriver-du-energikartlaggningsrapport.pdf
- Access method: Open PDF (Swedish)
- Description: Structure of a Swedish energy audit.
- Geography: Sweden
- Temporal coverage: Current at retrieval
- Intervals: Not applicable
- Units: Not applicable
- Data fields: Text passages with page numbers
- Licence and reuse: Public authority publication; terms not checked
- Known limitations: Swedish language.
- Use in the product: Searchable guidance
- Local files (git-ignored where raw or processed): `data/raw/guidance/stem_energikartlaggning.pdf`

## Region Örebro län: compressed air fact sheet

Status: **partly_verified**

- Original URL: https://utveckling.regionorebrolan.se/siteassets/regional-utveckling/dokument-regional-utveckling/dokument-energikontoret/tryckluft.pdf
- Access method: Open PDF (Swedish)
- Description: Short efficiency fact sheet on compressed air.
- Geography: Sweden
- Temporal coverage: Undated fact sheet
- Intervals: Not applicable
- Units: Not applicable
- Data fields: Text passages with page numbers
- Licence and reuse: Terms not checked
- Known limitations: Brief; Swedish language.
- Use in the product: Searchable guidance
- Local files (git-ignored where raw or processed): `data/raw/guidance/lansstyrelsen_tryckluft.pdf`

## UCI Steel Industry Energy Consumption (dataset 851)

Status: **not_retrieved**

- Original URL: https://archive.ics.uci.edu/dataset/851
- Access method: Open download
- Description: Energy data from a small steel plant in Gwangyang, South Korea.
- Geography: South Korea
- Temporal coverage: 365 days (reported as 2018 by third parties; not stated by UCI)
- Intervals: 15 minutes
- Units: kWh and related
- Data fields: Not inspected
- Licence and reuse: CC BY 4.0 (from search summary of the UCI page)
- Known limitations: Whole-plant data; different country and tariff regime.
- Use in the product: Candidate for testing the detectors on a second site

## HIPE: High-resolution Industrial Production Energy dataset

Status: **not_retrieved**

- Original URL: https://zenodo.org/records/14054775
- Access method: Open download, about 1.4 GB
- Description: Machine-level smart meter data from a power-electronics production plant (KIT).
- Geography: Germany
- Temporal coverage: October 2017 to January 2018
- Intervals: 5 seconds
- Units: Not inspected
- Data fields: Not inspected
- Licence and reuse: Not checked
- Known limitations: Large; short period.
- Use in the product: Candidate for machine state detection validation

## Engrate tariff and energy market APIs

Status: **not_retrieved**

- Original URL: https://docs.engrate.io/
- Access method: Company access on request to Engrate, then an API key from their console. Not requested
- Description: Cost of Energy add-on: grid fees, taxes and charges for Swedish system operators with published tariffs (per their documentation).
- Geography: Sweden
- Temporal coverage: Not checked
- Intervals: Not checked
- Units: Not checked
- Data fields: Not checked
- Licence and reuse: Not checked
- Known limitations: We use published Ellevio price lists instead.
- Use in the product: Best candidate to cover other grid operators than Ellevio

## Fixathon 2026 data source register and verified dataset list (v03)

Status: **partly_verified**

- Original URL: https://drive.google.com/file/d/1TvTiS0nSyaWjeq_St9K62URrEjoA1yya/view
- Access method: Shared download links (XLSX and CSV)
- Description: Organiser list of challenge requirements and datasets. Confirms the industrial asset dataset (CC BY 4.0) for the Reinventing Sustainable Industry track.
- Geography: Various
- Temporal coverage: Verification dated 2026-11-28
- Intervals: Not applicable
- Units: Not applicable
- Data fields: Sources, requirements, verified datasets, link checks
- Licence and reuse: Not stated
- Known limitations: Organiser's verification, not re-checked by us except for the datasets we use.
- Use in the product: Checking the product against the track requirements
- Local files (git-ignored where raw or processed): `data/raw/fixathon`

## Fixathon starter demo: steel plant load profile

Status: **partly_verified**

- Original URL: https://aelia.se/fixathon/fixathon_steel_load_profile.html
- Access method: Public web page
- Description: Weekday and weekend load profiles from the UCI steel dataset.
- Geography: South Korea (source data)
- Temporal coverage: 2018
- Intervals: 15 minutes
- Units: kWh
- Data fields: Aggregated profiles
- Licence and reuse: CC BY 4.0 (stated on the page)
- Known limitations: Descriptive only.
- Use in the product: Reference for what a basic analysis looks like; nothing is used

## Other sources named in the brief, not yet reviewed

Status: **not_retrieved**

- Original URL: https://zenodo.org/records/4106746
- Access method: Not checked
- Description: Zenodo 4106746, ACN-Data (EV charging), Open Power System Data, E.ON and Vattenfall tariffs, and further datasets listed in the Fixathon registers.
- Geography: Various
- Temporal coverage: Not checked
- Intervals: Not checked
- Units: Not checked
- Data fields: Not checked
- Licence and reuse: Not checked
- Known limitations: Nothing from these is used in the product.
- Use in the product: Backlog
