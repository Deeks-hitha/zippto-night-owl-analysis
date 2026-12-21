from pathlib import Path
import pandas as pd

raw_dir = Path("data/raw")
for f in sorted(raw_dir.glob("*.csv")):
    df = pd.read_csv(f)
    print(f"\n=== {f.name} | shape={df.shape} ===")
    print("columns:", list(df.columns))
    print(df.head(2).to_string())
