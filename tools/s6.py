print("URL:", page.url)
print("TITLE:", page.title())
print("COOKIES:", len(ctx.cookies()))
names = sorted({c["name"] for c in ctx.cookies() if "muse.ai" in c["domain"] or "meta" in c["domain"]})
print("NAMES:", names)
print("--- composer candidates ---")
for el in page.query_selector_all("[contenteditable=true], textarea, [role=textbox]")[:15]:
    print(el.evaluate("e=>e.tagName"), "|", el.evaluate("e=>e.getAttribute('contenteditable')"),
          "|", (el.get_attribute("placeholder") or ""), "|", (el.get_attribute("aria-label") or ""),
          "|", (el.get_attribute("data-testid") or ""))
print("--- buttons ---")
for el in page.query_selector_all("button")[:40]:
    print((el.get_attribute("aria-label") or ""), "|", (el.inner_text() or "")[:40].replace("\n"," "))
shot("06-now")
