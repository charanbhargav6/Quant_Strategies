QUANT TRADING PROJECT — COMPLETE PROJECT CONTEXT
V1 and V2 completed
 Diagnostics stage


This document consolidates our previous discussions, including where the project started, what we implemented, the results obtained, the problems identified, and what we need to develop next.

The primary objective is to develop a systematic quantitative trading strategy using Python, historical market data, backtesting, diagnostics and forward testing.

1. Project Overview
Item	Details
Project	Quantitative Trading Strategy Research
Instrument	EUR/USD
Market	Forex
Timeframe	Daily (D1)
Primary strategy	Turtle System 2
Programming language	Python
Data source	MetaTrader 5 historical export
Starting capital	$10,000
Initial strategy risk	Approximately 0.5% at the initial 2N stop
Current stage	Trade diagnostics
Future objective	Build a realistic, tested and robust trading system

Our approach is to develop one strategy at a time, test it, identify weaknesses, improve its implementation and validate it using unseen data.

We are not assuming that the strategy is profitable simply because it follows established trading rules.
2. Where We Started
Initially, we explored different quantitative trading strategies to identify candidates suitable for systematic implementation.

The initial shortlist was:
Strategy	Description	Priority
Turtle System 2	Trend-following breakout strategy	First
Intraday Noise-Area Momentum with VWAP Trail	Intraday momentum strategy	Second
Ornstein–Uhlenbeck Residual Statistical Arbitrage	Mean-reversion statistical strategy	Third
Conditional Momentum (cMOM)	Momentum-based risk overlay	Later

We selected Turtle System 2 because its rules are relatively straightforward to understand, implement and backtest.

We decided not to start with high-frequency trading, market making or complex intraday strategies.

Our first goal was to build a complete working strategy, not immediately search for the most profitable strategy.
3. Project Folder Structure
We established the following folder structure on the D: drive.
D:\Desktop\Quant_Trading_Project\
│
├── 01_Research_Papers
│
├── 02_Strategy_Rules
│
├── 03_Historical_Data
│   ├── EURUSD_D1.csv
│   └── EURUSD_D1_CLEAN.csv
│
├── 04_Python_Code
│   ├── turtle_backtest.py
│   ├── turtle_backtest_v2.py
│   └── turtle_diagnostics.py
│
├── 05_Backtest_Results
│   ├── V1 Results
│   ├── V2 Results
│   └── TURTLE_DIAGNOSTICS
│
└── 06_Forward_Testing


This structure separates research, historical data, code, backtest results and future forward-testing records.
4. Historical Data Collection
4.1 Data sources attempted
We attempted to obtain EUR/USD historical data from:
- Dukascopy — download attempt returned HTTP 403.
- Yahoo Finance — EURUSD=X did not return usable price data.
- MetaTrader 5 — successfully exported historical daily data.
We ultimately used the MT5 export.
4.2 Original data format
The exported CSV contained:
Column	Meaning
DATE	Trading date
OPEN	Opening price
HIGH	Highest price
LOW	Lowest price
CLOSE	Closing price
TICKVOL	Tick volume
VOL	Actual volume
SPREAD	Exported spread field

4.3 Cleaned historical data
Our cleaned dataset is:

EURUSD_D1_CLEAN.csv

Validation results:
Validation	Result
Total daily candles	1,557
Starting date	2020-01-02
Ending date	2025-12-31
Duplicate dates	None
Invalid OHLC relationships	None found
Price precision	5 decimal places

The dataset is now suitable for our initial daily backtesting experiments.
4.4 Data limitations
We identified several important limitations:
1. The exported OHLC data is likely BID-based.
2. The trading dates may follow the MT5 broker's server timezone.
3. Tick volume is available, but actual volume is zero or unavailable.
4. The exported spread column contains many zero values.
5. The exact units of the exported spread column have not been confirmed.
Therefore, we decided not to treat the exported zero spread values as free trading conditions.

Instead, we introduced separate assumed spread scenarios in V2.
5. Turtle System 2 — Strategy Rules
We selected a EUR/USD adaptation of the original Turtle System 2 trend-following strategy.

The original Turtle system traded diversified futures markets. Our implementation uses only EUR/USD, so its performance must be evaluated independently.
5.1 Entry rules
BUY condition

Enter a BUY when the current daily high breaks above the previous 55 completed daily highs.

SELL condition

Enter a SELL when the current daily low breaks below the previous 55 completed daily lows.

The channel calculations use previously completed candles, shifted by one bar, to avoid look-ahead bias.
5.2 Exit rules
Position	Exit condition
BUY	Break below previous 20-day low
SELL	Break above previous 20-day high

5.3 Stop-loss
We use a 20-period Wilder ATR.

The initial stop distance is:
\[
Stop = 2 \times ATR(20)
\]

Here, ATR represents the market's average true range.
5.4 Other strategy settings
Parameter	Value
Instrument	EUR/USD
Timeframe	D1
Entry channel	55 days
Exit channel	20 days
ATR	20 periods
Initial stop	2 ATR
Profit target	None
Pyramiding	Disabled
Maximum positions	One
Starting capital	$10,000
Risk per N	0.25%
Initial stop risk	Approximately 0.5%
Minimum lot	0.01
Lot step	0.01
Assumed pip value	$10 per standard lot

The position-sizing risk budget is based on 0.25% of equity per N. Since the initial stop is 2N, the initial stop risk is approximately 0.5% before any execution differences.
5.5 Conservative execution assumptions
We included the following conditions:
- If BUY and SELL entry conditions both trigger on the same candle, skip that signal because the sequence is ambiguous.
- If both stop-loss and channel exit are touched, stop-loss has priority.
- If the initial stop is hit on the entry candle, assume the trade is stopped out.
- Only one position is permitted at a time.
- No fixed profit target is used.
- No pyramiding is allowed.
6. V1 — First Python Backtest
Our first implementation was:

04_Python_Code\turtle_backtest.py

It implemented:
- ATR calculation.
- 55-day entry breakout.
- 20-day exit channel.
- 2 ATR initial stop.
- Position sizing.
- Trade entry and exit.
- Basic performance statistics.
6.1 V1 results
Metric	Result
Total trades	35
Winning trades	10
Losing trades	25
Win rate	28.57%
Net P&L	-$159.64
Final realized equity	$9,840.36
Profit factor	0.813
Average win	$69.39
Average loss	-$34.14
Expectancy	-$4.56
Maximum realized drawdown	$470.59
Drawdown percentage	4.67%

6.2 Directional performance
Direction	Trades	Net P&L
BUY	15	+$110.82
SELL	20	-$270.46

6.3 Problems identified in V1
V1 was only our initial prototype.

It did not fully account for:
- Spread.
- Slippage.
- Commission.
- Daily mark-to-market equity.
- Open-position unrealized P&L.
- Intraday order of events.
- Same-day initial stop handling.
We decided to improve the backtest rather than rely on the V1 results.

An important point: V1 and V2 results are not directly comparable as if only transaction costs changed. V2 also changed execution assumptions and stop handling.
7. V2 — Improved Backtesting Engine
We developed:

04_Python_Code\turtle_backtest_v2.py

The purpose was to improve execution assumptions, position sizing and equity tracking.
7.1 Transaction-cost scenarios
We selected three spread scenarios.
Scenario	Spread
LOW	0.8 pips
MEDIUM	1.5 pips
HIGH	2.0 pips

Slippage:
- 0.2 pips per execution.
- 0.4 pips for a complete entry and exit.
The program applies the spread once per round trip and slippage to both executions.

These are assumptions for research purposes, not verified historical spreads.
7.2 Improvements introduced in V2
We implemented:
1. ATR and shifted channel calculations.
2. Stop-loss priority over channel exits.
3. Gap-aware stop execution using the daily open where appropriate.
4. Entry-price calculations based on the breakout channel and open.
5. Risk-based position sizing.
6. Lot-size rounding to 0.01.
7. Transaction-cost calculations.
8. Same-day initial stop checks.
9. Daily closing-equity tracking.
10. Open-position unrealized P&L.
11. Annual performance summaries.
12. Three spread scenarios.
The V2 implementation does not force-close an open position at the end of the dataset.
8. V2 — Backtest Results
We successfully executed the V2 program using our cleaned EUR/USD historical dataset.
8.1 LOW spread scenario
Unprofitable
Metric	Result
Trades	37
Win rate	27.03%
Profit factor	0.584
Net realized P&L	-$385.26
Expectancy	-$10.41
Maximum daily closing-equity drawdown	$661.62
Drawdown percentage	6.51%
Final marked equity	$9,600.98

8.2 MEDIUM spread scenario
Metric	Result
Trades	37
Win rate	27.03%
Profit factor	0.578
Net realized P&L	-$392.33
Expectancy	-$10.60
Maximum drawdown	$666.94
Drawdown percentage	6.56%
Final marked equity	$9,593.63

8.3 HIGH spread scenario
Metric	Result
Trades	37
Win rate	27.03%
Profit factor	0.575
Net realized P&L	-$397.38
Expectancy	-$10.74
Maximum drawdown	$670.74
Drawdown percentage	6.60%
Final marked equity	$9,588.38

8.4 Scenario comparison
Metric	LOW	MEDIUM	HIGH
Trades	37	37	37
Win rate	27.03%	27.03%	27.03%
Profit factor	0.584	0.578	0.575
Net P&L	-$385.26	-$392.33	-$397.38
Drawdown	6.51%	6.56%	6.60%

Interpretation
The strategy remained unprofitable even under the lowest assumed spread.

The spread differences had a relatively small impact compared with the overall losses.

This suggests that transaction costs alone do not explain the negative results.

We need to investigate the strategy's trading behaviour before changing its rules.
9. V2 Results — Independent Audit
We uploaded two important result files:
- TURTLE_V2_LOW_TRADES.csv
- TURTLE_V2_LOW_EQUITY.csv
We independently checked the outputs.
9.1 P&L reconciliation
Item	Result
Gross trading P&L	-$373.14
Transaction costs	$12.12
Net realized P&L	-$385.26
Final balance	$9,614.74
Open unrealized P&L	-$13.76
Final marked equity	$9,600.98

The trade history and equity output reconciled with the V2 terminal results.
9.2 Exit-reason analysis
This was one of our most important discoveries.
Exit reason	Trades	Wins	Net P&L
20 DAY EXIT	17	10	+$469.38
STOP LOSS	16	0	-$675.43
SAME DAY STOP	4	0	-$179.21
TOTAL	37	10	-$385.26

Combined stop-related results:
- 20 stop-related trades.
- All were losing trades.
- Combined net loss was approximately $854.64.
The 20-day exit trades generated positive P&L, but stop-related losses exceeded those gains.

This is an important area for further investigation.

It does not automatically mean that the stop-loss should be removed or widened.
9.3 BUY versus SELL analysis
Direction	Trades	Wins	Net P&L
BUY	16	5	-$20.39
SELL	21	5	-$364.87

BUY trades performed better than SELL trades in this historical sample.

However, we should not immediately disable SELL trades.

We need to test directional performance on separate development and out-of-sample periods before making that decision.
9.4 Annual performance
LOW-spread annual results:
Year	Trades	Net P&L
2020	3	+$39.99
2021	7	+$9.17
2022	9	-$237.61
2023	6	-$61.71
2024	7	-$241.03
2025	5	+$105.93

This indicates that results vary across years and market conditions.

The sample is small, so we should avoid drawing strong conclusions from individual years.
9.5 Largest winning trades
Trade	P&L
BUY, March–May 2025	+$130.74
BUY, June–September 2020	+$112.48
SELL, November 2024–January 2025	+$66.87
SELL, November–December 2021	+$65.12
BUY, November 2020–January 2021	+$60.12

9.6 Largest losing trades
Trade	P&L
SELL, February 2022	-$56.16
SELL, November 2024	-$49.65
BUY, September 2025	-$48.07
SELL, November 2020	-$47.25
SELL, August 2021	-$46.54

9.7 Equity drawdown
- Peak daily closing equity: approximately $10,170.43 on 30 March 2021.
- Trough daily closing equity: approximately $9,508.81 on 6 November 2024.
- Maximum daily closing-equity drawdown: approximately $661.62 or 6.51%.
This is daily closing-equity drawdown, not true intraday maximum drawdown.
10. Current Stage — Turtle System Diagnostics
After auditing the V2 results, we decided that the next task should be diagnostics rather than immediately modifying the strategy.

The purpose is to understand why the strategy is losing money.

The diagnostics program is:

04_Python_Code\turtle_diagnostics.py

It should use:
- EURUSD_D1_CLEAN.csv
- TURTLE_V2_LOW_TRADES.csv
- TURTLE_V2_LOW_EQUITY.csv
The diagnostics program is intended to create:
05_Backtest_Results\
│
└── TURTLE_DIAGNOSTICS\
    │
    ├── TURTLE_DIAGNOSTICS_REPORT.txt
    ├── TURTLE_TRADE_DIAGNOSTICS.csv
    ├── TURTLE_WIN_LOSS_STREAKS.csv
    ├── TURTLE_BY_DIRECTION.csv
    ├── TURTLE_BY_EXIT_REASON.csv
    ├── TURTLE_BY_YEAR.csv
    └── TURTLE_BY_ENTRY_ATR_BUCKET.csv


10.1 Diagnostic analysis
The program should investigate the following.

1. Losing streaks
- Maximum consecutive losses.
- Maximum consecutive wins.
- Frequency of losing streaks.
- Whether losses occur in clusters.
2. Holding periods
- Average duration of winning trades.
- Average duration of losing trades.
- Shortest and longest trades.
- Whether longer-held trades capture larger trends.
3. BUY versus SELL
- Number of BUY trades.
- Number of SELL trades.
- Win rate by direction.
- Average P&L by direction.
- Profit factor by direction.
4. Exit behaviour
- Stop-loss performance.
- Same-day stop performance.
- 20-day exit performance.
- Whether stop-related losses dominate the strategy.
5. Entry volatility
- ATR at entry.
- Performance during low-volatility periods.
- Performance during medium-volatility periods.
- Performance during high-volatility periods.
6. MFE and MAE

MFE means Maximum Favorable Excursion.

It measures the largest favourable price movement during a trade.

MAE means Maximum Adverse Excursion.

It measures the largest adverse price movement during a trade.

These metrics can help us understand whether trades move in our favour before eventually hitting their stop.

Important limitation: Daily OHLC data does not reveal the exact intraday sequence of price movements. MFE and MAE calculations are estimates, not exact execution-level measurements.
10.2 Immediate action
Run the diagnostics program:
cd /d D:\Desktop\Quant_Trading_Project\04_Python_Code


Then:
python turtle_diagnostics.py


After successful execution, inspect these three files first:
1. TURTLE_DIAGNOSTICS_REPORT.txt
2. TURTLE_TRADE_DIAGNOSTICS.csv
3. TURTLE_BY_EXIT_REASON.csv
Share those files for interpretation before changing any strategy parameters.

11. Problems We Still Need to Solve
Although V2 is a significant improvement over V1, it is not yet a broker-accurate execution engine.

These are the important limitations.
Problem	Current situation	Required improvement
Bid/ask execution	Not fully modelled	Implement bid/ask-aware fills
Historical spread	Assumed fixed scenarios	Obtain reliable historical spread data
Slippage	Fixed 0.2 pips	Test realistic slippage assumptions
Commission	Not included	Add broker commission
Swap	Not included	Include overnight financing
Stop execution	Simplified	Improve gap and stop-fill modelling
Intraday sequencing	Unknown from D1 bars	Use lower-timeframe data if necessary
Drawdown	Daily closing equity	Estimate intraday drawdown
Pip value	Fixed $10 assumption	Verify contract and conversion rules
Broker timezone	Not fully confirmed	Validate MT5 candle boundaries

These issues should be addressed progressively.
12. Future Development Roadmap
We established the following development sequence.
1. Stage 1 — Complete diagnostics
   Current priority
   - Run the diagnostics program.
   - Examine winning and losing streaks.
   - Investigate stop-loss behaviour.
   - Compare BUY and SELL performance.
   - Analyse ATR and holding periods.
   - Identify possible weaknesses.
2. Stage 2 — Build Turtle V2.1 execution engine
   - Implement bid/ask-aware execution.
   - Improve spread modelling.
   - Add commission and swap.
   - Improve gap and stop execution.
   - Improve equity and drawdown calculations.
   - Re-run all cost scenarios.
3. Stage 3 — Controlled strategy experiments
   - Compare the original 2N stop with alternative stop rules.
   - Test BUY-only versus SELL-only.
   - Test volatility filters.
   - Compare different breakout and exit periods.
   - Test one change at a time.
4. Stage 4 — Robustness testing
   - Separate development and out-of-sample data.
   - Perform walk-forward testing.
   - Test parameter sensitivity.
   - Test different market regimes.
   - Test other currency pairs if suitable data is available.
   - Monitor overfitting.
5. Stage 5 — Forward testing
   - Freeze the selected strategy rules.
   - Run the strategy on a demo account.
   - Record actual spreads and execution prices.
   - Compare live signals against backtest expectations.
   - Monitor performance over a sufficiently meaningful period.
13. Other Strategies to Explore Later
After the Turtle System has been fully investigated, we can return to the original strategy shortlist.
Strategy	Future research
Intraday Noise-Area Momentum with VWAP Trail	Intraday trend and momentum research
OU Residual Statistical Arbitrage	Statistical mean-reversion research
cMOM	Potential portfolio or risk overlay

We should not start all these strategies simultaneously. First, finish the Turtle System research and build a reliable backtesting framework that can be reused.
14. Important Project Rules
These principles should be followed throughout the project:
1. Never overwrite original historical data.
2. Preserve the original V1 and V2 results.
3. Use versioned Python scripts for each major improvement.
4. Change one major assumption at a time.
5. Avoid look-ahead bias.
6. Separate gross P&L, transaction costs and net P&L.
7. Include unrealized P&L when calculating equity.
8. Distinguish daily closing drawdown from intraday drawdown.
9. Record every strategy assumption.
10. Never assume a better historical result guarantees future profitability.
11. Use out-of-sample testing before selecting a final strategy.
12. Perform demo forward testing before considering live deployment.
15. Complete Project Status
Task	Status
Quantitative strategy research	Completed initial shortlist
Turtle System 2 selection	Completed
EUR/USD historical data acquisition	Completed
Data cleaning	Completed
Data validation	Completed
ATR calculation	Implemented
55-day breakout entry	Implemented
20-day channel exit	Implemented
2 ATR stop-loss	Implemented
V1 backtest	Completed
V2 backtest	Completed
Spread scenarios	Completed
Position sizing	Implemented
Daily equity tracking	Implemented
V2 output audit	Completed for uploaded low-spread results
Trade diagnostics	Next task
V2.1 execution engine	Pending
Controlled strategy experiments	Pending
Robustness testing	Pending
Out-of-sample testing	Pending
Demo forward testing	Pending


16. Where We Should Continue From Now
Current milestone
Diagnostics

Turtle System V2 → Diagnostics → V2.1
We have already completed the initial strategy implementation, historical data preparation, V1 and V2 backtests, and the V2 results audit.

The next immediate task is to run and interpret the diagnostics output.

Do not modify the original Turtle rules until we understand the causes of the losses.

After diagnostics, the next coding milestone is the bid/ask-aware V2.1 execution engine.