"""Unit tests for Security Watch: parsers, matching rules and alert transitions."""

from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import security_watch as sw  # noqa: E402

NGINX_PAGE = """
<ul>
<li><p>Memory corruption in HTTP/2 flow control<br><a href="x">Advisory</a><br>
<a href="y">CVE-2026-123007</a><br>Not vulnerable: 1.31.9+, 1.30.7+<br>Vulnerable: 1.9.5-1.31.8</p></li>
<li><p>Use-after-free when discarding request body<br><a href="x">Advisory</a><br>
<a href="y">CVE-2026-137663</a><br>Not vulnerable: 1.31.11+, 1.30.9+<br>Vulnerable: 0.8.21-1.31.10</p></li>
<li><p>An error log data are not sanitized<br><a href="y">CVE-2009-4487</a><br>
Not vulnerable: none<br>Vulnerable: all</p></li>
</ul>
"""
SCORES = {"CVE-2026-123007": 9.2, "CVE-2026-137663": 6.9, "CVE-2009-4487": None}


class Clock:
    def __init__(self) -> None:
        self.value = dt.datetime(2026, 11, 18, 12, 0, tzinfo=dt.timezone.utc)

    def __call__(self) -> dt.datetime:
        return self.value

    def advance(self, **delta: float) -> None:
        self.value += dt.timedelta(**delta)


class FakeHA(sw.HomeAssistant):
    def __init__(self) -> None:
        super().__init__("token")
        self.sent: list[tuple[str, str, dict]] = []
        self.npm_state = "started"
        self.fail = False

    def npm_app(self, slug: str) -> dict:
        return {"state": self.npm_state}

    def call_service(self, domain: str, service: str, data: dict) -> None:
        if self.fail:
            raise sw.SourceError("down")
        self.sent.append((domain, service, data))

    def titles(self) -> list[str]:
        titles = [data["title"] for _domain, service, data in self.sent if service == "gmail"]
        self.sent.clear()
        return titles


class VersionTests(unittest.TestCase):
    def test_version_tuple(self) -> None:
        self.assertEqual(sw.version_tuple("2026.12.4-full"), (2026, 12, 4))
        self.assertEqual(sw.version_tuple("1.31.9.1"), (1, 31, 9, 1))
        self.assertEqual(sw.version_tuple("2026.06"), (2026, 6))
        self.assertEqual(sw.version_tuple("2.17.0"), (2, 17))
        self.assertIsNone(sw.version_tuple("N/A"))

    def test_nginx_ranges(self) -> None:
        affected = sw.nginx_affected
        self.assertTrue(affected((1, 31, 8), "1.9.5-1.31.8", "1.31.9+, 1.30.7+"))
        self.assertFalse(affected((1, 31, 9), "1.9.5-1.31.8", "1.31.9+, 1.30.7+"))
        self.assertFalse(affected((1, 30, 7), "1.9.5-1.31.8", "1.31.9+, 1.30.7+"))
        self.assertTrue(affected((1, 30, 6), "1.9.5-1.31.8", "1.31.9+, 1.30.7+"))
        self.assertFalse(affected((1, 9, 4), "1.9.5-1.31.8", "1.31.9+"))
        self.assertTrue(affected((1, 31, 9), "all", "none"))
        self.assertIsNone(affected((1, 31, 9), "unreadable", ""))
        self.assertEqual(sw.nginx_fixed_in("1.31.9+, 1.30.7+"), "1.31.9, 1.30.7")

    def test_github_ranges(self) -> None:
        affected = sw.github_affected
        self.assertTrue(affected((2026, 5), "<2026.5.0", None) is False)
        self.assertTrue(affected((2026, 4, 9), "<2026.5.0", "2026.5.0"))
        self.assertFalse(affected((2026, 5, 3), "≤ 2026.5.2", "2026.5.3"))
        self.assertTrue(affected((17, 1), "<= 17.1", "N/A"))
        self.assertFalse(affected((18, 4), "<= 17.1", "N/A"))
        self.assertTrue(affected((2025, 6), "2025.02 to 2026.01", "2026.01"))
        self.assertFalse(affected((2024, 12), "2025.02 to 2026.01", "2026.01"))
        self.assertFalse(affected((2026, 12, 2), "2025.1.4<", ">2026.06"))
        self.assertTrue(affected((2025, 10, 1), "2025.1.0 to 2025.10.1", "2025.10.2 and newer"))
        self.assertIsNone(affected((2026, 1), "< September 5, 2023", "September 5, 2023"))

    def test_npm_cves(self) -> None:
        def cve(text: str, configurations: list | None = None) -> dict:
            return {"descriptions": [{"lang": "en", "value": text}], "configurations": configurations or []}

        version = (2, 17, 1)
        self.assertFalse(sw.npm_affected_from_cve(version, cve("Nginx Proxy Manager before 2.17.0 allows x")))
        self.assertTrue(sw.npm_affected_from_cve(version, cve("Nginx Proxy Manager before 2.17.2 allows x")))
        self.assertFalse(sw.npm_affected_from_cve(version, cve("Nginx Proxy Manager through 2.16.0 lacks x")))
        self.assertFalse(sw.npm_affected_from_cve(
            version, cve("Nginx Proxy Manager versions 2.9.14 through 2.15.1, fixed in commit a")))
        self.assertTrue(sw.npm_affected_from_cve(version, cve("A CORS issue in Nginx Proxy Manager v2.17.1 allows")))
        configured = cve("x", [{"nodes": [{"cpeMatch": [{
            "criteria": "cpe:2.3:a:jc21:nginx_proxy_manager:*:*:*:*:*:*:*:*", "versionEndExcluding": "2.11.3"}]}]}])
        self.assertFalse(sw.npm_affected_from_cve(version, configured))
        self.assertIsNone(sw.npm_affected_from_cve(version, cve("Nginx Proxy Manager has a flaw")))
        self.assertTrue(sw.is_npm_cve(cve("jc21 NGINX Proxy Manager through 2.9.19 allows")))
        self.assertTrue(sw.is_npm_cve(cve("A CORS misconfiguration in Nginx Proxy Manager v2.12.3 allows")))
        self.assertFalse(sw.is_npm_cve(cve(
            "Tinyauth is a server. From 5.0.5 until 5.2.0, the endpoint trusts a header in Nginx or Nginx Proxy Manager.")))

    def test_npm_slug_beside(self) -> None:
        self.assertEqual(sw.npm_slug_beside("deb013c7_security_watch"), "deb013c7_nginx_proxy_manager")
        self.assertEqual(sw.npm_slug_beside("local_security_watch"), "local_nginx_proxy_manager")
        self.assertEqual(sw.npm_slug_beside(None), "")

    def test_npm_app_uses_only_info_paths(self) -> None:
        calls = []

        class Recorder(sw.HomeAssistant):
            def _call(self, method, path, body=None):
                calls.append(path)
                slug = "deb013c7_security_watch" if path == "/addons/self/info" else "x"
                return {"data": {"slug": slug, "state": "stopped"}}

        self.assertEqual(Recorder("t").npm_app("")["state"], "stopped")
        self.assertEqual(calls, ["/addons/self/info", "/addons/deb013c7_nginx_proxy_manager/info"])
        calls.clear()
        Recorder("t").npm_app("custom_npm")
        self.assertEqual(calls, ["/addons/custom_npm/info"])
        self.assertTrue(all(path.endswith("/info") for path in calls))

    def test_best_cvss(self) -> None:
        metrics = [{"cvssV3_1": {"baseScore": 8.1}, "cvssV4_0": {"baseScore": 9.2}}]
        self.assertEqual(sw.best_cvss(metrics), 9.2)
        nvd = {"cvssMetricV31": [{"cvssData": {"version": "3.1", "baseScore": 7.5}}],
               "cvssMetricV2": [{"cvssData": {"version": "2.0", "baseScore": 10.0}}]}
        self.assertEqual(sw.best_cvss(nvd), 7.5)
        self.assertIsNone(sw.best_cvss([]))


class FeatureTests(unittest.TestCase):
    def test_classify_and_use(self) -> None:
        config = {"directives": {"http2": ["off", "on"], "resolver": ["*"]}, "listen_parameters": ["ssl"],
                  "blocks": ["http", "server"], "variables": ["host"]}
        self.assertEqual(sw.classify("Memory corruption in HTTP/2 flow control").key, "http2")
        self.assertEqual(sw.classify("Use-after-free in HTTP/3 with OCSP").key, "http3")
        self.assertEqual(sw.classify("Buffer overflow in the ngx_http_mp4_module").key, "mp4")
        self.assertEqual(sw.classify("Use-after-free when discarding request body").key, "core")
        self.assertTrue(sw.feature_used(sw.classify("HTTP/2 bug"), config))
        self.assertFalse(sw.feature_used(sw.classify("HTTP/3 bug"), config))
        self.assertFalse(sw.feature_used(sw.classify("mp4 bug"), config))
        self.assertTrue(sw.feature_used(sw.classify("resolver bug"), config))
        self.assertTrue(sw.feature_used(sw.classify("mp4 bug"), None))
        self.assertFalse(sw.feature_used(sw.classify("Bug in stream module"), {"blocks": ["stream"], "npm_hosts": {}}))
        self.assertTrue(sw.feature_used(sw.classify("Bug in stream module"), {"npm_hosts": {"stream": 1}}))
        self.assertIsNone(sw.classify("resolver bug").mitigation)  # NPM always sets a resolver
        off = {"directives": {"http2": ["off"]}}
        self.assertFalse(sw.feature_used(sw.classify("HTTP/2 bug"), off))

    def test_parse_nginx_page(self) -> None:
        advisories = sw.parse_nginx_advisories(NGINX_PAGE)
        self.assertEqual([item.cve for item in advisories], ["CVE-2026-123007", "CVE-2026-137663", "CVE-2009-4487"])
        self.assertEqual(advisories[0].vulnerable, "1.9.5-1.31.8")
        with self.assertRaises(sw.SourceError):
            sw.parse_nginx_advisories("<html>moved</html>")


class WatcherTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.npm_file = root / "npm_info.json"
        sw.NPM_INFO_FILE = self.npm_file
        self.clock = Clock()
        self.ha = FakeHA()
        self.state = sw.State(root / "state.json")
        self.options = sw.Options(notify_services=["mobile_app_phone", "gmail"])
        self.github: list[dict] = []
        self.versions = {"core": (2026, 11, 1), "supervisor": (2026, 11, 2), "os": (18, 2)}
        self.failing: set[str] = set()
        self.watcher = sw.Watcher(self.options, self.state, self.ha, fetchers={
            "nginx.org": lambda: self.source("nginx.org", lambda: sw.parse_nginx_advisories(NGINX_PAGE)),
            "api.github.com": lambda: self.source("api.github.com", lambda: self.github),
            "services.nvd.nist.gov": lambda: self.source("services.nvd.nist.gov", lambda: []),
            "supervisor": lambda: self.source("supervisor", lambda: self.versions),
        }, clock=self.clock, sleep=lambda _seconds: None)
        sw.fetch_cve_score = SCORES.get
        self.npm("1.31.8", "on")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def source(self, name: str, result):
        if name in self.failing:
            raise sw.SourceError(f"{name} down")
        return result()

    def npm(self, nginx: str, http2: str) -> None:
        self.npm_file.write_text(json.dumps({
            "generated_at": self.clock().isoformat(), "npm_version": "2.17.1", "nginx_version": nginx,
            "config": {"directives": {"http2": [http2]}, "blocks": ["http"], "listen_parameters": [],
                       "variables": []},
        }))

    def check(self) -> list[str]:
        self.watcher.check()
        return self.ha.titles()

    def test_nginx_lifecycle(self) -> None:
        self.assertEqual(self.check(), ["⚠️ Faille grave nginx : HTTP/2"])
        self.assertEqual(self.check(), [])  # no repeat within the day
        self.clock.advance(hours=24)
        self.npm("1.31.8", "on")
        self.assertEqual(self.check(), ["⏰ Rappel : faille nginx non corrigée (HTTP/2)"])
        self.npm("1.31.8", "off")
        self.assertEqual(self.check(), ["✅ HTTP/2 désactivé : plus exposé"])
        self.clock.advance(hours=30)
        self.npm("1.31.8", "off")
        self.assertEqual(self.check(), [])  # mitigated: no reminder
        self.npm("1.31.8", "on")
        self.assertEqual(self.check(), ["⚠️ Faille grave nginx : HTTP/2"])  # turned back on too early
        self.npm("1.31.9", "off")
        self.check()
        self.npm("1.31.9", "on")
        self.assertEqual(self.check(), [])
        record = self.state.advisories["nginx:CVE-2026-123007"]
        self.assertEqual(record["status"], "resolved")

    def test_resolved_message_offers_to_turn_feature_back_on(self) -> None:
        self.check()
        self.npm("1.31.8", "off")
        self.check()
        self.npm("1.31.9", "off")
        self.watcher.check()
        bodies = [data["message"] for _d, service, data in self.ha.sent if service == "gmail"]
        self.assertEqual(len(bodies), 1)
        self.assertIn("Tu peux réactiver HTTP/2.", bodies[0])

    def test_minor_and_old_unscored_advisories_do_not_alert(self) -> None:
        self.npm("1.31.9", "on")
        self.assertEqual(self.check(), [])
        self.assertEqual(self.state.advisories["nginx:CVE-2026-137663"]["status"], "minor")
        self.assertEqual(self.state.advisories["nginx:CVE-2009-4487"]["status"], "minor")

    def test_npm_stopped_is_not_exposed(self) -> None:
        self.check()
        self.ha.npm_state = "stopped"
        self.assertEqual(self.check(), ["✅ NPM arrêté : plus exposé"])

    def test_mobile_push_is_urgent_and_persistent_notification_is_created(self) -> None:
        self.watcher.check()
        push = [data for _d, service, data in self.ha.sent if service == "mobile_app_phone"][0]
        self.assertEqual(push["data"]["priority"], "high")
        self.assertEqual(push["data"]["ttl"], 0)
        persistent = [data for domain, _s, data in self.ha.sent if domain == "persistent_notification"][0]
        self.assertEqual(persistent["notification_id"], "security_watch_nginx_cve_2026_123007")

    def test_failed_delivery_is_retried(self) -> None:
        self.ha.fail = True
        self.watcher.check()
        self.ha.fail = False
        self.assertEqual(self.check(), ["⚠️ Faille grave nginx : HTTP/2"])

    def test_silent_source_alert_after_one_hour(self) -> None:
        self.npm("1.31.9", "on")
        self.check()
        self.failing.add("nginx.org")
        self.clock.advance(minutes=30)
        self.npm("1.31.9", "on")
        self.assertEqual(self.check(), [])
        self.clock.advance(minutes=31)
        self.npm("1.31.9", "on")
        self.assertEqual(self.check(), ["⚠️ Veille sécurité : source muette"])
        self.clock.advance(minutes=60)
        self.npm("1.31.9", "on")
        self.assertEqual(self.check(), [])
        self.failing.clear()
        self.assertEqual(self.check(), ["✅ Veille sécurité : source rétablie"])

    def test_stale_npm_facts_are_a_silent_source(self) -> None:
        self.npm("1.31.9", "on")
        self.check()
        self.clock.advance(minutes=95)
        self.assertIn("⚠️ Veille sécurité : source muette", self.check())

    def test_home_assistant_advisories(self) -> None:
        self.npm("1.31.9", "on")
        self.github = [{
            "ghsa_id": "GHSA-test", "severity": "critical", "summary": "Auth bypass",
            "published_at": self.clock().isoformat(),
            "vulnerabilities": [{"package": {"name": "Home Assistant Core"},
                                 "vulnerable_version_range": "< 2026.11.2", "patched_versions": "2026.11.2"}],
        }, {
            "ghsa_id": "GHSA-android", "severity": "high", "summary": "Companion app (Android) leak",
            "published_at": self.clock().isoformat(),
            "vulnerabilities": [{"package": {"name": "Home Assistant Companion app", "ecosystem": "android"},
                                 "vulnerable_version_range": "< 2026.11.5", "patched_versions": "2026.11.5"}],
        }, {
            "ghsa_id": "GHSA-ios", "severity": "critical", "summary": "Companion app (iOS) leak",
            "published_at": self.clock().isoformat(),
            "vulnerabilities": [{"package": {"name": "Home Assistant Companion app", "ecosystem": "ios"},
                                 "vulnerable_version_range": "< 2026.11.5", "patched_versions": "2026.11.5"}],
        }]
        self.assertEqual(sorted(self.check()), [
            "⚠️ Faille critique dans Home Assistant Core",
            "⚠️ Faille haute dans l'app compagnon Android",
        ])
        self.assertEqual(self.check(), [])  # Android: one notice only
        self.versions["core"] = (2026, 11, 2)
        self.assertEqual(self.check(), ["✅ Faille corrigée : GHSA-test"])

    def test_home_assistant_core_flaw_advises_stopping_npm(self) -> None:
        self.npm("1.31.9", "on")
        self.github = [{
            "ghsa_id": "GHSA-core", "severity": "critical", "summary": "Remote code execution",
            "published_at": self.clock().isoformat(),
            "vulnerabilities": [
                {"package": {"name": "Home Assistant Core"},
                 "vulnerable_version_range": "< 2026.11.2", "patched_versions": "2026.11.2"},
                {"package": {"name": "Home Assistant Supervisor"},
                 "vulnerable_version_range": "< 2026.11.3", "patched_versions": "2026.11.3"},
            ],
        }]

        def bodies() -> dict[str, str]:
            sent = {data["title"]: data["message"] for _d, service, data in self.ha.sent if service == "gmail"}
            self.ha.sent.clear()
            return sent

        self.watcher.check()
        sent = bodies()
        self.assertIn("arrête NPM pour couper l'accès depuis Internet",
                      sent["⚠️ Faille critique dans Home Assistant Core"])
        self.assertNotIn("arrête NPM", sent["⚠️ Faille critique dans Home Assistant Supervisor"])

        self.ha.npm_state = "stopped"
        self.watcher.check()
        sent = bodies()
        self.assertEqual(list(sent), ["✅ NPM arrêté : plus exposé"])
        self.assertIn("n'est plus joignable depuis Internet", sent["✅ NPM arrêté : plus exposé"])

        self.clock.advance(hours=30)  # stopped NPM: no reminder for Core, one for Supervisor
        self.watcher.check()
        self.assertEqual(list(bodies()), ["⏰ Rappel : faille critique dans Home Assistant Supervisor"])

        self.versions["core"] = (2026, 11, 2)
        self.watcher.check()
        sent = bodies()
        self.assertTrue(sent["✅ Faille corrigée : GHSA-core"].endswith("Tu peux relancer NPM."))

    def test_english_messages(self) -> None:
        self.watcher.text = sw.TEXT["en"]
        self.options.language = "en"
        self.assertEqual(self.check(), ["⚠️ Serious nginx vulnerability: HTTP/2"])

    def test_text_catalogs_have_the_same_keys(self) -> None:
        self.assertEqual(set(sw.TEXT["fr"]), set(sw.TEXT["en"]))


if __name__ == "__main__":
    unittest.main()
