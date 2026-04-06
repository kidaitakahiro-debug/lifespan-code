import subprocess
import sys
import os
import glob
import datetime

# === スクリプトのパス設定 ===
PHASE1_SCRIPTS = [
    r"C:\lifespan\phase1_monthly_omuron.py",
    r"C:\lifespan\phase1_monthly_vinsta.py",
    # 今後ここに他の phase1 スクリプトを追加していく
]

PHASE2_SCRIPT = r"C:\lifespan\phase2_monthly.py"
OUTPUT_DIR = r"C:\lifespan\output_data\monthly"
CUSTOMER_INFO_PATH = r"C:\lifespan\config\customer_info.xlsx"  # 仮のパス

# === サブプロセス実行 ===
def run_script(script_path):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        result = subprocess.run(
            [sys.executable, script_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding='utf-8',
            text=True,
            env=env
        )
        return result.stdout, result.stderr, result.returncode
    except Exception as e:
        return None, str(e), -1

# === 結果表示 ===
def print_result(label, out, err, code):
    print(f"\n=== {label} ===")
    if code != 0:
        print(f"[ERROR] {label} でエラーが発生しました")
        print(err or "[詳細不明]")
    else:
        print(out or "[出力なし]")

# === 生成AI処理 & 報告書生成 ===
def post_phase2_ai_processing():
    print("\n=== PHASE3: 生成AIによる分析と報告書生成 ===")

    files = glob.glob(os.path.join(OUTPUT_DIR, "*.xlsx"))
    if not files:
        print("[WARNING] 月次出力フォルダにファイルが見つかりません")
        return

    for file in files:
        print(f"処理対象ファイル: {os.path.basename(file)}")
        try:
            # ↓ここに生成AIとの連携処理を記述（擬似的な処理として記述）
            analysis_result = simulate_ai_analysis(file)
            report_path = generate_report(file, analysis_result, CUSTOMER_INFO_PATH)
            print(f"✅ 報告書生成完了: {report_path}")
        except Exception as e:
            print(f"[ERROR] {file} の処理中にエラー: {e}")

# === 擬似AI分析（ダミー） ===
def simulate_ai_analysis(file_path):
    # 実際には外部APIなどと連携して分析
    return {"summary": "仮の要約", "score": 87}

# === 報告書生成処理（ダミー） ===
def generate_report(file_path, analysis, customer_info_path):
    # 仮の処理。実際にはpandasなどでExcelを読み込んで突合＆保存
    report_name = f"report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    report_path = os.path.join(OUTPUT_DIR, report_name)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"ファイル: {os.path.basename(file_path)}\n")
        f.write(f"要約: {analysis['summary']}\n")
        f.write(f"スコア: {analysis['score']}\n")
    return report_path

# === メイン処理 ===
def main():
    print("=== 月次処理 開始 ===")

    # Phase1：データ取得・生成（複数スクリプト）
    for i, script in enumerate(PHASE1_SCRIPTS, 1):
        out, err, code = run_script(script)
        print_result(f"PHASE1-{i}: {os.path.basename(script)}", out, err, code)

    # Phase2：統合・出力
    out2, err2, code2 = run_script(PHASE2_SCRIPT)
    print_result("PHASE2: 統合と出力", out2, err2, code2)

    # Phase3：AI処理＆報告書作成
    post_phase2_ai_processing()

    print("\n=== 月次処理 完了 ===")

if __name__ == "__main__":
    main()