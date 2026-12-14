print("URL:", page.url)
print("TITLE:", page.title())
shot("03b-state")
text(limit=1500)
print("--- el ---")
for el in page.query_selector_all("input,button,[role=button],a")[:50]:
    try:
        print(el.evaluate("e=>e.tagName"), "|", (el.get_attribute("type") or ""), "|",
              (el.get_attribute("placeholder") or ""), "|", (el.get_attribute("aria-label") or ""),
              "|", (el.inner_text() or "")[:60].replace("\n", " "))
    except Exception as e:
        print("err", e)
