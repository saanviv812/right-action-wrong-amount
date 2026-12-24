"""Reproduce the starting numbers for Project 1. Run: python check_scores.py"""
import csv
from pathlib import Path

rows = list(csv.DictReader(open(Path(__file__).with_name("published_scores.csv"))))
for model in ("Qwen 3.8 Max", "Claude Opus 5"):
    tries = [[int(r[f"{model} try {i}"]) for i in range(1, 5)] for r in rows]
    print(f"{model}: {len(tries)} requests, "
          f"{sum(t[0] for t in tries)} solved on the first try, "
          f"{sum(sum(t) == 4 for t in tries)} on all four, "
          f"{sum(sum(t) == 0 for t in tries)} never")
