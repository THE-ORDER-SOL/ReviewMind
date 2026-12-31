"""Exercise the deployed public page from a clean browser, without secrets."""
from os import environ
from time import sleep
from playwright.sync_api import sync_playwright, expect

owner, repo = environ["GITHUB_REPOSITORY"].split("/")
url = f"https://{owner.lower()}.github.io/{repo}/?build={environ['GITHUB_SHA']}#chat"

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width":390,"height":844})
    for attempt in range(6):
        response = page.goto(url, wait_until="domcontentloaded")
        if response and response.ok and page.locator("#chat").is_visible():
            break
        sleep(5)
    expect(page.locator("#chat")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    field = page.locator("#chatInput")
    expect(page.locator("#chatStats")).to_have_text("2.09%")
    for question, expected in [("只看 2022 年呢？","2.57%"),("只看已验证购买","1.93%"),("换成配送呢？","8.45%")]:
        field.fill(question)
        field.press("Enter")
        expect(page.locator("#chatStats")).to_have_text(expected)
        print(question, page.locator("#chatFraction").inner_text(), expected)
    page.locator("#clearTurns").click()
    expect(page.locator("#threadList section")).to_have_count(0)
    page.set_viewport_size({"width":1280,"height":900})
    field.fill("低星里有多少条提到退款？")
    field.press("Enter")
    expect(page.locator("#chatFraction")).to_have_text("85 条命中 / 4067 条正文")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("button", name="数据集分析").click()
    expect(page.locator("#summaryGrid")).to_contain_text("16,216")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.set_viewport_size({"width":390,"height":844})
    page.locator("#yearPick").get_by_text("2022").click()
    page.locator("#purchasePick").get_by_text("仅已验证购买").click()
    expect(page.locator("#summaryGrid")).to_contain_text("23.54%")
    page.locator("#trendChart button").first.click()
    expect(page.locator("#trendRead")).to_contain_text("2022-01")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    browser.close()
