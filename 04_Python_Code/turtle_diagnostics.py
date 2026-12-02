"""
Turtle System V2 - Trade Diagnostics
------------------------------------
Place this file in:
Quant_Trading_Project/04_Python_Code/

Expected inputs:
  ../03_Historical_Data/EURUSD_D1_CLEAN.csv
  ../05_Backtest_Results/TURTLE_V2_LOW_TRADES.csv
  ../05_Backtest_Results/TURTLE_V2_LOW_EQUITY.csv

Run from Command Prompt:
  cd /d D:\Desktop\Quant_Trading_Project\04_Python_Code
  python turtle_diagnostics.py

The script does NOT change the strategy or create new trades.
MFE/MAE are estimated from daily OHLC bars. Daily bars do not reveal
the exact intraday order of highs/lows or the precise fill sequence.
"""

from pathlib import Path
import sys
import numpy as np
import pandas as pd

# --------------------------- USER SETTINGS ---------------------------

INITIAL_CAPITAL = 10_000.0
PIP_SIZE = 0.0001                 # EUR/USD pip
PIP_VALUE_PER_STANDARD_LOT = 10.0 # USD account assumption
ATR_PERIOD = 20
ENTRY_CHANNEL = 55
EXIT_CHANNEL = 20

# File names are relative to the project folder.
PRICE_FILE = "03_Historical_Data/EURUSD_D1_CLEAN.csv"
TRADE_FILE = "05_Backtest_Results/TURTLE_V2_LOW_TRADES.csv"
EQUITY_FILE = "05_Backtest_Results/TURTLE_V2_LOW_EQUITY.csv"

# --------------------------------------------------------------------


def find_project_root():
    """Find project root when this script is stored in 04_Python_Code."""
    here = Path(__file__).resolve().parent
    if here.name.lower() == "04_python_code":
        return here.parent
    return here


def require_columns(df, required, file_label):
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            f"{file_label} is missing columns: {missing}\n"
            f"Available columns: {list(df.columns)}"
        )


def load_inputs(root):
    price_path = root / PRICE_FILE
    trade_path = root / TRADE_FILE
    equity_path = root / EQUITY_FILE

    for path in (price_path, trade_path, equity_path):
        if not path.exists():
            raise FileNotFoundError(
                f"Could not find:\n{path}\n"
                "Check the folder structure and file names at the top of the script."
            )

    prices = pd.read_csv(price_path)
    trades = pd.read_csv(trade_path)
    equity = pd.read_csv(equity_path)

    require_columns(
        prices, ["DATE", "OPEN", "HIGH", "LOW", "CLOSE"],
        "EURUSD price file"
    )
    require_columns(
        trades,
        ["DIRECTION", "ENTRY_DATE", "EXIT_DATE", "ENTRY_PRICE",
         "EXIT_PRICE", "LOTS", "ENTRY_ATR", "GROSS_PIPS",
         "GROSS_PNL", "COSTS", "PNL", "EXIT_REASON"],
        "Trade history file"
    )
    require_columns(
        equity, ["DATE", "BALANCE", "UNREALIZED_PNL", "EQUITY"],
        "Equity file"
    )

    for col in ["DATE"]:
        prices[col] = pd.to_datetime(prices[col], errors="coerce")
        equity[col] = pd.to_datetime(equity[col], errors="coerce")
    for col in ["ENTRY_DATE", "EXIT_DATE"]:
        trades[col] = pd.to_datetime(trades[col], errors="coerce")

    price_numeric = ["OPEN", "HIGH", "LOW", "CLOSE"]
    for col in price_numeric:
        prices[col] = pd.to_numeric(prices[col], errors="coerce")

    trade_numeric = [
        "ENTRY_PRICE", "EXIT_PRICE", "LOTS", "ENTRY_ATR",
        "GROSS_PIPS", "GROSS_PNL", "COSTS", "PNL"
    ]
    for col in trade_numeric:
        trades[col] = pd.to_numeric(trades[col], errors="coerce")

    prices = prices.dropna(subset=["DATE"] + price_numeric)
    prices = prices.sort_values("DATE").drop_duplicates("DATE").reset_index(drop=True)
    trades = trades.dropna(subset=["ENTRY_DATE", "EXIT_DATE", "ENTRY_PRICE", "EXIT_PRICE", "PNL"])
    trades = trades.sort_values(["EXIT_DATE", "ENTRY_DATE"]).reset_index(drop=True)
    equity = equity.dropna(subset=["DATE"]).sort_values("DATE").reset_index(drop=True)

    if prices.empty or trades.empty:
        raise ValueError("Price data or trade history is empty after cleaning.")

    return prices, trades, equity


def add_indicators(prices):
    df = prices.copy()
    previous_close = df["CLOSE"].shift(1)

    tr_components = pd.concat(
        [
            df["HIGH"] - df["LOW"],
            (df["HIGH"] - previous_close).abs(),
            (df["LOW"] - previous_close).abs(),
        ],
        axis=1,
    )
    df["TR"] = tr_components.max(axis=1)

    # Match the project's ATR convention: first ATR is the mean of
    # the first 20 true-range observations, followed by Wilder smoothing.
    df["ATR"] = np.nan
    if len(df) >= ATR_PERIOD:
        first_atr_index = ATR_PERIOD - 1
        df.loc[first_atr_index, "ATR"] = df.loc[:first_atr_index, "TR"].mean()
        for i in range(first_atr_index + 1, len(df)):
            previous_atr = df.loc[i - 1, "ATR"]
            df.loc[i, "ATR"] = (
                previous_atr * (ATR_PERIOD - 1) + df.loc[i, "TR"]
            ) / ATR_PERIOD

    # Shift by one day so each row's channel contains completed prior bars.
    df["ENTRY_55_HIGH"] = df["HIGH"].rolling(ENTRY_CHANNEL).max().shift(1)
    df["ENTRY_55_LOW"] = df["LOW"].rolling(ENTRY_CHANNEL).min().shift(1)
    df["EXIT_20_HIGH"] = df["HIGH"].rolling(EXIT_CHANNEL).max().shift(1)
    df["EXIT_20_LOW"] = df["LOW"].rolling(EXIT_CHANNEL).min().shift(1)
    df["CHANNEL_55_WIDTH_PIPS"] = (
        (df["ENTRY_55_HIGH"] - df["ENTRY_55_LOW"]) / PIP_SIZE
    )
    df["ATR_PIPS"] = df["ATR"] / PIP_SIZE
    df["ATR_PERCENTILE_252"] = (
        df["ATR"].rolling(252, min_periods=60)
        .apply(lambda x: pd.Series(x).rank(pct=True).iloc[-1], raw=False)
    )
    df["SMA_200"] = df["CLOSE"].rolling(200).mean()
    return df


def get_streaks(trades):
    ordered = trades.sort_values(["EXIT_DATE", "ENTRY_DATE"]).copy()
    ordered["RESULT"] = np.select(
        [ordered["PNL"] > 0, ordered["PNL"] < 0],
        ["WIN", "LOSS"],
        default="FLAT",
    )

    streak_rows = []
    current_type = None
    current_length = 0
    current_start = None
    current_end = None

    for _, row in ordered.iterrows():
        result = row["RESULT"]
        if result == current_type and result in ("WIN", "LOSS"):
            current_length += 1
            current_end = row["EXIT_DATE"]
        else:
            if current_type in ("WIN", "LOSS"):
                streak_rows.append({
                    "TYPE": current_type,
                    "LENGTH": current_length,
                    "START_EXIT_DATE": current_start,
                    "END_EXIT_DATE": current_end,
                })
            if result in ("WIN", "LOSS"):
                current_type = result
                current_length = 1
                current_start = row["EXIT_DATE"]
                current_end = row["EXIT_DATE"]
            else:
                current_type = None
                current_length = 0
                current_start = current_end = None

    if current_type in ("WIN", "LOSS"):
        streak_rows.append({
            "TYPE": current_type,
            "LENGTH": current_length,
            "START_EXIT_DATE": current_start,
            "END_EXIT_DATE": current_end,
        })

    return pd.DataFrame(streak_rows)


def enrich_trades(prices, trades):
    indexed = prices.set_index("DATE")
    records = []

    for _, trade in trades.iterrows():
        entry_date = trade["ENTRY_DATE"]
        exit_date = trade["EXIT_DATE"]
        direction = str(trade["DIRECTION"]).strip().upper()

        entry_pos = np.flatnonzero(prices["DATE"].to_numpy() == np.datetime64(entry_date))
        exit_pos = np.flatnonzero(prices["DATE"].to_numpy() == np.datetime64(exit_date))

        row = trade.to_dict()
        row["CALENDAR_HOLD_DAYS"] = (exit_date - entry_date).days

        if len(entry_pos) == 0 or len(exit_pos) == 0:
            row["OHLC_DIAGNOSTIC_STATUS"] = "ENTRY_OR_EXIT_DATE_NOT_IN_PRICE_FILE"
            for c in [
                "TRADING_BARS_HELD", "MFE_PIPS", "MAE_PIPS",
                "MFE_R", "MAE_R", "ENTRY_ATR_PIPS",
                "ATR_TO_CHANNEL_WIDTH"
            ]:
                row[c] = np.nan
            records.append(row)
            continue

        start = int(entry_pos[0])
        end = int(exit_pos[0])
        if end < start:
            row["OHLC_DIAGNOSTIC_STATUS"] = "EXIT_BEFORE_ENTRY"
            records.append(row)
            continue

        window = prices.iloc[start:end + 1]
        entry_price = float(trade["ENTRY_PRICE"])
        entry_atr = float(trade["ENTRY_ATR"]) if pd.notna(trade["ENTRY_ATR"]) else np.nan

        if direction == "BUY":
            favourable_price_move = max(0.0, float(window["HIGH"].max()) - entry_price)
            adverse_price_move = max(0.0, entry_price - float(window["LOW"].min()))
        elif direction == "SELL":
            favourable_price_move = max(0.0, entry_price - float(window["LOW"].min()))
            adverse_price_move = max(0.0, float(window["HIGH"].max()) - entry_price)
        else:
            favourable_price_move = adverse_price_move = np.nan

        mfe_pips = favourable_price_move / PIP_SIZE
        mae_pips = adverse_price_move / PIP_SIZE
        initial_stop_pips = (2.0 * entry_atr / PIP_SIZE) if pd.notna(entry_atr) else np.nan
        initial_risk_dollars = (
            initial_stop_pips * PIP_VALUE_PER_STANDARD_LOT * float(trade["LOTS"])
            if pd.notna(initial_stop_pips) and pd.notna(trade["LOTS"])
            else np.nan
        )

        entry_bar = prices.iloc[start]
        channel_width = entry_bar.get("CHANNEL_55_WIDTH_PIPS", np.nan)
        atr_pips = entry_atr / PIP_SIZE if pd.notna(entry_atr) else np.nan

        row.update({
            "OHLC_DIAGNOSTIC_STATUS": "OK_DAILY_OHLC_ESTIMATE",
            "TRADING_BARS_HELD": len(window),
            "MFE_PIPS": mfe_pips,
            "MAE_PIPS": mae_pips,
            "MFE_R": mfe_pips / initial_stop_pips if initial_stop_pips and np.isfinite(initial_stop_pips) else np.nan,
            "MAE_R": mae_pips / initial_stop_pips if initial_stop_pips and np.isfinite(initial_stop_pips) else np.nan,
            "ENTRY_ATR_PIPS": atr_pips,
            "INITIAL_STOP_DISTANCE_PIPS": initial_stop_pips,
            "INITIAL_RISK_DOLLARS_APPROX": initial_risk_dollars,
            "NET_PNL_R_APPROX": (
                float(trade["PNL"]) / initial_risk_dollars
                if initial_risk_dollars and np.isfinite(initial_risk_dollars) else np.nan
            ),
            "ENTRY_55_CHANNEL_WIDTH_PIPS": channel_width,
            "ATR_TO_CHANNEL_WIDTH": (
                atr_pips / channel_width
                if pd.notna(atr_pips) and pd.notna(channel_width) and channel_width != 0
                else np.nan
            ),
            "ENTRY_CLOSE_VS_SMA200": (
                "ABOVE" if pd.notna(entry_bar.get("SMA_200")) and entry_bar["CLOSE"] > entry_bar["SMA_200"]
                else "BELOW" if pd.notna(entry_bar.get("SMA_200"))
                else "NOT_AVAILABLE"
            ),
            "ATR_PERCENTILE_252": entry_bar.get("ATR_PERCENTILE_252", np.nan),
        })
        records.append(row)

    result = pd.DataFrame(records)
    result["EXIT_YEAR"] = result["EXIT_DATE"].dt.year
    result["WIN_LOSS"] = np.select(
        [result["PNL"] > 0, result["PNL"] < 0],
        ["WIN", "LOSS"],
        default="FLAT",
    )
    return result


def performance_table(df, group_col):
    rows = []
    for key, group in df.groupby(group_col, dropna=False):
        wins = group.loc[group["PNL"] > 0, "PNL"]
        losses = group.loc[group["PNL"] < 0, "PNL"]
        gross_profit = wins.sum()
        gross_loss_abs = abs(losses.sum())
        pf = gross_profit / gross_loss_abs if gross_loss_abs > 0 else np.nan
        rows.append({
            group_col: key,
            "TRADES": len(group),
            "WINS": int((group["PNL"] > 0).sum()),
            "LOSSES": int((group["PNL"] < 0).sum()),
            "WIN_RATE_PCT": (group["PNL"] > 0).mean() * 100,
            "NET_PNL": group["PNL"].sum(),
            "AVG_PNL": group["PNL"].mean(),
            "PROFIT_FACTOR": pf,
            "AVG_HOLDING_BARS": group["TRADING_BARS_HELD"].mean(),
            "AVG_MFE_PIPS": group["MFE_PIPS"].mean(),
            "AVG_MAE_PIPS": group["MAE_PIPS"].mean(),
            "AVG_ENTRY_ATR_PIPS": group["ENTRY_ATR_PIPS"].mean(),
        })
    return pd.DataFrame(rows)


def make_buckets(df, source_col, bucket_col, labels=4):
    valid = df[source_col].dropna()
    if valid.nunique() < 2:
        df[bucket_col] = "INSUFFICIENT_DATA"
        return df
    q = min(labels, valid.nunique())
    try:
        df[bucket_col] = pd.qcut(df[source_col], q=q, duplicates="drop").astype(str)
    except ValueError:
        df[bucket_col] = "BUCKET_ERROR"
    df[bucket_col] = df[bucket_col].replace("nan", "NOT_AVAILABLE")
    return df


def money(value):
    return f"${value:,.2f}"


def write_report(out_dir, trades, equity, streaks, prices):
    wins = trades.loc[trades["PNL"] > 0, "PNL"]
    losses = trades.loc[trades["PNL"] < 0, "PNL"]
    gross_profit = wins.sum()
    gross_loss = abs(losses.sum())
    pf = gross_profit / gross_loss if gross_loss else np.nan

    max_loss_streak = (
        int(streaks.loc[streaks["TYPE"] == "LOSS", "LENGTH"].max())
        if not streaks.empty and (streaks["TYPE"] == "LOSS").any() else 0
    )
    max_win_streak = (
        int(streaks.loc[streaks["TYPE"] == "WIN", "LENGTH"].max())
        if not streaks.empty and (streaks["TYPE"] == "WIN").any() else 0
    )

    equity = equity.sort_values("DATE").copy()
    equity["RUNNING_PEAK"] = equity["EQUITY"].cummax()
    equity["DRAWDOWN"] = equity["EQUITY"] - equity["RUNNING_PEAK"]
    equity["DRAWDOWN_PCT"] = equity["DRAWDOWN"] / equity["RUNNING_PEAK"] * 100
    max_dd = equity["DRAWDOWN"].min()
    max_dd_pct = equity["DRAWDOWN_PCT"].min()

    exit_stats = performance_table(trades, "EXIT_REASON")
    direction_stats = performance_table(trades, "DIRECTION")
    year_stats = performance_table(trades, "EXIT_YEAR")

    lines = [
        "TURTLE SYSTEM V2 - DIAGNOSTICS REPORT",
        "=" * 48,
        f"Price candles: {len(prices):,}",
        f"Price date range: {prices['DATE'].min().date()} to {prices['DATE'].max().date()}",
        f"Completed trades analysed: {len(trades)}",
        "",
        "OVERALL TRADE PERFORMANCE",
        "-" * 48,
        f"Wins: {len(wins)}",
        f"Losses: {len(losses)}",
        f"Win rate: {(len(wins) / len(trades) * 100):.2f}%" if len(trades) else "Win rate: N/A",
        f"Net P&L: {money(trades['PNL'].sum())}",
        f"Gross profit: {money(gross_profit)}",
        f"Gross loss: {money(gross_loss)}",
        f"Profit factor: {pf:.3f}" if np.isfinite(pf) else "Profit factor: N/A",
        f"Average trade P&L: {money(trades['PNL'].mean())}",
        f"Average holding bars: {trades['TRADING_BARS_HELD'].mean():.2f}",
        f"Average MFE: {trades['MFE_PIPS'].mean():.1f} pips",
        f"Average MAE: {trades['MAE_PIPS'].mean():.1f} pips",
        f"Maximum consecutive losing trades: {max_loss_streak}",
        f"Maximum consecutive winning trades: {max_win_streak}",
        "",
        "EQUITY DRAWDOWN (DAILY CLOSE MARK-TO-MARKET)",
        "-" * 48,
        f"Maximum drawdown: {money(max_dd)}",
        f"Maximum drawdown percentage: {max_dd_pct:.2f}%",
        "",
        "PERFORMANCE BY DIRECTION",
        "-" * 48,
        direction_stats.to_string(index=False) if not direction_stats.empty else "No data",
        "",
        "PERFORMANCE BY EXIT REASON",
        "-" * 48,
        exit_stats.to_string(index=False) if not exit_stats.empty else "No data",
        "",
        "PERFORMANCE BY EXIT YEAR",
        "-" * 48,
        year_stats.to_string(index=False) if not year_stats.empty else "No data",
        "",
        "IMPORTANT INTERPRETATION LIMITS",
        "-" * 48,
        "1. MFE/MAE use daily HIGH/LOW from entry date through exit date, inclusive.",
        "2. Daily OHLC cannot reveal the intraday order of the high and low.",
        "3. Entry-day MFE/MAE can be overstated if the extreme occurred before the entry fill.",
        "4. This report diagnoses the existing trade list; it does not retest or optimize the strategy.",
        "5. The approximate R values use 2 x entry ATR as initial stop distance.",
        "6. Results remain dependent on the original backtest's execution and cost assumptions.",
    ]

    (out_dir / "TURTLE_DIAGNOSTICS_REPORT.txt").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    return exit_stats, direction_stats, year_stats


def main():
    root = find_project_root()
    out_dir = root / "05_Backtest_Results" / "TURTLE_DIAGNOSTICS"
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Loading existing EUR/USD data and V2 trade history...")
    prices, trades, equity = load_inputs(root)

    print("Calculating ATR and prior-day Turtle channels...")
    prices = add_indicators(prices)

    print("Measuring trade duration, MFE, MAE and entry conditions...")
    diagnostics = enrich_trades(prices, trades)

    print("Calculating losing/winning streaks and grouped statistics...")
    streaks = get_streaks(diagnostics)

    # Add ATR quartile groups for exploratory comparisons.
    diagnostics = make_buckets(
        diagnostics, "ENTRY_ATR_PIPS", "ENTRY_ATR_BUCKET", labels=4
    )
    atr_bucket_stats = performance_table(diagnostics, "ENTRY_ATR_BUCKET")

    # Save detailed diagnostic files.
    diagnostics.to_csv(out_dir / "TURTLE_TRADE_DIAGNOSTICS.csv", index=False)
    streaks.to_csv(out_dir / "TURTLE_WIN_LOSS_STREAKS.csv", index=False)
    performance_table(diagnostics, "DIRECTION").to_csv(
        out_dir / "TURTLE_BY_DIRECTION.csv", index=False
    )
    performance_table(diagnostics, "EXIT_REASON").to_csv(
        out_dir / "TURTLE_BY_EXIT_REASON.csv", index=False
    )
    performance_table(diagnostics, "EXIT_YEAR").to_csv(
        out_dir / "TURTLE_BY_YEAR.csv", index=False
    )
    atr_bucket_stats.to_csv(
        out_dir / "TURTLE_BY_ENTRY_ATR_BUCKET.csv", index=False
    )

    exit_stats, direction_stats, year_stats = write_report(
        out_dir, diagnostics, equity, streaks, prices
    )

    print("\nDIAGNOSTICS COMPLETE")
    print(f"Output folder: {out_dir}")
    print("\nOverall:")
    print(f"  Trades analysed: {len(diagnostics)}")
    print(f"  Net P&L: ${diagnostics['PNL'].sum():,.2f}")
    print(f"  Average MFE: {diagnostics['MFE_PIPS'].mean():.1f} pips")
    print(f"  Average MAE: {diagnostics['MAE_PIPS'].mean():.1f} pips")
    print("\nFiles created:")
    for file in sorted(out_dir.glob("*")):
        print(f"  {file.name}")
    print("\nOpen TURTLE_DIAGNOSTICS_REPORT.txt first.")
    print("Then inspect TURTLE_TRADE_DIAGNOSTICS.csv for trade-by-trade detail.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nERROR: {exc}")
        sys.exit(1)
