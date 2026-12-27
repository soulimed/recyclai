#!/usr/bin/env python3
"""Validate YOLO dataset layout and print statistics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.modules.vision.dataset import dataset_statistics, ensure_dataset_layout, split_dataset, validate_dataset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="../data/vision")
    parser.add_argument("--split", action="store_true", help="Split flat images/labels into train/val/test")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    root = Path(args.root)
    ensure_dataset_layout(root)
    if args.split:
        print(json.dumps(split_dataset(root, seed=args.seed), indent=2))
    print(json.dumps(validate_dataset(root), indent=2))
    print(json.dumps(dataset_statistics(root), indent=2))


if __name__ == "__main__":
    main()
