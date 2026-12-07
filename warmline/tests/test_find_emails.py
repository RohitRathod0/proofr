"""Email finder: candidates, pattern evidence, and the SMTP probe against a local fake
server (no network, no port 25). The fake server also asserts that no message is sent."""
import csv
import socketserver
import sys
import threading

import pytest

import find_emails as fe


def test_candidates_order_and_pattern_preference():
    c = fe.candidates("Soham Ganatra", "composio.dev")
    assert c[0] == ("first", "soham@composio.dev")
    assert ("first.last", "soham.ganatra@composio.dev") in c
    assert len(c) == 8
    pref = fe.candidates("Soham Ganatra", "composio.dev", preferred="flast")
    assert pref[0] == ("flast", "sganatra@composio.dev")


def test_candidates_single_name_and_accents():
    assert [e for _, e in fe.candidates("Laduram", "x.io")] == ["laduram@x.io"]
    assert fe.candidates("José Núñez", "x.io")[0][1] == "jose@x.io"


def test_infer_pattern_from_public_address():
    assert fe.infer_pattern("Priya Shah <priya@acme.in>")[0] == "first"
    assert fe.infer_pattern("Priya Shah <p.shah@acme.in>; Ravi K <x@acme.in>")[0] == "f.last"
    assert fe.infer_pattern("Team <hello@acme.in>")[0] is None


def test_confidence_rules():
    assert fe.confidence("verified", False) == "high"
    assert fe.confidence("catch_all", True) == "medium"
    assert fe.confidence("catch_all", False) == "low"
    assert fe.confidence("unknown", False) == "low"


class FakeSMTP(socketserver.StreamRequestHandler):
    accept: set = set()
    catch_all = False
    log: list = []

    def handle(self):
        self.wfile.write(b"220 fake ESMTP\r\n")
        for raw in self.rfile:
            line = raw.decode().strip()
            cmd = line.split(" ", 1)[0].upper()
            FakeSMTP.log.append(line)
            if cmd in ("EHLO", "HELO"):
                self.wfile.write(b"250 fake\r\n")
            elif cmd == "MAIL":
                self.wfile.write(b"250 ok\r\n")
            elif cmd == "RCPT":
                addr = line[line.find("<") + 1: line.find(">")].lower()
                ok = FakeSMTP.catch_all or addr in FakeSMTP.accept
                self.wfile.write(b"250 ok\r\n" if ok else b"550 no such user\r\n")
            elif cmd == "QUIT":
                self.wfile.write(b"221 bye\r\n")
                return
            else:
                self.wfile.write(b"502 not implemented\r\n")


@pytest.fixture()
def fake_run(tmp_path, monkeypatch):
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), FakeSMTP)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(fe, "SMTP_PORT", server.server_address[1])
    monkeypatch.setattr(fe, "DATA", tmp_path)
    monkeypatch.setattr(fe, "preflight", lambda: "test")
    monkeypatch.setattr(fe, "mx_lookup", lambda d: (["127.0.0.1"], "") if d != "nomail.in" else ([], "no MX or A record"))
    (tmp_path / "startups.csv").write_text(
        "id,name,domain,known_emails\n1,Acme,acme.in,Priya Shah <p.shah@acme.in>\n2,Nomail,nomail.in,\n")
    (tmp_path / "people.csv").write_text(
        "id,company_id,name\n1,1,Rohan Mehta\n2,1,Kavya Rao\n3,2,Arjun Das\n")
    FakeSMTP.log = []

    def run(accept=(), catch_all=False):
        FakeSMTP.accept, FakeSMTP.catch_all = set(accept), catch_all
        monkeypatch.setattr(sys, "argv", ["find_emails.py", "--delay", "0", "--helo", "test.local", "--mail-from", "t@test.local"])
        assert fe.main() is None
        with open(tmp_path / "email_results.csv") as f:
            return {r["person_id"]: r for r in csv.DictReader(f)}

    yield run
    server.shutdown()


def test_probe_verifies_and_never_sends_data(fake_run):
    rows = fake_run(accept={"r.mehta@acme.in"})
    r1, r2, r3 = rows["1"], rows["2"], rows["3"]
    assert r1["status"] == "verified" and r1["best_email"] == "r.mehta@acme.in" and r1["confidence"] == "high"
    assert "public evidence" in r1["method"]  # f.last learned from Priya's public address, tried first
    assert r1["candidates_tried"] == "1"
    assert r2["status"] == "invalid"  # every candidate got 550
    assert r3["status"] == "invalid" and r3["notes"] == "no MX or A record"
    assert not any(line.upper().startswith("DATA") for line in FakeSMTP.log)
    assert sum(line.upper().startswith("QUIT") for line in FakeSMTP.log) == 1  # one session per domain


def test_probe_detects_catch_all(fake_run):
    rows = fake_run(catch_all=True)
    assert rows["1"]["status"] == "catch_all" and rows["1"]["catch_all"] == "yes"
    assert rows["1"]["best_email"] == "r.mehta@acme.in"  # evidence pattern ranked first
    assert rows["1"]["confidence"] == "medium"
    # catch-all is probed once per domain, then no per-person probes
    assert sum(line.upper().startswith("RCPT") for line in FakeSMTP.log) == 1


def test_broken_dns_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(fe, "DATA", tmp_path)
    (tmp_path / "startups.csv").write_text("id,name,domain,known_emails\n1,Acme,acme.in,\n")
    (tmp_path / "people.csv").write_text("id,company_id,name\n1,1,Rohan Mehta\n")

    def boom():
        raise fe.DNSUnavailable("sandbox")

    monkeypatch.setattr(fe, "preflight", boom)
    monkeypatch.setattr(sys, "argv", ["find_emails.py"])
    assert fe.main() == 2
    assert not (tmp_path / "email_results.csv").exists()
