page.goto("https://muse.ai/", wait_until="domcontentloaded")
page.wait_for_timeout(4000)
print("URL:", page.url)
print("TITLE:", page.title())
shot("01-home")
text(limit=2500)
print("--- inputs ---")
for el in page.query_selector_all("input,textarea,button"):
    try:
        print(el.evaluate("e=>e.tagName"), "|", (el.get_attribute("type") or ""), "|",
              (el.get_attribute("name") or ""), "|", (el.get_attribute("placeholder") or ""),
              "|", (el.inner_text() or "")[:40].replace("\n", " "))
    except Exception as e:
        print("err", e)
