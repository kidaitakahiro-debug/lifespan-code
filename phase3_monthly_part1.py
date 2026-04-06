# coding: utf-8
import os
import pandas as pd
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import Dict, Tuple
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.chart import BarChart, LineChart, Reference

# ==== パス設定 ====
CUSTOMER_INFO_PATH = r"C:\lifespan\customer_info\customer_info.xlsx"
CUSTOMER_DATA_DIR = r"C:\lifespan\customer_data"
REPORT_DIR = r"C:\lifespaneport"
LOG_DIR = r"C:\lifespan\log"

os.makedirs(REPORT_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)


# ============================================================
# 修復スコア計算コード
# ============================================================

@dataclass
class RepairFactorConfig:
    """1つの因子に対する設定"""
    ideal: float
    min_value: float
    max_value: float
    higher_is_better: bool
    weight: float


def value_to_score(value: float, cfg: RepairFactorConfig) -> float:
    """実測値 → スコア(0〜100) に変換"""
    v = value

    if cfg.higher_is_better:
        if v <= cfg.min_value:
            return 0.0
        if v >= cfg.ideal:
            return 100.0
        return (v - cfg.min_value) / (cfg.ideal - cfg.min_value) * 100.0
    else:
        if v <= cfg.ideal:
            return 100.0
        if v >= cfg.max_value:
            return 0.0
        return (cfg.max_value - v) / (cfg.max_value - cfg.ideal) * 100.0


@dataclass
class RepairScoreConfig:
    """修復スコアを構成する因子セット"""
    factors: Dict[str, RepairFactorConfig] = field(default_factory=dict)

    def check_weights(self) -> None:
        total_w = sum(f.weight for f in self.factors.values())
        if abs(total_w - 1.0) > 1e-6:
            print(f"[Warning] weight sum = {total_w:.4f} (≠ 1.0)")


def compute_repair_score(
    values: Dict[str, float],
    cfg: RepairScoreConfig
) -> Tuple[float, Dict[str, float]]:
    """修復スコア(0〜100)を計算"""
    factor_scores: Dict[str, float] = {}
    total_score = 0.0

    for name, fcfg in cfg.factors.items():
        if name not in values:
            raise ValueError(f"Missing value for factor '"'{name}"'")

        s = value_to_score(values[name], fcfg)
        factor_scores[name] = s
        total_score += s * fcfg.weight

    return total_score, factor_scores
