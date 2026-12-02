from selenium import webdriver
from selenium.webdriver.support.ui import Select
import pandas as pd
from selenium.webdriver.common.by import By
from selenium.common.exceptions import *
import time
import os
import sys
from datetime import datetime
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--login", action="store_true", help="Open Chrome to log in to Google Classroom")
args = parser.parse_args()

profile_path = os.path.abspath("./chrome_profile")
options = webdriver.ChromeOptions()
options.add_argument(f"--user-data-dir={profile_path}")
options.add_argument("--profile-directory=Default")
finished = False

if not args.login:
    options.add_argument("--headless=new")

driver = webdriver.Chrome(options=options)
driver.set_page_load_timeout(30)

if args.login:
    try:
        driver.get("https://accounts.google.com/")
        input("Log in to Google Classroom, then press Enter here...")
    finally:
        driver.quit()
    sys.exit(0)


website_assigned = "https://classroom.google.com/a/not-turned-in/all"
driver.get(website_assigned)
time.sleep(8)

count = 0
try:
    logs = open("./log.txt","a+", encoding="utf-8")
    data = open("./data.txt","w+", encoding="utf-8")
except Exception as e:
    print(f"Fatal Error | {type(e).__name__}: {e}")
    driver.quit()
    sys.exit(1)

def logger(logfile, context, e=None):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"{timestamp} | {context}"
    if e is not None:
        entry += f" | {type(e).__name__}: {e}"
    logfile.write(entry + "\n")


print("Scraping from Google Classroom, this might take a few minutes....")

types_assignment = []
try:
    types_assignment = driver.find_elements(By.XPATH, "//nav/div/div/div/div/div/a")
except Exception as e:
    logger(logs, "Couldn't find assignment types...", e)

tabs = []
# assignments types are Assigned, Missing, Done
for type_ in types_assignment:
    tabs.append(type_.get_attribute("href"))

for tab in tabs:
    try:
        driver.get(tab)
    except Exception as e:
        logger(logs, f"Couldn't find tab {tab}...", e)
    time.sleep(8)

    drop_down_arrows = []
    statuses = ['No due date', 'Done early', 'This week', 'Next week', 'Later', 'Last week', 'Earlier']

    # find and stores dropdown arrows
    for status in statuses:
        try:
            match = driver.find_element(By.XPATH, f"//button[starts-with(@aria-label, '{status}')]")
            drop_down_arrows.append(match)
            #print(status)
        except NoSuchElementException:
            continue

    
    for arrow in drop_down_arrows:
        if (arrow.is_displayed() == False) or (arrow.get_attribute("disabled") is not None):
            continue

        if arrow.get_attribute("aria-expanded") == "false":
            try:
                arrow.click()
            except:
                driver.execute_script("arguments[0].click();", arrow)
            time.sleep(1)
            
        #view all if exists
        try:
            view_all_button = driver.find_elements(By.XPATH, f"//c-wiz/div/div/div/div/div/div/div/div/div/button")
            for button in view_all_button:
                if (button.is_displayed()):
                    driver.execute_script("arguments[0].click();", button)
                    break
        except:
            pass

        #finding assignement contents
        assignment_elements = driver.find_elements(By.XPATH, "//p[not(@id)]")
        for assignment_contents in assignment_elements:
            if (assignment_contents.is_displayed()):
                try:
                    data.write(assignment_contents.text + "\n") 
                    count+=1
                except Exception as e:
                    logger(logs, "Error writing data...", e)
    data.write("\n\n$\n\n")
    #delimiter for data parsing
    data.flush()
    logs.flush()

logger(logs, f"Total lines scraped: {count} \n")
print("Data and logs stored in data.txt and logs.txt")

data.close()
logs.close()
driver.quit()