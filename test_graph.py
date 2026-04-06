# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, r'C:\lifespan')

from phase3_monthly import (
    create_score_table,
    create_age_table,
    create_lifespan_curve,
    create_cognitive_function_graph
)
import os

# テスト用パラメータ
customer_id = "100010000"
date_str = "2025.10.01-2025.10.31"
output_dir = r"C:\lifespan\test_output"

os.makedirs(output_dir, exist_ok=True)

# テストデータ
scores = {
    "睡眠スコア (VINSTA)": 85,
    "SpO2スコア": 96,
    "HRV回復スコア": 78,
    "呼吸スコア": 92,
    "ストレススコア": 75,
    "概日リズムスコア": 88
}

ages = {
    "脳年齢": 53,
    "身体年齢": 46,
    "自律神経年齢": 73,
    "心血管年齢": 66
}

# 推定年齢と実年齢
estimated_age = 103.7  # テスト用推定年齢
chronological_age = 72  # テスト用実年齢
cognitive_age = 65  # テスト用認知年齢

print("=== グラフ生成テスト開始 ===\n")

# 1. スコアテーブル
try:
    score_path = os.path.join(output_dir, f"{customer_id}-scores-test.png")
    create_score_table(scores, date_str, score_path)
    print(f"[OK] スコアテーブル生成成功: {score_path}")
except Exception as e:
    print(f"[ERROR] スコアテーブル生成エラー: {e}")

# 2. 推定年齢テーブル
try:
    age_path = os.path.join(output_dir, f"{customer_id}-ages-test.png")
    create_age_table(ages, date_str, age_path)
    print(f"[OK] 推定年齢テーブル生成成功: {age_path}")
except Exception as e:
    print(f"[ERROR] 推定年齢テーブル生成エラー: {e}")

# 3. Lifespan Curve
try:
    lifespan_path = os.path.join(output_dir, f"{customer_id}-lifespan-test.png")
    create_lifespan_curve(estimated_age, chronological_age, date_str, lifespan_path)
    print(f"[OK] Lifespan Curve生成成功: {lifespan_path}")
except Exception as e:
    print(f"[ERROR] Lifespan Curve生成エラー: {e}")

# 4. Cognitive Function
try:
    cognitive_path = os.path.join(output_dir, f"{customer_id}-cognitive-test.png")
    create_cognitive_function_graph(cognitive_age, chronological_age, date_str, cognitive_path)
    print(f"[OK] Cognitive Function生成成功: {cognitive_path}")
except Exception as e:
    print(f"[ERROR] Cognitive Function生成エラー: {e}")

print("\n=== テスト完了 ===")
print(f"結果は {output_dir} に保存されました")
