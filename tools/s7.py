info = page.evaluate("""() => {
  const out = [];
  const nodes = document.querySelectorAll('[data-testid], [data-message-id], [data-role], [data-author], [data-test-id]');
  const seen = new Set();
  nodes.forEach(n => {
    const key = n.tagName + '|' + (n.getAttribute('data-testid')||'') + '|' + (n.getAttribute('data-message-id')||'') + '|' + (n.getAttribute('data-role')||'');
    if (seen.has(key)) return; seen.add(key);
    out.push({tag:n.tagName, testid:n.getAttribute('data-testid'), mid:n.getAttribute('data-message-id'),
              role:n.getAttribute('data-role'), author:n.getAttribute('data-author'),
              cls:(n.className||'').toString().slice(0,60)});
  });
  return out.slice(0,80);
}""")
for i in info:
    print(i)
print("--- textarea ---")
print(page.evaluate("""() => {
  const t = document.querySelector('textarea');
  if(!t) return 'none';
  const p = t.closest('form') || t.parentElement;
  return {ta: t.outerHTML.slice(0,300), parent: p.outerHTML.slice(0,600)};
}"""))
