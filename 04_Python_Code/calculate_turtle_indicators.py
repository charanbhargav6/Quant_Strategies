
import pandas as pd
import numpy as np

# ==========================================
# 1. LOAD HISTORICAL EUR/USD DATA
# ==========================================

input_file = (
    r"D:\Desktop\Quant_Trading_Project"
    r"\03_Historical_Data\EURUSD_D1_CLEAN.csv"
)

output_file = (
    r"D:\Desktop\Quant_Trading_Project"
    r"\03_Historical_Data\EURUSD_TURTLE_INDICATORS.csv"
)

df = pd.read_csv(input_file)

df["DATE"] = pd.to_datetime(df["DATE"])

df = df.sort_values("DATE").reset_index(drop=True)

print("Historical data loaded:", len(df), "candles")


# ==========================================
# 2. CALCULATE TRUE RANGE (TR)
# ==========================================

previous_close = df["CLOSE"].shift(1)

range1 = df["HIGH"] - df["LOW"]

range2 = (df["HIGH"] - previous_close).abs()

range3 = (df["LOW"] - previous_close).abs()

df["TR"] = pd.concat(
    [range1, range2, range3],
    axis=1
).max(axis=1)

# ==========================================
# 3. CALCULATE 20-DAY ATR (TURTLE N)
# ==========================================

df["ATR_20"] = np.nan

# Initialize N using first 20 TR observations
initial_n = df["TR"].iloc[:20].mean()

df.loc[19, "ATR_20"] = initial_n

# Wilder-style smoothing
for i in range(20, len(df)):

    previous_n = df.loc[i - 1, "ATR_20"]

    current_tr = df.loc[i, "TR"]

    df.loc[i, "ATR_20"] = (
        (19 * previous_n + current_tr) / 20
    )

# ==========================================
# 4. CALCULATE 55-DAY ENTRY CHANNELS
# ==========================================

df["ENTRY_HIGH_55"] = (
    df["HIGH"]
    .rolling(window=55)
    .max()
    .shift(1)
)

df["ENTRY_LOW_55"] = (
    df["LOW"]
    .rolling(window=55)
    .min()
    .shift(1)
)

# ==========================================
# 5. CALCULATE 20-DAY EXIT CHANNELS
# ==========================================

df["EXIT_HIGH_20"] = (
    df["HIGH"]
    .rolling(window=20)
    .max()
    .shift(1)
)

df["EXIT_LOW_20"] = (
    df["LOW"]
    .rolling(window=20)
    .min()
    .shift(1)
)

# ==========================================
# 6. GENERATE PRELIMINARY BREAKOUT SIGNALS
# ==========================================

df["BUY_SIGNAL"] = (
    df["HIGH"] > df["ENTRY_HIGH_55"]
)

df["SELL_SIGNAL"] = (
    df["LOW"] < df["ENTRY_LOW_55"]
)

# Both breakout levels touched in the same candle
df["BOTH_BREAKOUTS"] = (
    df["BUY_SIGNAL"] & df["SELL_SIGNAL"]
)

# Do not interpret ambiguous candles as a clear direction
df["SIGNAL"] = "NO SIGNAL"

df.loc[
    df["BUY_SIGNAL"] & ~df["BOTH_BREAKOUTS"],
    "SIGNAL"
] = "BUY"

df.loc[
    df["SELL_SIGNAL"] & ~df["BOTH_BREAKOUTS"],
    "SIGNAL"
] = "SELL"

df.loc[
    df["BOTH_BREAKOUTS"],
    "SIGNAL"
] = "AMBIGUOUS"

# ==========================================
# 7. CONVERT ATR INTO PIPS
# ==========================================

df["ATR_PIPS"] = df["ATR_20"] * 10000

# ==========================================
# 8. SAVE INDICATOR DATA
# ==========================================

df.to_csv(output_file, index=False)

# ==========================================
# 9. DISPLAY RESULTS
# ==========================================

print("\n========== TURTLE INDICATOR REPORT ==========")

print("Total candles:", len(df))

print("\nFirst calculated indicator values:")

print(
    df[
        [
            "DATE",
            "TR",
            "ATR_20",
            "ATR_PIPS",
            "ENTRY_HIGH_55",
            "ENTRY_LOW_55",
            "EXIT_HIGH_20",
            "EXIT_LOW_20",
            "SIGNAL"
        ]
    ].dropna(subset=["ATR_20"]).head(10)
)

print("\n========== SIGNAL SUMMARY ==========")

print(df["SIGNAL"].value_counts())

print("\n========== FINAL RESULT ==========")

print("Indicator file saved successfully:")
print(output_file)
