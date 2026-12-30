"""Making event descriptions safe and consistent."""
import html as htmllib
import re
from urllib.parse import urljoin

import nh3
from bs4 import BeautifulSoup

TAGS = {"p", "br", "ul", "ol", "li", "strong", "em", "a"}
RENAME = {"b": "strong", "i": "em", "h1": "strong", "h2": "strong", "h3": "strong",
          "h4": "strong", "h5": "strong", "h6": "strong", "div": "p"}
MEET = re.compile(r"\s*(?:Join with Google Meet|Learn more about Meet at): *(?:<a[^>]*>[^<]*</a>|\S+)")
GAP = r"(?:\s|&nbsp;|\u00a0)*"


def clean_html(html, base_url=""):
    html = MEET.sub("", html or "").strip()
    if not re.search(r"<[a-z!/]", html, re.I):
        text = htmllib.escape(htmllib.unescape(html), quote=False)
        return re.sub(r"\r?\n", "<br>", text)

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["script", "style"]):
        tag.decompose()
    for tag in soup.find_all(list(RENAME)):
        tag.name = RENAME[tag.name]
    for tag in soup.find_all("a", href=True):
        tag["href"] = urljoin(base_url, tag["href"].strip())
    for tag in soup.find_all(["strong", "em"]):
        if tag.find_parent(tag.name):
            tag.unwrap()

    out = nh3.clean(str(soup), tags=TAGS, attributes={"a": {"href"}},
                    url_schemes={"http", "https", "mailto", "tel"})
    previous = None
    while previous != out:  # removing one empty tag can empty its parent
        previous = out
        out = re.sub(rf"<(p|strong|em|li|ul|ol)>{GAP}</\1>", "", out)
    out = re.sub(rf"(?:<br>{GAP}){{3,}}", "<br><br>", out)
    return re.sub(rf"^(?:{GAP}<br>)+|(?:<br>{GAP})+$", "", out).strip()


def find_registration_url(html):
    """The link labelled as registration, or the first one after the word "register"."""
    soup = BeautifulSoup(html or "", "html.parser")
    links = [a for a in soup.find_all("a", href=True) if a["href"].startswith("http")]
    for a in links:
        if re.search(r"regist|sign up|rsvp", a.get_text(), re.I) and not a.get_text().strip().startswith("http"):
            return a["href"]
    for a in links:
        a.replace_with(f" {a['href']} ")
    m = re.search(r"regist.{0,150}?(https?://\S+)", soup.get_text(" "), re.I | re.S)
    return m.group(1) if m else None
