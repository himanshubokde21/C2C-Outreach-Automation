"""Optional Playwright search. Results are saved for manual review before outreach."""
import re
from datetime import datetime
from urllib.parse import quote
from collections import Counter

from client_config import NON_USA_INDICATORS, US_INDICATORS, US_STATE_CODES

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
BENCH_TERMS = ["on my bench", "candidate available", "marketing my consultant", "available consultant", "hotlist"]
MISMATCH_TERMS = {"qa": ["qa engineer", "quality assurance"], "devops": ["devops engineer"], "salesforce": ["salesforce developer"]}


def is_usa_job(text):
    low = text.lower()
    if any(x in low for x in NON_USA_INDICATORS):
        return False
    if any(x in low for x in US_INDICATORS):
        return True
    if re.search(r"\b(?:remote|onsite|hybrid)\b.{0,25}\b(?:US|USA|United States)\b", text, re.I):
        return True
    return bool(re.search(r",\s*(" + "|".join(US_STATE_CODES) + r")\b", text, re.I))


def matches_strict_filter(text, role, exclusions=None):
    low = text.lower()
    if any(term in low for term in BENCH_TERMS + [x.lower() for x in (exclusions or [])]):
        return False, "bench or excluded keyword"
    if not is_usa_job(text):
        return False, "US location not established"
    role_low = role.lower()
    for domain, phrases in MISMATCH_TERMS.items():
        if domain not in role_low and any(phrase in low for phrase in phrases):
            return False, f"role mismatch: {domain}"
    return True, ""


async def scrape(role, limit=30, exclusions=None):
    print(f"Starting scraper function for {role}...", flush=True)
    try:
        from playwright.async_api import async_playwright
        from playwright.async_api import TimeoutError as PlaywrightTimeoutError
    except ImportError as exc:
        raise RuntimeError("Install requirements and run 'playwright install chromium'.") from exc
    from storage import ROOT
    session = ROOT / "session.json"
    if not session.exists():
        raise RuntimeError("No session.json. Run LinkedIn login setup first.")
    results = []
    stats = Counter()
    seen = set()
    print(f"Opening LinkedIn search for {role}...", flush=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        print("Chromium started; loading LinkedIn search...", flush=True)
        context = await browser.new_context(storage_state=str(session))
        page = await context.new_page()
        query = quote(f'{role} C2C -hotlist -fulltime -"available consultants" -bench')
        try:
            # LinkedIn may keep analytics requests open after rendering. Wait
            # only for the navigation commit, then wait for the actual page.
            await page.goto("https://www.linkedin.com/search/results/content/?keywords=" + query, wait_until="commit", timeout=30000)
        except PlaywrightTimeoutError:
            if "linkedin.com" not in page.url:
                raise
        try:
            await page.locator("main").wait_for(state="visible", timeout=20000)
        except PlaywrightTimeoutError:
            pass
        await page.wait_for_timeout(4000)
        landing_url = page.url
        landing_title = await page.title()
        landing_text = (await page.locator("body").inner_text())[:1200]
        print(f"Search page loaded: {landing_title} ({landing_url})", flush=True)
        if any(path in landing_url.lower() for path in ("/login", "/checkpoint", "/authwall")):
            await browser.close()
            raise RuntimeError(f"LinkedIn redirected the scraper to an authentication or security page ({landing_url}). Run option 2, finish login/checks, and press Enter only after the LinkedIn feed is visible.")
        if "sign in" in landing_text[:300].lower() and "join now" in landing_text[:700].lower():
            await browser.close()
            raise RuntimeError("The saved LinkedIn session is not authenticated. Run option 2 again and wait until the logged-in feed is visible before pressing Enter.")
        for _ in range(6):
            # LinkedIn changes its feed markup; try the current feed card markers
            # first, then fall back to update containers used by older layouts.
            locator = page.locator(
                "div[data-urn*='activity'], div.feed-shared-update-v2, div.occludable-update, "
                "[data-chameleon-result-urn], .search-content__result-item, "
                ".reusable-search__result-container, li.reusable-search__result-container"
            )
            cards = await locator.all()
            stats["cards_seen"] += len(cards)
            for card in cards:
                try:
                    await card.scroll_into_view_if_needed(timeout=1500)
                    # Expand truncated text so email addresses and location clues
                    # below LinkedIn's "...more" fold are included in extraction.
                    for button in await card.get_by_text(re.compile(r"(?:see\s*)?more", re.I)).all():
                        try:
                            if await button.is_visible():
                                await button.click(timeout=700)
                                await page.wait_for_timeout(100)
                        except Exception:
                            pass
                    text = (await card.inner_text(timeout=1500)).strip()
                except Exception:
                    stats["unreadable"] += 1
                    continue
                if not text:
                    continue
                fingerprint = re.sub(r"\s+", " ", text).strip()[:500]
                if fingerprint in seen:
                    stats["duplicate_cards"] += 1
                    continue
                seen.add(fingerprint)
                ok, _ = matches_strict_filter(text, role, exclusions)
                if not ok:
                    stats["filtered_out"] += 1
                    continue
                emails = EMAIL_RE.findall(text)
                if not emails:
                    links = await card.locator('a[href^="mailto:"]').all()
                    emails = [(await link.get_attribute("href")).split(":", 1)[-1] for link in links]
                if not emails:
                    stats["no_email"] += 1
                    continue
                author_locator = card.locator("a.update-components-actor__meta-link, a.update-components-actor__meta a, a[data-control-name='actor']")
                author = await author_locator.first.inner_text() if await author_locator.count() else ""
                results.append({"recruiter_name": author.splitlines()[0] if author.strip() else "", "recruiter_email": emails[0].lower(), "role": role, "post_url": "", "job_description": text, "email_sent_status": "pending", "timestamp": datetime.now().astimezone().isoformat(timespec="seconds")})
                stats["matches"] += 1
                if len(results) >= limit:
                    break
            if len(results) >= limit:
                break
            await page.mouse.wheel(0, 1600)
            await page.wait_for_timeout(1200)
        # LinkedIn's current search page uses generated class names and no
        # stable feed-card attributes. Recover post containers from their
        # mailto links and climb to the surrounding post text instead.
        if not results:
            # Include plain-text addresses as well as mailto links. Find the
            # smallest text-bearing div around each address, then expand to a
            # nearby profile-bearing post container when available.
            items = await page.locator("main").evaluate("""root => {
              const emailPattern = /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}/g;
              const emailTest = /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}/;
              const candidates = [...root.querySelectorAll('div')].map(el => ({el, text: (el.innerText || '').trim()}))
                .filter(x => x.text.length >= 120 && x.text.length <= 8000 && emailTest.test(x.text) && /(?:C2C|location|remote|hiring|job title)/i.test(x.text))
                .sort((a, b) => a.text.length - b.text.length);
              const found = new Map();
              for (const candidate of candidates) {
                emailPattern.lastIndex = 0;
                for (const email of (candidate.text.match(emailPattern) || [])) {
                  const key = email.toLowerCase();
                  if (found.has(key)) continue;
                  let card = candidate.el;
                  for (let parent = card.parentElement, i = 0; parent && parent !== root && i < 5; parent = parent.parentElement, i++) {
                    const parentText = (parent.innerText || '').trim();
                    if (parentText.length > 8000) break;
                    if (parent.querySelector("a[href*='/in/'], a[href*='/company/']")) { card = parent; break; }
                  }
                  const actor = card.querySelector("a[href*='/in/'], a[href*='/company/']");
                  const post = card.querySelector("a[href*='/feed/update/'], a[href*='/posts/']");
                  found.set(key, {email: key, text: (card.innerText || '').trim(), author: actor ? (actor.innerText || '').trim() : '', url: post ? post.href : ''});
                }
              }
              return [...found.values()];
            }""")
            for item in items:
                text = item["text"]
                fingerprint = re.sub(r"\s+", " ", text).strip()[:500]
                if fingerprint in seen:
                    continue
                seen.add(fingerprint)
                stats["cards_seen"] += 1
                ok, _ = matches_strict_filter(text, role, exclusions)
                if not ok:
                    stats["filtered_out"] += 1
                    continue
                results.append({"recruiter_name": item.get("author", "").splitlines()[0] if item.get("author", "").strip() else "", "recruiter_email": item["email"].lower(), "role": role, "post_url": item.get("url", ""), "job_description": text, "email_sent_status": "pending", "timestamp": datetime.now().astimezone().isoformat(timespec="seconds")})
                stats["matches"] += 1
                if len(results) >= limit:
                    break
        selector_counts = {}
        page_structure = {}
        if not results:
            selector_counts = {selector: await page.locator(selector).count() for selector in ("main", "article", "div[data-urn]", "[data-view-name]", "[data-chameleon-result-urn]", "div.feed-shared-update-v2")}
            page_structure = await page.evaluate("""() => {
              const root = document.querySelector('main') || document.body;
              const all = [...root.querySelectorAll('*')];
              const sample = all.filter(el => (el.innerText || '').includes('C2C and W2 positions/ Direct clients'))
                .sort((a, b) => (a.innerText || '').length - (b.innerText || '').length).slice(0, 5)
                .map(el => { let n = el, chain = []; for (let i = 0; n && i < 6; i++, n = n.parentElement) chain.push({node: n.tagName.toLowerCase() + '.' + (typeof n.className === 'string' ? n.className.trim().split(/\\s+/).slice(0, 3).join('.') : ''), length: (n.innerText || '').length}); return {length: (el.innerText || '').length, chain}; });
              const text = root.innerText || '';
              const emails = text.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}/g) || [];
              const emailPaths = [...root.querySelectorAll('a[href^="mailto:"]')].slice(0, 3).map(link => { let n = link, chain = []; for (let i = 0; n && i < 8; i++, n = n.parentElement) chain.push({node: n.tagName.toLowerCase() + '.' + (typeof n.className === 'string' ? n.className.trim().split(/\\s+/).slice(0, 3).join('.') : ''), length: (n.innerText || '').length}); return chain; });
              return {email_count: emails.length, email_links: root.querySelectorAll('a[href^="mailto:"]').length, title_nodes: sample, email_paths: emailPaths};
            }""")
        await context.close()
        await browser.close()
    print(f"{role}: saw {stats['cards_seen']} feed card(s), {stats['filtered_out']} filtered by location/exclusions, {stats['no_email']} had no visible email, {stats['matches']} matched.")
    if not results:
        print(f"LinkedIn page diagnostic: title={landing_title!r}, URL={landing_url}")
        print("Page text preview:", ascii(re.sub(r"\s+", " ", landing_text)[:500]))
        print("Selector counts:", selector_counts)
        print("Page structure:", page_structure)
        print("If the preview shows search results, LinkedIn's result-card markup has changed; share this diagnostic so the selector can be matched to the page.")
    return results
