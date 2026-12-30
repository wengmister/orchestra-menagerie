"""Check local links in the guides, gallery and generated model pages."""
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class Documentation(unittest.TestCase):
    def test_local_links(self):
        pages = [*ROOT.glob("*.md"), *(ROOT/"docs").rglob("*.md"), *(ROOT/"models").rglob("*.md")]
        for page in pages:
            text = page.read_text(encoding="utf8")
            links = re.findall(r'\]\(([^)\s]+)\)', text)
            links += re.findall(r'(?:src|href)="([^"]+)"', text)
            for link in links:
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                target = (page.parent/unquote(url.path)).resolve() if url.path else page
                message = f"{page.relative_to(ROOT)} links to {link}"
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), message)
                if url.fragment and target.suffix == ".md":
                    # The linked headings use plain words with spaces or hyphens.
                    titles = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf8"), re.MULTILINE)
                    anchors = {title.lower().replace(" ", "-") for title in titles}
                    self.assertIn(unquote(url.fragment), anchors, message)
