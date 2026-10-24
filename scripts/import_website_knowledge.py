"""Snapshot SAK's public service directory and linked service pages for approved RAG ingestion.

Writes a local JSON manifest only. Activation uses the existing knowledge approval service.
"""
import asyncio
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urlsplit

import httpx

BASE = 'https://1293466.eu13.myftpupload.com'
OVERVIEW = '''SAK Law Chamber can help with:
• UK visit, study, family, work and settlement applications.
• Visa refusals, reviews and appeals, subject to assessment.
• Sponsor licences and business immigration.
• Pakistan company, property, family, tax and dispute matters.
• Consultations, document reviews and application preparation.

Scope and fees are confirmed after review.'''


class ServicePage(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []; self.links = []; self.skip = []
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'nav', 'footer', 'header', 'form', 'select'): self.skip.append(tag)
        if tag == 'a' and not self.skip: self.links.extend(v for k, v in attrs if k == 'href')
    def handle_endtag(self, tag):
        if self.skip and self.skip[-1] == tag: self.skip.pop()
    def handle_data(self, data):
        if not self.skip and data.strip(): self.parts.append(data.strip())


async def snapshot():
    async with httpx.AsyncClient(timeout=40, follow_redirects=False) as client:
        async def fetch(url):
            response = await client.get(url); response.raise_for_status()
            page = ServicePage(); page.feed(response.text)
            return page
        directory = await fetch(BASE + '/services/')
        product_links = {link.split('#product-')[1]: link for link in directory.links if '#product-' in link and urlsplit(link).netloc == urlsplit(BASE).netloc}
        rows = []
        for i, line in enumerate(directory.parts):
            if re.fullmatch(r'(?:SD|DB|ST|LS)-\d{3}|PK-[AS]\d{2}', line):
                title = directory.parts[i + 2]
                rows.append({'title': title, 'source_path': 'website:sak-product-' + line.lower(),
                    'content': f'{title} ({line}).\n{directory.parts[i + 3]}',
                    'source_refs': [product_links[line]], 'questions': [f'Do you offer {title}?', f'What is {line}?']})
        assert len(rows) == 89 and len({r['source_path'] for r in rows}) == 89
        urls = sorted({urldefrag(link)[0] for link in product_links.values()})
        # Modest batches avoid overloading the company site.
        for start in range(0, len(urls), 4):
            pages = await asyncio.gather(*(fetch(url) for url in urls[start:start + 4]))
            for url, page in zip(urls[start:start + 4], pages):
                rows.append({'title': page.parts[0], 'source_path': 'website:sak-page-' + urlsplit(url).path.strip('/').replace('/', '-'),
                    'content': '\n'.join(page.parts), 'source_refs': [url],
                    'questions': [f'Tell me about {page.parts[0]}']})
        rows.append({'title': 'SAK services overview', 'source_path': 'website:sak-services-overview', 'content': OVERVIEW,
            'source_refs': [BASE + '/services/', BASE + '/'],
            'questions': ['What services do you offer?', 'What can you help with?', 'List your services']})
        return rows


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    rows = asyncio.run(snapshot())
    args.output.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Snapshotted {len(rows)} knowledge sources, including all 89 products.')
