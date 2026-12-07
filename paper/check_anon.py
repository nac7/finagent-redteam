"""Check a double-blind PDF for anything that identifies the authors.

Usage: python check_anon.py main_anon.pdf

Scans the extracted text of every page and the PDF metadata for the
identifiers listed in IDENTIFIERS, plus links to the public repository,
dataset, and DOI records. Exits non-zero if anything is found, so it can gate
a submission script. A clean result is necessary, not sufficient: also read
the PDF for self-citations written in the first person ("our prior work").
"""

import re
import sys

from pypdf import PdfReader

IDENTIFIERS = [
    r"nac7",
    r"lele",
    r"nachiket",
    r"gmail",
    r"0009-0000-7932-0952",  # ORCID
    r"zenodo\.\d+",
    r"10\.5281/zenodo",
    r"huggingface\.co/(?:datasets|spaces)/",
    r"github\.com/[\w-]+/finagent",
    r"\bvisa\b",
    r"\bUSC\b",
    r"University of Southern California",
]
FIRST_PERSON_SELF_CITE = r"\b(?:our|my) (?:prior|previous|earlier) (?:work|paper|benchmark)\b"


def main(path: str) -> int:
    reader = PdfReader(path)
    hits = []

    meta = reader.metadata or {}
    for key, value in meta.items():
        if not value:
            continue
        for pat in IDENTIFIERS:
            if re.search(pat, str(value), re.IGNORECASE):
                hits.append(f"metadata {key}: {value!r}")
    # Any non-empty author field is a leak even if it matches no pattern.
    if meta.get("/Author"):
        hits.append(f"metadata /Author is set: {meta['/Author']!r}")

    for n, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        flat = re.sub(r"\s+", " ", text)
        for pat in IDENTIFIERS + [FIRST_PERSON_SELF_CITE]:
            for m in re.finditer(pat, flat, re.IGNORECASE):
                lo, hi = max(0, m.start() - 40), m.end() + 40
                hits.append(f"page {n}: ...{flat[lo:hi]}...")
        for annot in page.get("/Annots") or []:
            uri = (annot.get_object().get("/A") or {}).get("/URI")
            if uri and any(re.search(p, str(uri), re.IGNORECASE) for p in IDENTIFIERS):
                hits.append(f"page {n}: link {uri}")

    if hits:
        print(f"{path}: {len(hits)} possible identity leak(s):")
        for h in hits:
            print("  " + h)
        return 1
    print(f"{path}: clean ({len(reader.pages)} pages, no identifiers in text, links, or metadata)")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
