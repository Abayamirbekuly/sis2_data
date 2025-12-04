"""Selenium scraper for Kaspi.kz smartphone listings with pagination.

Saves raw results to `project/data/raw_products.json`.
"""
import os
import time
import json
import argparse
import logging
import re
from typing import List, Dict

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import (
    NoSuchElementException, 
    TimeoutException, 
    StaleElementReferenceException,
    ElementClickInterceptedException
)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(ROOT, "data")
RAW_PATH = os.path.join(DATA_DIR, "raw_products.json")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("kaspi_scraper")

CATEGORY_URL = (
    "https://kaspi.kz/shop/c/smartphones%20and%20gadgets/?source=kaspikz"
)


def _ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def _text_to_int_price(text: str) -> int:
    # Extract digits and return integer price (tenge)
    if not text:
        return None
    digits = re.sub(r"[^0-9]", "", text)
    if digits == "":
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def _extract_from_product_page(driver) -> Dict:
    """Extract product data from Kaspi product page with improved selectors."""
    data = {"name": None, "price": None, "rating": None, "reviews_count": None}
    
    try:
        # Get name from h1 or page title
        try:
            el = driver.find_element(By.TAG_NAME, "h1")
            data["name"] = el.text.strip()
        except Exception:
            try:
                title_el = driver.find_element(By.CSS_SELECTOR, "[property='og:title']")
                data["name"] = title_el.get_attribute("content")
            except Exception:
                data["name"] = None
    except Exception:
        pass

    try:
        # Price extraction: look for text with tenge symbol or specific price classes
        price_text = None
        
        # Try multiple strategies
        price_selectors = [
            "//span[contains(@class, 'price') or contains(@class, 'Price')]",
            "//div[contains(@class, 'price') or contains(@class, 'Price')]",
            "//*[contains(text(), '₸')]",
        ]
        
        for selector in price_selectors:
            try:
                els = driver.find_elements(By.XPATH, selector)
                for el in els:
                    txt = el.text or ""
                    if txt.strip():
                        price_text = txt
                        break
                if price_text:
                    break
            except Exception:
                pass
        
        if price_text:
            data["price"] = _text_to_int_price(price_text)
    except Exception:
        pass

    try:
        # Rating: look for star ratings or numeric ratings
        rating_text = None
        try:
            rating_el = driver.find_element(By.XPATH, 
                "//*[contains(@class, 'rating') or contains(@class, 'Rating') or contains(@class, 'stars')]")
            rating_text = rating_el.text
        except Exception:
            pass
        
        if rating_text:
            m = re.search(r'([0-4]\.?[0-9]*)', rating_text)
            if m:
                try:
                    data["rating"] = float(m.group(1))
                except Exception:
                    pass
    except Exception:
        pass

    try:
        # Reviews count: look for review/comment counts
        reviews_text = None
        try:
            reviews_el = driver.find_element(By.XPATH, 
                "//*[contains(text(), 'отзыв') or contains(text(), 'отзывов') or contains(text(), 'отзывов')]")
            reviews_text = reviews_el.text
        except Exception:
            pass
        
        if reviews_text:
            m = re.search(r'(\d+)', reviews_text)
            if m:
                try:
                    data["reviews_count"] = int(m.group(1))
                except Exception:
                    pass
    except Exception:
        pass

    return data


def scrape(min_items: int = 100, headless: bool = True, max_pages: int = 200) -> List[Dict]:
    """Run the scraper with pagination support.

    Strategy:
    1. Open the category page
    2. Collect all product links from current page
    3. Open each product link in new tab and extract data
    4. Look for the "Next" button (button[aria-label="Следующая страница"])
    5. If found and enabled, click it and repeat steps 2-4
    6. Continue until button is disabled or we have min_items results
    """
    _ensure_data_dir()

    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option('useAutomationExtension', False)

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_window_size(1200, 900)
    wait = WebDriverWait(driver, 10)

    try:
        logger.info("Opening category page")
        driver.get(CATEGORY_URL)
        time.sleep(3)

        results = []
        page_count = 0
        processed_links = set()

        # Loop through pages
        while page_count < max_pages and len(results) < min_items:
            page_count += 1
            logger.info("========== PAGE %d ==========", page_count)

            # STEP 1: Collect all product links on current page
            logger.info("Collecting product links from page %d", page_count)
            page_links = []
            try:
                a_elements = driver.find_elements(By.CSS_SELECTOR, "a[href*='/shop/p/']")
                for a in a_elements:
                    try:
                        href = a.get_attribute("href")
                        if href and '/shop/p/' in href:
                            clean_href = href.split('?')[0]
                            if clean_href not in processed_links:
                                page_links.append(clean_href)
                                processed_links.add(clean_href)
                    except Exception:
                        pass
                logger.info("Found %d new product links on page %d", len(page_links), page_count)
            except Exception as e:
                logger.warning("Error collecting links: %s", str(e)[:50])

            # STEP 2: Open each link and extract data
            for i, href in enumerate(page_links):
                if len(results) >= min_items:
                    logger.info("Reached target of %d items", min_items)
                    break

                try:
                    logger.info("  Product %d/%d: %s", i + 1, len(page_links), href[-40:])
                    driver.execute_script("window.open(arguments[0]);", href)
                    driver.switch_to.window(driver.window_handles[-1])
                    time.sleep(1.0)

                    data = _extract_from_product_page(driver)
                    data["link"] = href
                    if not data.get("name"):
                        data["name"] = driver.title or f"Product"
                    
                    results.append(data)
                    logger.info("    ✓ %s | $%s", data.get("name", "?")[:45], data.get("price", "?"))

                    driver.close()
                    driver.switch_to.window(driver.window_handles[0])
                except Exception as e:
                    logger.warning("    ✗ Failed: %s", str(e)[:40])
                    try:
                        if len(driver.window_handles) > 1:
                            driver.close()
                            driver.switch_to.window(driver.window_handles[0])
                    except Exception:
                        pass
                    continue

            logger.info("Page %d: Extracted %d products (total: %d)", page_count, len(page_links), len(results))

            # STEP 3: Check if we have enough results
            if len(results) >= min_items:
                logger.info("Reached minimum %d items, stopping", min_items)
                break

            # STEP 4: Find and click the "Next" button
            logger.info("Looking for Next button...")
            next_button = None
            try:
                # Try to find the next-page button by aria-label
                next_button = driver.find_element(By.CSS_SELECTOR, "button[aria-label='Следующая страница']")
                
                # Check if button is enabled (not disabled)
                if next_button.get_attribute("disabled") is not None:
                    logger.info("Next button is disabled, stopping pagination")
                    break

                logger.info("Found Next button, clicking...")
                driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                time.sleep(0.5)
                driver.execute_script("arguments[0].click();", next_button)
                logger.info("Clicked Next button")
                time.sleep(2)

            except NoSuchElementException:
                logger.info("Next button not found, end of pages reached")
                break
            except ElementClickInterceptedException:
                logger.warning("Next button click intercepted, retrying...")
                time.sleep(1)
                try:
                    driver.execute_script("arguments[0].click();", next_button)
                    time.sleep(2)
                except Exception as e:
                    logger.warning("Retry failed: %s", str(e)[:30])
                    break
            except Exception as e:
                logger.warning("Error clicking next button: %s", str(e)[:50])
                break

        logger.info("\n========== SCRAPING COMPLETE ==========")
        logger.info("Total pages processed: %d", page_count)
        logger.info("Total products extracted: %d", len(results))

        # Save raw JSON
        with open(RAW_PATH, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        logger.info("Scraping finished. Saved %d raw items to %s", len(results), RAW_PATH)
        return results

    finally:
        driver.quit()


def main():
    parser = argparse.ArgumentParser(description="Kaspi.kz scraper")
    parser.add_argument("--min", type=int, default=100, help="Minimum number of records to collect")
    parser.add_argument("--headless", action="store_true", help="Run browser headless")
    args = parser.parse_args()
    scrape(min_items=args.min, headless=args.headless)


if __name__ == "__main__":
    main()
