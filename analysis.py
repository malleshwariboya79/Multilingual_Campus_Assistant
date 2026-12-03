"""Summarises the user study: time, accuracy and satisfaction by method."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

LOG = Path("logs/interactions.jsonl")
CONVENTIONAL = Path("logs/conventional.csv")   # filled in by hand during the study

rows = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
df = pd.DataFrame(rows)[["participant", "mode", "latency_s", "correct", "rating"]]

# Add the conventional-source results (time per task, recorded with a stopwatch)
if CONVENTIONAL.exists():
    conv = pd.read_csv(CONVENTIONAL)   # columns: participant, time_s, correct, rating
    conv = conv.assign(mode="conventional", latency_s=conv["time_s"])
    df = pd.concat([df, conv[["participant", "mode", "latency_s", "correct", "rating"]]],
                   ignore_index=True)

df["is_correct"] = df["correct"].eq("Yes")

summary = df.groupby("mode").agg(
    tasks=("mode", "count"),
    participants=("participant", "nunique"),
    avg_time_s=("latency_s", "mean"),
    accuracy_pct=("is_correct", "mean"),
    avg_rating=("rating", "mean"),
).round(2)
summary["accuracy_pct"] = (summary["accuracy_pct"] * 100).round(1)

print(summary)
summary.to_csv("logs/summary_by_method.csv")

summary["avg_time_s"].plot.bar(title="Average time per task (seconds)", rot=0)
plt.tight_layout()
plt.savefig("logs/time_by_method.png")
print("Saved logs/summary_by_method.csv and logs/time_by_method.png")