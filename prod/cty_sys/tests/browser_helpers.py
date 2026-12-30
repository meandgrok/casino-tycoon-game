
"""Shared helpers for the three-quarter browser tests."""
import json, os, time, urllib.request, urllib.error
import yaml

class BrowserGame:
    def __init__(self, browser, base, check, saves):
        self.base, self.check, self.saves = base, check, saves
        self.ctx = browser.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True)
        self.pg = self.ctx.new_page()
        self.pg.set_default_timeout(10000)
        self.errors, self.console = [], []
        self.pg.route("http://127.0.0.1:43170/**", lambda route: route.abort())
        self.pg.on("pageerror", lambda e: self.errors.append(str(e)))
        def con(m):
            if m.type != "error": return
            url = (m.location or {}).get("url", "")
            if "127.0.0.1:43170" in url or url.endswith("/skins/active") or url.endswith("/favicon.ico"): return
            self.console.append(m.text + " " + url)
        self.pg.on("console", con)

    def raw(self, path, data=None):
        req = urllib.request.Request(self.base + path, data=None if data is None else data.encode(),
                                     headers={} if data is None else {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def api(self, path, body=None, ok=True):
        code, data = self.raw(path, None if body is None else json.dumps(body))
        if ok: assert code == 200, (path, code, data)
        return data if ok else code

    def state(self):
        return self.api("/api/state")["state"]

    def wait(self, fn, timeout=10):
        end = time.time() + timeout
        last = None
        while time.time() < end:
            last = fn()
            if last: return last
            self.pg.wait_for_timeout(100)
        raise AssertionError("Timed out waiting for game state: " + repr(last))

    def click_api(self, selector, path):
        with self.pg.expect_response(lambda r: r.url.endswith(path) and r.request.method == "POST") as resp:
            self.pg.locator(selector).click()
        assert resp.value.status == 200, (path, resp.value.status, resp.value.text())
        self.pg.wait_for_timeout(120)
        return resp.value.json()

    def new_ui(self, name="E2E Velvet Moon", seed="42"):
        pg = self.pg
        pg.goto(self.base + "/", wait_until="domcontentloaded")
        pg.wait_for_selector("#setup:not([hidden])")
        pg.fill("#in-name", name); pg.fill("#in-seed", seed)
        pg.click("#btn-new")
        pg.wait_for_selector("#floor.tq-floor .tile")

    def resume(self):
        self.pg.goto(self.base + "/", wait_until="domcontentloaded")
        self.pg.click("#btn-resume")
        self.pg.wait_for_selector("#floor.tq-floor .tile")

    def load_ui(self, slug):
        self.pg.goto(self.base + "/", wait_until="domcontentloaded")
        self.pg.click('.save-row[data-slug="' + slug + '"] .load')
        self.pg.wait_for_selector("#floor-screen:not([hidden])")
        self.pg.wait_for_selector("#floor.tq-floor .tile")

    def edit_save(self, name, **changes):
        slug = self.api("/api/save", {"name": name, "overwrite": True})
        st = self.state()
        slug = st["slug"]
        path = os.path.join(self.saves, slug + ".yaml")
        with open(path) as f: doc = yaml.safe_load(f)
        for k, v in changes.items():
            if v is None: doc.pop(k, None)
            else: doc[k] = v
        with open(path, "w") as f: yaml.safe_dump(doc, f)
        self.api("/api/load", {"slug": slug, "migrate_banks": True})
        return path

    def unlock_floors(self, name="Grand Test", tier=4):
        self.edit_save(name, bankroll=500000)
        for _ in range(6): self.api("/api/run-day", {})
        for t in range(2, tier + 1): self.api("/api/expand-floor", {"tier": t})

    def done(self):
        self.pg.wait_for_function("() => Array.from(document.images).every(i => i.complete)")
        broken = self.pg.evaluate("""() => Array.from(document.images).filter(i => i.complete && i.offsetParent !== null && i.naturalWidth === 0 && i.getAttribute('src')).map(i => i.src)""")
        self.check("zero broken visible images", not broken, str(broken))
        self.check("zero uncaught page errors", not self.errors, str(self.errors))
        self.check("zero unexpected console errors", not self.console, str(self.console))
