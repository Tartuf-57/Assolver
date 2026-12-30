import csv
import os
import time
from tempfile import TemporaryDirectory
from datetime import datetime
from selenium import webdriver


def logger(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logs.write(f"{timestamp} | Download | {message}\n")


def folder_name(name):
    return name.strip().replace("%", "%25").replace("/", "%2F").replace("\\", "%5C")


def save_progress():
    with open("data.csv.tmp", "w", newline="", encoding="utf-8") as data:
        writer = csv.DictWriter(data, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    os.replace("data.csv.tmp", "data.csv")


def download_file(folder, file_id):
    with TemporaryDirectory(dir=folder) as temp:
        driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": os.path.abspath(temp)
        })
        driver.get("https://drive.google.com/uc?export=download&id=" + file_id)
        for second in range(120):
            for file in os.listdir(temp):
                if file.startswith(".") or file.endswith(".crdownload"):
                    continue

                path = os.path.join(folder, file)
                name, ext = os.path.splitext(file)
                number = 1
                while os.path.exists(path):
                    path = os.path.join(folder, f"{name} ({number}){ext}")
                    number += 1

                os.rename(os.path.join(temp, file), path)
                logger(f"Saved {path}")
                return "downloaded"
            time.sleep(1)

    logger(f"Download timed out for {file_id} in {folder}")
    return "failed"


with open("data.csv", newline="", encoding="utf-8") as data:
    reader = csv.DictReader(data)
    columns = reader.fieldnames
    rows = list(reader)

if columns and "download_status" not in columns:
    columns.append("download_status")

logs = open("log.txt", "a", encoding="utf-8")
options = webdriver.ChromeOptions()
options.add_argument("--user-data-dir=" + os.path.abspath("chrome_profile"))
options.add_argument("--headless=new")
driver = None
visited = []

for row in rows:
    if row.get("download_status") == "downloaded":
        continue

    class_name = folder_name(row["class_name"])
    name = folder_name(row["name"])
    folder = os.path.join("downloads", class_name, name)
    url = row["drive_url"]

    try:
        if class_name in ["", ".", ".."] or name in ["", ".", ".."]:
            logger(f"Invalid folder {folder}")
            row["download_status"] = "failed"
            continue

        os.makedirs(folder, exist_ok=True)
        if not url:
            row["download_status"] = "no_link"
            continue

        file_id = url.split("/")[5].split("?")[0].split("#")[0]
        if (folder, file_id) in visited:
            row["download_status"] = "downloaded"
            continue

        if driver is None:
            driver = webdriver.Chrome(options=options)
            driver.set_page_load_timeout(30)

        row["download_status"] = download_file(folder, file_id)
        if row["download_status"] == "downloaded":
            visited.append((folder, file_id))
    except Exception as e:
        logger(f"Could not download {url} for {folder}: {e}")
        row["download_status"] = "failed"
    finally:
        save_progress()

if driver is not None:
    driver.quit()
logs.close()
