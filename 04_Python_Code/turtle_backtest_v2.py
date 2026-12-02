
import pandas as pd
import numpy as np
import os
import math

# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE = r"D:\Desktop\Quant_Trading_Project"

DATA_FILE = os.path.join(
    BASE, "03_Historical_Data", "EURUSD_D1_CLEAN.csv"
)

OUTPUT_DIR = os.path.join(
    BASE, "05_Backtest_Results"
)

os.makedirs(OUTPUT_DIR, exist_ok=True)

STARTING_CAPITAL = 10000.0

RISK_PER_N = 0.0025
INITIAL_STOP_N = 2.0

ATR_PERIOD = 20
ENTRY_PERIOD = 55
EXIT_PERIOD = 20

PIP_SIZE = 0.0001
PIP_VALUE_PER_LOT = 10.0

MIN_LOT = 0.01
LOT_STEP = 0.01

SLIPPAGE_PIPS = 0.2

SPREAD_SCENARIOS = {
    "LOW": 0.8,
    "MEDIUM": 1.5,
    "HIGH": 2.0
}


# ==========================================
# 2. LOAD AND VALIDATE DATA
# ==========================================

df = pd.read_csv(DATA_FILE)

required = [
    "DATE", "OPEN", "HIGH", "LOW", "CLOSE"
]

for col in required:
    if col not in df.columns:
        raise ValueError(f"Missing column: {col}")

df["DATE"] = pd.to_datetime(
    df["DATE"], errors="coerce"
)

for col in ["OPEN", "HIGH", "LOW", "CLOSE"]:
    df[col] = pd.to_numeric(
        df[col], errors="coerce"
    )

df = df.dropna(
    subset=["DATE", "OPEN", "HIGH", "LOW", "CLOSE"]
)

df = df.sort_values("DATE").reset_index(drop=True)

if df["DATE"].duplicated().any():
    raise ValueError("Duplicate dates found.")

if (
    (df[["OPEN", "HIGH", "LOW", "CLOSE"]] <= 0)
    .any().any()
):
    raise ValueError("Non-positive prices found.")

if (
    (df["HIGH"] < df[["OPEN", "CLOSE", "LOW"]].max(axis=1))
    | (df["LOW"] > df[["OPEN", "CLOSE", "HIGH"]].min(axis=1))
).any():
    raise ValueError("Invalid OHLC data.")


# ==========================================
# 3. CALCULATE ATR AND CHANNELS
# ==========================================

previous_close = df["CLOSE"].shift(1)

tr1 = df["HIGH"] - df["LOW"]
tr2 = (df["HIGH"] - previous_close).abs()
tr3 = (df["LOW"] - previous_close).abs()

df["TR"] = pd.concat(
    [tr1, tr2, tr3], axis=1
).max(axis=1)

# Wilder ATR initialization
df["ATR"] = np.nan

if len(df) > ATR_PERIOD:
    df.loc[ATR_PERIOD - 1, "ATR"] = (
        df["TR"].iloc[:ATR_PERIOD].mean()
    )

    for i in range(ATR_PERIOD, len(df)):
        previous_atr = df.loc[i - 1, "ATR"]
        current_tr = df.loc[i, "TR"]

        df.loc[i, "ATR"] = (
            (previous_atr * (ATR_PERIOD - 1))
            + current_tr
        ) / ATR_PERIOD

# Previous completed channel values only
df["ENTRY_HIGH"] = (
    df["HIGH"].rolling(ENTRY_PERIOD).max().shift(1)
)

df["ENTRY_LOW"] = (
    df["LOW"].rolling(ENTRY_PERIOD).min().shift(1)
)

df["EXIT_HIGH"] = (
    df["HIGH"].rolling(EXIT_PERIOD).max().shift(1)
)

df["EXIT_LOW"] = (
    df["LOW"].rolling(EXIT_PERIOD).min().shift(1)
)


# ==========================================
# 4. BACKTEST FUNCTION
# ==========================================

def run_backtest(scenario, spread_pips):

    balance = STARTING_CAPITAL
    position = None

    trades = []
    equity_records = []

    total_cost_pips = (
        spread_pips + 2 * SLIPPAGE_PIPS
    )

    for i in range(len(df)):

        row = df.iloc[i]

        date = row["DATE"]
        open_price = row["OPEN"]
        high = row["HIGH"]
        low = row["LOW"]
        close = row["CLOSE"]

        # ----------------------------------
        # Manage existing position
        # ----------------------------------

        if position is not None:

            direction = position["direction"]
            stop = position["stop"]
            entry = position["entry"]
            lots = position["lots"]

            exit_price = None
            exit_reason = None

            if direction == "BUY":

                if low <= stop:

                    exit_price = (
                        open_price
                        if open_price <= stop
                        else stop
                    )

                    exit_reason = "STOP LOSS"

                elif low <= row["EXIT_LOW"]:

                    exit_price = (
                        open_price
                        if open_price <= row["EXIT_LOW"]
                        else row["EXIT_LOW"]
                    )

                    exit_reason = "20 DAY EXIT"

            elif direction == "SELL":

                if high >= stop:

                    exit_price = (
                        open_price
                        if open_price >= stop
                        else stop
                    )

                    exit_reason = "STOP LOSS"

                elif high >= row["EXIT_HIGH"]:

                    exit_price = (
                        open_price
                        if open_price >= row["EXIT_HIGH"]
                        else row["EXIT_HIGH"]
                    )

                    exit_reason = "20 DAY EXIT"

            if exit_price is not None:

                if direction == "BUY":
                    gross_pips = (
                        exit_price - entry
                    ) / PIP_SIZE

                else:
                    gross_pips = (
                        entry - exit_price
                    ) / PIP_SIZE

                costs = (
                    total_cost_pips
                    * PIP_VALUE_PER_LOT
                    * lots
                )

                gross_pnl = (
                    gross_pips
                    * PIP_VALUE_PER_LOT
                    * lots
                )

                net_pnl = gross_pnl - costs

                balance += net_pnl

                trades.append({
                    "SCENARIO": scenario,
                    "DIRECTION": direction,
                    "ENTRY_DATE": position["entry_date"],
                    "EXIT_DATE": date,
                    "ENTRY_PRICE": entry,
                    "EXIT_PRICE": exit_price,
                    "LOTS": lots,
                    "ENTRY_ATR": position["atr"],
                    "GROSS_PIPS": gross_pips,
                    "GROSS_PNL": gross_pnl,
                    "COSTS": costs,
                    "PNL": net_pnl,
                    "EXIT_REASON": exit_reason,
                    "EQUITY": balance
                })

                position = None

        # ----------------------------------
        # Look for a new position
        # ----------------------------------

        elif (
            pd.notna(row["ATR"])
            and pd.notna(row["ENTRY_HIGH"])
            and pd.notna(row["ENTRY_LOW"])
            and pd.notna(row["EXIT_HIGH"])
            and pd.notna(row["EXIT_LOW"])
        ):

            atr = row["ATR"]

            buy_signal = high > row["ENTRY_HIGH"]
            sell_signal = low < row["ENTRY_LOW"]

            # Both directions crossed:
            # skip because daily order is unknown.
            if buy_signal and sell_signal:
                pass

            elif buy_signal or sell_signal:

                if buy_signal:

                    direction = "BUY"

                    entry = max(
                        open_price, row["ENTRY_HIGH"]
                    )

                    stop = (
                        entry - INITIAL_STOP_N * atr
                    )

                else:

                    direction = "SELL"

                    entry = min(
                        open_price, row["ENTRY_LOW"]
                    )

                    stop = (
                        entry + INITIAL_STOP_N * atr
                    )

                stop_distance_pips = (
                    abs(entry - stop) / PIP_SIZE
                )

                risk_budget = (
                    balance * RISK_PER_N * INITIAL_STOP_N
                )

                # Include estimated transaction costs
                risk_per_lot = (
                    stop_distance_pips + total_cost_pips
                ) * PIP_VALUE_PER_LOT

                raw_lots = risk_budget / risk_per_lot

                lots = (
                    math.floor(raw_lots / LOT_STEP)
                    * LOT_STEP
                )

                lots = round(lots, 2)

                # Do not exceed risk budget
                if lots >= MIN_LOT:

                    estimated_risk = lots * risk_per_lot

                    if estimated_risk <= risk_budget:

                        position = {
                            "direction": direction,
                            "entry": entry,
                            "stop": stop,
                            "lots": lots,
                            "entry_date": date,
                            "atr": atr
                        }

                        # Conservative entry-day stop check.
                        # If the stop was also touched,
                        # assume the trade stopped out.

                        same_day_exit = False
                        same_day_price = None

                        if direction == "BUY" and low <= stop:

                            same_day_price = (
                                open_price
                                if open_price <= stop
                                else stop
                            )

                            same_day_exit = True

                        elif direction == "SELL" and high >= stop:

                            same_day_price = (
                                open_price
                                if open_price >= stop
                                else stop
                            )

                            same_day_exit = True

                        if same_day_exit:

                            if direction == "BUY":
                                gross_pips = (
                                    same_day_price - entry
                                ) / PIP_SIZE
                            else:
                                gross_pips = (
                                    entry - same_day_price
                                ) / PIP_SIZE

                            gross_pnl = (
                                gross_pips
                                * PIP_VALUE_PER_LOT
                                * lots
                            )

                            costs = (
                                total_cost_pips
                                * PIP_VALUE_PER_LOT
                                * lots
                            )

                            net_pnl = gross_pnl - costs
                            balance += net_pnl

                            trades.append({
                                "SCENARIO": scenario,
                                "DIRECTION": direction,
                                "ENTRY_DATE": date,
                                "EXIT_DATE": date,
                                "ENTRY_PRICE": entry,
                                "EXIT_PRICE": same_day_price,
                                "LOTS": lots,
                                "ENTRY_ATR": atr,
                                "GROSS_PIPS": gross_pips,
                                "GROSS_PNL": gross_pnl,
                                "COSTS": costs,
                                "PNL": net_pnl,
                                "EXIT_REASON": "SAME DAY STOP",
                                "EQUITY": balance
                            })

                            position = None

        # ----------------------------------
        # Daily mark-to-market equity
        # ----------------------------------

        unrealized = 0.0

        if position is not None:

            if position["direction"] == "BUY":

                unrealized_pips = (
                    close - position["entry"]
                ) / PIP_SIZE

            else:

                unrealized_pips = (
                    position["entry"] - close
                ) / PIP_SIZE

            unrealized = (
                unrealized_pips
                * PIP_VALUE_PER_LOT
                * position["lots"]
            )

            # Estimate cost of liquidating open position
            unrealized -= (
                total_cost_pips
                * PIP_VALUE_PER_LOT
                * position["lots"]
            )

        equity = balance + unrealized

        equity_records.append({
            "DATE": date,
            "BALANCE": balance,
            "UNREALIZED_PNL": unrealized,
            "EQUITY": equity
        })

    # ----------------------------------
    # Final reporting
    # ----------------------------------

    trade_df = pd.DataFrame(trades)
    equity_df = pd.DataFrame(equity_records)

    # Calculate an open position's final valuation
    open_position = None

    if position is not None:

        last_close = df.iloc[-1]["CLOSE"]

        if position["direction"] == "BUY":
            open_pips = (
                last_close - position["entry"]
            ) / PIP_SIZE
        else:
            open_pips = (
                position["entry"] - last_close
            ) / PIP_SIZE

        open_unrealized = (
            open_pips
            * PIP_VALUE_PER_LOT
            * position["lots"]
        )

        open_unrealized -= (
            total_cost_pips
            * PIP_VALUE_PER_LOT
            * position["lots"]
        )

        open_position = {
            "direction": position["direction"],
            "entry_date": position["entry_date"],
            "lots": position["lots"],
            "unrealized_pnl": open_unrealized
        }

    if trade_df.empty:

        winners = pd.DataFrame()
        losers = pd.DataFrame()

        gross_profit = 0.0
        gross_loss = 0.0
        net_profit = 0.0
        profit_factor = 0.0
        expectancy = 0.0
        win_rate = 0.0

    else:

        winners = trade_df[trade_df["PNL"] > 0]
        losers = trade_df[trade_df["PNL"] < 0]

        gross_profit = winners["PNL"].sum()
        gross_loss = abs(losers["PNL"].sum())

        net_profit = trade_df["PNL"].sum()

        profit_factor = (
            gross_profit / gross_loss
            if gross_loss > 0 else np.inf
        )

        expectancy = trade_df["PNL"].mean()
        win_rate = len(winners) / len(trade_df) * 100

    # Daily mark-to-market drawdown
    equity_values = pd.concat([
        pd.Series([STARTING_CAPITAL]),
        equity_df["EQUITY"]
    ], ignore_index=True)

    running_peak = equity_values.cummax()
    drawdown = equity_values - running_peak

    drawdown_pct = (
        drawdown / running_peak
    ) * 100

    max_dd = abs(drawdown.min())
    max_dd_pct = abs(drawdown_pct.min())

    final_equity = (
        equity_df["EQUITY"].iloc[-1]
        if not equity_df.empty
        else STARTING_CAPITAL
    )

    annual = pd.DataFrame()

    if not trade_df.empty:

        trade_df["EXIT_YEAR"] = pd.to_datetime(
            trade_df["EXIT_DATE"]
        ).dt.year

        def calc_pf(group):
            gp = group.loc[group["PNL"] > 0, "PNL"].sum()
            gl = abs(group.loc[group["PNL"] < 0, "PNL"].sum())
            return gp / gl if gl > 0 else np.inf

        annual = trade_df.groupby("EXIT_YEAR").agg(
            TRADES=("PNL", "count"),
            NET_PNL=("PNL", "sum"),
            AVG_PNL=("PNL", "mean")
        )

        annual["PROFIT_FACTOR"] = (
            trade_df.groupby("EXIT_YEAR").apply(
                calc_pf, include_groups=False
            )
        )

    direction_report = pd.DataFrame()

    if not trade_df.empty:

        direction_report = trade_df.groupby(
            "DIRECTION"
        )["PNL"].agg(
            ["count", "sum", "mean"]
        )

    # Save results
    trade_df.to_csv(
        os.path.join(
            OUTPUT_DIR,
            f"TURTLE_V2_{scenario}_TRADES.csv"
        ),
        index=False
    )

    equity_df.to_csv(
        os.path.join(
            OUTPUT_DIR,
            f"TURTLE_V2_{scenario}_EQUITY.csv"
        ),
        index=False
    )

    annual.to_csv(
        os.path.join(
            OUTPUT_DIR,
            f"TURTLE_V2_{scenario}_ANNUAL.csv"
        )
    )

    summary = {
        "SCENARIO": scenario,
        "SPREAD_PIPS": spread_pips,
        "SLIPPAGE_PIPS": SLIPPAGE_PIPS,
        "TRADES": len(trade_df),
        "WIN_RATE": win_rate,
        "PROFIT_FACTOR": profit_factor,
        "NET_REALIZED_PNL": net_profit,
        "EXPECTANCY": expectancy,
        "MAX_DRAWDOWN": max_dd,
        "MAX_DRAWDOWN_PCT": max_dd_pct,
        "FINAL_EQUITY_INCLUDING_OPEN_PNL": final_equity,
        "OPEN_POSITION": str(open_position)
    }

    print("\n===================================")
    print("SCENARIO:", scenario)
    print("Spread:", spread_pips, "pips")
    print("Trades:", len(trade_df))
    print("Win rate:", round(win_rate, 2), "%")
    print("Profit factor:", round(profit_factor, 3))
    print("Net realized P&L: $", round(net_profit, 2))
    print("Expectancy: $", round(expectancy, 2))
    print("Maximum daily drawdown: $", round(max_dd, 2))
    print("Maximum daily drawdown:", round(max_dd_pct, 2), "%")
    print("Final equity including open P&L: $", round(final_equity, 2))
    print("Open position:", open_position)

    print("\nDirection analysis:")
    print(direction_report)

    print("\nAnnual performance:")
    print(annual)

    return summary


# ==========================================
# 5. RUN ALL THREE SCENARIOS
# ==========================================

all_summaries = []

for scenario, spread in SPREAD_SCENARIOS.items():

    result = run_backtest(
        scenario,
        spread
    )

    all_summaries.append(result)


# ==========================================
# 6. SAVE SCENARIO COMPARISON
# ==========================================

comparison = pd.DataFrame(all_summaries)

comparison.to_csv(
    os.path.join(
        OUTPUT_DIR,
        "TURTLE_V2_SCENARIO_COMPARISON.csv"
    ),
    index=False
)

print("\n===================================")
print("FINAL SCENARIO COMPARISON")
print(comparison.to_string(index=False))

print("\nAll V2 backtests completed.")
