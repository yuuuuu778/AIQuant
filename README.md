# AI Quant Research OS

AI Quant Research OS is a local-first personal AI quant strategy research system for A-share strategy experiments. The current codebase contains the Sprint 1 backend foundation and the completed Sprint 2 DSL core enhancement.

Sprint 2 still does not include frontend pages, real AI API calls, backtesting, broker integration, full-market scanning, or arbitrary Python strategy execution.

## Install

Use Python 3.10+.

```powershell
cd D:\MrYU9\Documents\CodexFiles\AIQuant
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `.venv` does not exist:

```powershell
cd D:\MrYU9\Documents\CodexFiles\AIQuant
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Start Backend

Port `8000` may be restricted on some Windows machines. Port `18080` is the recommended local dev port.

```powershell
cd D:\MrYU9\Documents\CodexFiles\AIQuant
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 18080
```

Open:

```text
http://127.0.0.1:18080/docs
http://127.0.0.1:18080/health
```

## Initialize Database

The FastAPI app initializes SQLite automatically on startup with `Base.metadata.create_all()`.

Default database file:

```text
aiquant.db
```

Optional environment override:

```powershell
$env:AIQUANT_DATABASE_URL="sqlite:///./local_aiquant.db"
```

## Run Tests

```powershell
cd D:\MrYU9\Documents\CodexFiles\AIQuant
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use in-memory SQLite and do not write to the default local database.

## Current DSL Shape

The Sprint 2 DSL supports:

- `strategy`: `name`, `description`
- `market`: `type`, `universe`, `filters`
- `timeframe`: `bar`
- `signal.entry`: list of `{name, expression, description}`
- `signal.exit`: list of `{name, expression, description}`
- `position`: `size`, `max_positions`, optional `rebalance`
- `risk`: `stop_loss`, `take_profit`, optional `max_drawdown`
- `execution`: `t_plus_1`, `delay`, `commission`, `slippage`, `allow_buy_limit_up`, `allow_sell_limit_down`
- `factors`: list of strings
- `tags`: list of strings
- `metadata`: optional source and note fields

Sprint 1 style DSL with `logic + conditions` is still accepted and normalized into the Sprint 2 condition-list shape.

## Validate DSL

```powershell
$dsl = Get-Content -Raw .\core\dsl\examples\basic_ma_volume_strategy.yaml
Invoke-RestMethod -Uri "http://127.0.0.1:18080/dsl/validate" `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{ dsl_yaml = $dsl } | ConvertTo-Json)
```

Response shape:

```json
{
  "valid": true,
  "errors": [],
  "warnings": [],
  "normalized_dsl": {}
}
```

Errors block saving. Warnings are risk hints and do not block saving.

## Draft DSL From Natural Language

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/dsl/draft" `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    natural_language_text = "5日均线上穿20日均线，成交量大于20日均量1.5倍时买入，止损5%，止盈15%，最多5只股票。"
  } | ConvertTo-Json)
```

Response:

```json
{
  "draft_dsl_yaml": "...",
  "missing_fields": [],
  "warnings": []
}
```

The draft generator is rule-based. It does not call OpenAI, Gemini, Claude, DeepSeek, or any other AI API.

## Generate Draft DSL For An Experiment

Create a project and experiment first, then call:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/experiments/{experiment_id}/draft-dsl" `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{} | ConvertTo-Json)
```

If `natural_language_text` is omitted, the endpoint uses `experiment.raw_prompt`.

Response:

```json
{
  "strategy_version_id": "...",
  "draft_dsl_yaml": "...",
  "validation_result": {
    "valid": true,
    "errors": [],
    "warnings": [],
    "normalized_dsl": {}
  },
  "missing_fields": [],
  "warnings": []
}
```

## A-share Daily Data Layer

Sprint 3 adds a local-first A-share daily data layer. It standardizes every source into the same OHLCV schema:

- `date`
- `symbol`
- `open`
- `high`
- `low`
- `close`
- `volume`
- `amount`
- `adjust`
- `source`

Supported symbol inputs include `000001`, `000001.SZ`, `SZ000001`, `sz000001`, `600519.SH`, `SH600519`, and `sh600519`. They are normalized to six-digit symbols such as `000001` and `600519`.

### Get Daily Data

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/data/daily?symbol=SZ000001&start_date=2023-01-01&end_date=2023-01-31&adjust=qfq" `
  -Method Get
```

Response shape:

```json
{
  "symbol": "000001",
  "start_date": "2023-01-01",
  "end_date": "2023-01-31",
  "adjust": "qfq",
  "source": "cache",
  "cache_hit": true,
  "quality": {
    "valid": true,
    "errors": [],
    "warnings": [],
    "row_count": 5,
    "start_date": "2023-01-03",
    "end_date": "2023-01-09"
  },
  "data": []
}
```

### Cache Status

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/data/cache/status" -Method Get
```

The default cache path is:

```text
data/cache/daily/{symbol}_{start_date}_{end_date}_{adjust}.csv
```

You can override it:

```powershell
$env:AIQUANT_DATA_CACHE_DIR="D:\tmp\aiquant-cache"
```

### Local CSV Fixture

Offline tests use:

```text
tests/fixtures/sample_daily_000001.csv
```

The service can also use a local fallback directory:

```powershell
$env:AIQUANT_LOCAL_DATA_DIR="D:\path\to\csv-fixtures"
```

Expected local file names include:

```text
sample_daily_000001.csv
000001.csv
```

### AKShare

AKShare is optional in Sprint 3. The adapter supports it, but tests do not require real network access.

Install AKShare only when you want live free A-share data fetching:

```powershell
.\.venv\Scripts\python.exe -m pip install akshare
```

If AKShare is not installed or the network fails, the service returns a clear data-fetch error unless a local CSV fallback is available.

## Pandas Event Backtest

Sprint 4 adds the first pandas event backtest engine. It takes a validated DSL, loads standardized daily bars from the Sprint 3 data layer, compiles whitelisted DSL expressions into controlled pandas signals, runs an A-share daily event simulation, calculates metrics, and saves results to SQLite.

The engine never uses `eval` or `exec`, and it never executes AI-generated Python code.

### Supported DSL Expressions

- `ma(close, 5)`
- `ma(close, 20)`
- `cross_up(ma(close, 5), ma(close, 20))`
- `cross_down(ma(close, 5), ma(close, 20))`
- `volume > ma(volume, 20) * 1.5`
- `macd_cross_up(close)`
- `macd_cross_down(close)`
- `rsi(close, 14) < 30`
- `rsi(close, 14) > 70`
- `risk_exit_triggered`

Unknown expressions fail explicitly.

### Simplified A-share Rules

- Signals are generated after day `t` close.
- Orders execute at day `t+1` open by default.
- `execution.delay` controls execution delay.
- T+1 is respected: a stock bought today is not sold by normal signal on the same day.
- Buy price uses `open * (1 + slippage)`.
- Sell price uses `open * (1 - slippage)`.
- Stop loss and take profit are based on entry cost.
- If stop loss and take profit are both touched on one day, stop loss wins conservatively.
- Limit-up and limit-down settings are recorded as warnings only in v0.1.

### Run Backtest

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/backtest/run" `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    experiment_id = "replace-with-experiment-id"
    strategy_version_id = "replace-with-strategy-version-id"
    symbols = @("000001")
    start_date = "2023-01-02"
    end_date = "2023-03-31"
    initial_cash = 1000000
    force_refresh = $false
  } | ConvertTo-Json)
```

Response:

```json
{
  "backtest_result_id": "...",
  "metrics": {},
  "trade_count": 1,
  "equity_curve_points": 45,
  "warnings": []
}
```

### Query Backtest Result

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/backtest/results/{backtest_result_id}" -Method Get
```

The response includes metrics, trades, equity curve, and warnings.

### List Experiment Backtests

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/experiments/{experiment_id}/backtests" -Method Get
```

## Strategy Scoring And Rule-Based Analyst

Sprint 5 adds a rule-based `ScoringEngine` and a template-style `Analyst`. It does not call OpenAI, Gemini, Claude, DeepSeek, or any other AI API.

The analysis is a research aid only. It is not investment advice, and it does not guarantee paper-trading or live-trading results.

### Score Dimensions

Weights:

- `return_score`: 30%
- `risk_score`: 25%
- `stability_score`: 20%
- `execution_score`: 15%
- `complexity_score`: 5%
- `confidence_score`: 5%

The total score is a weighted 0-100 score. Low trade count, short backtest windows, large drawdown, warnings, or poor benchmark-relative performance can lower the score.

### Analyst Output

The rule-based analyst generates:

- Chinese summary
- Strengths
- Weaknesses
- Risk analysis
- Improvement suggestions
- Conclusion
- Recommendation

Supported recommendations:

- `continue_research`
- `optimize`
- `archive`
- `paper_trade_candidate`

If trade count is below 5, the analyst will not return `paper_trade_candidate`, even if the total score is high.

### Run Analysis

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/analysis/run" `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    backtest_result_id = "replace-with-backtest-result-id"
  } | ConvertTo-Json)
```

Response:

```json
{
  "score_id": "...",
  "analysis_report_id": "...",
  "score": {},
  "report": {}
}
```

### Query Analysis Report

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/analysis/reports/{analysis_report_id}" -Method Get
```

### List Experiment Analysis And Scores

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/experiments/{experiment_id}/analysis" -Method Get
Invoke-RestMethod -Uri "http://127.0.0.1:18080/experiments/{experiment_id}/scores" -Method Get
```

## Experiment Pipeline

Sprint 6 adds a one-click minimum research loop for a single experiment. It connects the existing DSL, backtest, scoring, analyst, persistence, and logging modules into one application workflow.

Pipeline flow:

```text
Experiment
-> load latest StrategyVersion or draft one from raw_prompt
-> DSL validation
-> pandas event backtest
-> metrics persistence
-> ScoringEngine
-> rule-based Analyst report
-> experiment status update
-> experiment logs
-> pipeline_runs record
```

The Pipeline does not call real AI APIs. If an experiment has no `StrategyVersion`, it uses the local rule-based DSL draft generator with `experiment.raw_prompt`.

### Run Pipeline

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/experiments/{experiment_id}/run-pipeline" `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    strategy_version_id = $null
    symbols = @("000001")
    start_date = "2023-01-02"
    end_date = "2023-03-31"
    initial_cash = 1000000
    force_refresh = $false
  } | ConvertTo-Json)
```

Response shape:

```json
{
  "pipeline_run_id": "...",
  "experiment_id": "...",
  "strategy_version_id": "...",
  "backtest_result_id": "...",
  "score_id": "...",
  "analysis_report_id": "...",
  "final_status": "analyzed",
  "dsl_validation": {},
  "metrics": {},
  "score": {},
  "report": {},
  "warnings": [],
  "errors": [],
  "logs": []
}
```

If DSL validation has errors, the Pipeline stops before backtest, marks the experiment as `failed`, records logs, and returns the errors in the response. DSL warnings do not block the run; they are returned in `warnings` and carried into backtest/scoring context.

### Pipeline Summary

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/experiments/{experiment_id}/pipeline-summary" -Method Get
```

Response shape:

```json
{
  "experiment": {},
  "latest_strategy_version": {},
  "latest_backtest_result": {},
  "latest_score": {},
  "latest_analysis_report": {},
  "logs": []
}
```

### Pipeline Status Flow

Successful flow:

```text
draft/ready -> running -> backtested -> analyzed
```

Failure flow:

```text
running -> failed
```

Major log steps:

```text
pipeline_started
dsl_loaded / dsl_drafted
dsl_validation_started
dsl_validation_completed / dsl_validation_failed
backtest_started
backtest_completed / backtest_failed
analysis_started
analysis_completed / analysis_failed
pipeline_completed / pipeline_failed
```

### pipeline_runs Table

Every `/run-pipeline` call writes a `pipeline_runs` row, even when the run fails.

Stored fields include:

- `experiment_id`
- `strategy_version_id`
- `backtest_result_id`
- `score_id`
- `analysis_report_id`
- `status`
- `input_json`
- `output_json`
- `errors_json`
- `warnings_json`
- `started_at`
- `finished_at`
- `created_at`

This makes one-click experiment runs reproducible and auditable.

### Sprint 6 Boundaries

- No frontend
- No real AI API calls
- No automatic batch research
- No parameter optimization
- No broker or live trading integration
- No full-market scan
- No arbitrary Python execution
- No `eval`, `exec`, or `compile`
- Reports are research aids only and do not constitute investment advice

## Knowledge Engine

Sprint 7 adds a lightweight, rule-based Knowledge Engine. It turns completed experiment results into traceable research knowledge:

- `strategy_dna`
- `knowledge_nodes`
- success patterns
- failure patterns
- risk warnings
- factor observations
- improvement suggestions

It is not a graph database, not an autonomous research agent, and does not call any real AI API.

### Strategy DNA

Strategy DNA is a normalized factor record extracted from DSL and experiment evidence. Each DNA item stores:

- `experiment_id`
- `strategy_version_id`
- `backtest_result_id`
- `score_id`
- `factor`
- `factor_type`
- `weight`
- `evidence`

Currently recognized factors include:

- `ma_cross`
- `volume_breakout`
- `macd_cross`
- `rsi_reversal`
- `ma_exit`
- `risk_exit`
- `stop_loss`
- `take_profit`
- `t_plus_1`
- DSL `tags`
- DSL `factors`
- limit-up / limit-down execution-risk markers when enabled

### Knowledge Node Types

Current node types:

- `success_pattern`
- `failure_pattern`
- `risk_warning`
- `strategy_insight`
- `improvement_suggestion`
- `factor_observation`
- `execution_note`

Every knowledge node stores source IDs:

- `source_experiment_id`
- `source_strategy_version_id`
- `source_backtest_result_id`
- `source_analysis_report_id`
- `source_score_id`

The node also stores `evidence_json`, `tags_json`, `confidence`, and `content_hash`.

### Extract Knowledge

Run this after an experiment has an analysis report:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/knowledge/extract" `
  -Method Post `
  -ContentType "application/json" `
  -Body (@{
    experiment_id = "replace-with-experiment-id"
  } | ConvertTo-Json)
```

Response:

```json
{
  "experiment_id": "...",
  "dna_count": 8,
  "knowledge_count": 12,
  "knowledge_nodes": [],
  "dna_items": [],
  "warnings": []
}
```

### Query Knowledge Nodes

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/knowledge/nodes?type=risk_warning&min_confidence=0.7" -Method Get
```

Supported query parameters:

- `type`
- `experiment_id`
- `tag`
- `min_confidence`

### Query Strategy DNA

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/knowledge/dna?factor=ma_cross" -Method Get
```

Supported query parameters:

- `experiment_id`
- `factor`
- `factor_type`

### Experiment Knowledge View

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/experiments/{experiment_id}/knowledge" -Method Get
```

Response:

```json
{
  "experiment_id": "...",
  "knowledge_nodes": [],
  "strategy_dna": []
}
```

### Pipeline Integration

`/experiments/{experiment_id}/run-pipeline` now automatically attempts knowledge extraction after analysis succeeds.

If knowledge extraction fails, the pipeline still returns `final_status = analyzed`. The failure is recorded as:

- `knowledge_warnings`
- `experiment_logs.step = knowledge_extraction_failed`

Pipeline responses now include:

```json
{
  "knowledge_count": 0,
  "dna_count": 0,
  "knowledge_warnings": []
}
```

### Knowledge Deduplication

Knowledge nodes use:

```text
source_experiment_id + type + title + content
```

to generate a stable `content_hash`. If the same experiment produces the same node again, it is not inserted twice.

### Sprint 7 Boundaries

- Rule-based knowledge extraction only
- No real knowledge graph
- No real AI API calls
- No frontend
- No parameter optimization
- No automatic batch research
- No broker or live trading integration
- No full-market scan
- No investment advice

## Frontend Dashboard And Experiment Lab

Sprint 8 adds a minimal React + Vite + TypeScript frontend for local browser-based research workflows.

Frontend capabilities:

- Dashboard summary
- Create research projects
- Create experiments
- Generate a rule-based DSL draft from an experiment
- Edit DSL YAML in a textarea
- Validate DSL
- Save DSL to an experiment
- Run the full experiment pipeline
- View backtest metrics
- View strategy score
- View rule-based analysis report
- View Knowledge Nodes and Strategy DNA

The frontend is intentionally small and local-first. It does not include login, permissions, real AI API calls, broker integration, live trading, parameter optimization, or full-market scanning.

### Frontend API URL

Create a local env file from:

```text
frontend/.env.example
```

Default:

```text
VITE_API_BASE_URL=http://127.0.0.1:18080
```

### Start Backend

```powershell
cd D:\MrYU9\Documents\CodexFiles\AIQuant
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 18080
```

### Start Frontend

```powershell
cd D:\MrYU9\Documents\CodexFiles\AIQuant\frontend
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

If PowerShell blocks `npm.ps1`, use:

```powershell
npm.cmd install
npm.cmd run dev
```

### Browser Experiment Flow

1. Open the frontend.
2. Go to `Experiment Lab`.
3. Create a Research Project.
4. Create an Experiment with a raw strategy prompt.
5. Click `Draft DSL`.
6. Review or edit the YAML.
7. Click `Validate DSL`.
8. Click `Save DSL`.
9. Set symbol/date/cash parameters.
10. Click `Run Pipeline`.
11. Review metrics, score, analysis report, Knowledge Nodes, and Strategy DNA.

The analysis report page displays:

```text
本报告仅为研究辅助，不构成投资建议。
```

### Dashboard Summary API

Sprint 8 also adds:

```text
GET /dashboard/summary
```

Response shape:

```json
{
  "project_count": 0,
  "experiment_count": 0,
  "status_counts": {
    "draft": 0,
    "running": 0,
    "backtested": 0,
    "analyzed": 0,
    "failed": 0
  },
  "latest_experiments": [],
  "latest_pipeline_runs": [],
  "best_scores": [],
  "knowledge_count": 0,
  "dna_count": 0
}
```

### Sprint 8 Frontend Boundaries

- No login
- No permission system
- No complex strategy library
- No advanced charting beyond a small dashboard status chart
- No real AI API calls
- No broker or live trading integration
- No parameter optimization
- Local personal research use only

## Sprint 1 Completed

- FastAPI app skeleton
- `/health`
- Unified error response shape
- SQLite + SQLAlchemy 2.0 session management
- Core tables: `research_projects`, `experiments`, `strategy_versions`, `experiment_logs`, `ai_decision_logs`
- Research project APIs
- Experiment APIs
- Experiment DSL save and latest DSL query
- Experiment log query
- Stable DSL hash
- pytest coverage for the core Sprint 1 flow

## Sprint 2 Completed

- Expanded DSL schema
- Error/warning-aware DSL validator
- Future-function keyword blocking
- A-share rule warnings
- Rule-based DSL draft generator
- Parser prompt template
- Reviewer prompt template
- `/dsl/validate`
- `/dsl/draft`
- `/experiments/{experiment_id}/draft-dsl`
- Additional valid and invalid DSL examples
- Expanded pytest coverage

## Sprint 2 Boundaries

- No real AI API calls
- No frontend
- No backtest engine
- No generated Python execution
- No broker or live trading integration
- No full A-share market scanning
- No LangChain, AutoGen, or complex agent framework

## Sprint 3 Completed

- `BaseDataAdapter` abstraction
- `AkshareDataAdapter`
- `LocalCSVAdapter`
- A-share symbol normalization
- Daily OHLCV schema standardization
- Local CSV cache
- Data quality checks
- `data_fetch_logs` table
- `/data/daily`
- `/data/cache/status`
- Offline data tests with fixture CSV

## Sprint 3 Boundaries

- No backtest engine
- No frontend
- No real AI API calls
- No broker or live trading integration
- No full A-share scan
- No complex limit-up or limit-down fill simulation
- No database-scale historical market data warehouse

## Sprint 4 Completed

- Whitelisted pandas signal compiler
- Pandas event backtest engine
- T+1 delayed execution
- Commission and slippage handling
- Stop loss and take profit exits
- Trade records
- Equity curve
- Basic metrics
- `backtest_results` table
- `backtest_trades` table
- Equity curve stored in `backtest_results.result_json`
- `/backtest/run`
- `/backtest/results/{backtest_result_id}`
- `/experiments/{experiment_id}/backtests`
- Offline backtest tests using temporary cache data

## Sprint 4 Boundaries

- No frontend
- No real AI API calls
- No broker or live trading integration
- No full A-share scan
- No Backtrader
- No `eval` or `exec`
- No arbitrary Python strategy execution
- No complex parameter optimization
- No complete limit-up or limit-down fill simulation

## Sprint 5 Completed

- Rule-based `ScoringEngine`
- Rule-based template `Analyst`
- `strategy_scores` table
- `analysis_reports` table
- `/analysis/run`
- `/analysis/reports/{analysis_report_id}`
- `/experiments/{experiment_id}/analysis`
- `/experiments/{experiment_id}/scores`
- Experiment status update to `analyzed`
- Analysis logs
- Offline tests built on local backtest fixtures

## Sprint 5 Boundaries

- No real AI API calls
- No frontend
- No parameter optimization
- No automatic research loop
- No broker or live trading integration
- No full-market scan
- No arbitrary Python execution
- Reports are research aids, not investment advice
- Scores depend on sample quality and do not guarantee future returns

## Sprint 6 Completed

- `ExperimentPipeline`
- `/experiments/{experiment_id}/run-pipeline`
- `/experiments/{experiment_id}/pipeline-summary`
- `pipeline_runs` table
- Existing StrategyVersion pipeline path
- raw_prompt -> rule-based DSL draft pipeline path
- DSL validation stop-on-error behavior
- Warning propagation without stopping the run
- Backtest, score, and analysis persistence through one workflow
- Full major-step experiment logs
- Failure persistence with clear errors
- Offline pytest coverage for success, failure, summary, no-AI, and no dynamic execution checks

## Sprint 6 Boundaries

- No real AI API calls
- No frontend
- No automatic batch research
- No parameter optimization
- No broker or live trading integration
- No full-market scan
- No arbitrary Python execution
- No complex Agent framework

## Sprint 7 Completed

- Lightweight `KnowledgeEngine`
- `strategy_dna` table
- `knowledge_nodes` table
- `content_hash` duplicate protection for knowledge nodes
- DSL-based Strategy DNA extraction
- Rule-based success, failure, risk, low-sample, suggestion, and factor-observation nodes
- `/knowledge/extract`
- `/knowledge/nodes`
- `/knowledge/dna`
- `/experiments/{experiment_id}/knowledge`
- Pipeline integration after analysis
- Knowledge extraction warning behavior that does not fail successful pipelines
- Offline pytest coverage for extractor, engine, API, deduplication, and pipeline integration

## Sprint 7 Boundaries

- No real AI API calls
- No complex knowledge graph
- No frontend
- No automatic batch research
- No parameter optimization
- No broker or live trading integration
- No full-market scan
- Knowledge is rule-based and intended only as research support

## Sprint 8 Completed

- React + Vite + TypeScript frontend
- Minimal Dashboard page
- Minimal Experiment Lab page
- Frontend API client
- Frontend type definitions
- Project and experiment creation forms
- DSL draft, edit, validate, and save workflow
- Pipeline runner
- Metrics, score, analysis report, Knowledge Node, and Strategy DNA display
- `GET /dashboard/summary`
- Dashboard backend tests
- Frontend production build verification

## Sprint 8 Boundaries

- No login
- No permission system
- No complex frontend state framework
- No complex UI framework
- No real AI API calls
- No automatic batch research
- No parameter optimization
- No broker or live trading integration
- No full-market scan
