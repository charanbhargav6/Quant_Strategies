
import pandas as pd
import math

# ==========================================
# 1. SETTINGS
# ==========================================

INPUT_FILE = (
    r"D:\Desktop\Quant_Trading_Project"
    r"\03_Historical_Data\EURUSD_TURTLE_INDICATORS.csv"
)

OUTPUT_FILE = (
    r"D:\Desktop\Quant_Trading_Project"
    r"\05_Backtest_Results\TURTLE_TRADE_HISTORY.csv"
)

STARTING_CAPITAL = 10000.0
RISK_PER_N = 0.0025

PIP_VALUE_PER_LOT = 10.0
LOT_STEP = 0.01
MIN_LOT = 0.01

# ==========================================
# 2. LOAD DATA
# ==========================================

df = pd.read_csv(INPUT_FILE)
df["DATE"] = pd.to_datetime(df["DATE"])

df = df.sort_values("DATE").reset_index(drop=True)

required = [
    "DATE", "OPEN", "HIGH", "LOW", "CLOSE",
    "ATR_20", "ENTRY_HIGH_55", "ENTRY_LOW_55",
    "EXIT_HIGH_20", "EXIT_LOW_20"
]

if not all(column in df.columns for column in required):
    raise ValueError("Required indicator columns are missing.")

print("Loaded candles:", len(df))

# ==========================================
# 3. BACKTEST VARIABLES
# ==========================================

equity = STARTING_CAPITAL
position = None
trades = []

# ==========================================
# 4. TRADE SIMULATION
# ==========================================

for i in range(len(df)):

    row = df.iloc[i]

    if pd.isna(row["ATR_20"]):
        continue

    if pd.isna(row["ENTRY_HIGH_55"]):
        continue

    if pd.isna(row["ENTRY_LOW_55"]):
        continue

    if pd.isna(row["EXIT_HIGH_20"]):
        continue

    if pd.isna(row["EXIT_LOW_20"]):
        continue

    date = row["DATE"]

    open_price = row["OPEN"]
    high_price = row["HIGH"]
    low_price = row["LOW"]

    # --------------------------------------
    # A. MANAGE EXISTING POSITION
    # --------------------------------------

    if position is not None:

        direction = position["direction"]
        stop = position["stop"]
        entry = position["entry"]
        lots = position["lots"]

        exit_price = None
        exit_reason = None

        if direction == "BUY":

            # Stop-loss has priority
            if open_price <= stop:
                exit_price = open_price
                exit_reason = "STOP LOSS GAP"

            elif low_price <= stop:
                exit_price = stop
                exit_reason = "STOP LOSS"

            elif open_price < row["EXIT_LOW_20"]:
                exit_price = open_price
                exit_reason = "20 DAY EXIT GAP"

            elif low_price < row["EXIT_LOW_20"]:
                exit_price = row["EXIT_LOW_20"]
                exit_reason = "20 DAY EXIT"

            if exit_price is not None:
                pnl_pips = (exit_price - entry) * 10000

        else:

            if open_price >= stop:
                exit_price = open_price
                exit_reason = "STOP LOSS GAP"

            elif high_price >= stop:
                exit_price = stop
                exit_reason = "STOP LOSS"

            elif open_price > row["EXIT_HIGH_20"]:
                exit_price = open_price
                exit_reason = "20 DAY EXIT GAP"

            elif high_price > row["EXIT_HIGH_20"]:
                exit_price = row["EXIT_HIGH_20"]
                exit_reason = "20 DAY EXIT"

            if exit_price is not None:
                pnl_pips = (entry - exit_price) * 10000

        if exit_price is not None:

            pnl_money = pnl_pips * PIP_VALUE_PER_LOT * lots

            equity += pnl_money

            trades.append({
                "ENTRY_DATE": position["entry_date"],
                "EXIT_DATE": date,
                "DIRECTION": direction,
                "ENTRY_PRICE": entry,
                "EXIT_PRICE": exit_price,
                "STOP_PRICE": stop,
                "LOTS": lots,
                "PIPS": pnl_pips,
                "PNL": pnl_money,
                "EQUITY": equity,
                "EXIT_REASON": exit_reason
            })

            position = None

        # No same-day re-entry after an exit
        continue

    # --------------------------------------
    # B. DETECT NEW BREAKOUT
    # --------------------------------------

    buy_signal = high_price > row["ENTRY_HIGH_55"]
    sell_signal = low_price < row["ENTRY_LOW_55"]

    # If both levels are crossed, skip the ambiguous candle
    if buy_signal and sell_signal:
        continue

    if not buy_signal and not sell_signal:
        continue

    direction = "BUY" if buy_signal else "SELL"

    # --------------------------------------
    # C. USE PREVIOUS DAY'S ATR FOR SIZING
    # --------------------------------------

    if i == 0:
        continue

    previous_atr = df.loc[i - 1, "ATR_20"]

    if pd.isna(previous_atr) or previous_atr <= 0:
        continue

    entry_level = (
        row["ENTRY_HIGH_55"]
        if direction == "BUY"
        else row["ENTRY_LOW_55"]
    )

    # Stop-entry fill: if the market gaps through
    # the breakout, use the less favorable opening price.
    if direction == "BUY":
        entry_price = max(open_price, entry_level)
    else:
        entry_price = min(open_price, entry_level)

    stop_distance = 2 * previous_atr
    stop_pips = stop_distance * 10000

    stop_price = (
        entry_price - stop_distance
        if direction == "BUY"
        else entry_price + stop_distance
    )

    # --------------------------------------
    # D. POSITION SIZING
    # --------------------------------------

    risk_per_n = equity * RISK_PER_N
    risk_money = risk_per_n * 2

    raw_lots = (
        risk_money /
        (stop_pips * PIP_VALUE_PER_LOT)
    )

    lots = math.floor(raw_lots / LOT_STEP) * LOT_STEP

    if lots < MIN_LOT:
        continue

    # --------------------------------------
    # E. OPEN POSITION
    # --------------------------------------

    position = {
        "direction": direction,
        "entry_date": date,
        "entry": entry_price,
        "stop": stop_price,
        "lots": lots
    }

# ==========================================
# 5. SAVE COMPLETED TRADES
# ==========================================

results = pd.DataFrame(trades)

if not results.empty:

    results.to_csv(OUTPUT_FILE, index=False)

    wins = (results["PNL"] > 0).sum()
    losses = (results["PNL"] <= 0).sum()

    net_profit = results["PNL"].sum()

    win_rate = wins / len(results) * 100

    print("\n========== BACKTEST RESULTS ==========")

    print("Completed trades:", len(results))
    print("Winning trades:", wins)
    print("Losing trades:", losses)

    print("Win rate:", round(win_rate, 2), "%")
    print("Net profit: $", round(net_profit, 2))
    print("Starting capital: $", STARTING_CAPITAL)
    print("Final realized equity: $", round(equity, 2))

    print("\nTrade history:")
    print(results.head(10))

    print("\nTrade history saved:")
    print(OUTPUT_FILE)

else:

    print("No completed trades found.")

# ==========================================
# 6. OPEN POSITION CHECK
# ==========================================

if position is not None:
    print("\nWARNING: One position remains open.")
    print("Direction:", position["direction"])
    print("Entry:", position["entry"])
    print("Stop:", position["stop"])

print("\nBacktest completed.")
