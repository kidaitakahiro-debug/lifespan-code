import os
import requests
import base64
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from datetime import datetime, timedelta

# -----------------------------
# VINSTA ログイン情報
# -----------------------------
VINSTA_URL = "https://phr.vinsta.jp/login"
USERNAME = "pwd@vinsta.jp"
PASSWORD = "vinsta_2023"

# -----------------------------
# 保存先ディレクトリ
# -----------------------------
DOWNLOAD_DIR = os.path.expanduser(r"C:\Users\kidai\Downloads")
TARGET_DIR = r"C:\lifespan\data\vinsta\monthly"
LOG_DIR = r"C:\lifespan\log"

os.makedirs(TARGET_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# -----------------------------
# 先月の日付範囲を自動計算
# -----------------------------
today = datetime.today()
first_day_this_month = today.replace(day=1)
last_day_last_month = first_day_this_month - timedelta(days=1)
first_day_last_month = last_day_last_month.replace(day=1)

START_DATE = first_day_last_month.strftime('%Y-%m-%d')
END_DATE = last_day_last_month.strftime('%Y-%m-%d')

# -----------------------------
# Chromeドライバー起動
# -----------------------------
chrome_options = webdriver.ChromeOptions()
prefs = {
    "download.default_directory": DOWNLOAD_DIR,
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "safebrowsing.enabled": True
}
chrome_options.add_experimental_option("prefs", prefs)
driver = webdriver.Chrome(options=chrome_options)
wait = WebDriverWait(driver, 15)

try:
    driver.get(VINSTA_URL)

    # ログインフォームが表示されるまで待機
    username_input = wait.until(
        EC.visibility_of_element_located((By.XPATH, '//*[@id="username"]'))
    )
    username_input.send_keys(USERNAME)

    password_input = wait.until(
        EC.visibility_of_element_located((By.XPATH, '//*[@id="userpassword"]'))
    )
    password_input.send_keys(PASSWORD)

    login_button = wait.until(
        EC.element_to_be_clickable((By.XPATH, '//*[@id="LoginButton"]'))
    )
    login_button.click()
    print("ログイン成功")

    # CSVダウンロードページへ
    csv_menu = wait.until(
        EC.element_to_be_clickable((By.XPATH, '//*[@id="_health_sleep_list_csv"]'))
    )
    csv_menu.click()

    # サブメニューが表示されてクリック可能になるまで待機
    menu_elem = wait.until(
        EC.element_to_be_clickable((By.XPATH, '//*[@id="collapse-_health_sleep_list_csv"]/li[1]/a'))
    )
    menu_elem.click()

    # CSVページが読み込まれるまで待機（認証トークンが設定されるまで）
    print("CSVページの読み込み完了を待機中...")
    wait.until(
        EC.visibility_of_element_located((By.XPATH, '//*[@id="layout-wrapper"]/div[3]/div/div/div/div[1]/div/div[2]/div/div[1]/div/input'))
    )
    print("CSVページ読み込み完了")

    # -----------------------------
    # API経由でCSVダウンロード
    # -----------------------------
    print("API経由でCSVダウンロードを開始します...")

    # JWTトークンをquantumStateから取得
    try:
        auth_token = driver.execute_script("""
            var state = localStorage.getItem('quantumState');
            if (state) {
                try {
                    var parsed = JSON.parse(state);
                    return parsed.token;
                } catch (e) {
                    return null;
                }
            }
            return null;
        """)

        if auth_token:
            print(f"Auth Token取得成功: {auth_token[:50]}...")
        else:
            print("Auth Token取得失敗")
    except Exception as e:
        print(f"[WARNING] Auth Token取得エラー: {e}")
        auth_token = None

    # Cookieを取得してrequestsで使用できる形式に変換
    selenium_cookies = driver.get_cookies()
    cookies = {cookie['name']: cookie['value'] for cookie in selenium_cookies}

    # APIエンドポイント
    api_url = "https://frontapi.vinsta.jp/v1/health/sleepinfo/downloadcsv"

    # リクエストボディ
    payload = {
        "user_id": "227",
        "freekey": "",
        "search_date_from": START_DATE,
        "search_date_to": END_DATE,
        "time_zone": "Asia/Tokyo"
    }

    # リクエストヘッダー
    headers = {
        "Content-Type": "application/json",
        "User-Agent": driver.execute_script("return navigator.userAgent;"),
        "Referer": driver.current_url
    }

    # Authorizationヘッダーを追加
    if auth_token:
        headers["Authorization"] = auth_token
        print("Authorizationヘッダーを追加しました")
    else:
        print("[WARNING] 認証トークンが取得できませんでした")

    print(f"APIリクエスト送信: {api_url}")
    print(f"パラメータ: {payload}")

    # APIリクエスト
    response = requests.post(api_url, json=payload, cookies=cookies, headers=headers)

    if response.status_code == 200:
        print("API呼び出し成功")
        response_data = response.json()

        if response_data.get('code') == 200 and 'data' in response_data:
            # Base64デコード
            csv_data_base64 = response_data['data']
            csv_data = base64.b64decode(csv_data_base64).decode('utf-8-sig')

            # CSVファイルとして保存
            csv_filename = f"vinsta{START_DATE.replace('-', '.')}-{END_DATE.replace('-', '.')}.csv"
            dst_path = os.path.join(TARGET_DIR, csv_filename)

            with open(dst_path, 'w', encoding='utf-8-sig') as f:
                f.write(csv_data)

            print(f"ファイル作成完了: {dst_path}")
        else:
            print(f"[WARNING] APIレスポンスエラー: {response_data}")
    else:
        print(f"[WARNING] APIリクエスト失敗: Status {response.status_code}")
        print(f"Response: {response.text}")

finally:
    driver.quit()
    print("ブラウザを閉じました")
