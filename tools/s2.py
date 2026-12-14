import os

inp = page.query_selector('input[placeholder="Mobile number or email"]') or page.query_selector("input")
inp.click()
inp.fill(os.environ.get("MUSE_EMAIL", "<your-muse-account-email>"))
page.wait_for_timeout(500)
page.click('button[type="submit"]')
page.wait_for_timeout(6000)
print("URL:", page.url)
print("TITLE:", page.title())
shot("02-after-email")
text(limit=2000)
print("--- inputs ---")
for el in page.query_selector_all("input,button,[role=button]")[:40]:
    try:
        print(el.evaluate("e=>e.tagName"), "|", (el.get_attribute("type") or ""), "|",
              (el.get_attribute("placeholder") or ""), "|", (el.get_attribute("aria-label") or ""),
              "|", (el.inner_text() or "")[:50].replace("\n", " "))
    except Exception as e:
        print("err", e)
