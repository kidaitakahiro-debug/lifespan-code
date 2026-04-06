# -*- coding: utf-8 -*-
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import Dict, Tuple

# 日本語フォント設定
matplotlib.rcParams['font.family'] = ['MS Gothic', 'Yu Gothic', 'Meiryo', 'sans-serif']
matplotlib.rcParams['axes.unicode_minus'] = False

# ==== パス設定 ====
CUSTOMER_INFO_PATH = r"C:\lifespan\customer_info\customer_info.xlsx"
CUSTOMER_DATA_DIR = r"C:\lifespan\customer_data"
ESTIMATED_DATA_DIR = r"C:\lifespan\Estimated_data"
LOG_DIR = r"C:\lifespan\log"

os.makedirs(ESTIMATED_DATA_DIR, exist_ok=True)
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
            raise ValueError(f"Missing value for factor '{name}'")

        s = value_to_score(values[name], fcfg)
        factor_scores[name] = s
        total_score += s * fcfg.weight

    return total_score, factor_scores


# ==== 脳修復スコア設定 ====
brain_sleep_factor = RepairFactorConfig(
    ideal=180.0,
    min_value=60.0,
    max_value=240.0,
    higher_is_better=True,
    weight=0.50
)

brain_ans_factor = RepairFactorConfig(
    ideal=40.0,
    min_value=10.0,
    max_value=80.0,
    higher_is_better=True,
    weight=0.30
)

brain_cns_calm_factor = RepairFactorConfig(
    ideal=50.0,
    min_value=40.0,
    max_value=80.0,
    higher_is_better=False,
    weight=0.20
)

brain_repair_config = RepairScoreConfig(
    factors={
        "sleep": brain_sleep_factor,
        "ans": brain_ans_factor,
        "cns_calm": brain_cns_calm_factor,
    }
)

# ==== 心血管修復スコア設定 ====
cardiac_hr_factor = RepairFactorConfig(
    ideal=52.0,
    min_value=45.0,
    max_value=80.0,
    higher_is_better=False,
    weight=0.40
)

cardiac_hrv_factor = RepairFactorConfig(
    ideal=35.0,
    min_value=10.0,
    max_value=70.0,
    higher_is_better=True,
    weight=0.35
)

cardiac_bp_dip_factor = RepairFactorConfig(
    ideal=15.0,
    min_value=0.0,
    max_value=25.0,
    higher_is_better=True,
    weight=0.25
)

cardiac_repair_config = RepairScoreConfig(
    factors={
        "hr": cardiac_hr_factor,
        "hrv": cardiac_hrv_factor,
        "bp_dip": cardiac_bp_dip_factor,
    }
)


# ============================================================
# 推定年齢計算コード
# ============================================================

@dataclass
class DomainAgeConfig:
    """1つのドメイン（brain / body / ans / cv）の設定"""
    max_shift_years: float
    weight: float


@dataclass
class EstimatedAgeConfig:
    """4ドメインの設定"""
    domains: Dict[str, DomainAgeConfig]

    def check_weights(self) -> None:
        w_sum = sum(d.weight for d in self.domains.values())
        if abs(w_sum - 1.0) > 1e-6:
            print(f"[Warning] weight sum = {w_sum:.4f} (≠ 1.0)")


def score_to_delta_age(score: float, max_shift_years: float) -> float:
    """スコア(0〜100) → ΔAge(歳)"""
    s = max(0.0, min(100.0, score))
    s_norm = (s - 50.0) / 50.0
    delta_age = - s_norm * max_shift_years
    return delta_age


def compute_domain_age(
    chronological_age: float,
    score: float,
    cfg: DomainAgeConfig
) -> float:
    """1ドメインのスコアから推定年齢を計算"""
    delta = score_to_delta_age(score, cfg.max_shift_years)
    return chronological_age + delta


def compute_estimated_age_from_scores(
    chronological_age: float,
    brain_score: float,
    body_score: float,
    ans_score: float,
    cv_score: float,
    cfg: EstimatedAgeConfig = None
) -> Dict[str, float]:
    """4つのスコア(0〜100)から推定年齢を計算"""
    if cfg is None:
        cfg = EstimatedAgeConfig(
            domains={
                "brain": DomainAgeConfig(max_shift_years=15.0, weight=0.30),
                "body":  DomainAgeConfig(max_shift_years=15.0, weight=0.30),
                "ans":   DomainAgeConfig(max_shift_years=15.0, weight=0.20),
                "cv":    DomainAgeConfig(max_shift_years=15.0, weight=0.20),
            }
        )
    cfg.check_weights()

    brain_age = compute_domain_age(chronological_age, brain_score, cfg.domains["brain"])
    body_age  = compute_domain_age(chronological_age, body_score,  cfg.domains["body"])
    ans_age   = compute_domain_age(chronological_age, ans_score,   cfg.domains["ans"])
    cv_age    = compute_domain_age(chronological_age, cv_score,    cfg.domains["cv"])

    w = cfg.domains
    estimated_age = (
        brain_age * w["brain"].weight
        + body_age * w["body"].weight
        + ans_age  * w["ans"].weight
        + cv_age   * w["cv"].weight
    )

    return {
        "chronological_age": chronological_age,
        "brain_age":         brain_age,
        "body_age":          body_age,
        "ans_age":           ans_age,
        "cv_age":            cv_age,
        "estimated_age":     estimated_age,
        "delta_age_total":   estimated_age - chronological_age,
        "delta_brain":       brain_age - chronological_age,
        "delta_body":        body_age  - chronological_age,
        "delta_ans":         ans_age   - chronological_age,
        "delta_cv":          cv_age    - chronological_age,
    }


# ============================================================
# 身体年齢計算コード
# ============================================================

def _linear_penalty(value: float, ideal: float, worst: float, higher_is_worse: bool) -> float:
    """線形ペナルティ計算 (0.0〜1.0)"""
    if higher_is_worse:
        if value <= ideal:
            return 0.0
        if value >= worst:
            return 1.0
        return (value - ideal) / (worst - ideal)
    else:
        if value >= ideal:
            return 0.0
        if value <= worst:
            return 1.0
        return (ideal - value) / (ideal - worst)


def compute_body_age_minatomirai(
    body_fat_pct: float,
    skeletal_muscle_pct: float,
    basal_metabolic_rate: float,
    visceral_fat_level: float
) -> float:
    """みなとみらい身体機能年齢モデル

    Returns:
        body_age: 身体年齢 (15〜75歳の範囲)
    """
    # ペナルティ計算
    p_fat = _linear_penalty(body_fat_pct, ideal=15.0, worst=35.0, higher_is_worse=True)
    p_muscle = _linear_penalty(skeletal_muscle_pct, ideal=40.0, worst=25.0, higher_is_worse=False)
    p_bmr = _linear_penalty(basal_metabolic_rate, ideal=1600.0, worst=1100.0, higher_is_worse=False)
    p_visceral = _linear_penalty(visceral_fat_level, ideal=5.0, worst=15.0, higher_is_worse=True)

    # 加重平均ペナルティ
    P = (p_fat * 0.30 + p_muscle * 0.30 + p_bmr * 0.25 + p_visceral * 0.15)

    # 身体年齢計算
    body_age = 45.0 + P * 30.0

    # 範囲制限
    return max(15.0, min(75.0, body_age))


def body_age_to_score(body_age: float) -> float:
    """身体年齢 → スコア(0〜100)に変換

    15歳 = 100点
    45歳 = 50点
    75歳 = 0点
    """
    if body_age <= 15.0:
        return 100.0
    if body_age >= 75.0:
        return 0.0

    # 線形変換
    return 100.0 - ((body_age - 15.0) / (75.0 - 15.0)) * 100.0


# ============================================================
# 認知年齢計算コード
# ============================================================

def compute_cognitive_age(
    chronological_age: float,
    sleep_score: float,
    ans_score: float,
    cardiac_score: float
) -> float:
    """認知年齢計算

    3因子モデル: 睡眠、自律神経、心血管
    ±20年シフト
    """
    # 3因子の加重平均スコア
    cognitive_score = (
        sleep_score * 0.40 +
        ans_score * 0.35 +
        cardiac_score * 0.25
    )

    # スコア → Δ年齢変換 (±20年)
    max_shift = 20.0
    s_norm = (cognitive_score - 50.0) / 50.0
    delta_age = -s_norm * max_shift

    cognitive_age = chronological_age + delta_age

    return cognitive_age


# ============================================================
# グラフ生成コード
# ============================================================

def create_score_table(scores_dict, date_str, save_path):
    """スコアテーブル画像を生成

    Args:
        scores_dict: スコア辞書 {"睡眠スコア": 99, "SpO2スコア": 96, ...}
        date_str: 日付文字列
        save_path: 保存先パス
    """
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.axis('tight')
    ax.axis('off')

    # タイトル
    fig.suptitle(f'みなとみらいクリニックスコア\n({date_str})',
                 fontsize=16, fontweight='bold', y=0.98)

    # テーブルデータ
    table_data = []
    for key, value in scores_dict.items():
        comment = ""
        if "睡眠" in key:
            comment = "VINSTA Sleep Score"
        elif "SpO2" in key:
            comment = "Mean SpO2 / ODI3"
        elif "HRV" in key:
            comment = "SDNN / rMSSD"
        elif "呼吸" in key:
            comment = "Respiratory rate pattern"
        elif "ストレス" in key:
            comment = "rMSSD・LF/HFバランス"
        elif "概日" in key:
            comment = "Skin temperature rhythm"

        table_data.append([key, f"{value:.0f}" if isinstance(value, (int, float)) else str(value), comment])

    # テーブル作成
    table = ax.table(cellText=table_data,
                     colLabels=['項目', 'スコア (0-100)', 'コメント'],
                     cellLoc='left',
                     loc='center',
                     colWidths=[0.3, 0.2, 0.5])

    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1, 2)

    # ヘッダー行のスタイル
    for i in range(3):
        table[(0, i)].set_facecolor('#4472C4')
        table[(0, i)].set_text_props(weight='bold', color='white')

    # データ行のスタイル（交互に色を変える）
    for i in range(1, len(table_data) + 1):
        for j in range(3):
            if i % 2 == 0:
                table[(i, j)].set_facecolor('#D9E1F2')
            else:
                table[(i, j)].set_facecolor('#E7E6E6')

    plt.tight_layout()
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    plt.close()


def create_age_table(age_dict, date_str, save_path):
    """推定年齢テーブル画像を生成

    Args:
        age_dict: 年齢辞書 {"脳年齢": 53, "身体年齢": 46, ...}
        date_str: 日付文字列
        save_path: 保存先パス
    """
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.axis('tight')
    ax.axis('off')

    # タイトル
    fig.suptitle(f'推定年齢 ({date_str})',
                 fontsize=16, fontweight='bold', y=0.98)

    # テーブルデータ
    table_data = []
    for key, value in age_dict.items():
        calc_method = ""
        if "脳年齢" in key:
            calc_method = "N3 + REM 睡眠時間"
        elif "身体年齢" in key:
            calc_method = "みなとみらい身体機能年齢モデル"
        elif "自律神経" in key:
            calc_method = "rMSSD ベース"
        elif "心血管" in key:
            calc_method = "平均夜間心拍数"

        table_data.append([key, f"{value:.0f}" if isinstance(value, (int, float)) else str(value), calc_method])

    # テーブル作成
    table = ax.table(cellText=table_data,
                     colLabels=['指標', '推定年齢（歳）', '算出根拠'],
                     cellLoc='left',
                     loc='center',
                     colWidths=[0.3, 0.2, 0.5])

    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1, 2.5)

    # ヘッダー行のスタイル
    for i in range(3):
        table[(0, i)].set_facecolor('#4472C4')
        table[(0, i)].set_text_props(weight='bold', color='white')

    # データ行のスタイル
    for i in range(1, len(table_data) + 1):
        for j in range(3):
            if i % 2 == 0:
                table[(i, j)].set_facecolor('#D9E1F2')
            else:
                table[(i, j)].set_facecolor('#E7E6E6')

    plt.tight_layout()
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    plt.close()


def compute_survival_curve(estimated_age, chronological_age, k=0.15, uncertainty_years=15):
    """生存確率曲線を計算（ロジスティック回帰）

    Args:
        estimated_age: 推定年齢（50%生存の変曲点）
        chronological_age: 現在の年齢（100%生存まで）
        k: 曲線の傾き（デフォルト0.15）
        uncertainty_years: 信頼区間の幅（±年数、デフォルト15）

    Returns:
        ages: 年齢配列
        survival_probs: 生存確率配列
        survival_probs_lower: 下限曲線（-uncertainty_years）
        survival_probs_upper: 上限曲線（+uncertainty_years）
        p50: 50%生存年齢（= estimated_age）
        p110: 110歳での生存確率
        p120: 120歳での生存確率
    """
    # 年齢範囲: 現在の年齢-10歳 から 130歳まで
    start_age = max(0, chronological_age - 10)
    ages = np.linspace(start_age, 130, 300)

    # ロジスティック曲線: S(x) = 1 / (1 + exp(k * (x - x0)))
    # x0 = estimated_age（50%生存の変曲点）
    survival_probs = 1.0 / (1.0 + np.exp(k * (ages - estimated_age)))

    # 信頼区間の幅を計算（変曲点で最大、両端で0に収束）
    # ガウス関数を使用: uncertainty(x) = max_uncertainty * exp(-((x - x0) / sigma)^2)
    sigma = 25.0  # 収束の速さを調整するパラメータ
    uncertainty_factor = np.exp(-((ages - estimated_age) / sigma) ** 2)

    # 各年齢での不確実性幅
    uncertainty_at_age = uncertainty_years * uncertainty_factor

    # 上限・下限曲線を計算（メイン曲線から±uncertainty_at_ageだけシフト）
    survival_probs_upper = 1.0 / (1.0 + np.exp(k * (ages - (estimated_age + uncertainty_at_age))))
    survival_probs_lower = 1.0 / (1.0 + np.exp(k * (ages - (estimated_age - uncertainty_at_age))))

    # 現在の年齢までは100%に補正
    survival_probs[ages <= chronological_age] = 1.0
    survival_probs_upper[ages <= chronological_age] = 1.0
    survival_probs_lower[ages <= chronological_age] = 1.0

    # P50は推定年齢
    p50 = estimated_age

    # P110, P120を計算
    p110 = 1.0 / (1.0 + np.exp(k * (110 - estimated_age)))
    p120 = 1.0 / (1.0 + np.exp(k * (120 - estimated_age)))

    return ages, survival_probs, survival_probs_lower, survival_probs_upper, p50, p110, p120


def create_lifespan_curve(estimated_age, chronological_age, date_str, save_path, k=0.15):
    """Lifespan Curve画像を生成

    Args:
        estimated_age: 推定年齢（50%生存の変曲点）
        chronological_age: 実年齢
        date_str: 日付文字列
        save_path: 保存先パス
        k: 曲線の傾き（デフォルト0.15）
    """
    ages, survival_probs, survival_probs_lower, survival_probs_upper, p50, p110, p120 = compute_survival_curve(
        estimated_age, chronological_age, k, uncertainty_years=15
    )

    fig, ax = plt.subplots(figsize=(10, 6))

    # タイトル
    ax.set_title(f'Estimated Lifespan Curve ({date_str})', fontsize=14, fontweight='bold')

    # 信頼区間の塗りつぶし
    # マイナスエリア（実線より下）を薄い水色に
    ax.fill_between(ages, survival_probs_lower, survival_probs,
                     alpha=0.3, color='#ADD8E6', label='Uncertainty (-15y)')

    # プラスエリア（実線より上）を薄いピンク+肌色に
    ax.fill_between(ages, survival_probs, survival_probs_upper,
                     alpha=0.3, color='#FFD7BE', label='Uncertainty (+15y)')

    # 信頼区間の境界線（点線）
    ax.plot(ages, survival_probs_lower, color='#4682B4', linewidth=1.5, linestyle='--', alpha=0.7)
    ax.plot(ages, survival_probs_upper, color='#FF8C69', linewidth=1.5, linestyle='--', alpha=0.7)

    # メイン曲線描画（実線）
    ax.plot(ages, survival_probs, color='#FF8C00', linewidth=2.5, label='Estimated Survival')

    # 現在の年齢マーカー
    ax.axvline(x=chronological_age, color='#4169E1', linestyle='-', linewidth=2, alpha=0.7,
               label=f'Current Age: {chronological_age:.0f}')

    # P50（推定年齢）の垂直線
    ax.axvline(x=p50, color='#FF8C00', linestyle='--', linewidth=1.5, label=f'P50: {p50:.1f} y')
    ax.axhline(y=0.5, color='#FF8C00', linestyle='--', linewidth=1.5, alpha=0.5)

    # P50の年齢を横軸に表記
    ax.text(p50, -0.08, f'{p50:.1f}',
            ha='center', fontsize=10, color='#FF8C00', fontweight='bold',
            transform=ax.get_xaxis_transform())

    # 10歳刻みの交点に%表記を追加（実線のみ）
    # 横軸の絶対値での10歳刻み (80, 90, 100, 110, 120, 130)
    for age_point in range(80, 131, 10):
        if age_point <= chronological_age:
            continue  # 現在の年齢以前はスキップ
        # その年齢での生存確率を計算
        prob_at_age = 1.0 / (1.0 + np.exp(k * (age_point - estimated_age)))
        # ポイントをプロット
        ax.plot(age_point, prob_at_age, 'o', color='#FF8C00', markersize=6)
        # パーセント表記
        ax.text(age_point, prob_at_age + 0.03, f'{prob_at_age*100:.1f}%',
                ha='center', fontsize=9, color='#FF8C00', fontweight='bold')

    # テキストボックス（P50, P110, P120）
    textstr = f'P50 = {p50:.1f} y\nP110 = {p110*100:.1f}%\nP120 = {p120*100:.1f}%'
    props = dict(boxstyle='round', facecolor='white', alpha=0.8)
    ax.text(0.95, 0.95, textstr, transform=ax.transAxes, fontsize=11,
            verticalalignment='top', horizontalalignment='right', bbox=props)

    # 軸設定
    ax.set_xlabel('Age (years)', fontsize=12)
    ax.set_ylabel('Survival probability (%)', fontsize=12)
    start_age = max(0, chronological_age - 10)
    ax.set_xlim(start_age, 130)
    ax.set_ylim(0, 1.05)

    # Y軸を%表記に変更
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda y, _: f'{int(y*100)}%'))

    ax.grid(True, alpha=0.3)
    ax.legend(loc='upper right', fontsize=9)

    plt.tight_layout()
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    plt.close()


def create_cognitive_function_graph(cognitive_age, chronological_age, date_str, save_path):
    """Cognitive Function確率グラフを生成（仮実装）

    Args:
        cognitive_age: 認知年齢
        chronological_age: 実年齢
        date_str: 日付文字列
        save_path: 保存先パス

    Note:
        確率計算ロジックは後日実装予定
    """
    # 仮の確率値（後で実装）
    probs = {
        'Normal': 72.0,
        'Subtle Change': 18.0,
        'MCI': 7.0,
        'Dementia': 3.0
    }

    fig, ax = plt.subplots(figsize=(10, 6))

    # タイトル
    ax.set_title(f'Estimated Cognitive Function ({date_str})', fontsize=14, fontweight='bold')

    # 棒グラフ
    categories = list(probs.keys())
    values = list(probs.values())
    colors = ['#90EE90', '#FFFF99', '#FFA07A', '#FFB6C1']

    bars = ax.bar(categories, values, color=colors, edgecolor='black', linewidth=1)

    # パーセンテージラベル
    for bar, val in zip(bars, values):
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'{val:.0f}%', ha='center', va='bottom', fontsize=11, fontweight='bold')

    # 軸設定
    ax.set_ylabel('Probability (%)', fontsize=12)
    ax.set_ylim(0, 85)
    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    plt.close()


# ============================================================
# ユーティリティ関数
# ============================================================

def hhmm_to_minutes(time_str):
    """hh:mm → 分数に変換"""
    try:
        if pd.isna(time_str) or time_str == "":
            return None
        h, m = map(int, str(time_str).split(":"))
        return h * 60 + m
    except:
        return None


def calculate_age(birthdate_str, reference_date=None):
    """生年月日から年齢を計算"""
    try:
        if pd.isna(birthdate_str):
            return None
        birthdate = pd.to_datetime(birthdate_str)
        if reference_date is None:
            reference_date = datetime.now()
        age = reference_date.year - birthdate.year
        if (reference_date.month, reference_date.day) < (birthdate.month, birthdate.day):
            age -= 1
        return age
    except:
        return None


# ============================================================
# データ読み込み
# ============================================================

def load_customer_info():
    """顧客情報を読み込み"""
    df = pd.read_excel(CUSTOMER_INFO_PATH, dtype=str)
    return df


def find_monthly_file(customer_id, target_period):
    """顧客IDと対象月からファイルを検索"""
    monthly_dir = os.path.join(CUSTOMER_DATA_DIR, customer_id, "monthly")
    if not os.path.exists(monthly_dir):
        return None

    for fname in os.listdir(monthly_dir):
        if fname.startswith("~$"):
            continue
        if fname.endswith(".xlsx") and fname.startswith(customer_id) and target_period in fname:
            return os.path.join(monthly_dir, fname)
    return None


def extract_data_from_excel(file_path):
    """Excelファイルから生データと統計情報を抽出"""
    try:
        df_raw = pd.read_excel(file_path, sheet_name="Sheet1")
        df_stats = pd.read_excel(file_path, sheet_name="統計情報", index_col=0)
        return df_raw, df_stats
    except Exception as e:
        print(f"エラー: {file_path} の読み込みに失敗 - {e}")
        return None, None


def compute_average_from_raw(df, column_name, is_time_format=False):
    """生データから平均値を計算"""
    if column_name not in df.columns:
        return None

    try:
        if is_time_format:
            values = df[column_name].apply(hhmm_to_minutes).dropna()
            if len(values) == 0:
                return None
            return values.mean()
        else:
            values = pd.to_numeric(df[column_name], errors='coerce').dropna()
            if len(values) == 0:
                return None
            return values.mean()
    except:
        return None


def get_stat_value(df_stats, column_name):
    """統計情報シートから平均値を取得"""
    try:
        if column_name in df_stats.index:
            val = df_stats.loc[column_name, "平均"]
            if isinstance(val, str) and ":" in val:
                return hhmm_to_minutes(val)
            return float(val) if not pd.isna(val) else None
        return None
    except:
        return None


def get_omron_body_age(df, use_stats=False):
    """オムロン体年齢を取得

    Args:
        df: DataFrameまたは統計情報DataFrame
        use_stats: Trueの場合は統計情報シートから取得

    Returns:
        body_age: 体年齢の値、存在しない場合はNone
    """
    try:
        if use_stats:
            # 統計情報シートから
            if "体年齢" in df.index:
                val = df.loc["体年齢", "平均"]
                return float(val) if not pd.isna(val) else None
        else:
            # 生データから平均
            if "体年齢" in df.columns:
                values = pd.to_numeric(df["体年齢"], errors='coerce').dropna()
                if len(values) > 0:
                    return values.mean()
        return None
    except:
        return None


# ============================================================
# メイン処理
# ============================================================

def process_customer(customer_id, birthdate, target_period, date_range_str):
    """1人の顧客データを処理"""
    log = []

    # ファイル検索
    file_path = find_monthly_file(customer_id, target_period)
    if not file_path:
        log.append(f"スキップ: {customer_id} - ファイルが見つかりません")
        return None, log

    # データ読み込み
    df_raw, df_stats = extract_data_from_excel(file_path)
    if df_raw is None:
        log.append(f"スキップ: {customer_id} - データ読み込みエラー")
        return None, log

    # 年齢計算
    age = calculate_age(birthdate)
    if age is None:
        log.append(f"スキップ: {customer_id} - 年齢計算エラー")
        return None, log

    # === 生データから平均値を計算 ===
    raw_n3 = compute_average_from_raw(df_raw, "N3時間", is_time_format=True)
    raw_rem = compute_average_from_raw(df_raw, "REM時間", is_time_format=True)
    raw_rmssd = compute_average_from_raw(df_raw, "rmssd", is_time_format=False)
    raw_hr = compute_average_from_raw(df_raw, "脈拍平均値", is_time_format=False)
    raw_body_fat = compute_average_from_raw(df_raw, "体脂肪率", is_time_format=False)
    raw_skeletal = compute_average_from_raw(df_raw, "骨格筋率 全身", is_time_format=False)
    raw_bmr = compute_average_from_raw(df_raw, "基礎代謝", is_time_format=False)
    raw_visceral = compute_average_from_raw(df_raw, "内臓脂肪レベル", is_time_format=False)

    # === 統計情報シートから平均値を取得 ===
    stat_n3 = get_stat_value(df_stats, "N3時間")
    stat_rem = get_stat_value(df_stats, "REM時間")
    stat_rmssd = get_stat_value(df_stats, "rmssd")
    stat_hr = get_stat_value(df_stats, "脈拍平均値")
    stat_body_fat = get_stat_value(df_stats, "体脂肪率")
    stat_skeletal = get_stat_value(df_stats, "骨格筋率 全身")
    stat_bmr = get_stat_value(df_stats, "基礎代謝")
    stat_visceral = get_stat_value(df_stats, "内臓脂肪レベル")

    # オムロン体年齢を取得
    omron_age_raw = get_omron_body_age(df_raw, use_stats=False)
    omron_age_stat = get_omron_body_age(df_stats, use_stats=True)

    # 計算結果を格納
    results = {
        "customer_id": customer_id,
        "age": age,
        "date_range": date_range_str,
    }

    # TODO: 夜間血圧dipの計算を後で追加
    # bp_dip = 10.0  # 仮の値（コメントアウト）
    bp_dip = 0.0  # 未実装のためデフォルト値

    # ============================================================
    # パターン1: 生データ平均値 × オムロン体年齢
    # ============================================================
    if all([raw_n3 is not None, raw_rem is not None, raw_rmssd is not None, raw_hr is not None, omron_age_raw is not None]):
        try:
            # 脳修復スコア
            brain_values = {
                "sleep": (raw_n3 or 0) + (raw_rem or 0),
                "ans": raw_rmssd or 0,
                "cns_calm": raw_hr or 0,
            }
            brain_repair, _ = compute_repair_score(brain_values, brain_repair_config)

            # 心血管修復スコア
            cardiac_values = {
                "hr": raw_hr or 0,
                "hrv": raw_rmssd or 0,
                "bp_dip": bp_dip,
            }
            cardiac_repair, _ = compute_repair_score(cardiac_values, cardiac_repair_config)

            # オムロン体年齢 → スコア変換
            body_score = body_age_to_score(omron_age_raw)

            # 認知年齢計算
            cognitive_age = compute_cognitive_age(age, brain_repair, brain_repair, cardiac_repair)

            # 推定年齢計算
            age_result = compute_estimated_age_from_scores(
                chronological_age=age,
                brain_score=brain_repair,
                body_score=body_score,
                ans_score=brain_repair,
                cv_score=cardiac_repair,
            )

            results["p1_brain_repair"] = brain_repair
            results["p1_cardiac_repair"] = cardiac_repair
            results["p1_body_score"] = body_score
            results["p1_omron_age"] = omron_age_raw
            results["p1_cognitive_age"] = cognitive_age
            results["p1_estimated_age"] = age_result["estimated_age"]
            results["p1_delta_age"] = age_result["delta_age_total"]
        except Exception as e:
            log.append(f"パターン1計算エラー: {e}")

    # ============================================================
    # パターン2: 生データ平均値 × みなとみらい体年齢
    # ============================================================
    if all([raw_n3 is not None, raw_rem is not None, raw_rmssd is not None, raw_hr is not None,
            raw_body_fat is not None, raw_skeletal is not None, raw_bmr is not None, raw_visceral is not None]):
        try:
            # 脳修復スコア
            brain_values = {
                "sleep": (raw_n3 or 0) + (raw_rem or 0),
                "ans": raw_rmssd or 0,
                "cns_calm": raw_hr or 0,
            }
            brain_repair, _ = compute_repair_score(brain_values, brain_repair_config)

            # 心血管修復スコア
            cardiac_values = {
                "hr": raw_hr or 0,
                "hrv": raw_rmssd or 0,
                "bp_dip": bp_dip,
            }
            cardiac_repair, _ = compute_repair_score(cardiac_values, cardiac_repair_config)

            # みなとみらい体年齢計算
            minatomirai_age = compute_body_age_minatomirai(
                raw_body_fat, raw_skeletal, raw_bmr, raw_visceral
            )
            body_score = body_age_to_score(minatomirai_age)

            # 認知年齢計算
            cognitive_age = compute_cognitive_age(age, brain_repair, brain_repair, cardiac_repair)

            # 推定年齢計算
            age_result = compute_estimated_age_from_scores(
                chronological_age=age,
                brain_score=brain_repair,
                body_score=body_score,
                ans_score=brain_repair,
                cv_score=cardiac_repair,
            )

            results["p2_brain_repair"] = brain_repair
            results["p2_cardiac_repair"] = cardiac_repair
            results["p2_body_score"] = body_score
            results["p2_minatomirai_age"] = minatomirai_age
            results["p2_cognitive_age"] = cognitive_age
            results["p2_estimated_age"] = age_result["estimated_age"]
            results["p2_delta_age"] = age_result["delta_age_total"]
        except Exception as e:
            log.append(f"パターン2計算エラー: {e}")

    # ============================================================
    # パターン3: 統計情報シート × オムロン体年齢
    # ============================================================
    if all([stat_n3 is not None, stat_rem is not None, stat_rmssd is not None, stat_hr is not None, omron_age_stat is not None]):
        try:
            # 脳修復スコア
            brain_values = {
                "sleep": (stat_n3 or 0) + (stat_rem or 0),
                "ans": stat_rmssd or 0,
                "cns_calm": stat_hr or 0,
            }
            brain_repair, _ = compute_repair_score(brain_values, brain_repair_config)

            # 心血管修復スコア
            cardiac_values = {
                "hr": stat_hr or 0,
                "hrv": stat_rmssd or 0,
                "bp_dip": bp_dip,
            }
            cardiac_repair, _ = compute_repair_score(cardiac_values, cardiac_repair_config)

            # オムロン体年齢 → スコア変換
            body_score = body_age_to_score(omron_age_stat)

            # 認知年齢計算
            cognitive_age = compute_cognitive_age(age, brain_repair, brain_repair, cardiac_repair)

            # 推定年齢計算
            age_result = compute_estimated_age_from_scores(
                chronological_age=age,
                brain_score=brain_repair,
                body_score=body_score,
                ans_score=brain_repair,
                cv_score=cardiac_repair,
            )

            results["p3_brain_repair"] = brain_repair
            results["p3_cardiac_repair"] = cardiac_repair
            results["p3_body_score"] = body_score
            results["p3_omron_age"] = omron_age_stat
            results["p3_cognitive_age"] = cognitive_age
            results["p3_estimated_age"] = age_result["estimated_age"]
            results["p3_delta_age"] = age_result["delta_age_total"]
        except Exception as e:
            log.append(f"パターン3計算エラー: {e}")

    # ============================================================
    # パターン4: 統計情報シート × みなとみらい体年齢
    # ============================================================
    if all([stat_n3 is not None, stat_rem is not None, stat_rmssd is not None, stat_hr is not None,
            stat_body_fat is not None, stat_skeletal is not None, stat_bmr is not None, stat_visceral is not None]):
        try:
            # 脳修復スコア
            brain_values = {
                "sleep": (stat_n3 or 0) + (stat_rem or 0),
                "ans": stat_rmssd or 0,
                "cns_calm": stat_hr or 0,
            }
            brain_repair, _ = compute_repair_score(brain_values, brain_repair_config)

            # 心血管修復スコア
            cardiac_values = {
                "hr": stat_hr or 0,
                "hrv": stat_rmssd or 0,
                "bp_dip": bp_dip,
            }
            cardiac_repair, _ = compute_repair_score(cardiac_values, cardiac_repair_config)

            # みなとみらい体年齢計算
            minatomirai_age = compute_body_age_minatomirai(
                stat_body_fat, stat_skeletal, stat_bmr, stat_visceral
            )
            body_score = body_age_to_score(minatomirai_age)

            # 認知年齢計算
            cognitive_age = compute_cognitive_age(age, brain_repair, brain_repair, cardiac_repair)

            # 推定年齢計算
            age_result = compute_estimated_age_from_scores(
                chronological_age=age,
                brain_score=brain_repair,
                body_score=body_score,
                ans_score=brain_repair,
                cv_score=cardiac_repair,
            )

            results["p4_brain_repair"] = brain_repair
            results["p4_cardiac_repair"] = cardiac_repair
            results["p4_body_score"] = body_score
            results["p4_minatomirai_age"] = minatomirai_age
            results["p4_cognitive_age"] = cognitive_age
            results["p4_estimated_age"] = age_result["estimated_age"]
            results["p4_delta_age"] = age_result["delta_age_total"]
        except Exception as e:
            log.append(f"パターン4計算エラー: {e}")

    log.append(f"✅ 処理成功: {customer_id}")
    return results, log


def save_results_to_excel(results, customer_id, date_range_str):
    r"""計算結果をExcelに保存

    保存先: C:\lifespan\Estimated_data\monthly\{customer_id}\{date_range}\
    """
    # 新しい保存先: Estimated_data/monthly/{customer_id}/{date_range}/
    output_dir = os.path.join(ESTIMATED_DATA_DIR, "monthly", customer_id, date_range_str)
    os.makedirs(output_dir, exist_ok=True)

    filename = f"{customer_id}-{date_range_str}.xlsx"
    path = os.path.join(output_dir, filename)

    # DataFrameを作成
    df = pd.DataFrame([results])

    # Excelに書き込み
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="計算結果", index=False)

    return path


def save_graphs(results, customer_id, date_range_str):
    r"""グラフ画像を生成・保存

    保存先: C:\lifespan\Estimated_data\monthly\{customer_id}\{date_range}\
    """
    # 新しい保存先: Estimated_data/monthly/{customer_id}/{date_range}/
    output_dir = os.path.join(ESTIMATED_DATA_DIR, "monthly", customer_id, date_range_str)
    os.makedirs(output_dir, exist_ok=True)

    # パターン1のデータを使用（他のパターンも同様に処理可能）
    if "p1_brain_repair" not in results:
        return []

    saved_paths = []

    # スコアテーブル（仮データ - 実際のVINSTAスコアなどは後で実装）
    scores = {
        "睡眠スコア (VINSTA)": results.get("p1_brain_repair", 0),
        "SpO2スコア": 96,  # 仮値
        "HRV回復スコア": results.get("p1_brain_repair", 0),
        "呼吸スコア": 98,  # 仮値
        "ストレススコア": results.get("p1_cardiac_repair", 0),
        "概日リズムスコア": 88  # 仮値
    }

    # 推定年齢テーブル
    ages = {
        "脳年齢": results.get("p1_estimated_age", 0) - 10,  # 仮計算
        "身体年齢": results.get("p1_omron_age", 0),
        "自律神経年齢": results.get("p1_estimated_age", 0),
        "心血管年齢": results.get("p1_estimated_age", 0) + 5  # 仮計算
    }

    # 各グラフを生成
    try:
        # スコアテーブル
        score_path = os.path.join(output_dir, f"{customer_id}-scores-{date_range_str}.png")
        create_score_table(scores, date_range_str, score_path)
        saved_paths.append(score_path)

        # 推定年齢テーブル
        age_path = os.path.join(output_dir, f"{customer_id}-ages-{date_range_str}.png")
        create_age_table(ages, date_range_str, age_path)
        saved_paths.append(age_path)

        # Lifespan Curve
        lifespan_path = os.path.join(output_dir, f"{customer_id}-lifespan-{date_range_str}.png")
        estimated_age = results.get("p1_estimated_age", 70)
        chronological_age = results.get("age", 70)
        create_lifespan_curve(estimated_age, chronological_age, date_range_str, lifespan_path)
        saved_paths.append(lifespan_path)

        # Cognitive Function（後日実装予定）
        cognitive_path = os.path.join(output_dir, f"{customer_id}-cognitive-{date_range_str}.png")
        cognitive_age = results.get("p1_cognitive_age", chronological_age)
        create_cognitive_function_graph(cognitive_age, chronological_age, date_range_str, cognitive_path)
        saved_paths.append(cognitive_path)

    except Exception as e:
        print(f"グラフ生成エラー: {e}")

    return saved_paths


def save_log(log_lines, period):
    """ログを保存"""
    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(LOG_DIR, f"phase3_{period}_{now}.txt")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"=== PHASE3 {period.upper()} 処理ログ ===\n")
        f.write("="*40 + "\n")
        for line in log_lines:
            f.write(line + "\n")
    print(f"ログ保存: {log_path}")


# ============================================================
# メイン実行
# ============================================================

if __name__ == "__main__":
    # 先月の期間を計算
    today = datetime.today()
    first_day = today.replace(day=1)
    last_month = first_day - timedelta(days=1)
    start_date = last_month.replace(day=1).strftime("%Y.%m.%d")
    end_date = last_month.strftime("%Y.%m.%d")
    date_range_str = f"{start_date}-{end_date}"
    target_period = last_month.strftime("%Y.%m")

    print(f"=== Phase3 月次処理開始: {target_period} ===\n")

    # 顧客情報読み込み
    customer_df = load_customer_info()

    all_logs = []
    success_count = 0
    skip_count = 0

    # 全顧客を処理
    for _, row in customer_df.iterrows():
        customer_id = row.get("院内-ID", "").strip()
        birthdate = row.get("生年月日", "")

        if not customer_id:
            continue

        results, log = process_customer(customer_id, birthdate, target_period, date_range_str)
        all_logs.extend(log)

        if results:
            # Excel保存
            excel_path = save_results_to_excel(results, customer_id, date_range_str)
            all_logs.append(f"Excel保存: {excel_path}")

            # グラフ保存
            graph_paths = save_graphs(results, customer_id, date_range_str)
            for gpath in graph_paths:
                all_logs.append(f"グラフ保存: {gpath}")

            # TODO: PDF保存

            success_count += 1
        else:
            skip_count += 1

    # サマリー
    all_logs.append("\n====== 処理サマリ ======")
    all_logs.append(f"成功: {success_count}")
    all_logs.append(f"スキップ: {skip_count}")
    all_logs.append("=======================")

    # ログ保存
    save_log(all_logs, "monthly")

    print("\n=== Phase3 月次処理完了 ===")

