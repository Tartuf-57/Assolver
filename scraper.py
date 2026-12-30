from selenium import webdriver
import csv
from selenium.webdriver.common.by import By
from selenium.common.exceptions import *
import time
import os
import sys
from datetime import datetime
from tempfile import NamedTemporaryFile
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--login", action="store_true", help="Open Chrome to log in to Google Classroom")
args = parser.parse_args()

profile_path = os.path.abspath("./chrome_profile")
options = webdriver.ChromeOptions()
options.add_argument(f"--user-data-dir={profile_path}")
options.add_argument("--profile-directory=Default")

# if not args.login:
#     options.add_argument("--headless=new")

def logger(logfile, context, e=None):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{timestamp} | {context}"
    if e is not None:
        entry += f" | {type(e).__name__}: {e}"
    logfile.write(entry + "\n")


def read_assignment(link):
    paragraphs = link.find_elements(By.TAG_NAME, "p")
    if not paragraphs or not paragraphs[0].text.strip():
        logger(logs, f"Missing assignment name ({link.get_attribute('href')})")
        return None

    name = paragraphs[0].text.strip()
    class_name = ""
    posted = ""
    due_date = ""
    extra = []

    if len(paragraphs) > 1:
        class_name = paragraphs[1].text.strip()

    # remaining slug
    for paragraph in paragraphs[2:]:
        text = paragraph.text.strip()
        if not text or text.lower() == "no due date":
            continue

        label = text.lower().replace(":", " ").replace("\n", " ")
        if label.startswith("posted ") and not posted:
            posted = text[len("posted"):].strip(" :\n\t")
        elif label.startswith("due ") and not due_date:
            due_date = text[len("due"):].strip(" :\n\t")
        else:
            extra.append(text)

    return name, class_name, posted, due_date, " | ".join(extra)

def get_drive_urls(web_url, name):
    driver.get(web_url)
    title_found = False
    for _ in range(10):
        try:
            headings = driver.find_elements(By.TAG_NAME, "h1")
            for heading in headings:
                if heading.text.split() == name.split():
                    title_found = True
                    break
        except StaleElementReferenceException:
            pass

        if title_found:
            break
        time.sleep(1)

    if not title_found:
        logger(logs, f"Assignment title did not appear for {name} ({web_url})")
        return []

    urls = []
    for attempt in range(10):
        previous_count = len(urls)
        try:
            links = driver.find_elements(By.CSS_SELECTOR, 'a[href^="https://drive.google.com/file/d/"]')
            for link in links:
                url = link.get_attribute("href")
                if url and url not in urls:
                    urls.append(url)
        except StaleElementReferenceException:
            time.sleep(1)
            continue

        if urls and len(urls) == previous_count:
            break
        time.sleep(1)

    return urls


def save_csv(filename, rows):
    with NamedTemporaryFile(mode="w", dir=".", delete=False, newline="", encoding="utf-8") as data:
        writer = csv.writer(data)
        writer.writerow(["name", "web_url", "drive_url", "class_name", "posted", "due_date", "slug", "download_status"])
        writer.writerows(rows)
    os.replace(data.name, filename)

def scrape():
    website_assigned = "https://classroom.google.com/a/not-turned-in/all"
    driver.get(website_assigned)
    time.sleep(8)

    assignments = {}
    old_links = {}
    refresh_links = False

    old_rows = []
    download_status = {}
    if os.path.exists("./data.csv"):
        with open("./data.csv", newline="", encoding="utf-8") as old_data:
            reader = csv.DictReader(old_data)

            if reader.fieldnames and "class_name" not in reader.fieldnames:
                refresh_links = True
            for row in reader:
                web_url = row.get("web_url")
                if not web_url:
                    web_url = row["url"]
                if web_url not in old_links:
                    old_links[web_url] = []
                drive_url = row.get("drive_url", "")
                status = row.get("download_status") or "pending"
                if not drive_url:
                    status = "no_link"
                download_status[web_url, drive_url] = status
                old_rows.append([row["name"], web_url, drive_url, row.get("class_name", ""),
                                 row.get("posted", ""), row.get("due_date", ""), row.get("slug", ""), status])
                if drive_url and drive_url not in old_links[web_url]:
                    old_links[web_url].append(drive_url)

    types_assignment = driver.find_elements(By.XPATH, "//nav/div/div/div/div/div/a")
    tabs = []
    for assignment_type in types_assignment:
        tabs.append(assignment_type.get_attribute("href"))

    for tab in tabs:
        try:
            driver.get(tab)
        except Exception as e:
            logger(logs, f"Couldn't find tab {tab}...", e)
            continue
        time.sleep(8)

        drop_down_arrows = []
        statuses = ['No due date'] #, 'Done early', 'This week', 'Next week', 'Later', 'Last week', 'Earlier']

        # find and stores dropdown arrows
        for status in statuses:
            try:
                match = driver.find_element(By.XPATH, f"//button[starts-with(@aria-label, '{status}')]")
                drop_down_arrows.append(match)
            except NoSuchElementException:
                continue


        for arrow in drop_down_arrows:
            if (arrow.is_displayed() == False) or (arrow.get_attribute("disabled") is not None):
                continue

            if arrow.get_attribute("aria-expanded") == "false":
                try:
                    arrow.click()
                except WebDriverException:
                    driver.execute_script("arguments[0].click();", arrow)
                time.sleep(1)

            #view all if exists
            try:
                view_all_button = driver.find_elements(By.XPATH, f"//c-wiz/div/div/div/div/div/div/div/div/div/button")
                for button in view_all_button:
                    if (button.is_displayed()):
                        driver.execute_script("arguments[0].click();", button)
                        break
            except Exception as e:
                logger(logs, "Could not click View all", e)

            #finding assignment names and links
            assgn_links = driver.find_elements(By.CSS_SELECTOR, 'a[data-focus-id^="/c/"][data-focus-id*="/a/"][data-focus-id$="/details"]')
            for link in assgn_links:
                if (link.is_displayed()):
                    try:
                        web_url = link.get_attribute("href")
                        if web_url in assignments:
                            continue
                        assignment = read_assignment(link)
                        if assignment is not None:
                            assignments[web_url] = assignment
                    except Exception as e:
                        logger(logs, "Error reading assgn link...", e)

        logs.flush()

    all_rows = []
    new_rows = []
    for web_url in assignments:
        name, class_name, posted, due_date, slug = assignments[web_url]
        drive_urls = old_links.get(web_url, [])
        if refresh_links or not drive_urls:
            try:
                found = get_drive_urls(web_url, name)
                for url in found:
                    if url not in drive_urls:
                        drive_urls.append(url)
            except Exception as e:
                logger(logs, f"Couldn't visit {name} ({web_url})...", e)

        if not drive_urls:
            drive_urls = [""]

        for drive_url in drive_urls:
            status = download_status.get((web_url, drive_url), "pending")
            if not drive_url:
                status = "no_link"
            row = [name, web_url, drive_url, class_name, posted, due_date, slug, status]
            all_rows.append(row)
            if web_url not in old_links:
                new_rows.append(row)

    # Keep assignments from tabs or sections we didn't scrape this time.
    for row in old_rows:
        if row[1] not in assignments:
            all_rows.append(row)

    save_csv("./data.csv", all_rows)
    save_csv("./last_newly_added.csv", new_rows)
    logger(logs, f"Total assignments scraped: {len(assignments)}")


logs = open("./log.txt", "a", encoding="utf-8")
driver = webdriver.Chrome(options=options)
driver.set_page_load_timeout(30)

try:
    if args.login:
        driver.get("https://accounts.google.com/")
        input("Log in to Google Classroom, then press Enter here...")
    else:
        scrape()
except Exception as e:
    logger(logs, "Fatal error", e)
    sys.exit(1)
finally:
    logs.close()
    driver.quit()
