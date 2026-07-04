
# ============================================================
# SULEKHA GYM SCRAPER - DELHI
# Playwright + BeautifulSoup + pandas
#
# Features:
# 1. Loads all listings using #listings-view-more
# 2. Extracts gym name, address, rating, reviews and card text
# 3. Opens each gym profile page in a new tab
# 4. Extracts optional overview, contact person, working hours,
#    social media links, email IDs, phone numbers and website links
# 5. Uses try/except, selector fallbacks, delays and duplicate checks
#
# Install:
# pip install playwright beautifulsoup4 pandas lxml
# playwright install chromium
# ============================================================

import os
import re
import time
import random
from datetime import datetime
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


# ============================================================
# CONFIGURATION
# ============================================================
locations = ["delhi","faridabad", "ghaziabad", "gurgaon", "noida"]
categories = ["gyms", "zumba-dance-classes", "kick-boxing-classes", "karate-classes", "taekwon-do-classes", 
              "yoga-classes", "calisthenics-classes", "pilates-classes"]
colate_files = []
for loc in locations:
    for cat in categories:
        start_url = f"https://www.sulekha.com/{cat}/{loc}"
        output_file = f"Scraper_ETL/Metadata/{cat}/sulekha_{loc}_{cat}_detailed.csv"
        colate_files.append(output_file)

    HEADLESS = False
    MAX_VIEW_MORE_CLICKS = 30
    MAX_DETAIL_PAGES = None          # Example: 20 for testing; None = all detected gyms

    PAGE_TIMEOUT = 60_000            # milliseconds
    ACTION_TIMEOUT = 15_000          # milliseconds

    MIN_DELAY = 1.5
    MAX_DELAY = 3.5

    USER_AGENTS = [
        (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) "
            "Gecko/20100101 Firefox/125.0"
        ),
        (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
            "Version/17.4 Safari/605.1.15"
        ),
    ]


    # ============================================================
    # GENERAL HELPERS
    # ============================================================

    def human_delay(min_seconds=MIN_DELAY, max_seconds=MAX_DELAY):
        """Random delay between browser actions."""
        time.sleep(random.uniform(min_seconds, max_seconds))


    def clean_text(value):
        """Normalize whitespace and return None for blank values."""
        if not value:
            return None

        value = re.sub(r"\s+", " ", str(value)).strip()
        return value if value else None


    def unique_join(values, separator=" | "):
        """Remove blank/duplicate values while preserving order."""
        cleaned = []

        for value in values:
            value = clean_text(value)

            if value and value not in cleaned:
                cleaned.append(value)

        return separator.join(cleaned) if cleaned else None


    def extract_emails(text):
        """Extract all unique email IDs from text."""
        if not text:
            return []

        emails = re.findall(
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
            text,
        )

        return list(dict.fromkeys(emails))


    def extract_phone_numbers(text):
        """Extract likely Indian phone numbers from page text."""
        if not text:
            return []

        patterns = [
            r"(?:\+91[\s-]?)?[6-9]\d{9}",
            r"\+?\d[\d\s().-]{7,}\d",
        ]

        phones = []

        for pattern in patterns:
            matches = re.findall(pattern, text)

            for phone in matches:
                phone = clean_text(phone)

                if phone and phone not in phones:
                    phones.append(phone)

        return phones


    def normalize_review_count(review_text):
        """Convert '1,250 Reviews' into '1250'."""
        if not review_text:
            return None

        match = re.search(r"([\d,]+)", review_text)

        if match:
            return match.group(1).replace(",", "")

        return clean_text(review_text)


    # ============================================================
    # BEAUTIFULSOUP CARD HELPERS
    # ============================================================

    def safe_bs4_text(element, selectors):
        """Try multiple CSS selectors and return first non-empty text."""
        for selector in selectors:
            try:
                node = element.select_one(selector)

                if node:
                    text = clean_text(node.get_text(" ", strip=True))

                    if text:
                        return text

            except Exception:
                continue

        return None


    def safe_bs4_href(element, selectors):
        """Try multiple selectors and return the first href."""
        for selector in selectors:
            try:
                node = element.select_one(selector)

                if node and node.get("href"):
                    return clean_text(node.get("href"))

            except Exception:
                continue

        return None


    def get_listing_cards(soup):
        """
        Find actual gym listing cards.
        The first selector should work for the current Sulekha layout.
        Fallback selectors protect against small HTML layout changes.
        """
        selectors = [
            "#business-list #ls-business-card-list > div",
            "#ls-business-card-list > div",
            "#business-list [id*='business-card']",
            "#business-list .business-card",
        ]

        for selector in selectors:
            try:
                cards = soup.select(selector)

                valid_cards = [
                    card
                    for card in cards
                    if len(card.get_text(" ", strip=True)) > 25
                ]

                if valid_cards:
                    return valid_cards

            except Exception:
                continue

        return []


    def extract_listing_card(card, start_url):
        """
        Extract data from a single gym card.
        Uses card-relative selectors, NOT nth-child selectors.
        """

        gym_name = safe_bs4_text(
            card,
            [
                "h3",
                "a h3",
                "a[href] h3",
            ],
        )

        gym_address = safe_bs4_text(
            card,
            [
                "address",
                "[class*='address']",
            ],
        )

        rating = safe_bs4_text(
            card,
            [
                "span.font-bold.h-5.leading-5.text-gray-800.text-lg",
                "span[class*='font-bold'][class*='text-gray-800']",
                "[class*='rating'] span",
            ],
        )

        reviews_raw = safe_bs4_text(
            card,
            [
                "span.text-gray-600.text-sm a",
                "a[href*='review']",
                "a[class*='review']",
            ],
        )

        no_of_reviews = normalize_review_count(reviews_raw)

        profile_href = safe_bs4_href(
            card,
            [
                "a:has(h3)",
                "h3 a[href]",
                "a[href] h3",
            ],
        )

        profile_url = None

        if profile_href:
            profile_url = urljoin(start_url, profile_href)

        # Card description may not be available for every listing.
        description = safe_bs4_text(
            card,
            [
                "[class*='description']",
                "[class*='desc']",
                "p",
                "div[class*='line-clamp']",
            ],
        )

        # Avoid accidentally storing gym name or address as description.
        if description == gym_name or description == gym_address:
            description = None

        raw_listing_text = clean_text(card.get_text(" ", strip=True))

        return {
            "Gym Name": gym_name,
            "Gym Address": gym_address,
            "Rating": rating,
            "Number of Reviews": no_of_reviews,
            "Listing Description": description,
            "Profile URL": profile_url,
            "Raw Listing Text": raw_listing_text,
            "Source URL": start_url,
            "Scraped On": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }


    # ============================================================
    # PLAYWRIGHT DETAIL PAGE HELPERS
    # ============================================================

    def safe_page_text(page, selectors):
        """Try selectors one by one and return first visible text."""
        for selector in selectors:
            try:
                locator = page.locator(selector).first

                if locator.count() > 0:
                    text = clean_text(locator.inner_text(timeout=5_000))

                    if text:
                        return text

            except Exception:
                continue

        return None


    def safe_page_all_text(page, selectors):
        """Collect all visible text values from multiple selectors."""
        results = []

        for selector in selectors:
            try:
                locator = page.locator(selector)

                if locator.count() == 0:
                    continue

                texts = locator.all_inner_texts()

                for text in texts:
                    text = clean_text(text)

                    if text and text not in results:
                        results.append(text)

                if results:
                    return results

            except Exception:
                continue

        return results


    def extract_social_contact_data(page):
        """
        Extract social links, website links, emails and phones.
        It starts with #socialMediaSection and uses fallback sections.
        """

        social_media_links = []
        all_links = []
        combined_text = ""

        section_selectors = [
            "#socialMediaSection",
            "#overviewContentSection",
            "#contactSection",
            "[id*='contact']",
            "[class*='contact']",
        ]

        social_domains = [
            "facebook.com",
            "instagram.com",
            "linkedin.com",
            "twitter.com",
            "x.com",
            "youtube.com",
            "whatsapp.com",
            "wa.me",
            "t.me",
        ]

        for selector in section_selectors:
            try:
                section = page.locator(selector).first

                if section.count() == 0:
                    continue

                try:
                    section_text = section.inner_text(timeout=5_000)
                    combined_text += " " + section_text
                except Exception:
                    pass

                links = section.locator("a").evaluate_all(
                    """
                    elements => elements.map(a => ({
                        href: a.href || '',
                        text: (a.innerText || '').trim(),
                        aria: a.getAttribute('aria-label') || '',
                        title: a.getAttribute('title') || ''
                    }))
                    """
                )

                for link in links:
                    href = clean_text(link.get("href"))
                    text = clean_text(link.get("text"))
                    aria = clean_text(link.get("aria"))
                    title = clean_text(link.get("title"))

                    if not href:
                        continue

                    if href not in all_links:
                        all_links.append(href)

                    link_check_text = f"{href} {text} {aria} {title}".lower()

                    if any(domain in link_check_text for domain in social_domains):
                        if href not in social_media_links:
                            social_media_links.append(href)

            except Exception:
                continue

        emails = extract_emails(combined_text)
        phones = extract_phone_numbers(combined_text)

        # Check mailto: and tel: URLs too.
        for link in all_links:
            if link.startswith("mailto:"):
                email = link.replace("mailto:", "").split("?")[0].strip()

                if email and email not in emails:
                    emails.append(email)

            elif link.startswith("tel:"):
                phone = link.replace("tel:", "").strip()

                if phone and phone not in phones:
                    phones.append(phone)

        # Website links exclude social, tel and mailto links.
        website_links = []

        for link in all_links:
            link_lower = link.lower()

            is_social = any(domain in link_lower for domain in social_domains)
            is_phone = link_lower.startswith("tel:")
            is_email = link_lower.startswith("mailto:")

            if not is_social and not is_phone and not is_email:
                if link not in website_links:
                    website_links.append(link)

        return {
            "Center Website Links": unique_join(website_links),
            "Social Media Links": unique_join(social_media_links),
            "Email Addresses": unique_join(emails),
            "Phone Numbers": unique_join(phones),
            "All Contact / External Links": unique_join(all_links),
        }


    def scrape_profile_page(context, profile_url):
        """
        Open one gym profile page in a separate tab and safely extract
        optional detail sections.
        """

        detail_data = {
            "Center Overview": None,
            "Contact Person": None,
            "Working Hours": None,
            "Center Website Links": None,
            "Social Media Links": None,
            "Email Addresses": None,
            "Phone Numbers": None,
            "All Contact / External Links": None,
        }

        if not profile_url:
            return detail_data

        detail_page = None

        try:
            detail_page = context.new_page()
            detail_page.set_default_timeout(ACTION_TIMEOUT)

            detail_page.goto(
                profile_url,
                wait_until="domcontentloaded",
                timeout=PAGE_TIMEOUT,
            )

            human_delay(2, 4)

            # Optional center overview
            try:
                detail_data["Center Overview"] = safe_page_text(
                    detail_page,
                    [
                        "#overviewContentSection > div.group.description > div > p",
                        "#overviewContentSection .group.description p",
                        "#overviewContentSection [class*='description'] p",
                        "#overviewContentSection p",
                    ],
                )
            except Exception:
                pass

            # Optional contact person
            try:
                detail_data["Contact Person"] = safe_page_text(
                    detail_page,
                    [
                        (
                            "#overviewContentSection > div:nth-child(5) "
                            "> div.additionals.three-column > div:nth-child(1) > p"
                        ),
                        "#overviewContentSection .additionals.three-column div p",
                        "#overviewContentSection [class*='additionals'] div p",
                    ],
                )
            except Exception:
                pass

            # Optional working hours
            try:
                working_hours = safe_page_all_text(
                    detail_page,
                    [
                        "#faqBlock > div.sk-collapse > div > div.sk-data > div > ul > li",
                        "#faqBlock ul li",
                        "[class*='working-hours'] li",
                        "[class*='working'] li",
                        "[class*='hours'] li",
                    ],
                )

                if working_hours:
                    detail_data["Working Hours"] = unique_join(working_hours)

            except Exception:
                pass

            # Optional social media/contact section
            try:
                social_contact_data = extract_social_contact_data(detail_page)
                detail_data.update(social_contact_data)
            except Exception:
                pass

        except PlaywrightTimeoutError:
            print(f"      Timeout: {profile_url}")

        except Exception as error:
            print(f"      Detail page error: {error}")

        finally:
            if detail_page:
                try:
                    detail_page.close()
                except Exception:
                    pass

        return detail_data


    # ============================================================
    # LOAD MORE LISTINGS
    # ============================================================

    def click_view_more_until_finished(page):
        """
        Repeatedly click #listings-view-more until no more cards load.
        """

        previous_count = 0

        for click_number in range(1, MAX_VIEW_MORE_CLICKS + 1):
            try:
                cards_before = page.locator("#ls-business-card-list > div").count()

                button = page.locator("#listings-view-more").first

                if button.count() == 0:
                    print("View More button no longer exists.")
                    break

                if not button.is_visible():
                    print("View More button is not visible.")
                    break

                disabled = button.get_attribute("disabled")
                aria_disabled = button.get_attribute("aria-disabled")

                if disabled is not None or aria_disabled == "true":
                    print("View More button is disabled.")
                    break

                print(
                    f"View More click {click_number}: "
                    f"{cards_before} cards currently loaded."
                )

                button.scroll_into_view_if_needed()
                human_delay(1, 2)

                button.click(timeout=ACTION_TIMEOUT)

                try:
                    page.wait_for_function(
                        """
                        oldCount => document.querySelectorAll(
                            '#ls-business-card-list > div'
                        ).length > oldCount
                        """,
                        arg=cards_before,
                        timeout=15_000,
                    )
                except PlaywrightTimeoutError:
                    pass

                human_delay(2, 4)

                cards_after = page.locator("#ls-business-card-list > div").count()
                print(f"Cards after click: {cards_after}")

                if cards_after <= cards_before and cards_before <= previous_count:
                    print("No new cards loaded. Stopping View More loop.")
                    break

                previous_count = cards_after

            except Exception as error:
                print(f"View More error: {error}")
                break


    # ============================================================
    # MAIN SCRAPER
    # ============================================================

    def scrape_sulekha_gyms():
        all_records = []
        user_agent = random.choice(USER_AGENTS)

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=HEADLESS,
                slow_mo=random.randint(50, 150),
            )

            context = browser.new_context(
                user_agent=user_agent,
                viewport={"width": 1440, "height": 900},
                locale="en-IN",
                timezone_id="Asia/Kolkata",
            )

            listing_page = context.new_page()
            listing_page.set_default_timeout(ACTION_TIMEOUT)

            try:
                print(f"Opening listing page: {start_url}")

                listing_page.goto(
                    start_url,
                    wait_until="domcontentloaded",
                    timeout=PAGE_TIMEOUT,
                )

                human_delay(3, 6)

                try:
                    listing_page.wait_for_selector(
                        "#business-list",
                        timeout=30_000,
                    )
                    print("Business list loaded.")
                except PlaywrightTimeoutError:
                    print("Warning: #business-list was not found.")

                # Trigger initial lazy loading.
                for _ in range(4):
                    listing_page.mouse.wheel(0, random.randint(500, 1000))
                    human_delay(1, 2)

                # Load more listing cards.
                click_view_more_until_finished(listing_page)

                # Parse rendered listing HTML while context is still open.
                soup = BeautifulSoup(listing_page.content(), "lxml")
                cards = get_listing_cards(soup)

                print(f"\nTotal listing cards detected: {len(cards)}\n")

                # Extract profile URLs and card-level information first.
                listing_records = []

                for card_number, card in enumerate(cards, start=1):
                    try:
                        record = extract_listing_card(card, start_url)

                        if not record["Gym Name"]:
                            continue

                        listing_records.append(record)

                    except Exception as error:
                        print(f"Card parsing error at card {card_number}: {error}")

                # Remove duplicate listing cards before opening profiles.
                unique_records = []
                seen_keys = set()

                for record in listing_records:
                    key = (
                        record.get("Gym Name"),
                        record.get("Gym Address"),
                        record.get("Profile URL"),
                    )

                    if key not in seen_keys:
                        seen_keys.add(key)
                        unique_records.append(record)

                print(f"Unique gym records detected: {len(unique_records)}\n")

                # Open each gym profile page.
                for index, record in enumerate(unique_records, start=1):
                    if MAX_DETAIL_PAGES and index > MAX_DETAIL_PAGES:
                        print("Detail page limit reached.")
                        break

                    gym_name = record.get("Gym Name", "Unknown Gym")
                    profile_url = record.get("Profile URL")

                    print(
                        f"[{index}/{len(unique_records)}] "
                        f"Extracting profile details: {gym_name}"
                    )

                    try:
                        profile_data = scrape_profile_page(
                            context=context,
                            profile_url=profile_url,
                        )

                        record.update(profile_data)

                    except Exception as error:
                        print(f"   Profile extraction error: {error}")

                    all_records.append(record)
                    human_delay(1.5, 3.5)

            except Exception as error:
                print(f"Main scraper error: {error}")

            finally:
                browser.close()

        # ========================================================
        # SAVE OUTPUT
        # ========================================================

        if not all_records:
            print("No records were extracted.")
            return pd.DataFrame()

        dataframe = pd.DataFrame(all_records)

        # Keep all meaningful records. This only removes exact repeated rows.
        dataframe.drop_duplicates(inplace=True)
        dataframe.reset_index(drop=True, inplace=True)

        dataframe.to_csv(
            output_file,
            index=False,
            encoding="utf-8-sig",
        )

        print("\n" + "=" * 65)
        print("SCRAPING COMPLETED")
        print(f"Total gym records saved: {len(dataframe)}")
        print(f"Output file: {os.path.abspath(output_file)}")
        print("=" * 65)

        return dataframe


    # ============================================================
    # RUN SCRIPT
    # ============================================================

    if __name__ == "__main__":
        final_dataframe = scrape_sulekha_gyms()

        if not final_dataframe.empty:
            print("\nFirst 10 extracted records:\n")
            print(final_dataframe.head(10).to_string(index=False))

Files = colate_files
for file in Files:
    print(file)