print("URL:", page.url)
print("history len:", page.evaluate("history.length"))
page.keyboard.press("Escape")
page.wait_for_timeout(500)
page.click('[data-testid="hatch-nav-create-space"]')
page.wait_for_timeout(2000)
shot("08-create-space")
for el in page.query_selector_all("input,textarea,button,[role=dialog]")[:40]:
    try:
        print(el.evaluate("e=>e.tagName"), "|", (el.get_attribute("aria-label") or ""), "|",
              (el.get_attribute("placeholder") or ""), "|", repr((el.inner_text() or "")[:60].replace("\n", " ")))
    except Exception:
        pass
print("--- dialog text ---")
d = page.query_selector("[role=dialog]")
if d:
    print(d.inner_text()[:500])
