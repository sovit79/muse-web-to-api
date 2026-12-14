btns = page.query_selector_all("button")
target = None
for b in btns:
    t = (b.inner_text() or "").strip()
    if t.startswith("Han KJ"):
        target = b
        print("picked:", t.replace("\n", " | "))
        break
assert target is not None, "no Han KJ button"
target.click()
page.wait_for_timeout(10000)
print("URL:", page.url)
print("TITLE:", page.title())
shot("04-after-account")
text(limit=2000)
print("--- el ---")
for el in page.query_selector_all("input,textarea,button,[contenteditable=true]")[:50]:
    try:
        print(el.evaluate("e=>e.tagName"), "|", (el.get_attribute("type") or ""), "|",
              (el.get_attribute("placeholder") or ""), "|", (el.get_attribute("aria-label") or ""),
              "|", (el.inner_text() or "")[:60].replace("\n", " "))
    except Exception as e:
        print("err", e)
