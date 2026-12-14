"""Geo21: build a browsable, generated-only synthetic archive demonstration."""
import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
import tarfile
from urllib.parse import urljoin, urlsplit

from .synthetic import Occurrence, validate, manifest_digest
from .storage_benchmark import Store

HOST = 'www.geocities.com'
DATES = ('1999-06-15', '2001-09-02')
HOME = '/SiliconValley/Heights/4242/'
NEIGHBOUR = '/SiliconValley/Heights/4243/'
CSS = b'body{background:#fff5ce;color:#202050;font-family:Georgia,serif;max-width:720px;margin:2em auto;padding:1em} h1{color:#800040} a{color:#0000bb} hr{border:2px ridge #b19b62} .archive{background:#eee;padding:.8em;font:14px sans-serif}'
REF = re.compile(r'\b(href|src)="([^"\n]+)"')


def page(title, body):
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>'
            + escape(title) + '</title><body>' + body + '</body></html>')


def fixture(date):
    year = date[:4]
    banner = f'<p><b>SYNTHETIC ARCHIVE - fictional content, {year} capture</b></p>'
    def html(title, body):
        return page(title, banner + '<link rel="stylesheet" href="style.css">' + body).encode()
    def graphic(colour, label):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="90">'
                f'<rect width="240" height="90" fill="{colour}"/>'
                f'<text x="12" y="50" fill="white" font-size="20">{label}</text></svg>').encode()
    return [(HOME+'index.html', html('Retro Computer Corner',
        f'<h1>Retro Computer Corner</h1><hr><img src="Logo.svg" alt="Retro computer logo">'
        f'<p>Welcome to my homepage! {"My first web page." if year == "1999" else "Updated: new computer collection!"}</p>'
        '<p><a href="Links.html">My links</a> | <a href="http://www.geocities.com/SiliconValley/Heights/4243/">Next door</a></p>'
        '<p><img src="logo.svg" alt="Small alternate logo"> <img src="Missing.gif" alt="Uncaptured visitor counter"></p>')),
        (HOME+'Links.html', html('My links','<h1>My favourite links</h1><p><a href="index.html">Home</a></p><p><a href="Missing.html">Lost guestbook</a></p>')),
        (HOME+'style.css', CSS), (HOME+'Logo.svg', graphic('#153060','RETRO COMPUTERS')),
        (HOME+'logo.svg', graphic('#804020','CASE VARIANT')),
        (HOME+'Logo.svg', graphic('#153060','RETRO COMPUTERS')),
        (NEIGHBOUR+'index.html', html('Neighbourhood radio club','<h1>Neighbourhood Radio Club</h1><p>Welcome, fellow hobbyists!</p><a href="../4242/">Back to Retro Computer Corner</a>')),
        (NEIGHBOUR+'style.css', CSS)]


def build(root):
    # Only this built-in fixture is accepted. No external archive inputs.
    root.mkdir(exist_ok=False)
    site = root / 'site'; site.mkdir()
    archive = root / 'synthetic.tar'
    with tarfile.open(archive, 'w', format=tarfile.USTAR_FORMAT) as out:
        for date in DATES:
            mtime = int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp()) - 86400
            for path, payload in fixture(date):
                info = tarfile.TarInfo(date+'/'+HOST+path)
                info.size = len(payload); info.mtime = mtime; info.mode = 0o644
                out.addfile(info, BytesIO(payload))
    archive_pin = sha256(archive.read_bytes()).hexdigest()
    rows, objects, captures, metadata = [], {}, {}, []
    with tarfile.open(archive, 'r:') as source:
        for ordinal, info in enumerate(source):
            date, host, path = info.name.split('/', 2)
            if date not in DATES or host != HOST or not info.isfile() or ordinal >= 16 or info.size > 65536:
                raise ValueError('Unexpected generated fixture member')
            with source.extractfile(info) as stream:
                data = stream.read()
            digest = sha256(data).hexdigest(); objects[digest] = data
            row = Occurrence(ordinal, 'synthetic-geo21', ordinal, host, ('/'+path).encode(), None,
                             info.mtime*10**9, digest, len(data), archive_pin, info.name.encode())
            rows.append(row); captures[ordinal] = date
            metadata.append(dict(asdict(row), path=row.path.hex(), member_path=row.member_path.hex(),
                                 capture_date=date, tar_offset=info.offset, tar_mode=info.mode))
    validate(rows, objects)
    store = Store(root/'storage', 'blob')
    try:
        store.ingest(rows, objects); store.verify(rows, objects)
        def resolve(url, date):
            u = urlsplit(url)
            if u.scheme != 'http' or u.netloc.lower() != HOST or u.query:
                return None
            path = u.path + ('index.html' if u.path.endswith('/') else '')
            probe = replace(rows[0], host=u.netloc, path=path.encode(), query=None)
            matches = [(i,d) for i,d in store.lookup(probe) if captures[i] == date]
            if not matches or len({d for _,d in matches}) != 1:
                return None
            return rows[matches[0][0]]
        def url(row):
            return 'http://'+row.host+row.path.decode()
        def location(row):
            # Ordinal directories also work on case-insensitive preview disks.
            return f'replay/{captures[row.id]}/{row.id:02d}/{row.host}'+row.path.decode()
        def write(path, payload):
            dest = site/path; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(payload)
        missing = []
        placeholder = '<svg xmlns="http://www.w3.org/2000/svg" width="180" height="50"><rect width="180" height="50" fill="#ddd"/><text x="8" y="30">Not captured</text></svg>'
        write('missing.svg', placeholder.encode())
        for row in rows:
            dest = location(row); data = store.read(row.sha256); date = captures[row.id]
            if row.path.endswith(b'.html'):
                def rewrite(match):
                    attr, ref = match.groups(); target_url = urljoin(url(row), ref)
                    target = resolve(target_url, date)
                    if target is None:
                        n = len(missing)+1
                        missing.append(dict(id=n, capture=date, referring_url=url(row), resource=target_url, role=attr))
                        link = 'missing.svg' if attr == 'src' else f'missing.html#missing-{n}'
                    else:
                        link = location(target)
                    return f'{attr}="{posixpath.relpath(link, posixpath.dirname(dest))}"'
                text = REF.sub(rewrite, data.decode())
                relative = lambda p: posixpath.relpath(p, posixpath.dirname(dest))
                links = ' | '.join(f'<a href="{relative(location(other))}">{d}</a>' for d in DATES
                                   if (other := resolve(url(row), d)) is not None)
                bar = f'<div class="archive"><a href="{relative("index.html")}">Neighbourhood directory</a> | <a href="{relative("missing.html")}">Missing resources</a><p>Historical URL (synthetic): {escape(url(row))}<br>Capture: {date}<br>Other captures: {links}</p></div>'
                data = text.replace('<body>', '<body>'+bar, 1).encode()
            write(dest, data)
        directory = '<h1>GeoCities - Synthetic Reconstruction</h1><p>Fictional sites only. No original archive content. Select a dated capture.</p><h2>SiliconValley / Heights</h2>'
        for address, title in ((HOME,'4242 - Retro Computer Corner'), (NEIGHBOUR,'4243 - Neighbourhood Radio Club')):
            directory += '<h3>'+title+'</h3><p>'+' | '.join(f'<a href="{location(resolve("http://"+HOST+address,d))}">{d}</a>' for d in DATES)+'</p>'
        directory += '<p><a href="missing.html">Missing resources report</a></p>'
        write('index.html',page('GeoCities synthetic directory',directory).encode())
        report = '<h1>Missing Resources</h1><p>No live fallback was attempted.</p><a href="index.html">Directory</a><ul>'
        for m in missing:
            report += f'<li id="missing-{m["id"]}">{m["capture"]}: {escape(m["resource"])} (from {escape(m["referring_url"])})</li>'
        write('missing.html',page('Missing resources',report+'</ul>').encode())
        manifest = dict(synthetic=True, archive_sha256=archive_pin, occurrence_manifest_sha256=manifest_digest(rows),
                        records=metadata, missing=missing, distinct_payloads=len(objects))
        (root/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        return manifest
    finally:
        store.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='New disposable directory only')
    args = parser.parse_args()
    result = build(args.output)
    print(f'{len(result["records"])} occurrences, {result["distinct_payloads"]} distinct payloads, {len(result["missing"])} missing references')
