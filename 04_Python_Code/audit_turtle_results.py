
import pandas as pd
import numpy as np

FILE = (
    r"D:\Desktop\Quant_Trading_Project"
    r"\05_Backtest_Results\TURTLE_TRADE_HISTORY.csv"
)

STARTING_CAPITAL = 10000.0

# Load completed trades
df = pd.read_csv(FILE)

if df.empty:
    raise ValueError("Trade history is empty.")

# Basic checks
df["PNL"] = pd.to_numeric(df["PNL"], errors="coerce")
df["EQUITY"] = pd.to_numeric(df["EQUITY"], errors="coerce")

df = df.dropna(subset=["PNL", "EQUITY"])

# Separate winners and losers
winners = df[df["PNL"] > 0]
losers = df[df["PNL"] < 0]

gross_profit = winners["PNL"].sum()
gross_loss = abs(losers["PNL"].sum())

net_profit = df["PNL"].sum()

win_rate = len(winners) / len(df) * 100

average_win = (
    winners["PNL"].mean() if len(winners) else 0
)

average_loss = (
    losers["PNL"].mean() if len(losers) else 0
)

profit_factor = (
    gross_profit / gross_loss if gross_loss > 0 else np.inf
)

expectancy = df["PNL"].mean()

# Realized equity curve, including starting capital
equity_curve = pd.concat([
    pd.Series([STARTING_CAPITAL]),
    df["EQUITY"].reset_index(drop=True)
], ignore_index=True)

running_peak = equity_curve.cummax()

drawdown = equity_curve - running_peak

drawdown_pct = (
    drawdown / running_peak * 100
)

max_drawdown_money = abs(drawdown.min())
max_drawdown_pct = abs(drawdown_pct.min())

# Verify the reported equity
final_equity = STARTING_CAPITAL + net_profit

# Results
print("\n========== TURTLE PERFORMANCE AUDIT ==========")

print("Completed trades:", len(df))
print("Winning trades:", len(winners))
print("Losing trades:", len(losers))

print("\n========== PROFIT ANALYSIS ==========")

print("Gross profit: $", round(gross_profit, 2))
print("Gross loss: $", round(gross_loss, 2))
print("Net profit: $", round(net_profit, 2))

print("Win rate:", round(win_rate, 2), "%")
print("Profit factor:", round(profit_factor, 3))

print("Average winning trade: $", round(average_win, 2))
print("Average losing trade: $", round(average_loss, 2))
print("Expectancy per trade: $", round(expectancy, 2))

print("\n========== RISK ANALYSIS ==========")

print("Maximum realized drawdown: $",
      round(max_drawdown_money, 2))

print("Maximum realized drawdown:",
      round(max_drawdown_pct, 2), "%")

print("\n========== EQUITY CHECK ==========")

print("Final realized equity: $",
      round(final_equity, 2))

print("\n========== DIRECTION ANALYSIS ==========")

print(df.groupby("DIRECTION")["PNL"].agg(
    ["count", "sum", "mean"]
))

print("\nAudit completed.")
