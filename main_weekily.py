import subprocess
import sys
import os

PHASE1_SCRIPT = r"C:\lifespan\phase1_weekly.py"
PHASE2_SCRIPT = r"C:\lifespan\phase2_weekly.py"

def run_script(script_path):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"  # 子プロセスの標準出力をUTF-8に統一
    try:
        result = subprocess.run(
            [sys.executable, script_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding='utf-8',  # main側もUTF-8で読む
            text=True,
            env=env
        )
        return result.stdout, result.stderr, result.returncode
    except Exception as e:
        return None, str(e), -1

def main():
    print("=== PHASE1: データ生成と取得 ===")
    out1, err1, code1 = run_script(PHASE1_SCRIPT)
    if code1 != 0:
        print("[ERROR] PHASE1でエラーが発生しました")
        print(err1 or "[詳細不明]")
    else:
        print(out1 or "[出力なし]")

    print("\n=== PHASE2: ID紐づけと出力 ===")
    out2, err2, code2 = run_script(PHASE2_SCRIPT)
    if code2 != 0:
        print("[ERROR] PHASE2でエラーが発生しました")
        print(err2 or "[詳細不明]")
    else:
        print(out2 or "[出力なし]")

    print("\n=== 全体処理完了 ===")

if __name__ == "__main__":
    main()
