import os
import pandas as pd
from datetime import datetime, timedelta
from openpyxl import load_workbook

# ==== StatisticalSheetAppenderクラス ====
class StatisticalSheetAppender:
    def __init__(self):
        # 時間扱い列リスト（必要に応じて変更してください）
        self.time_columns = ["睡眠時間", "中途覚醒時間", "REM時間", "N1/N2時間", "N3時間"]

    def hhmm_to_minutes(self, time_str):
        try:
            if pd.isna(time_str) or time_str == "":
                return None
            h, m = map(int, time_str.split(":"))
            return h * 60 + m
        except:
            return None

    def minutes_to_hhmm(self, minutes):
        if pd.isna(minutes):
            return ""
        h = int(minutes // 60)
        m = int(round(minutes % 60))
        return f"{h:02d}:{m:02d}"

    def append_statistics(self, excel_path):
        df = pd.read_excel(excel_path)

        # 時間列を分数列に変換
        for col in self.time_columns:
            if col in df.columns:
                df[col + "_分"] = df[col].apply(self.hhmm_to_minutes)

        # 数値列だけ抽出（時間の分数列も含む）
        numeric_df = df.select_dtypes(include='number')
        if numeric_df.empty:
            return

        stats = pd.DataFrame({
            "平均": numeric_df.mean(),
            "第一四分位": numeric_df.quantile(0.25),
            "中央値": numeric_df.median(),
            "第三四分位": numeric_df.quantile(0.75),
        })

        # 時間の分数列の統計値は hh:mm形式に変換し直す
        for time_col in self.time_columns:
            col_min = time_col + "_分"
            if col_min in stats.index:
                stats.loc[time_col, :] = stats.loc[col_min, :].apply(self.minutes_to_hhmm)
                stats = stats.drop(index=col_min)

        # 元のデータの行順を保持（numeric列のみ、元df列順でフィルター）
        cols_order = [col for col in df.columns if col in stats.index]
        stats = stats.loc[cols_order]

        with pd.ExcelWriter(excel_path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
            stats.to_excel(writer, sheet_name="統計情報")

# ==== パス設定 ====
CUSTOMER_INFO_PATH = r"C:\lifespan\customer_info\customer_info.xlsx"
DATA_DIR = r"C:\lifespan\data"
OUTPUT_DATA_DIR = r"C:\lifespan\output_data"
CUSTOMER_DATA_DIR = r"C:\lifespan\customer_data"
LOG_DIR = r"C:\lifespan\log"
VINSTA_DIR = os.path.join(DATA_DIR, "vinsta", "monthly")

os.makedirs(LOG_DIR, exist_ok=True)

# ==== 顧客情報読込 ====
def load_customer_info():
    df = pd.read_excel(CUSTOMER_INFO_PATH, dtype=str)
    df["VINSTA-ID"] = df.get("VINSTA-ID", pd.Series([""]*len(df))).fillna("").astype(str).str.strip()
    return df[["院内-ID", "UL-ID", "オムロン-ID", "VINSTA-ID"]].dropna(subset=["院内-ID", "UL-ID", "オムロン-ID"])

# ==== ファイル取得 ====
def get_latest_files_by_period(data_type, target_period):
    dir_path = os.path.join(DATA_DIR, data_type, "monthly")
    if not os.path.exists(dir_path):
        print(f"フォルダが存在しません: {dir_path}")
        return {}
    file_dict = {}
    for fname in os.listdir(dir_path):
        if fname.startswith("~$"):
            continue
        if fname.endswith(".csv") and fname.startswith(data_type) and target_period in fname:
            file_dict[fname] = os.path.join(dir_path, fname)
            print(f"見つかった {data_type} ファイル: {fname}")
    return file_dict

def get_vinsta_files_for_period(target_period):
    if not os.path.exists(VINSTA_DIR):
        print(f"VINSTAフォルダが存在しません: {VINSTA_DIR}")
        return []
    files = []
    for fname in os.listdir(VINSTA_DIR):
        if fname.startswith("~$"):
            continue
        if fname.endswith(".csv") and target_period in fname:
            files.append(os.path.join(VINSTA_DIR, fname))
            print(f"見つかった VINSTA ファイル: {fname}")
    return files

# ==== VINSTAデータ読み込み・統合 ====
def load_vinsta_data(target_period):
    files = get_vinsta_files_for_period(target_period)
    if not files:
        return pd.DataFrame()
    dfs = []
    for f in files:
        df = pd.read_csv(f, dtype=str)
        df["VINSTA-ID"] = df["フリーキー"].astype(str).str.strip()
        dfs.append(df)
    return pd.concat(dfs, ignore_index=True)

# ==== メイン処理 ====
def merge_and_save_files(bp_files, weight_files, vinsta_df, customer_df, period, date_range_str):
    log = []
    success_counts = {"bp":0, "weight":0, "vinsta":0}
    error_counts = {"bp":0, "weight":0, "vinsta":0}
    error_details = []
    vinsta_unlinked_count = 0

    total_customer_ids = len(customer_df)
    log.append(f"処理対象期間: {period} 顧客数: {total_customer_ids}")
    log.append(f"bpファイル数: {len(bp_files)} / weightファイル数: {len(weight_files)} / VINSTAレコード数: {len(vinsta_df)}")

    appender = StatisticalSheetAppender()

    for _, row in customer_df.iterrows():
        in_id = row["院内-ID"]
        ul_id = row["UL-ID"]
        omron_id = row["オムロン-ID"]
        vinsta_id = row.get("VINSTA-ID", "").strip()

        df_bp_person = pd.DataFrame()
        df_weight_person = pd.DataFrame()

        # bpファイル・weightファイル統合
        for bp_path in bp_files.values():
            df = pd.read_csv(bp_path, dtype=str)
            df_bp_person = pd.concat([df_bp_person, df[df.iloc[:,0] == omron_id]], ignore_index=True)
        for weight_path in weight_files.values():
            df = pd.read_csv(weight_path, dtype=str)
            df_weight_person = pd.concat([df_weight_person, df[df.iloc[:,0] == omron_id]], ignore_index=True)

        # VINSTAデータ
        if not vinsta_id:
            vinsta_unlinked_count += 1
            vinsta_person = pd.DataFrame()
        else:
            vinsta_person = vinsta_df[vinsta_df["VINSTA-ID"].astype(str).str.strip() == vinsta_id]

        if df_bp_person.empty and df_weight_person.empty and vinsta_person.empty:
            continue

        combined_df = df_bp_person.copy()
        if not df_weight_person.empty:
            combined_df = pd.concat([combined_df.reset_index(drop=True),
                                     df_weight_person.iloc[:,1:].reset_index(drop=True)],
                                    axis=1)

        if not vinsta_person.empty:
            vinsta_cols = vinsta_person.columns[1:15]
            vinsta_data = vinsta_person[vinsta_cols].reset_index(drop=True)
            if combined_df.empty:
                combined_df = vinsta_data
            else:
                combined_df = pd.concat([combined_df.reset_index(drop=True), vinsta_data], axis=1)
            success_counts["vinsta"] += 1
        else:
            if not df_bp_person.empty:
                success_counts["bp"] += 1
            if not df_weight_person.empty:
                success_counts["weight"] += 1

        # ファイル名生成
        ul_output_dir = os.path.join(OUTPUT_DATA_DIR, period)
        os.makedirs(ul_output_dir, exist_ok=True)
        ul_path = os.path.join(ul_output_dir, f"{ul_id}-{date_range_str}.xlsx")

        in_output_dir = os.path.join(CUSTOMER_DATA_DIR, in_id, period)
        os.makedirs(in_output_dir, exist_ok=True)
        in_path = os.path.join(in_output_dir, f"{in_id}-{date_range_str}.xlsx")

        try:
            combined_df.to_excel(ul_path, index=False)
            combined_df.to_excel(in_path, index=False)

            # 統計情報シート追加
            appender.append_statistics(ul_path)
            appender.append_statistics(in_path)

            log.append(f"出力成功: UL-ID={ul_id}, 院内-ID={in_id}, ファイル={date_range_str}.xlsx")
        except Exception as e:
            err_msg = f"❌ 出力エラー: UL-ID={ul_id}, 院内-ID={in_id}, ファイル={date_range_str}.xlsx → {e}"
            log.append(err_msg)
            error_details.append(err_msg)

    log.append("\n====== 処理サマリ ======")
    for k in ["bp", "weight", "vinsta"]:
        log.append(f"{k} 正常件数: {success_counts[k]}")
        log.append(f"{k} 異常件数: {error_counts[k]}")
    log.append(f"VINSTA未結合顧客数: {vinsta_unlinked_count}")
    if error_details:
        log.append("\n-- エラー詳細 --")
        log.extend(error_details)
    log.append("=======================")
    return log

# ==== ログ保存 ====
def save_log(log_lines, period):
    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(LOG_DIR, f"phase2_{period}_{now}.txt")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(f"=== {period.upper()} 処理ログ ===\n")
        f.write("="*40 + "\n")
        for line in log_lines:
            f.write(line + "\n")
    print(f"ログ保存: {log_path}")

# ==== メイン ====
if __name__ == "__main__":
    today = datetime.today()
    first_day = today.replace(day=1)
    last_month = first_day - timedelta(days=1)
    start_date = last_month.replace(day=1).strftime("%Y.%m.%d")
    end_date = last_month.strftime("%Y.%m.%d")
    date_range_str = f"{start_date}-{end_date}"  # 例: "2025.07.01-2025.07.31"
    target_period = last_month.strftime("%Y.%m")  # 対象月

    customer_info = load_customer_info()

    bp_files = get_latest_files_by_period("bp", target_period)
    weight_files = get_latest_files_by_period("weight", target_period)
    vinsta_df = load_vinsta_data(target_period)

    log_lines = merge_and_save_files(bp_files, weight_files, vinsta_df, customer_info, "monthly", date_range_str)
    save_log(log_lines, "monthly")

    print("\n月次処理が完了しました。")