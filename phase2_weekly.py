#!/usr/bin/env python
# coding: utf-8

# In[1]:


import os
import pandas as pd
from datetime import datetime
from openpyxl import load_workbook

# ==== パス設定 ====
CUSTOMER_INFO_PATH = r"C:\lifespan\customer_info\customer_info.xlsx"
DATA_DIR = r"C:\lifespan\data"
OUTPUT_DATA_DIR = r"C:\lifespan\output_data"
CUSTOMER_DATA_DIR = r"C:\lifespan\customer_data"
LOG_DIR = r"C:\lifespan\log"
os.makedirs(LOG_DIR, exist_ok=True)

# ==== 顧客情報読込 ====
def load_customer_info():
    df = pd.read_excel(CUSTOMER_INFO_PATH, dtype=str)
    return df[["院内-ID", "UL-ID", "オムロン-ID"]].dropna(subset=["院内-ID", "UL-ID", "オムロン-ID"])

# ==== 最新ファイル取得（週次／月次どちらか） ====
def get_latest_files_by_period(target_period):
    file_dict = {}
    for dtype in ["bp", "weight"]:
        dir_path = os.path.join(DATA_DIR, dtype, target_period)
        if not os.path.exists(dir_path):
            continue
        for fname in os.listdir(dir_path):
            if fname.endswith(".xlsx") and fname.startswith(dtype):
                date_part = fname.replace(f"{dtype}", "").replace(".xlsx", "")
                if date_part not in file_dict:
                    file_dict[date_part] = {}
                file_dict[date_part][dtype] = os.path.join(dir_path, fname)
    return file_dict

# ==== 合成・保存処理（個人ごと） ====
def merge_and_save_files(latest_files, customer_df, period):
    log = []
    success_count = 0
    error_entries = []
    total_id_count = 0

    log.append(f"▶️ 処理対象: {period} - ファイル数: {len(latest_files)}")

    for date_part, paths in latest_files.items():
        log.append(f"\n📂 日付: {date_part}")
        if "bp" not in paths or "weight" not in paths:
            msg = f"⚠️ bp または weight ファイルが見つからない: {paths}"
            print(msg)
            log.append(msg)
            error_entries.append(f"{date_part}: ファイル欠損（bp/weight）")
            continue

        try:
            df_bp = pd.read_excel(paths["bp"], dtype=str)
            df_weight = pd.read_excel(paths["weight"], dtype=str)

            for _, row in customer_df.iterrows():
                total_id_count += 1
                in_id = row["院内-ID"]
                ul_id = row["UL-ID"]
                omron_id = row["オムロン-ID"]

                df_bp_person = df_bp[df_bp.iloc[:, 0] == omron_id]
                df_weight_person = df_weight[df_weight.iloc[:, 0] == omron_id]

                if df_bp_person.empty and df_weight_person.empty:
                    continue

                combined_df = df_bp_person.copy()
                if not df_weight_person.empty:
                    combined_df = pd.concat([
                        combined_df.reset_index(drop=True),
                        df_weight_person.iloc[:, 1:].reset_index(drop=True)
                    ], axis=1)

                file_name = f"{date_part}.xlsx"

                ul_output_dir = os.path.join(OUTPUT_DATA_DIR, period)
                os.makedirs(ul_output_dir, exist_ok=True)
                ul_path = os.path.join(ul_output_dir, f"{ul_id}-{file_name}")
                combined_df.to_excel(ul_path, index=False)

                in_output_dir = os.path.join(CUSTOMER_DATA_DIR, in_id, period)
                os.makedirs(in_output_dir, exist_ok=True)
                in_path = os.path.join(in_output_dir, f"{in_id}-{file_name}")
                combined_df.to_excel(in_path, index=False)

                log.append(f"✅ 作成: {ul_id}-{file_name} / {in_id}-{file_name}")
                success_count += 1

        except Exception as e:
            msg = f"❌ エラー: {date_part} → {e}"
            print(msg)
            log.append(msg)
            error_entries.append(f"{date_part}: {e}")

    log.append("\n========== 処理サマリ ==========")
    log.append(f"🧾 対象ID数       : {total_id_count}")
    log.append(f"📁 正常ファイル数 : {success_count}")
    log.append(f"⚠️ エラー件数     : {len(error_entries)}")
    if error_entries:
        log.append("-- エラー詳細 --")
        log.extend(error_entries)
    log.append("================================")

    return log

# ==== ログ出力 ====
def save_log(log_lines, period):
    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(LOG_DIR, f"phase2_{period}_{now}.txt")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"=== {period.upper()} 処理ログ ===\n")
        f.write("=" * 40 + "\n")
        for line in log_lines:
            f.write(line + "\n")
    print(f"📄 ログ保存: {log_path}")

# ==== メイン処理 ====
if __name__ == "__main__":
    customer_info = load_customer_info()

    # === 週次処理 ===
    weekly_files = get_latest_files_by_period("weekly")
    log_weekly = merge_and_save_files(weekly_files, customer_info, "weekly")
    save_log(log_weekly, "weekly")

    # === 月次処理はスキップ ===
    """
    monthly_files = get_latest_files_by_period("monthly")
    log_monthly = merge_and_save_files(monthly_files, customer_info, "monthly")
    save_log(log_monthly, "monthly")
    """

    print("\n🎉 週次処理が完了しました。")


# In[ ]:




