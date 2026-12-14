code = os.environ.get("MUSE_CODE", "").strip()
assert code, "no code"
inp = page.query_selector('input[placeholder="6-digit security code"]') or page.query_selector('input[type=text]')
inp.click()
inp.fill(code)
page.wait_for_timeout(400)
page.click('button[type="submit"]')
page.wait_for_timeout(8000)
print("URL:", page.url)
print("TITLE:", page.title())
shot("03-after-code")
text(limit=2000)
print("--- buttons ---")
for el in page.query_selector_all("button,[role=button],a")[:40]:
    try:
        print(el.evaluate("e=>e.tagName"), "|", (el.get_attribute("aria-label") or ""),
              "|", (el.inner_text() or "")[:60].replace("\n", " "))
    except Exception as e:
        print("err", e)
