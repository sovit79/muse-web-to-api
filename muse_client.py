#!/usr/bin/env python3
"""Muse web client: drives the logged-in muse.ai tab in the dedicated Chromium (CDP 9223).

Used by the OpenAI-compatible bridge (server.py) and by test scripts.
"""
import json
import os
import time

from playwright.sync_api import sync_playwright

CDP = os.environ.get("MUSE_CDP", "http://127.0.0.1:9223")
URL = "https://muse.ai/"

# Text of a message node, skipping buttons/links/code toolbars, keeping block breaks.
TEXT_JS = r"""
(root) => {
  const SKIP = new Set(['BUTTON','A','SVG','PATH','SCRIPT','STYLE','NOSCRIPT','IMG','INPUT']);
  const BLOCK = new Set(['DIV','P','LI','UL','OL','PRE','BLOCKQUOTE','H1','H2','H3','H4','H5','H6','TR','TABLE','SECTION','ARTICLE','BR','HR']);
  const out = [];
  const walk = (n) => {
    for (const c of n.childNodes) {
      if (c.nodeType === 3) {
        out.push(c.nodeValue.replace(/\s+/g, ' '));
      } else if (c.nodeType === 1) {
        const tag = c.tagName;
        if (SKIP.has(tag)) continue;
        if (c.getAttribute && c.getAttribute('aria-hidden') === 'true') continue;
        const block = BLOCK.has(tag);
        if (block) out.push('\n');
        walk(c);
        if (block) out.push('\n');
      }
    }
  };
  walk(root);
  let s = out.join('');
  s = s.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n');
  s = s.replace(/[ \t]{2,}/g, ' ');
  return s.trim();
}
"""


class MuseClient:
    def __init__(self, cdp=CDP):
        self.cdp = cdp
        self._pw = None
        self.browser = None
        self.ctx = None
        self.page = None

    # ---------- connection ----------
    def connect(self):
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.connect_over_cdp(self.cdp)
        self.ctx = self.browser.contexts[0] if self.browser.contexts else self.browser.new_context()
        pages = [p for p in self.ctx.pages if "muse.ai" in (p.url or "")]
        self.page = pages[0] if pages else (self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page())
        self.page.set_default_timeout(30000)
        if "muse.ai" not in (self.page.url or ""):
            self.page.goto(URL, wait_until="domcontentloaded")
            self.page.wait_for_timeout(3000)
        return self

    def close(self):
        try:
            if self._pw:
                self._pw.stop()
        except Exception:
            pass

    # ---------- state ----------
    def logged_in(self):
        return self.page.evaluate(
            "() => !!document.querySelector('textarea[aria-label=\"Message\"]')"
        )

    def msg_ids(self):
        return self.page.evaluate(
            "() => Array.from(document.querySelectorAll('[data-message-id]')).map(e => e.getAttribute('data-message-id'))"
        )

    def new_assistant_msgs(self, before):
        before = set(before)
        return self.page.evaluate(
            """(before) => {
              const set = new Set(before);
              const nodes = Array.from(document.querySelectorAll('[data-message-id]'));
              const out = [];
              for (const n of nodes) {
                const id = n.getAttribute('data-message-id');
                if (!id || set.has(id)) continue;
                if (!id.startsWith('assistant-msg-')) continue;
                out.push({id: id, node: n});
              }
              return out.map(o => ({id: o.id, el: o.node.outerHTML.length}));
            }""",
            list(before),
        )

    def assistant_text(self, msg_id):
        return self.page.evaluate(
            """(args) => {
              const [id, fnSrc] = args;
              const node = document.querySelector('[data-message-id="' + id + '"]');
              if (!node) return null;
              const textOf = eval('(' + fnSrc + ')');
              return textOf(node);
            }""",
            [msg_id, TEXT_JS],
        )

    def all_assistant(self):
        return self.page.evaluate(
            """(fnSrc) => {
              const textOf = eval('(' + fnSrc + ')');
              const out = [];
              document.querySelectorAll('[data-message-id]').forEach(n => {
                const id = n.getAttribute('data-message-id') || '';
                if (!id.startsWith('assistant-msg-')) return;
                out.push({id: id, text: textOf(n)});
              });
              return out;
            }""",
            TEXT_JS,
        )

    def last_assistant(self):
        items = self.all_assistant()
        return items[-1] if items else None

    def generating(self):
        return self.page.evaluate(
            """() => {
              const sel = 'button[aria-label*="Stop" i],[data-testid*="stop" i],[aria-label*="stop generating" i]';
              return !!document.querySelector(sel);
            }"""
        )

    def composer_state(self):
        return self.page.evaluate(
            """() => {
              const b = Array.from(document.querySelectorAll('button')).map(x => x.getAttribute('aria-label') || x.getAttribute('data-testid')).filter(Boolean);
              return b.slice(0, 14);
            }"""
        )

    # ---------- action ----------
    def send(self, text):
        ta = self.page.query_selector('textarea[aria-label="Message"]')
        if ta is None:
            raise RuntimeError("composer not found (logged out?)")
        ta.click()
        self.page.wait_for_timeout(200)
        # clear then insert text
        self.page.keyboard.press("Control+a")
        self.page.keyboard.insert_text(text)
        self.page.wait_for_timeout(300)
        self.page.keyboard.press("Enter")

    def delete_current_thread(self, sleep=0.8):
        """Delete the side chat the page is showing, identified by the app's own
        aria-current="page" row. Never touches the main chat. Best effort."""
        try:
            rows = self.page.query_selector_all('[data-testid="hatch-thread-row"][aria-current="page"]')
            if not rows:
                return False
            row = rows[0]
            title = (row.inner_text() or "").strip().split("\n")[0].strip()
            if title.lower() in ("main chat", "whatsapp"):
                return False
            row.hover()
            self.page.wait_for_timeout(200)
            btn = row.query_selector('button[aria-label="More thread actions"]')
            if btn is None:
                return False
            btn.click()
            self.page.wait_for_timeout(int(sleep * 1000))
            target = None
            for item in self.page.query_selector_all('[role=menuitem]'):
                if (item.inner_text() or "").strip().lower() in ("delete", "삭제"):
                    target = item
                    break
            if target is None:
                self.page.keyboard.press("Escape")
                return False
            target.click()
            self.page.wait_for_timeout(int(sleep * 1000))
            clicked = False
            for b in self.page.query_selector_all('[role=alertdialog] button, [role=dialog] button'):
                if (b.inner_text() or "").strip().lower() in ("delete", "삭제"):
                    b.click()
                    clicked = True
                    break
            self.page.wait_for_timeout(int(sleep * 2000))
            return clicked
        except Exception:
            return False

    def wait_reply(self, before, timeout=180, quiet=2.0, on_update=None):
        """Wait for a new assistant message and its text to settle."""
        t0 = time.time()
        last = ""
        stable_since = None
        while time.time() - t0 < timeout:
            time.sleep(1.0)
            new = self.new_assistant_msgs(before)
            if not new:
                continue
            text = self.assistant_text(new[-1]["id"]) or ""
            if on_update:
                on_update(new[-1]["id"], text)
            if text and text == last:
                if stable_since is None:
                    stable_since = time.time()
                elif time.time() - stable_since >= quiet and not self.generating():
                    return new[-1]["id"], text
            else:
                stable_since = None
            last = text
        raise TimeoutError("muse reply timeout (last len %d)" % len(last))
