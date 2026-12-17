"""Generate a YouTube publish-metadata draft from an episode request.

Local JSON only: never uploads, never touches the network. The output is a
``metadataDraft`` compatible with the existing publish-package validation
(title/description/tags), plus Arabic hashtags derived from the tags.
``externalUpload`` is always False; publishing needs explicit owner approval.
"""

from __future__ import annotations

import json
import re
import sys

SERIES_TITLES = {
    "letters": "سلسلة الحروف العربية للأطفال",
    "arabic-letters": "سلسلة الحروف العربية للأطفال",
    "numbers": "سلسلة الأرقام للأطفال",
    "animals": "سلسلة الحيوانات للأطفال",
    "countries": "سلسلة بلدان العالم للأطفال",
}

BASE_TAGS = ["أطفال", "تعليم أطفال", "أغاني أطفال", "كرتون عربي", "تعلم مع أرنوب"]


def hashtag(tag: str) -> str:
    cleaned = re.sub(r"[^\w\u0600-\u06FF]+", "_", tag.strip(), flags=re.UNICODE)
    cleaned = cleaned.strip("_")
    return f"#{cleaned}" if cleaned else ""


def generate_metadata(request: dict) -> dict:
    series = request.get("series", "letters")
    subject = request.get("subjectArabic") or request.get("subject") or ""
    kind = request.get("kind", "lesson")
    series_title = SERIES_TITLES.get(series, "حلقات أرنوب التعليمية")

    if kind == "short":
        title = f"{subject} | شورت أرنوب للأطفال" if subject else "شورت أرنوب للأطفال"
    elif series in {"letters", "arabic-letters"} and subject.startswith("حرف "):
        # Owner template (2026-12-17): every letter episode is titled by its
        # letter, e.g. «حكايتنا حرف الباء» / «حكايتنا حرف التاء».
        title = f"حكايتنا {subject} | {series_title}"
    else:
        title = f"تعلم {subject} مع أرنوب | {series_title}" if subject else series_title
    title = title[:100]

    tags = list(dict.fromkeys(BASE_TAGS + [str(t) for t in request.get("tags", [])] + ([subject] if subject else [])))
    hashtags = [h for h in (hashtag(t) for t in tags) if h][:8]

    description_lines = [
        f"حلقة جديدة من {series_title} مع أرنوب.",
        f"نتعلم اليوم: {subject}." if subject else "",
        "فيديو تعليمي آمن للأطفال بالعربية، بأسلوب مرح وبسيط.",
        "",
        " ".join(hashtags),
    ]
    description = "\n".join(line for line in description_lines if line != "" or True).strip()

    return {
        "title": title,
        "description": description,
        "tags": tags,
        "hashtags": hashtags,
        "madeForKids": True,
        "aiDisclosure": True,
        "externalUpload": False,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: publish_metadata.py <episode-request.json>", file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        request = json.load(fh)
    print(json.dumps(generate_metadata(request), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
