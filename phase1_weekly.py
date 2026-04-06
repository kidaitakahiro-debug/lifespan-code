import os
import re
import time
import zipfile
import requests
import pandas as pd
from datetime import date, timedelta, datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

# ==== ログイン情報 ====
ACCOUNT_ID = 'tadayasu'
PASSWORD = 'xJTD4fW!rfKx'

# ==== カテゴリマップ（string:付き）====
CATEGORY_VALUE_MAP = {
    '血圧計': 'string:b_0',
    '体重・体組成計': 'string:b_1'
}

# ==== ダウンロード先フォルダ ====
DOWNLOAD_DIR = r"C:\lifespan\download"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# ==== ログ保存フォルダ ====
LOG_DIR = r"C:\lifespan\log"
os.makedirs(LOG_DIR, exist_ok=True)

# ==== ドライバ起動 ====
driver = webdriver.Chrome()
driver.implicitly_wait(10)

def login_and_navigate():
    driver.get("https://b2bdsp.odhpf.com/")
    time.sleep(3)
    driver.find_element(By.CSS_SELECTOR, 'input[placeholder="ACCOUNT ID"]').send_keys(ACCOUNT_ID)
    driver.find_element(By.CSS_SELECTOR, 'input[placeholder="PASSWORD"]').send_keys(PASSWORD)
    driver.find_element(By.CLASS_NAME, 'btn-submit').click()
    time.sleep(3)
    driver.find_element(By.XPATH, '/html/body/div[3]/div[2]/main/div/div[3]/div[2]/div[1]/table/tbody/tr/td[2]/a[1]').click()
    WebDriverWait(driver, 5).until(
        EC.presence_of_element_located((By.XPATH, '//*[@id="scroll_area"]/div[1]/table[3]/tbody/tr[1]/td/button/b'))
    )

def click_create_file_button():
    try:
        WebDriverWait(driver, 10).until(
            EC.invisibility_of_element((By.ID, "vitalDownload-result-modal"))
        )
    except:
        pass
    file_button = WebDriverWait(driver, 5).until(
        EC.element_to_be_clickable((By.XPATH, '//*[@id="scroll_area"]/div[1]/table[3]/tbody/tr[1]/td/button/b'))
    )
    file_button.click()
    time.sleep(2)

def set_category_and_dates(category_value, start_date, end_date):
    select_element = WebDriverWait(driver, 5).until(
        EC.element_to_be_clickable((By.XPATH, '//select[@ng-model="FormValue.selectedCategory"]'))
    )
    select = Select(select_element)
    select.select_by_value(category_value)
    time.sleep(1)
    start_input = driver.find_element(By.XPATH, '//*[@id="groupVitalKeySearchStartDateFrom"]/input')
    start_input.clear()
    start_input.send_keys(start_date)
    end_input = driver.find_element(By.XPATH, '//*[@id="vital-calendar"]')
    end_input.clear()
    end_input.send_keys(end_date)
    time.sleep(1)
    decision_button = driver.find_element(By.XPATH, '//button[@type="submit" and contains(text(),"決定")]')
    decision_button.click()

def confirm_and_accept():
    first_ok_button_xpath = '//div[@id="vitalFile-count-result-modal"]//button[contains(text(),"OK")]'
    first_ok_button = WebDriverWait(driver, 15).until(
        EC.element_to_be_clickable((By.XPATH, first_ok_button_xpath))
    )
    first_ok_button.click()
    WebDriverWait(driver, 15).until(
        EC.invisibility_of_element_located((By.ID, "vitalFile-count-result-modal"))
    )
    time.sleep(3)
    second_ok_button_xpath = '//div[@id="vitalDownload-result-modal"]//button[contains(text(),"OK")]'
    second_ok_button = WebDriverWait(driver, 15).until(
        EC.element_to_be_clickable((By.XPATH, second_ok_button_xpath))
    )
    second_ok_button.click()
    time.sleep(2)

def create_data(category_name, start_date, end_date):
    if category_name not in CATEGORY_VALUE_MAP:
        raise ValueError(f"[ERROR] 無効なカテゴリ名です: {category_name}")
    category_value = CATEGORY_VALUE_MAP[category_name]
    click_create_file_button()
    set_category_and_dates(category_value, start_date, end_date)
    confirm_and_accept()

def get_recent_sevenday_range():
    today = date.today()
    start_date = today - timedelta(days=6)
    end_date = today
    return start_date.strftime('%Y/%m/%d'), end_date.strftime('%Y/%m/%d')

def get_month_range(use_previous_month=False):
    today = date.today()
    if use_previous_month:
        first_day_this_month = today.replace(day=1)
        last_day_last_month = first_day_this_month - timedelta(days=1)
        first_day_last_month = last_day_last_month.replace(day=1)
        return first_day_last_month.strftime('%Y/%m/%d'), last_day_last_month.strftime('%Y/%m/%d')
    else:
        month_start = today.replace(day=1)
        next_month = today.replace(day=28) + timedelta(days=4)
        month_end = next_month.replace(day=1) - timedelta(days=1)
        return month_start.strftime('%Y/%m/%d'), month_end.strftime('%Y/%m/%d')

def click_created_file_list():
    created_file_list_button = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.XPATH, '//b[text()="作成ファイル一覧"]'))
    )
    created_file_list_button.click()
    time.sleep(3)

def parse_date_str(date_str):
    return datetime.strptime(date_str, '%Y/%m/%d %H:%M')

def normalize_filename(category_str):
    if "血圧計" in category_str:
        prefix = "bp"
    elif "体重・体組成計" in category_str:
        prefix = "weight"
    else:
        prefix = "unknown"
    match = re.search(r'(\d{4}/\d{2}/\d{2})\s*~\s*(\d{4}/\d{2}/\d{2})', category_str)
    if match:
        start_date = match.group(1).replace('/', '.')
        end_date = match.group(2).replace('/', '.')
        return f"{prefix}{start_date}-{end_date}.zip"
    else:
        return f"{prefix}unknown_date.zip"

def download_file(url, filepath):
    response = requests.get(url)
    response.raise_for_status()
    with open(filepath, 'wb') as f:
        f.write(response.content)

def download_recent_zip_files():
    rows = driver.find_elements(By.XPATH, '//tr[@ng-repeat="(key, value) in UrlList"]')
    now = datetime.now()
    threshold = now - timedelta(hours=19, minutes=5)
    for row in rows:
        try:
            date_td = row.find_element(By.XPATH, './td[contains(@class, "col-xs-2-custom01")]')
            file_date = parse_date_str(date_td.text.strip())
            if file_date >= threshold:
                url_td = row.find_element(By.XPATH, './td[contains(@class, "col-xs-3-custom01")]/a')
                url = url_td.get_attribute('href')
                category_td = row.find_element(By.XPATH, './td[contains(@class, "col-xs-3-custom01") and not(a)]')
                category_str = category_td.text.strip() if category_td.text else url_td.text.strip()
                filename = normalize_filename(category_str)
                filepath = os.path.join(DOWNLOAD_DIR, filename)
                if os.path.exists(filepath):
                    print(f"ファイル既に存在: {filepath} をスキップします")
                    continue
                print(f"ダウンロード中: {filename}")
                download_file(url, filepath)
                print(f"[OK] ダウンロード完了: {filepath}")
        except Exception as e:
            print(f"[WARN] 例外が発生しました: {e}")

def process_downloaded_zips():
    for file in os.listdir(DOWNLOAD_DIR):
        if file.endswith('.zip') and (file.startswith('bp') or file.startswith('weight')):
            zip_path = os.path.join(DOWNLOAD_DIR, file)
            match = re.search(r'(\d{4}\.\d{2}\.\d{2})-(\d{4}\.\d{2}\.\d{2})', file)
            if not match:
                print(f"[ERROR] 不正な日付形式のファイル: {file}")
                continue
            start_str, end_str = match.groups()
            start_date = datetime.strptime(start_str, "%Y.%m.%d")
            end_date = datetime.strptime(end_str, "%Y.%m.%d")
            duration_days = (end_date - start_date).days + 1
            if duration_days <= 8:
                period = "weekly"
            elif duration_days >= 28:
                period = "monthly"
            else:
                print(f"[WARN] 期間不明のファイル: {file}")
                continue
            data_type = "bp" if file.startswith("bp") else "weight"
            dest_dir = os.path.join(r"C:\lifespan\data", data_type, period)
            os.makedirs(dest_dir, exist_ok=True)
            try:
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    for zip_info in zip_ref.infolist():
                        if zip_info.filename.endswith('.csv'):
                            temp_csv_path = os.path.join(dest_dir, "temp.csv")
                            zip_info.filename = os.path.basename("temp.csv")
                            zip_ref.extract(zip_info, dest_dir)
                            try:
                                df = pd.read_csv(temp_csv_path, encoding="cp932")
                                if data_type == "bp" and df.shape[1] > 8:
                                    df = df.iloc[:, :8]
                                elif data_type == "weight" and df.shape[1] > 12:
                                    df = df.iloc[:, :12]
                                new_filename = file.replace(".zip", ".xlsx")
                                output_path = os.path.join(dest_dir, new_filename)
                                df.to_excel(output_path, index=False)
                                print(f"[OK] 解凍・変換・整形完了: {file} → {output_path}")
                            except Exception as e:
                                print(f"[WARN] ファイル処理失敗: {file} → {e}")
                            if os.path.exists(temp_csv_path):
                                os.remove(temp_csv_path)
            except Exception as e:
                print(f"[ERROR] ZIP解凍失敗: {file} → {e}")

def cleanup_download_folder():
    for filename in os.listdir(DOWNLOAD_DIR):
        filepath = os.path.join(DOWNLOAD_DIR, filename)
        try:
            if os.path.isfile(filepath):
                os.remove(filepath)
        except Exception as e:
            print(f"[WARN] ファイル削除失敗: {filepath} → {e}")

# ==== メイン処理 ====
success_count_weekly = 0
error_entries_weekly = []
success_count_monthly = 0  # 月次は未実装のため0
error_entries_monthly = []

try:
    login_and_navigate()

    # 週次処理（有効）
    start_date, end_date = get_recent_sevenday_range()


    try:
        create_data('血圧計', start_date, end_date)
        success_count_weekly += 1
    except Exception as e:
        error_entries_weekly.append(f"血圧計 週次: {type(e).__name__} - {e}")

    try:
        create_data('体重・体組成計', start_date, end_date)
        success_count_weekly += 1
    except Exception as e:
        error_entries_weekly.append(f"体重・体組成計 週次: {type(e).__name__} - {e}")

    # 月次処理（コメントアウト）
    """
    month_start, month_end = get_month_range(use_previous_month=True)
    try:
        create_data('血圧計', month_start, month_end)
        success_count_monthly += 1
    except Exception as e:
        error_entries_monthly.append(f"血圧計 月次: {type(e).__name__} - {e}")

    try:
        create_data('体重・体組成計', month_start, month_end)
        success_count_monthly += 1
    except Exception as e:
        error_entries_monthly.append(f"体重・体組成計 月次: {type(e).__name__} - {e}")
    """

    click_created_file_list()
    download_recent_zip_files()
    process_downloaded_zips()
    cleanup_download_folder()

except Exception as e:
    error_entries_weekly.append(f"大域エラー: {type(e).__name__} - {e}")

finally:
    log_path = os.path.join(LOG_DIR, f"phase1_weekly_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
    with open(log_path, 'w', encoding='utf-8') as log_file:
        log_file.write(f"処理完了日時: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        log_file.write("=== 週次処理 ===\n")
        log_file.write(f"[OK] 正常件数: {success_count_weekly}\n")
        log_file.write(f"[WARN] エラー件数: {len(error_entries_weekly)}\n")
        if error_entries_weekly:
            log_file.write("------ エラー詳細 ------\n")
            for err in error_entries_weekly:
                log_file.write(err + "\n")
        else:
            log_file.write("エラーはありませんでした。\n")

        log_file.write("\n=== 月次処理 ===\n")
        log_file.write(f"[OK] 正常件数: {success_count_monthly} (未実行)\n")
        log_file.write(f"[WARN] エラー件数: {len(error_entries_monthly)} (未実行)\n")
        log_file.write("エラーはありませんでした。\n")

    print(f"週次処理が完了しました。ログを保存しました: {log_path}")
    driver.quit()
