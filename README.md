## Project: SignalDesk — Portfolio Risk Analysis & AI Research Briefings

**SignalDesk** is an AI-powered portfolio risk analysis and research briefing platform for wealth-management workflows.

It helps users manage a portfolio, run a structured risk analysis, and generate cited AI research briefings using **portfolio exposure, market data, financial news, sentiment signals, and risk metrics**.

The goal is not to tell users what to buy or sell. The goal is to act like a **portfolio-aware risk analyst** that explains:

> "What matters in this portfolio, what risks are driving it, and what evidence supports the analysis?"

SignalDesk is designed to be more than a finance chatbot. The main product is the **portfolio risk analysis report**. The AI copilot exists as a follow-up layer that helps users ask questions about that report.

---

# 1. Product identity

SignalDesk combines two ideas:

1. **Portfolio Risk Monitor**
2. **Investment Research Briefing Assistant**

Most AI finance tools summarize stocks or documents in isolation. SignalDesk is different because it connects research back to the user's actual portfolio.

A normal finance chatbot might say:

> "Here is recent news about NVDA."

SignalDesk should say:

> "NVDA matters most to this portfolio because it is the largest holding, has high recent volatility, and recent semiconductor news may affect the portfolio more than other positions."

The key product rule is:

> Every insight should answer: "Why does this matter for this portfolio?"

---

# 2. Main user problem

Retail investors, students, analysts, or relationship managers may know what a portfolio contains, but they often struggle to answer:

* Which holdings are driving the most portfolio risk?
* Is the portfolio too concentrated in one ticker or sector?
* What recent news affects the holdings?
* How has market movement changed the portfolio's risk profile?
* What are the main bullish and bearish considerations for key positions?
* How can the portfolio's current situation be summarized clearly for a client or stakeholder?

SignalDesk solves this by turning holdings, prices, risk metrics, and news into a structured portfolio-aware risk report.

---

# 3. Target users

## Primary user

A **wealth-management analyst / relationship manager** who needs to quickly understand a client portfolio and produce a short research or risk briefing.

## Secondary user

A serious retail investor or finance student who wants AI-assisted portfolio analysis with evidence, risk context, and clear explanations instead of generic investment advice.

---

# 4. Core product structure

SignalDesk should stay focused around three main areas.

## A. Portfolio Workspace

The Portfolio Workspace is where users create and maintain their portfolio.

Purpose:

> "What do I own, what is it worth, and what does my baseline exposure look like?"

Main features:

* create a portfolio
* add ticker holdings
* update quantity and average cost
* remove holdings
* fetch latest market prices
* view total portfolio value
* view unrealized profit/loss
* view weight of each holding
* view simple allocation and exposure charts
* launch a portfolio risk analysis

Example holdings table:

| Ticker | Quantity | Avg Cost | Current Price | Market Value | P/L | Weight |
| ------ | -------: | -------: | ------------: | -----------: | --: | -----: |
| NVDA   |        5 |      850 |           920 |        4,600 | 350 |    31% |
| AAPL   |       20 |      180 |           195 |        3,900 | 300 |    26% |
| JPM    |       10 |      195 |           205 |        2,050 | 100 |    14% |

The Portfolio Workspace should be clean and practical. It is not the AI-heavy page. Its job is to establish accurate portfolio context.

---

## B. Risk Analysis Engine

The Risk Analysis Engine is the core feature of SignalDesk.

Purpose:

> "Run a structured analysis of this portfolio using exposure, market data, news, sentiment, and AI."

The user should be able to click something like:

> **Run Portfolio Risk Analysis**

SignalDesk then generates a structured report that includes:

* portfolio overview
* total value and unrealized P/L
* holding weights
* top risk drivers
* concentration risk
* sector exposure
* volatility and drawdown
* recent news affecting holdings
* sentiment summary
* AI explanation of why each risk matters
* cited evidence and source links
* key monitoring points
* memo-style summary

Example report insight:

> "The portfolio is highly exposed to technology because NVDA and AAPL represent 57% of total market value. NVDA is the largest single-name risk due to its 31% portfolio weight and higher recent volatility. Recent semiconductor-related news may therefore have an outsized effect on the portfolio's short-term movement."

The report should be structured, not just a free-form AI answer.

Possible report sections:

* **Executive Summary**
* **Portfolio Exposure**
* **Performance Snapshot**
* **Top Risk Drivers**
* **News & Sentiment Impact**
* **Holding-Level Notes**
* **Key Questions to Monitor**
* **Client-Friendly Summary**

This report is the main output users come to SignalDesk for.

---

## C. Report Copilot

The Report Copilot lets users ask follow-up questions grounded in the generated risk analysis report.

Purpose:

> "Help me understand, explain, or reuse this report."

This should not be positioned as a generic finance chatbot. It should answer using:

* the user's portfolio
* the generated risk report
* risk metrics
* retrieved news
* sentiment summaries
* cited sources

Example follow-up questions:

* "Explain this report to a conservative client."
* "Which risk matters most and why?"
* "Why is NVDA the top risk driver?"
* "What evidence supports the technology concentration risk?"
* "Summarize this into a short client email."
* "What should I monitor next week?"
* "Which holdings are most affected by recent negative news?"

The copilot is easier to build because the generated report becomes its main context. Instead of asking the model to reason from scratch every time, SignalDesk can pass the structured report into the AI prompt.

Example copilot behavior:

> "Based on the report, the main risk is technology concentration. NVDA and AAPL make up 57% of the portfolio, so negative sector news or high volatility in either name could affect the portfolio more than smaller holdings. This is a research explanation, not investment advice."

---

# 5. MVP user flow

The MVP should have a simple flow:

1. User creates a portfolio.
2. User adds holdings with ticker, quantity, and average cost.
3. SignalDesk fetches current and historical market data.
4. The Portfolio Workspace shows value, P/L, weights, and basic exposure.
5. User clicks **Run Portfolio Risk Analysis**.
6. SignalDesk fetches recent news for the portfolio holdings.
7. SignalDesk calculates risk metrics and summarizes relevant news/sentiment.
8. SignalDesk generates a structured risk analysis report with citations.
9. User asks follow-up questions through the Report Copilot.
10. User can reuse the report as a client-friendly or analyst-style briefing.

This keeps the product focused and avoids becoming a broad AI finance chatbot.

---

# 6. MVP feature set

For the first version, keep the scope tight.

## Portfolio Workspace

* create one portfolio
* add/edit/delete holdings
* fetch latest prices
* calculate market value
* calculate unrealized P/L
* calculate holding weights
* show basic allocation chart

## Risk Metrics

* top holding concentration
* sector concentration, if sector data is available
* daily / recent return
* volatility
* maximum drawdown
* top risk drivers

## News & Sentiment

* fetch recent news for each holding
* store article title, source, URL, date, and related ticker
* classify basic sentiment as positive, neutral, or negative
* summarize news impact by holding

## Risk Analysis Report

* generate portfolio overview
* explain top exposures
* explain top risk drivers
* summarize relevant news
* connect news and sentiment back to portfolio impact
* include citations/source links
* include a client-friendly summary

## Report Copilot

* answer follow-up questions using the generated report as context
* cite report sections or source links where possible
* avoid unsupported claims
* avoid direct investment advice
* explain uncertainty clearly

---

# 7. What the dashboard should show

## Portfolio Workspace

* total portfolio value
* total unrealized P/L
* holdings table
* holding weights
* allocation chart
* basic risk indicators
* button to run analysis

## Risk Analysis Report

* executive summary
* portfolio exposure
* top risks
* risk metrics
* recent news grouped by holding
* sentiment summary
* AI-generated explanations
* source citations
* monitoring points
* client-friendly briefing

## Report Copilot

* follow-up question box
* suggested questions
* cited answers grounded in the report

---

# 8. Later features

After the MVP works, add more advanced features gradually:

* multi-portfolio support
* benchmark comparison
* beta calculation
* correlation matrix
* earnings transcript ingestion
* SEC filing ingestion
* event classification
* PDF report export
* alert system
* risk profile personalization
* watchlist mode
* portfolio backtesting
* sentiment-vs-price movement analysis
* saved report history
* comparison between current and previous reports

These are valuable, but they should not block the first working version.

---

# 9. Finance concepts this project demonstrates

SignalDesk can demonstrate:

* portfolio construction
* asset allocation
* concentration risk
* sector exposure
* volatility
* drawdown
* benchmark comparison
* market catalysts
* equity research
* risk profiling
* investment memo writing
* sentiment analysis
* portfolio-aware research workflows

---

# 10. Applied AI concepts this project demonstrates

SignalDesk can demonstrate:

* portfolio-grounded AI analysis
* Retrieval-Augmented Generation
* financial news summarization
* financial sentiment analysis
* LLM-based report generation
* structured AI outputs
* citation-backed answers
* hallucination control
* prompt design
* report-grounded copilot Q&A
* human-in-the-loop decision support

This is stronger than saying:

> "I built a finance chatbot."

The better interview angle is:

> "I noticed many AI finance tools summarize documents, but they often lack portfolio context. I wanted to build something closer to how investment platforms are actually used: connecting research, market data, risk exposure, and client-ready briefings into one workflow."

---

# 11. Engineering concepts this project demonstrates

SignalDesk can demonstrate:

* REST APIs
* database design
* scheduled data ingestion
* background jobs
* caching
* frontend dashboards
* data visualization
* AI workflow orchestration
* structured report generation
* clean system architecture
* authentication, later
* cloud deployment, later
* CI/CD, later

The project should be built in a way that is impressive but still realistic to finish.

---

# 12. Development setup

## Local services

SignalDesk uses PostgreSQL and Redis for local development.

```bash
docker compose up -d
```

## Backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e "backend[dev]"
cp backend/.env.example backend/.env
cd backend
uvicorn app.main:app --reload
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

## Frontend

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

The frontend expects the backend at `NEXT_PUBLIC_API_BASE_URL`, which defaults to `http://localhost:8000`.
