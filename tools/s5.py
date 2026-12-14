print("URL:", page.url)
print("TITLE:", page.title())
shot("05-loggedin")
cookies = ctx.cookies()
print("COOKIES:", len(cookies), "domains:", sorted({c["domain"] for c in cookies}))
names = sorted({c["name"] for c in cookies if "muse.ai" in c["domain"] or "meta" in c["domain"]})
print("NAMES:", names)
import json, stat
with open("/home/sovit/muse-web-to-api/.cookies.json", "w", encoding="utf-8") as f:
    json.dump(cookies, f)
os.chmod("/home/sovit/muse-web-to-api/.cookies.json", 0o600)
print("saved cookies file")
print("--- composer candidates ---")
for el in page.query_selector_all("[contenteditable=true], textarea, [role=textbox]")[:15]:
    print(el.evaluate("e=>e.tagName"), "|", el.evaluate("e=>e.getAttribute('contenteditable')"),
          "|", (el.get_attribute("placeholder") or ""), "|", (el.get_attribute("aria-label") or ""),
          "|", (el.get_attribute("data-testid") or ""))
print("--- body text tail ---")
t = page.inner_text("body")
print(t[-1200:])
