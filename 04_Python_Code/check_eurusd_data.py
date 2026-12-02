
import pandas as pd

# Change this path if your CSV is stored elsewhere
file_path = r"D:\Desktop\Quant_Trading_Project\03_Historical_Data\EURUSD_D1.csv"

# Load MT5 historical data
df = pd.read_csv(file_path, sep=None, engine="python")

# Clean column headings
df.columns = df.columns.str.strip().str.upper()
df.columns = df.columns.str.replace("<", "", regex=False)
df.columns = df.columns.str.replace(">", "", regex=False)

# Convert date
df["DATE"] = pd.to_datetime(
    df["DATE"],
    format="%Y.%m.%d",
    errors="coerce"
)

# Convert price columns to numeric
price_columns = ["OPEN", "HIGH", "LOW", "CLOSE"]

for col in price_columns:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# Remove invalid rows
df = df.dropna(subset=["DATE"] + price_columns)

# Sort dates
df = df.sort_values("DATE").reset_index(drop=True)

# Check for duplicates
duplicates = df["DATE"].duplicated().sum()

# Check price validity
invalid_prices = (
    (df["HIGH"] < df["LOW"]) |
    (df["HIGH"] < df["OPEN"]) |
    (df["HIGH"] < df["CLOSE"]) |
    (df["LOW"] > df["OPEN"]) |
    (df["LOW"] > df["CLOSE"])
).sum()

print("\n========== EUR/USD DATA REPORT ==========")

print("Total candles:", len(df))
print("Starting date:", df["DATE"].min())
print("Ending date:", df["DATE"].max())
print("Duplicate dates:", duplicates)
print("Invalid price rows:", invalid_prices)

print("\nFirst five records:")
print(df.head())

print("\nLast five records:")
print(df.tail())

if duplicates == 0 and invalid_prices == 0:
    print("\nDATA VALIDATION PASSED")
else:
    print("\nCHECK DATA BEFORE BACKTESTING")

# Save cleaned dataset
df.to_csv(
    r"D:\Desktop\Quant_Trading_Project\03_Historical_Data\EURUSD_D1_CLEAN.csv",
    index=False
)

print("\nCleaned file saved successfully.")
