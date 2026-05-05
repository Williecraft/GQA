#!/usr/bin/env python3
"""CLI: 訓練 TWIG 模型

用法:
    python scripts/train.py
    python scripts/train.py --epochs 50 --lr 0.001
    python scripts/train.py --device cpu
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import Settings
from src.model.trainer import Trainer


def main():
    parser = argparse.ArgumentParser(description="訓練 TWIG GNN 模型")
    parser.add_argument("--device", default="cuda", help="運算裝置")
    parser.add_argument("--dataset", default="datagov", help="資料集名稱")
    parser.add_argument("--epochs", type=int, default=30, help="訓練回合數")
    parser.add_argument("--lr", type=float, default=5.5e-4, help="學習率")
    parser.add_argument("--batch-size", type=int, default=128, help="批次大小")
    parser.add_argument("--chunk-size", type=int, default=1024, help="計算 query×table 分數矩陣的分塊大小，OOM 時調小")
    parser.add_argument("--hidden-channels", type=int, default=768, help="GraphSAGE 隱藏維度，OOM 時調小（如 384/256）")
    parser.add_argument("--patience", type=int, default=10, help="Early stopping 耐心值")
    args = parser.parse_args()

    cfg = Settings(
        device=args.device,
        dataset=args.dataset,
        num_epochs=args.epochs,
        learning_rate=args.lr,
        batch_size=args.batch_size,
        chunk_size=args.chunk_size,
        hidden_channels=args.hidden_channels,
        early_stopping_patience=args.patience,
    )

    trainer = Trainer(cfg)
    save_path = trainer.train()

    if save_path:
        print(f"\n訓練完成！模型儲存於: {save_path}")
    else:
        print("\n訓練失敗")


if __name__ == "__main__":
    main()
