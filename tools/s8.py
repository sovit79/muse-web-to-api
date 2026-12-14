page.click('[data-testid="hatch-chat-switcher-trigger"]')
page.wait_for_timeout(2500)
shot("07-chats")
print(page.evaluate("""() => {
  const out=[];
  document.querySelectorAll('[data-testid]').forEach(n=>{
    const t=n.getAttribute('data-testid');
    if(/new|create|chat-list|compose|space/i.test(t)) out.push(t+' :: '+(n.innerText||'').slice(0,40).replace(/\\n/g,' '));
  });
  return out.slice(0,60);
}"""))
print("--- visible buttons ---")
for el in page.query_selector_all("button,[role=menuitem],a")[:60]:
    try:
        t = (el.inner_text() or "").strip().replace("\n", " ")
        a = el.get_attribute("aria-label") or ""
        if t or a:
            print(repr(a), "|", repr(t[:50]), "|", el.get_attribute("data-testid"))
    except Exception:
        pass
