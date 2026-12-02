"""Download the IEEE papers listed in papers.csv through the IIIT proxy.

Usage (on the IIIT network, from this folder):
    pip install requests
    python download_ieee.py

If the proxy asks for a login, set PROXY_USER and PROXY_PASS first:
    set PROXY_USER=your_id      (Windows cmd)
    set PROXY_PASS=your_password

PDFs go into one subfolder per topic (the 'folder' column). Files that
already exist are skipped, so the script can be re-run after a failure.
Papers that could not be fetched are written to failed.csv.

How it behaves (the proxy delivers ~20 KB/s per connection and sometimes drops
a transfer midway or right after the last byte; large PDFs do succeed):
  * a new paper is started every DELAY_S seconds, several downloads overlap;
  * a stalled connection (no data for STALL_TIMEOUT s) is dropped quickly;
  * a failed paper waits for its retry WITHOUT holding a download slot, and
    gets up to MAX_ATTEMPTS tries;
  * a transfer that ends early is accepted if the data is already a complete
    PDF (valid trailing startxref + %%EOF);
  * the run stops starting papers if STOP_AFTER_FAILS papers in a row fail
    without having received a megabyte (e.g. not a PDF / proxy error = blocked).
"""
import csv
import heapq
import os
import re
import socket
import threading
import time
import urllib.parse
from collections import deque
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

import requests

PROXY_HOST = "cproxy.iiit.ac.in"
PROXY_PORT = 3128
DELAY_S = 10  # a new paper is started every DELAY_S seconds; IEEE blocks fast bulk downloads
MAX_WORKERS = 8  # downloads in flight at once
MAX_ATTEMPTS = 2  # tries per paper before it goes to failed.csv
RETRY_WAIT_S = 5  # wait before retry n is RETRY_WAIT_S * n seconds (does not block a slot)
CONNECT_TIMEOUT = 15  # seconds to open the connection
STALL_TIMEOUT = 60  # seconds without any data = dead connection
TOTAL_TIMEOUT = 1500  # hard limit for one download (a 25 MB PDF at ~20 KB/s needs ~20 min)
CUT_MIN_BYTES = 1_000_000  # dropped after this many bytes = cut by the proxy time limit
MAX_CUTS = MAX_ATTEMPTS  # cut-offs get the same retries as any other failure (big files do succeed)
NET_WAIT_S = 30  # re-check interval while the proxy is unreachable (not counted as an attempt)
STOP_AFTER_FAILS = 4  # stop after this many non-cut failures in a row

HERE = os.path.dirname(os.path.abspath(__file__))  # holds papers.csv
OUT = os.path.join(os.path.dirname(HERE), "references")  # PDFs and failed.csv go here
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

_local = threading.local()
_ar_cache = {}


class DlError(Exception):
    def __init__(self, msg, got=0, secs=0.0):
        super().__init__(msg)
        self.got = got
        self.secs = secs


def make_session():
    user = os.environ.get("PROXY_USER")
    pwd = os.environ.get("PROXY_PASS")
    auth = ""
    if user and pwd:
        auth = urllib.parse.quote(user) + ":" + urllib.parse.quote(pwd) + "@"
    proxy = f"http://{auth}{PROXY_HOST}:{PROXY_PORT}"
    s = requests.Session()
    s.proxies = {"http": proxy, "https": proxy}
    s.headers["User-Agent"] = UA
    return s


def thread_session():
    if not hasattr(_local, "s"):
        _local.s = make_session()
    return _local.s


def reset_session():
    s = getattr(_local, "s", None)
    if s is not None:
        s.close()
        del _local.s


def arnumber_from_doi(s, doi):
    """doi.org redirects to ieeexplore.ieee.org/document/<arnumber>/ (cached)."""
    if doi in _ar_cache:
        return _ar_cache[doi]
    r = s.get("https://doi.org/" + doi, timeout=(CONNECT_TIMEOUT, 60), allow_redirects=True)
    m = re.search(r"/document/(\d+)", r.url)
    if not m:
        raise DlError(f"no arnumber in redirect: {r.url}")
    _ar_cache[doi] = m.group(1)
    return m.group(1)


def proxy_up():
    """True if a TCP connection to the proxy can be opened right now."""
    try:
        socket.create_connection((PROXY_HOST, PROXY_PORT), timeout=5).close()
        return True
    except OSError:
        return False


def looks_complete(buf):
    """True if buf ends with 'startxref <offset> %%EOF' and the offset points at an xref table/stream."""
    if len(buf) < 1000 or bytes(buf[:4]) != b"%PDF":
        return False
    m = list(re.finditer(rb"startxref\s+(\d+)\s*%%EOF\s*$", bytes(buf[-2048:])))
    if not m:
        return False
    off = int(m[-1].group(1))
    if off >= len(buf):
        return False
    head = bytes(buf[off:off + 40])
    return head.startswith(b"xref") or re.match(rb"\d+\s+\d+\s+obj", head) is not None


def fetch_pdf(s, ar):
    ref = f"https://ieeexplore.ieee.org/document/{ar}"
    url = f"https://ieeexplore.ieee.org/stampPDF/getPDF.jsp?tp=&arnumber={ar}&ref="
    t0 = time.time()
    buf = bytearray()
    try:
        r = s.get(url, headers={"Referer": ref}, timeout=(CONNECT_TIMEOUT, STALL_TIMEOUT), stream=True)
        try:
            for chunk in r.iter_content(65536):
                if not buf and chunk[:4] != b"%PDF":
                    raise DlError(f"not a PDF (HTTP {r.status_code}; no subscription access "
                                  f"through the proxy, or blocked?)", 0, time.time() - t0)
                buf += chunk
                if time.time() - t0 > TOTAL_TIMEOUT:
                    raise DlError("total timeout", len(buf), time.time() - t0)
        finally:
            r.close()
    except DlError:
        raise
    except requests.RequestException as e:  # includes ChunkedEncodingError, timeouts
        if looks_complete(buf):  # the proxy reset the connection after the last byte
            return bytes(buf), time.time() - t0
        raise DlError(f"{type(e).__name__}: {str(e)[:110]}", len(buf), time.time() - t0)
    if not buf:
        raise DlError("empty response", 0, time.time() - t0)
    if b"%%EOF" not in bytes(buf[-2048:]):
        raise DlError("truncated PDF (no %%EOF)", len(buf), time.time() - t0)
    return bytes(buf), time.time() - t0


def file_name(row):
    venue = row["doi"].split("/")[1].split(".")[0].upper()  # e.g. JSSC, TMTT
    title = re.sub(r'[\\/:*?"<>|]', "", row["title"])[:110].strip()
    return f"{row['year']}_{venue}_{title}.pdf"


def download_one(row, path):
    """Runs in a worker thread: returns (bytes, seconds) or raises DlError."""
    try:
        s = thread_session()
        pdf, secs = fetch_pdf(s, arnumber_from_doi(s, row["doi"]))
        tmp = path + ".part"
        with open(tmp, "wb") as f:
            f.write(pdf)
        os.replace(tmp, path)
        return len(pdf), secs
    except DlError:
        reset_session()
        raise
    except requests.RequestException as e:
        reset_session()
        raise DlError(f"{type(e).__name__}: {str(e)[:110]}")


def main():
    rows = list(csv.DictReader(open(os.path.join(HERE, "papers_v2b.csv"), encoding="utf-8")))
    n = len(rows)
    papers = {}
    first_queue = deque()
    for i, row in enumerate(rows, 1):
        folder = os.path.join(OUT, row["folder"])
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, file_name(row))
        if os.path.exists(path):
            print(f"[{i}/{n}] skip (exists) {row['doi']}", flush=True)
            continue
        papers[i] = {"row": row, "path": path, "attempts": 0, "cuts": 0}
        first_queue.append(i)
    print(f"{len(papers)} papers to download, {n - len(papers)} already on disk", flush=True)

    failed, retry_heap, running = [], [], {}
    hard_fails = 0
    net_down = False
    stopped = False
    next_first = time.time()
    pool = ThreadPoolExecutor(max_workers=MAX_WORKERS)

    def launch(i):
        p = papers[i]
        running[pool.submit(download_one, p["row"], p["path"])] = i

    while first_queue or retry_heap or running:
        now = time.time()
        while retry_heap and retry_heap[0][0] <= now and len(running) < MAX_WORKERS:
            launch(heapq.heappop(retry_heap)[1])
        if first_queue and not stopped and now >= next_first and len(running) < MAX_WORKERS:
            launch(first_queue.popleft())
            next_first = time.time() + DELAY_S
        if stopped and first_queue:
            print(f"not attempted: {len(first_queue)} papers", flush=True)
            first_queue.clear()

        if running:
            done, _ = wait(list(running), timeout=1, return_when=FIRST_COMPLETED)
        else:
            time.sleep(0.5)
            done = set()
        for f in done:
            i = running.pop(f)
            p = papers[i]
            row = p["row"]
            try:
                size, secs = f.result()
                hard_fails = 0
                if net_down:
                    net_down = False
                    print("network is back", flush=True)
                note = f" (attempt {p['attempts'] + 1})" if p["attempts"] else ""
                print(f"[{i}/{n}] ok   {row['doi']}  {size / 1e6:.1f} MB in {secs:.0f}s{note}", flush=True)
                continue
            except DlError as e:
                err = e
            except Exception as e:  # unexpected: treat like a failed attempt
                err = DlError(f"{type(e).__name__}: {str(e)[:110]}")
            if err.got == 0 and not proxy_up():
                # our network / the proxy is down: not the paper's fault, so no attempt is used
                heapq.heappush(retry_heap, (time.time() + NET_WAIT_S, i))
                if not net_down:
                    net_down = True
                    print(f"proxy {PROXY_HOST}:{PROXY_PORT} unreachable - waiting for the network "
                          f"(attempts are not counted)", flush=True)
                continue
            p["attempts"] += 1
            cut = err.got >= CUT_MIN_BYTES
            if cut:
                p["cuts"] += 1
            info = f"{err} [{err.got / 1e6:.1f} MB in {err.secs:.0f}s]" if err.got else str(err)
            if p["attempts"] >= MAX_ATTEMPTS or p["cuts"] >= MAX_CUTS:
                why = f"{p['attempts']} attempts"
                print(f"[{i}/{n}] FAIL {row['doi']} ({why}): {info}", flush=True)
                failed.append({**row, "error": str(err), "mb_received": f"{err.got / 1e6:.1f}",
                               "reason": why})
                if not cut:
                    hard_fails += 1
                    if hard_fails >= STOP_AFTER_FAILS and not stopped:
                        stopped = True
                        print(f"STOPPING: {hard_fails} papers in a row failed without being cut "
                              f"off mid-transfer (blocked?).", flush=True)
            else:
                wait_s = RETRY_WAIT_S * p["attempts"]
                heapq.heappush(retry_heap, (time.time() + wait_s, i))
                print(f"[{i}/{n}] retry {p['attempts']}/{MAX_ATTEMPTS - 1} in {wait_s}s "
                      f"{row['doi']}: {info}", flush=True)
    pool.shutdown()

    fp = os.path.join(OUT, "failed.csv")
    if failed:
        with open(fp, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(failed[0].keys()))
            w.writeheader()
            w.writerows(failed)
    elif os.path.exists(fp):
        os.remove(fp)  # stale list from an earlier run
    print(f"done: {n - len(failed)} ok/skipped, {len(failed)} failed", flush=True)


if __name__ == "__main__":
    main()
