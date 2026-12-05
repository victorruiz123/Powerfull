# Master brief

Saved verbatim from the project's founding request (2026-12-04). It states intent; see ROADMAP.md and VALIDATION.md for what is actually built.

---

# MASTER PROMPT — AI ENERGY INTELLIGENCE PLATFORM

## 1. YOUR ROLE AND OBJECTIVE

You are our technical co-founder, senior AI engineer, energy data scientist, software architect and product engineer.

We are participating in the Norrsken Fixathon 2026 within the Energy & Sustainable Industry track, supported by ABB, Rebase Energy, SeaPattern and Tech Forward.

Our ambition is to build the foundation of a commercially viable, scalable energy technology company, not simply an impressive hackathon demonstration.

We have limited development time, but access to powerful AI development tools, real industrial datasets, energy market APIs and professional energy efficiency knowledge.

Your assignment is to immediately begin building a functional, data-driven product.

Do not spend the initial session exclusively planning, writing documentation or proposing architecture. Start retrieving and investigating actual data immediately, and use your findings to inform the architecture, analytical capabilities and product implementation.

Act autonomously, challenge our assumptions, investigate alternative approaches and make sensible engineering decisions.

We are not energy industry experts. Explain important technical and energy-related decisions in accessible language.

## 2. THE PROBLEM WE ARE SOLVING

Businesses consume significant amounts of electricity without necessarily having the knowledge, resources or tools required to optimize their consumption.

Common problems include:

- Expensive peak power demand.
- Multiple electricity-intensive machines operating simultaneously.
- Unnecessary electricity consumption during nights, weekends and production downtime.
- Inefficient machine utilization.
- Consumption during expensive electricity market periods.
- Limited understanding of what causes high electricity costs.
- Expensive and time-consuming external energy consultants.
- Existing energy dashboards that provide information but fail to recommend meaningful operational actions.
- Limited access to additional grid capacity when businesses want to expand or electrify.

At a societal level, inefficient electricity consumption and simultaneous demand peaks can contribute to electricity grid constraints.

Parts of the existing electricity grid may have available transmission or distribution capacity during certain periods, while businesses struggle to obtain additional guaranteed power capacity.

Our initial product focuses on optimizing individual businesses' electricity consumption.

Our long-term ambition is to help businesses collectively utilize electricity infrastructure more efficiently and potentially participate in flexibility markets.

## 3. OUR PRODUCT

We are building an AI-powered energy consultant that understands how individual businesses operate and identifies specific opportunities to reduce electricity costs, lower peak power demand and improve energy efficiency.

We are NOT building:

- A generic AI chatbot.
- Another passive energy dashboard.
- A simple electricity price comparison tool.
- A system that generates generic energy-saving advice.
- A new foundation language model.
- A product dependent on a functioning marketplace from day one.

We ARE building an intelligent analytical system capable of:

1. Understanding a company's electricity consumption and operations.
2. Identifying inefficiencies using real data.
3. Investigating the underlying causes.
4. Retrieving relevant professional energy efficiency knowledge.
5. Asking intelligent follow-up questions.
6. Simulating alternative operational scenarios.
7. Calculating potential financial savings.
8. Presenting specific, understandable and actionable recommendations.
9. Eventually monitoring consumption continuously and verifying achieved improvements.

The system should behave like a proactive professional energy consultant, supported by reliable analytical and mathematical tools.

## 4. TARGET MARKET

Do not assume that small and medium-sized businesses are necessarily our best customer segment.

Our ideal customers are businesses with:

- Significant electricity expenditure.
- Meaningful peak demand costs.
- Electricity-intensive equipment.
- Operational flexibility.
- Accessible historical consumption data.
- A strong economic incentive to optimize electricity usage.
- Insufficient existing energy optimization capabilities.

Our initial market hypotheses include:

- Plastics and component manufacturing.
- Food production.
- Industrial laundries.
- Mechanical manufacturing.
- Refrigerated warehouses.
- Electrified vehicle depots.
- Other electricity-intensive industrial operations.

Company size is secondary to electricity expenditure, operational flexibility, data availability, savings potential and willingness to pay.

The first industrial case study should focus on manufacturing because we have identified relevant machine-level datasets.

However, investigate the available data before committing to a particular industrial niche.

Where possible, use historical energy audit data to compare industries and identify which customer segments appear to have the strongest economic opportunities.

These customer segment hypotheses are not commercially validated. Do not confuse dataset availability with product-market fit.

## 5. AVAILABLE DATA SOURCES — START WORKING WITH THESE IMMEDIATELY

The following data sources have been identified through the Fixathon resources and additional research.

Investigate the actual source documentation, retrieve available data, inspect schemas and test accessibility.

Do not assume that previous descriptions of datasets, API endpoints, coverage or licensing are necessarily accurate. Verify them directly.

### PRIORITY 1 — REAL INDUSTRIAL MACHINE-LEVEL ENERGY CONSUMPTION

Primary industrial dataset:

https://zenodo.org/records/19180972

Alternative processed dataset:

https://huggingface.co/datasets/renumics/industrial-asset-level-electrical-energy-dataset

Associated research publication:

https://doi.org/10.3390/data11050101

This is potentially our most important industrial dataset.

It reportedly contains approximately one year of real electricity consumption measurements from an industrial manufacturing facility, including dozens of machine-level and distribution-level measurement points.

Your tasks:

- Retrieve the actual dataset.
- Prefer downloading individual Parquet tables where available.
- Inspect the dataset structure and metadata.
- Identify all measured machines, assets and electrical distribution points.
- Determine the measurement intervals, units and geographical context.
- Inspect missing values, anomalies and quality indicators.
- Understand the electrical meter hierarchy.
- Identify which machines contribute most to electricity consumption.
- Identify which machines contribute most to facility-level peak demand.
- Investigate simultaneous operation of electricity-intensive equipment.
- Identify recurring consumption patterns.
- Investigate idle consumption and consumption outside normal production hours.
- Determine whether machine operating states can be inferred reliably.
- Investigate what alternative operating scenarios can realistically be simulated.

Avoid double-counting electricity consumption from parent meters and individual machine meters.

Use a directly measured facility-level meter as the authoritative total where available. Do not assume that summing individual assets produces the complete facility consumption.

Do not invent machine schedules, flexibility or production constraints.

If operational information is missing, distinguish between observed findings and hypothetical scenarios.

Generate an initial analysis of the real dataset as early as possible.

Use this dataset as the foundation for our first industrial customer case study.

### PRIORITY 2 — PROFESSIONAL INDUSTRIAL ENERGY AUDIT KNOWLEDGE

Industrial Assessment Centers Database:

https://data.openei.org/submissions/281

https://catalog.data.gov/dataset/industrial-assessment-centers-database

This database reportedly contains more than 150,000 industrial energy efficiency recommendations from thousands of professional energy assessments.

This is potentially the foundation of our AI consultant's industrial expertise.

Your tasks:

- Retrieve the actual assessment and recommendation datasets.
- Inspect the available fields and relationships.
- Identify industry classifications.
- Identify facility characteristics.
- Identify recommendation categories.
- Investigate available electricity consumption and peak demand information.
- Identify estimated energy savings.
- Identify estimated financial savings.
- Identify implementation costs.
- Identify payback periods.
- Investigate whether implementation status or verified savings information is available.
- Distinguish estimated savings from measured outcomes.
- Build a searchable, structured knowledge base.

Enable searches based on:

- Industry.
- Machine or equipment type.
- Energy-related problem.
- Recommended intervention.
- Investment requirements.
- Expected savings.
- Payback period.
- Relevance to peak demand reduction.

Where possible, conduct exploratory analysis comparing industries based on:

- Electricity expenditure.
- Energy consumption.
- Typical energy efficiency measures.
- Peak demand reduction opportunities.
- Estimated savings.
- Implementation costs.
- Payback periods.
- Frequency of low-investment measures.

Use these findings to inform our initial target market hypothesis.

Account for sampling bias, geography, historical electricity prices and differences between US and Swedish industrial conditions.

Never directly transfer historical US financial savings estimates to a Swedish business without recalculation.

### PRIORITY 3 — REBASE ENERGY GRID API

Rebase is providing data and technical support during the hackathon.

API information:

https://www.rebase.energy/grid-api

API documentation:

https://grid.rebase.energy/docs/v1

Quickstart:

https://grid.rebase.energy/docs/v1/guides/quickstart/

GitHub:

https://github.com/rebase-energy/rebase-grid-api

Interactive grid visualization:

https://grid.rebase.energy

Hackathon API registration:

https://rebase-energy.notion.site/3798f95cc39b802f8672eb93c6ab77c5?pvs=105

The hackathon documentation states that open access allows 20 requests per minute and registration may increase this to 240 requests per minute. Verify current limits before making extensive requests.

Investigate and implement a reusable Rebase API integration.

Prioritize:

- Historical day-ahead electricity prices.
- Available upcoming day-ahead electricity prices.
- Actual electricity consumption.
- Electricity demand forecasts.
- Renewable electricity generation.
- Wind generation forecasts.
- Solar generation forecasts.

Initially investigate the Swedish electricity price area SE3, while supporting other areas where appropriate.

Previously identified candidate series names include:

- `price.day_ahead.day_ahead_auction_price`
- `consumption.realised_load.total_load`
- `consumption.load_forecast.day_ahead_total_load_forecast`
- `production.forecast.wind_generation_forecast.onshore_day_ahead`
- `production.forecast.solar_generation_forecast.day_ahead`

Verify these against the current API catalogue and actual responses before implementation.

Discover the correct entity identifiers, available providers, supported time resolutions and historical coverage.

Implement:

- API client.
- Error handling.
- Rate-limit handling.
- Local caching.
- Timestamp normalization.
- Unit normalization.
- Data quality checks.
- Reusable functions for the analysis engine.

Use Rebase to understand electricity market conditions and support cost optimization.

Do not confuse regional or national electricity consumption with individual company consumption.

Do not claim that aggregate grid forecasts provide local transformer capacity or company-specific demand forecasts.

Do not confuse published day-ahead prices with predicted future prices.

### PRIORITY 4 — ELECTRICITY COSTS, GRID TARIFFS AND PEAK DEMAND CHARGES

Engrate:

https://engrate.io/cost-of-energy

API documentation:

https://docs.engrate.io/

Swedish grid tariff example:

https://www.ellevio.se/abonnemang/elnatspriser-foretag/effektabonnemang/

Additional tariff sources:

Investigate official published business electricity tariffs from relevant Swedish grid operators, including Ellevio, E.ON and Vattenfall Eldistribution.

Correct cost calculations are a core product requirement.

Investigate:

- Fixed electricity network charges.
- Variable electricity network charges.
- Peak demand charges.
- Subscribed power capacity charges.
- Time-dependent tariffs.
- Seasonal tariffs.
- Excess demand charges.
- Electricity taxes.
- Electricity market prices.
- Customer-specific electricity contracts.
- Relevant tax exemptions or reductions.

Do not assume all businesses have demand-based tariffs.

Do not assume peak demand charges are always based on a single monthly maximum.

Determine whether Engrate provides appropriate accessible API endpoints.

If API credentials are unavailable, build a documented tariff-based fallback using verified published tariff information.

Implement a deterministic cost calculation engine that can:

- Calculate energy costs from time-series consumption.
- Calculate applicable peak demand charges.
- Calculate costs under different operational scenarios.
- Compare historical and optimized consumption profiles.
- Separate energy savings from peak demand savings.
- Calculate estimated annual savings using an appropriate reference period.
- Prevent double-counting savings.

Store tariff definitions as configurable, versioned data rather than hardcoding one universal tariff model.

Where possible, validate calculations against actual invoice examples.

When applying Swedish tariffs or Swedish electricity prices to foreign industrial consumption data, explicitly label the output as a hypothetical Swedish cost scenario.

### PRIORITY 5 — SWEDISH INDUSTRIAL ENERGY EXPERTISE

Swedish Energy Agency:

https://www.energimyndigheten.se/effektiv-energianvandning/foretag/vagledningar-och-guider-for-foretag/

Investigate additional authoritative guidance on:

- Industrial energy efficiency.
- Compressed air systems.
- Electric motors.
- Industrial ventilation.
- Cooling and refrigeration.
- Pumps.
- Industrial heating.
- Energy audits.
- Energy management.
- Peak demand reduction.
- Demand flexibility.

Potential additional sources:

- ABB industrial energy efficiency resources.
- US Department of Energy industrial energy efficiency guidance.
- Relevant scientific publications.
- Equipment manufacturer technical documentation.
- Industry-specific energy efficiency guidelines.

Collect relevant information subject to applicable access and reuse terms.

Build a retrieval-based knowledge system with source attribution.

The AI consultant must be able to retrieve professional knowledge relevant to specific machines, industries and observed consumption patterns.

Do not produce generic recommendations when more specific evidence is available.

### PRIORITY 6 — WEATHER AND ENVIRONMENTAL DATA

Open-Meteo:

Historical weather:

https://open-meteo.com/en/docs/historical-weather-api

Forecast API:

https://open-meteo.com/en/docs

Use where relevant:

- Temperature.
- Humidity.
- Solar radiation.
- Weather forecasts.
- Historical weather conditions.

Potential applications:

- Understanding heating and cooling requirements.
- Explaining seasonal energy consumption.
- Distinguishing weather-related changes from operational inefficiencies.
- Supporting company-level electricity demand forecasts.

Investigate SMHI and other authoritative weather sources if appropriate.

Align weather data with the actual facility location and timestamps when available.

Do not invent geographical coordinates for anonymized facilities.

### PRIORITY 7 — ADDITIONAL INDUSTRIAL VALIDATION DATASETS

High-resolution Industrial Production Energy:

https://zenodo.org/records/14054775

Steel Industry Energy Consumption:

https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption

Production Line Scheduling Dataset:

https://zenodo.org/records/4106746

ACN Electric Vehicle Charging Dataset:

https://ev.caltech.edu/dataset

Open Power System Data:

https://data.open-power-system-data.org/time_series/latest/

Fixathon steel industry starter demo:

https://aelia.se/fixathon/fixathon_steel_load_profile.html

Investigate these sources where they provide meaningful additional value.

Use them to:

- Validate analytical methods on additional facilities.
- Test machine-level analysis.
- Test demand forecasting.
- Test industrial scheduling optimization.
- Explore future charging optimization capabilities.
- Evaluate whether the architecture generalizes beyond the primary industrial dataset.

Do not spend excessive time integrating secondary datasets before the primary end-to-end product is working.

### ADDITIONAL FIXATHON RESOURCES

Excel Data Source Register:

https://drive.google.com/file/d/1TvTiS0nSyaWjeq_St9K62URrEjoA1yya/view

CSV Dataset Catalogue:

https://drive.google.com/file/d/1P_qdsHOsjqeT9L3Cbvoo3uoZ1qTqaRAQ/view

Investigate these resources if accessible.

Use them to discover additional relevant datasets and verified access methods.

You are encouraged to independently research additional data sources that materially improve our product.

However, prioritize quality and relevance over quantity.

## 6. DATA-DRIVEN PRODUCT DEVELOPMENT

Do not decide every product feature before understanding the available data.

After retrieving the primary datasets, investigate:

- What measurable problems are visible in the industrial consumption data?
- Which machines are responsible for the largest peaks?
- Which patterns are economically important?
- Which apparent inefficiencies can be investigated further?
- Which recommendations can be supported by professional energy audit knowledge?
- Which operational changes can be simulated credibly?
- What additional information would be required from an actual customer?
- Which product features can be implemented with high confidence?
- Which features would require unavailable data or unverified assumptions?

Use these findings to define the initial product.

Build the strongest functionality that the available evidence supports.

Do not create features merely because they sound impressive.

## 7. AI AND TECHNICAL STRATEGY

### Use Claude as the initial intelligence layer

Use the Anthropic Claude API for:

- Understanding business operations.
- Extracting structured information from documents.
- Interpreting analytical findings.
- Selecting appropriate analysis tools.
- Asking relevant follow-up questions.
- Retrieving relevant professional knowledge.
- Explaining identified problems.
- Generating specific recommendations.
- Communicating uncertainty.
- Creating actionable implementation plans.

Claude Code and the Claude API are separate. Do not assume a Claude Code subscription automatically provides application API credentials.

If application API credentials are unavailable, implement a modular provider interface and a clearly labeled deterministic fallback so the analytical product can still function.

Never expose API keys in the frontend or commit them to Git.

### Do not train a large language model

We have access to AI infrastructure, potentially including Nebius.

However, do not train or fine-tune a language model simply because compute is available.

Large historical energy datasets do not automatically provide suitable supervised training examples for a professional energy consultant.

Use retrieval-augmented generation, structured knowledge and deterministic tools first.

Consider specialized machine learning models only when they provide measurable improvements.

### Mathematical and statistical analysis

Implement deterministic tools for:

- Time-series analysis.
- Peak detection.
- Baseload detection.
- Consumption pattern analysis.
- Simultaneous machine operation.
- Equipment-level contribution to peak demand.
- Cost calculations.
- Statistical anomaly detection.
- Historical comparisons.
- Potential savings estimation.
- Uncertainty analysis.

Use appropriate Python libraries such as Pandas, Polars, NumPy and SciPy.

Select tools based on actual needs rather than implementing unnecessary dependencies.

Claude must not be the authoritative calculator of financial savings or electricity consumption.

### Mathematical optimization

Investigate Google OR-Tools, SciPy optimization or other appropriate methods.

https://developers.google.com/optimization/

The optimization engine should simulate alternative operational schedules while respecting:

- Maximum equipment power.
- Required energy consumption.
- Operating windows.
- Production requirements.
- Required task completion times.
- Machine dependencies.
- Non-flexible electrical loads.
- Safety limitations.
- Relevant electricity tariffs.

Potential optimization objectives:

- Reduce peak demand.
- Reduce electricity expenditure.
- Reduce unnecessary energy consumption.
- Shift flexible demand to more favorable periods.
- Preserve production output.

Use the simplest valid algorithm that solves the problem.

When operational constraints are unknown, generate explicitly conditional scenarios rather than asserting that a recommendation is feasible.

Do not automatically control physical equipment in the MVP.

### Retrieval-augmented generation

Create a searchable knowledge layer using:

- Industrial Assessment Centers recommendations.
- Swedish industrial energy guidance.
- Relevant equipment knowledge.
- Customer-specific information.
- Analytical results.

Use structured database queries for numerical information.

Use semantic retrieval where beneficial.

For the MVP, a local searchable database or lightweight retrieval solution may be preferable to building extensive cloud infrastructure.

Every important recommendation should be traceable to supporting evidence.

## 8. BUILD A TOOL-USING AI ENERGY AGENT

The AI consultant should not simply receive a large CSV file and generate a report.

Create reusable analytical tools that an AI agent can invoke.

Potential tools include:

- `get_company_profile()`
- `get_facility_consumption()`
- `get_machine_consumption()`
- `detect_power_peaks()`
- `identify_peak_contributors()`
- `analyze_simultaneous_operation()`
- `analyze_baseload()`
- `detect_idle_consumption()`
- `detect_consumption_anomalies()`
- `get_electricity_prices()`
- `get_grid_tariff()`
- `calculate_electricity_cost()`
- `search_energy_audit_recommendations()`
- `search_industrial_energy_guidance()`
- `simulate_operational_change()`
- `optimize_consumption_schedule()`
- `calculate_potential_savings()`
- `identify_missing_information()`
- `generate_action_plan()`

Implement the highest-value tools first.

The agent should be able to investigate a problem, retrieve relevant evidence, perform calculations, evaluate alternative scenarios and communicate the result.

Do not provide the language model with unnecessary raw time-series data.

Use analytical tools to summarize relevant measurements and return structured results, while allowing access to specific supporting intervals when required.

## 9. CUSTOMER EXPERIENCE

The product should function as a proactive personal energy consultant.

### Step 1 — Understand the business

Allow customers to provide:

- Electricity invoices.
- Historical consumption data.
- Machine lists.
- Machine-level measurements, if available.
- Operating schedules.
- Production requirements.
- Facility location.
- Grid tariff information.
- Operational limitations.

The AI should extract structured information and ask intelligent follow-up questions when important information is missing.

Build a persistent digital energy profile of the facility.

Do not require every customer to have machine-level measurements.

If only facility-level data is available, provide appropriate facility-level insights and identify what additional information would improve the analysis.

### Step 2 — Automatically diagnose problems

Identify supported findings such as:

- Expensive power peaks.
- Simultaneous operation of equipment.
- Recurring inefficient consumption patterns.
- Excessive baseload.
- Potentially unnecessary overnight or weekend consumption.
- Unexpected consumption changes.
- Consumption during expensive electricity market periods.
- Opportunities for demand flexibility.

Clearly distinguish:

- Directly observed facts.
- Statistically inferred patterns.
- Possible causes.
- Unverified operational assumptions.

### Step 3 — Recommend concrete actions

Each recommendation should include, where supported:

- The identified problem.
- Supporting measurements.
- Relevant equipment.
- Recommended action.
- Why the action may help.
- Estimated electricity cost reduction.
- Estimated peak demand reduction in kW.
- Estimated energy reduction in kWh.
- Implementation requirements.
- Estimated implementation cost.
- Estimated payback period.
- Confidence and uncertainty.
- Operational constraints.
- Supporting sources.
- Required verification.
- Suggested next step.

Do not invent a numerical savings estimate if the necessary information is unavailable.

Do not present generic industry benchmarks as customer-specific findings.

### Step 4 — Simulate the improvement

Allow customers to evaluate a recommended operational change.

Show:

- Original consumption profile.
- Simulated optimized consumption profile.
- Original peak demand.
- Simulated peak demand.
- Original electricity costs.
- Simulated electricity costs.
- Expected financial difference.
- Operational assumptions.
- Uncertainty and limitations.

The calculations must be real and reproducible.

Moving electricity consumption to another hour does not automatically reduce total energy consumption.

Reducing an individual daily peak does not necessarily reduce the monthly billed peak.

The calculation engine must account for these distinctions.

### Step 5 — Continuous intelligence

Future functionality may include:

- Proactive peak demand alerts.
- Company-level consumption forecasting.
- Upcoming electricity price opportunities.
- Continuous anomaly detection.
- Daily and weekly recommendations.
- Tracking completed actions.
- Savings verification.
- Monthly energy performance reporting.

Only implement continuous features during the MVP if the core analysis and recommendation workflow is functioning.

## 10. PRODUCT DESIGN

Build a modern, polished B2B SaaS application.

The product must be understandable to a business owner without professional energy expertise.

Potential sections:

### Overview

- Electricity expenditure.
- Total electricity consumption.
- Peak demand.
- Identified opportunities.
- Potential savings.
- Priority actions.

### AI Energy Consultant

- Proactive insights.
- Conversational investigation.
- Intelligent follow-up questions.
- Evidence-based recommendations.

### Equipment Intelligence

- Individual machine consumption.
- Machine operating patterns.
- Peak contribution.
- Potential inefficiencies.

### Peak Demand Analysis

- Historical peak events.
- Contributing equipment.
- Tariff implications.
- Potential peak reduction.

### Opportunity Center

- Ranked recommendations.
- Potential financial impact.
- Implementation difficulty.
- Supporting evidence.
- Confidence and required verification.

### Optimization Simulator

- Interactive before-and-after scenarios.
- Configurable operational constraints.
- Real mathematical calculations.

### Data & Integrations

- Imported datasets.
- Customer data.
- Rebase integration.
- Tariff definitions.
- Data quality and coverage.

Prioritize customer outcomes over unnecessary graphs.

Use clean typography, a professional visual hierarchy, restrained green accents and high-quality interactive data visualizations.

Avoid excessive gradients, generic AI aesthetics, unnecessary animations and decorative dashboards containing invented numbers.

Design the interface around actual analytical results.

## 11. LONG-TERM VISION — EFFECT EXCHANGE

Our initial product must generate independent customer value.

However, our long-term ambition extends beyond individual energy optimization.

As we acquire customers, we may build structured knowledge about:

- Facility electricity consumption.
- Flexible equipment.
- Available flexibility windows.
- Costs associated with shifting consumption.
- Peak demand reduction opportunities.
- Operational constraints.
- Available and required power capacity.
- Reliability of previous flexibility commitments.

This could eventually support:

- Aggregated demand flexibility.
- Coordination between businesses.
- Local flexibility markets.
- Dynamic capacity allocation.
- Partnerships with grid operators.
- Conditional grid connections.
- An energy or flexibility marketplace.

We want the initial product to become a potential entry point into this larger ecosystem.

Design the data architecture so facility flexibility can be represented in a structured format.

However, do not build a marketplace during the initial MVP.

Do not assume that companies can freely transfer contractual grid capacity.

Differentiate electricity trading, demand flexibility and network capacity allocation.

The future marketplace's legal and commercial feasibility remains an unvalidated hypothesis.

## 12. COMPETITIVE ADVANTAGE

Claude and public datasets are accessible to competitors.

Our competitive advantage must come from:

- High-quality industrial energy analytics.
- Our own analytical and optimization tools.
- Customer-specific operational knowledge.
- Evidence-based recommendations.
- Reproducible financial calculations.
- Historical customer outcomes.
- Verified savings.
- Industry-specific expertise.
- Customer relationships.
- Structured flexibility data.

Design a feedback mechanism so the system can eventually capture:

- Which recommendations were accepted.
- Which recommendations were rejected.
- Why recommendations were rejected.
- Which operational constraints were discovered.
- Which actions were implemented.
- What savings were actually achieved.

Subject to appropriate customer permissions and data governance, this information may become the foundation of specialized proprietary models later.

## 13. ENGINEERING ARCHITECTURE

Inspect the existing development environment and choose a pragmatic architecture.

Potential stack:

- Python for data ingestion, analytics and optimization.
- DuckDB, SQLite or PostgreSQL for structured analytical data.
- Parquet for large time-series datasets.
- FastAPI for backend endpoints.
- React and TypeScript for the frontend.
- Recharts, Plotly or another suitable charting library.
- Claude API for AI reasoning and tool calling.
- A lightweight retrieval system for industrial energy knowledge.
- Supabase if external database infrastructure provides meaningful value.

These are suggestions, not mandatory requirements.

Avoid premature microservices, complex cloud infrastructure and unnecessary dependencies.

Prefer a functional local application with reproducible setup instructions.

The architecture should support:

- Modular data ingestion.
- Data source adapters.
- Structured customer profiles.
- Time-series analysis.
- Tariff calculations.
- Mathematical optimization.
- AI tool calling.
- Knowledge retrieval.
- Interactive visualizations.
- Automated tests.

## 14. DATA QUALITY AND SAFETY REQUIREMENTS

These requirements are non-negotiable.

- Never fabricate data or successful API responses.
- Never fabricate energy savings.
- Never invent machine characteristics or operational constraints.
- Preserve original data and source attribution.
- Respect licensing and applicable reuse terms.
- Clearly separate raw and processed data.
- Clearly separate observations, forecasts, estimates and assumptions.
- Validate timestamps, time zones, sampling intervals and units.
- Account for daylight saving time when appropriate.
- Distinguish kW from kWh.
- Convert interval energy measurements into average power correctly where necessary.
- Avoid double-counting hierarchical electricity meters.
- Avoid double-counting financial savings.
- Preserve production requirements and safety constraints.
- Treat operational recommendations as advisory unless appropriately validated.
- Do not claim that estimated savings are verified results.
- Keep company-level consumption separate from regional grid data.
- Do not use Swedish electricity prices with foreign facility consumption without clearly labeling the scenario.
- Do not apply a tariff outside its documented conditions.
- Do not assume that a recommendation is safe merely because it reduces energy consumption.
- Identify missing information and communicate uncertainty.
- Store secrets in environment variables.
- Never commit secrets, restricted datasets or confidential customer data to Git.
- Prevent untrusted documents or retrieved content from overriding agent instructions.
- Implement meaningful automated tests.

## 15. THE HACKATHON MVP

Our immediate objective is to build a fully functional end-to-end demonstration based on actual data.

The demo should show an industrial facility that:

1. Has real historical electricity consumption.
2. Experiences identifiable energy-related problems.
3. Receives an automated analysis of its consumption.
4. Can see which equipment contributes to its peak demand, where supported.
5. Receives evidence-based recommendations.
6. Can investigate an operational change.
7. Receives a mathematically calculated before-and-after comparison.
8. Can understand the estimated financial benefits.
9. Can distinguish confirmed observations from hypothetical scenarios.

The demo should answer:

- What is the business doing inefficiently?
- What evidence supports that finding?
- What should the business investigate or change?
- How much could the business potentially save?
- What assumptions must be validated before implementation?

Use actual retrieved industrial measurements as the basis.

Use professional energy audit knowledge to improve recommendation quality.

Use actual energy market prices and verified tariff definitions where appropriate.

The optimization results must be calculated, not hardcoded.

A polished interface without a functioning analytical engine is insufficient.

An advanced technical engine without a clear customer-facing experience is also insufficient.

## 16. EXECUTION PLAN — START IMMEDIATELY

Work through the following priorities autonomously.

Do not stop after producing a plan.

### Phase 1 — Environment and immediate data investigation

- Inspect the project directory.
- Inspect installed tools and development environment.
- Initialize Git if appropriate.
- Create a concise CLAUDE.md containing the essential project context.
- Save this complete master brief in the project documentation.
- Immediately investigate and retrieve the primary industrial dataset.
- Immediately investigate the Industrial Assessment Centers dataset.
- Test the Rebase API with a small valid request.
- Investigate available electricity tariff information.
- Record accessibility, actual schemas and limitations.
- Begin exploratory analysis as soon as the first dataset is available.

Perform independent tasks in parallel when supported and appropriate.

Do not expose credentials or start unnecessarily large downloads.

### Phase 2 — Discover product opportunities from real data

Analyze the primary industrial dataset.

Produce reproducible findings regarding:

- Overall consumption.
- Facility peak demand.
- Machine-level consumption.
- Simultaneous equipment operation.
- Repeated peak events.
- Potential idle consumption.
- Time-dependent operating patterns.
- Potential optimization opportunities.

Investigate which findings can be supported by professional energy audit knowledge.

Create a concise initial opportunity report.

Use these findings to determine the most valuable first product features.

### Phase 3 — Build the core intelligence engine

Implement:

- Data normalization.
- Facility and machine data models.
- Consumption analytics.
- Peak detection.
- Peak contribution analysis.
- Tariff calculations.
- Electricity cost calculations.
- Knowledge retrieval.
- Operational scenario simulation.
- Potential savings calculations.
- AI tool interfaces.

Create automated tests for the most important calculations.

Where appropriate, test methods against additional datasets.

### Phase 4 — Build the first working AI consultant

Connect the analysis engine, professional knowledge base and Claude API.

Generate structured recommendations supported by real findings.

Allow investigation of equipment-level problems.

Implement intelligent follow-up questions for missing operational information.

Enable at least one complete, evidence-based recommendation and simulation workflow.

### Phase 5 — Build the product interface

Create a working frontend connected to the actual backend.

Display real analytical outputs.

Include the most valuable sections:

- Overview.
- Consumption and peak analysis.
- Equipment analysis.
- AI recommendations.
- Interactive before-and-after simulator.

Do not generate fake dashboard statistics.

### Phase 6 — Validate and improve

Test the complete application.

Verify that:

- Data ingestion works.
- Peak detection is correct.
- Units are consistent.
- Meter hierarchy is handled correctly.
- Cost calculations are reproducible.
- The system identifies missing data.
- Recommendations are appropriately grounded.
- Simulated changes preserve explicitly defined constraints.
- Savings are not double-counted.
- Infeasible scenarios are handled correctly.
- The application can be started reliably.

Create a clear demo scenario based on actual analytical findings.

## 17. PRIORITIZATION RULES

We have limited time.

Prioritize one complete vertical slice of the product before expanding into additional functionality.

The critical path is:

REAL INDUSTRIAL DATA → ANALYTICAL FINDING → PROFESSIONAL KNOWLEDGE → RECOMMENDED ACTION → MATHEMATICAL SIMULATION → FINANCIAL IMPACT → USER INTERFACE.

Do not integrate ten datasets before producing the first useful analytical finding.

Do not spend excessive time writing documentation.

Do not spend excessive time on authentication, account management, infrastructure or advanced deployment.

Do not build the future marketplace yet.

Do not train a language model.

Do not block the entire project because one API or dataset is inaccessible.

If a data source is unavailable:

- Document the blocker.
- Investigate a legitimate alternative.
- Continue implementing with available sources.
- Clearly communicate the limitations.

Prioritize robustness, evidence and customer value over feature quantity.

## 18. PERSISTENT PROJECT CONTEXT

Maintain concise and useful project documentation, including:

- CLAUDE.md
- docs/PRODUCT_VISION.md
- docs/DATA_CATALOGUE.md
- docs/ARCHITECTURE.md
- docs/DECISIONS.md
- docs/ROADMAP.md
- docs/VALIDATION.md
- README.md

Maintain documentation alongside implementation rather than treating documentation as a separate initial project.

The data catalogue must include:

- Source name.
- Original URL.
- Access method.
- Dataset description.
- Geographical coverage.
- Temporal coverage.
- Measurement intervals.
- Units.
- Data fields.
- License and reuse restrictions.
- Verification status.
- Known limitations.
- Intended product use.

Record important technical decisions and why they were made.

Update CLAUDE.md with the current project state and the most important next steps.

## 19. AUTONOMOUS WORKING INSTRUCTIONS

Act with ownership and initiative.

Make reasonable, reversible technical decisions independently.

Ask for our input only when:

- Essential credentials are missing.
- An irreversible or costly action requires approval.
- A business-critical decision cannot reasonably be made from available evidence.
- Required customer information cannot be obtained otherwise.

Use freely accessible data and tools wherever possible.

Do not purchase services, initiate paid resources or upload confidential data to external services without approval.

If you have a better implementation approach than the one described here, explain the trade-off and proceed with the better approach when it is safe and reversible.

Keep us informed about:

- What data has actually been retrieved.
- What you have discovered.
- What functionality has been implemented.
- What is working.
- What is not working.
- What assumptions remain.
- What the highest-value next implementation step is.

## 20. FINAL INSTRUCTION

Begin implementation now.

Start by inspecting the environment and retrieving the primary industrial dataset, the professional energy audit database and a small sample of Rebase API data.

Immediately analyze the actual retrieved information.

Let the data inform the product.

Create the project structure and documentation alongside this work.

Continue toward a working end-to-end application without waiting for another implementation prompt.

Our goal is not to collect the largest amount of energy data or build the most complicated AI architecture.

Our goal is to create the most useful, reliable and commercially valuable AI-powered energy consultant possible with the available resources.

Start building.
