"""Publish public audio first, then update the Spotify-readable feed."""
import datetime as dt
from email.utils import format_datetime
from html import escape
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

REPO = "allardsab/medical-aid-podcast"
ITUNES = "http://www.itunes.com/dtds/podcast-1.0.dtd"

def git(folder, *args):
    subprocess.run(["git", "-C", str(folder), *args], check=True)

def main():
    edition = dt.date.fromisoformat(sys.argv[1])
    tag = edition.isoformat()
    label = edition.strftime("%d-%m-%Y")
    folder = Path(os.environ["MEDICAL_AID_DATA"]) / "episodes" / tag
    metadata = json.loads((folder / "episode.json").read_text())
    title = f"{label} · {metadata['title']}"
    sources = metadata.get("sources") or []
    links = [
        f'<li><a href="{escape(source["url"], quote=True)}">{escape(source["label"])}</a></li>'
        for source in sources if source["url"].startswith("https://")
    ]
    description = f"<p>{escape(metadata['title'])}</p>"
    if links:
        description += "<ul>" + "".join(links) + "</ul>"
    asset = f"Medical-Aid-{label}.mp3"
    guid = f"medical-aid-{tag}"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        checkout = tmp / "feed"
        subprocess.run(["git", "clone", "--branch", "main", f"git@github.com:{REPO}.git", str(checkout)], check=True)
        for prefix, uri in [("itunes", ITUNES), ("atom", "http://www.w3.org/2005/Atom"),
                            ("content", "http://purl.org/rss/1.0/modules/content/")]:
            ET.register_namespace(prefix, uri)
        feed_path = checkout / "feed.xml"
        feed = ET.parse(feed_path)
        channel = feed.find("channel")
        if any(item.findtext("guid") == guid or
               (item.findtext("title") or "").startswith((label, edition.strftime("%d/%m/%Y")))
               for item in channel.findall("item")):
            return
        audio = folder / f"Medical Aid {label}.mp3"
        release = subprocess.run(["gh", "release", "view", tag, "-R", REPO],
                                 capture_output=True)
        if release.returncode:
            subprocess.run(["gh", "release", "create", tag, "-R", REPO, "--title", title,
                            "--notes", ""], check=True)
        upload = tmp / asset
        shutil.copyfile(audio, upload)
        subprocess.run(["gh", "release", "upload", tag, str(upload), "-R", REPO,
                        "--clobber"], check=True)
        url = f"https://github.com/{REPO}/releases/download/{tag}/{asset}"
        subprocess.run(["curl", "-fsSL", "--retry", "4", "--range", "0-0", "-o",
                        os.devnull, url], check=True)
        item = ET.Element("item")
        for key, value in {
            "title": title, "description": description,
            "pubDate": format_datetime(dt.datetime.now(dt.timezone.utc)),
            f"{{{ITUNES}}}duration": str(round(metadata["seconds"])),
        }.items():
            ET.SubElement(item, key).text = value
        ET.SubElement(item, "guid", isPermaLink="false").text = guid
        ET.SubElement(item, "enclosure", url=url, type="audio/mpeg",
                      length=str(audio.stat().st_size))
        channel.append(item)
        feed.write(feed_path, encoding="utf-8", xml_declaration=True)
        git(checkout, "add", "feed.xml")
        git(checkout, "-c", "user.name=Medical Aid", "-c",
            "user.email=medical-aid@users.noreply.github.com", "commit", "-m", f"Publish podcast {tag}")
        git(checkout, "push")

if __name__ == "__main__":
    main()
