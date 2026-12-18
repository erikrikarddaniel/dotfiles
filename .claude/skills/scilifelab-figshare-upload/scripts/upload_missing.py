#!/usr/bin/env python3
"""Upload the files of a local directory that are missing from a Figshare draft item.

Usage: FIGSHARE_TOKEN=... upload_missing.py ITEM_ID DIR [--go] [--replace]
       upload_missing.py --selftest

Without --go it only prints what it would do.
A remote file with the same name but another MD5, or not yet "available", is reported and left alone;
--replace deletes it and uploads the local file again.
Never submits for review or publishes.
"""
import hashlib, json, os, sys, time
import urllib.request, urllib.error

API = "https://api.figshare.com/v2/"
CHUNK = 1 << 20


def call(method, url, data=None, binary=False, retries=5):
    if not url.startswith("http"):
        url = API + url
    body = data if binary or data is None else json.dumps(data).encode()
    for attempt in range(retries):
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("Authorization", "token " + os.environ["FIGSHARE_TOKEN"])
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
            try:
                return json.loads(raw)
            except ValueError:
                return raw
        except (urllib.error.URLError, TimeoutError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code < 500:
                sys.exit(f"{method} {url}: HTTP {e.code} {e.read()[:300]!r}")
            print(f"  retry {attempt + 1}/{retries}: {e}", flush=True)
            time.sleep(5 * (attempt + 1))
    sys.exit(f"{method} {url}: gave up after {retries} tries")


def md5_of(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def classify(local, remote):
    """local: {name: (md5, size)}; remote: {name: (md5, size, status)}. Returns (ok, missing, differs, pending).

    Only status "created" (upload started, never completed) counts as unfinished.
    Any other status that is not "available" is still being processed by Figshare: never replaced.
    """
    ok, missing, differs, pending = [], [], [], []
    for name, (md5, size) in sorted(local.items()):
        r = remote.get(name)
        if r is None:
            missing.append(name)
        elif r[2] not in ("available", "created"):
            pending.append(name)
        elif r[0] == md5 and r[1] == size and r[2] == "available":
            ok.append(name)
        else:
            differs.append(name)
    return ok, missing, differs, pending


def upload(item, path, name, md5, size):
    info = call("POST", f"account/articles/{item}/files", {"name": name, "md5": md5, "size": size})
    info = call("GET", info["location"])
    parts = call("GET", info["upload_url"])["parts"]
    with open(path, "rb") as f:
        for p in parts:
            f.seek(p["startOffset"])
            data = f.read(p["endOffset"] - p["startOffset"] + 1)
            call("PUT", f"{info['upload_url']}/{p['partNo']}", data, binary=True)
            print(f"  {name}: part {p['partNo']}/{len(parts)}", flush=True)
    call("POST", f"account/articles/{item}/files/{info['id']}")


def selftest():
    local = {n: (f"m{i}", i) for i, n in enumerate("abcde")}
    remote = {"a": ("m0", 0, "available"), "b": ("xx", 1, "available"), "c": ("m2", 2, "created"),
              "d": ("m3", 3, "moving_to_final")}
    assert classify(local, remote) == (["a"], ["e"], ["b", "c"], ["d"])
    print("selftest ok")


def main(argv):
    if "--selftest" in argv:
        return selftest()
    args = [a for a in argv if not a.startswith("--")]
    go, replace = "--go" in argv, "--replace" in argv
    item, d = args
    art = call("GET", f"account/articles/{item}")
    print(f"item {item}: {art['title']!r} (status {art.get('status')}, published {art.get('published_date')})")
    remote_files = call("GET", f"account/articles/{item}/files?page_size=1000")
    remote = {f["name"]: (f.get("computed_md5") or f.get("supplied_md5"), f["size"], f["status"]) for f in remote_files}
    ids = {f["name"]: f["id"] for f in remote_files}
    names = sorted(n for n in os.listdir(d) if not n.startswith(".") and os.path.isfile(os.path.join(d, n)))
    local = {n: (md5_of(os.path.join(d, n)), os.path.getsize(os.path.join(d, n))) for n in names}
    ok, missing, differs, pending = classify(local, remote)
    extra = sorted(set(remote) - set(local))
    print(f"ok {len(ok)}, missing {len(missing)}, differs {len(differs)}, pending {len(pending)}, remote only {len(extra)}")
    for n in pending:
        print(f"  PENDING {n}: status {remote[n][2]} (Figshare is still processing it; not touched, rerun later)")
    for n in differs:
        print(f"  DIFFERS {n}: remote {remote[n]}, local {local[n]}")
    for n in extra:
        print(f"  REMOTE ONLY {n} (not touched)")
    for n in missing:
        print(f"  MISSING {n} ({local[n][1]} bytes)")
    todo = missing + (differs if replace else [])
    if not go:
        print("dry run; add --go to upload" + (" (and --replace to redo the DIFFERS files)" if differs and not replace else ""))
        return
    for n in todo:
        if n in differs:
            call("DELETE", f"account/articles/{item}/files/{ids[n]}")
            print(f"  deleted remote {n}")
        print(f"uploading {n}", flush=True)
        upload(item, os.path.join(d, n), n, *local[n])
    print("done")


if __name__ == "__main__":
    main(sys.argv[1:])
