import re
import time
import fitz
from typing import Optional, List, Dict
from pdfminer.high_level import extract_text
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options

def extract_text_from_pdf(pdf_path: str) -> str:
    return extract_text(pdf_path)

def extract_github_link(pdf_path: str) -> Optional[str]:
    text = extract_text_from_pdf(pdf_path)
    matches = re.findall(r"https?://github\.com/[\w\-]+(?:/[\w\-]+)?", text)
    for match in matches:
        base_match = re.match(r"(https?://github\.com/[\w\-]+)", match)
        if base_match:
            return base_match.group(1).rstrip("/") + "/"
    doc = fitz.open(pdf_path)
    try:
        for page in doc:
            links = page.get_links()
            for link in links:
                uri = link.get("uri", "") or ""
                if "github.com" in uri.lower():
                    base_match = re.match(r"(https?://github\.com/[\w\-]+)", uri, flags=re.IGNORECASE)
                    if base_match:
                        return base_match.group(1).rstrip("/") + "/"
    finally:
        doc.close()
    return None

def scrape_github_data(github_url: str) -> Dict[str, List[str] | str]:
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    driver = webdriver.Chrome(options=options)
    try:
        driver.get(github_url)
        time.sleep(3)
        try:
            repos = driver.find_elements(By.CLASS_NAME, "repo")
            repo_names = [r.text.replace(" ", "").lower() for r in repos if r.text.strip()]
        except Exception:
            repo_names = []
        try:
            contribs = driver.find_element(By.CLASS_NAME, "js-yearly-contributions").text
        except Exception:
            contribs = "No activity"
        return {"repo_names": repo_names, "activity": contribs}
    finally:
        driver.quit()

def scrape_all_readmes(profile_url: str) -> List[Optional[str]]:
    driver = webdriver.Chrome()
    try:
        driver.get(profile_url.rstrip("/") + "/?tab=repositories")
        time.sleep(3)
        readmes: List[Optional[str]] = []
        last_height = driver.execute_script("return document.body.scrollHeight")
        while True:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
        repo_elements = driver.find_elements(By.CSS_SELECTOR, "a[itemprop='name codeRepository']")
        repo_links = [elem.get_attribute("href") for elem in repo_elements]
        for repo_url in repo_links:
            driver.get(repo_url)
            time.sleep(2)
            try:
                readme_element = driver.find_element(By.CSS_SELECTOR, "article.markdown-body")
                readmes.append(readme_element.text.strip())
            except Exception:
                readmes.append(None)
        return readmes
    finally:
        driver.quit()

def scrape_readmes_from_pdf(pdf_path: str) -> Optional[List[Optional[str]]]:
    profile_url = extract_github_link(pdf_path)
    if not profile_url:
        return None
    return scrape_all_readmes(profile_url)

def extract_projects_from_text(text: str):
    start_match = re.search(r"(?im)^\s*PROJECTS\s*$", text)
    if not start_match:
        return []
    start = start_match.end()
    stop_pat = r"(?im)^\s*(ACHIEVEMENTS|CERTIFICATION\S*|EXPERIENCE|LANGUAGE\S*|EDUCATION|SKILL\S*|INTERNSHIP\S*|SUMMARY|CONTACT)\s*$"
    stop_match = re.search(stop_pat, text[start:])
    end = start + stop_match.start() if stop_match else len(text)
    section = text[start:end].strip()
    lines = [l.strip() for l in section.splitlines() if l.strip()]

    titles = []
    for line in lines:
        if line.lower().startswith("technologies used"):
            continue
        if line.lower().startswith(("designed", "developed", "implemented")):
            continue
        if len(line.split()) <= 12 and not line.endswith("."):
            if line[0].isupper():
                titles.append(line)
    return list(dict.fromkeys(titles))

def classify_resume(score):
    if score >= 50:
        return "Likely Genuine"
    elif score > 0:
        return "Possibly Suspicious"
    else:
        return "Likely Fake"