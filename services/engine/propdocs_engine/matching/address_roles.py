"""Whose address is it? A lease names the building it is about and, often first, the landlord's own office.

Fuzzy matching alone cannot tell the two apart: both are perfect address matches. This module reads the words
around an address and splits a document into three parts:

- **subject**: spans introduced by a label such as "Premises:" or "property located at";
- **other**: spans introduced by another party or purpose ("Landlord:", "notices to", "comparable");
- **neutral**: everything else.

The scorer never takes evidence from **other** text, and the router never files a document automatically on an
address that nothing identifies as the subject. When the wording is unfamiliar the result is a review, not a guess.
"""

import re
from dataclasses import dataclass

# A cue stops applying after this many characters even without a new line or label: a clause, not a page.
MAX_SPAN_CHARS = 240

_PLACE = r"(?:premises|property|building|site|land|unit|facility)"
_SUBJECT = rf"""
    (?:demised\s+|leased\s+|subject\s+|entire\s+)?{_PLACE}
        (?:\s+(?:address|location|code|id|name|no\.?|number))?\s*[:#]
  | (?:location|situs(?:\s+address)?|parcel(?:\s+(?:no\.?|number|id))?|re)\s*:
  | {_PLACE}\s+(?:is\s+|are\s+)?(?:commonly\s+)?(?:located|known|situated|described)\s+(?:at|as|in|on)
  | {_PLACE}\s+at\b
"""
_OTHER = r"""
    landlord | lessor | tenant | lessee | sub-?lessee | guarantor | borrower | lender | mortgagee
  | (?:building\s+|property\s+)?owner | seller | buyer | purchaser | vendor
  | (?:property|asset|building)\s+manage(?:r|ment) | managing\s+agent | managed\s+by
  | (?:mailing|billing|remittance|correspondence|notice|return|registered|corporate)\s+address
  | (?:principal|registered|corporate|head|main)\s+(?:place\s+of\s+business|office)s? | headquarters
  | notices?\s+(?:to|shall|must|under|address) | with\s+(?:a\s+)?cop(?:y|ies)\s+to | remit(?:tance)?\s+to | c/o
  | compar(?:able|ison)s? | comps?\s*: | adjacent\s+to | neighbou?ring | see\s+also
"""
_CUE = re.compile(rf"\b(?:(?P<other>{_OTHER})|(?P<subject>{_SUBJECT}))", re.IGNORECASE | re.VERBOSE)
# A blank line, or a new "Label:" line, starts something else.
_SPAN_END = re.compile(r"\n\s*\n|\n(?=[ \t]*[A-Z][\w &/.'-]{1,32}:)")


@dataclass(frozen=True)
class RoleText:
    """One document's text by role. ``evidence`` is subject plus neutral text in reading order."""

    subject: str
    evidence: str
    other: str


def split_by_role(text: str) -> RoleText:
    """Split document text by whose details each part gives. Overlapping cues: the latest one wins."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    cues = list(_CUE.finditer(text))
    subject, other, evidence = [], [], []
    cursor = 0
    for i, cue in enumerate(cues):
        start = cue.start()
        limit = min(start + MAX_SPAN_CHARS, cues[i + 1].start() if i + 1 < len(cues) else len(text))
        boundary = _SPAN_END.search(text, cue.end(), limit)
        end = boundary.start() if boundary else limit
        evidence.append(text[cursor:start])
        if cue.lastgroup == "other":
            other.append(text[start:end])
            evidence.append("\n")
        else:
            subject.append(text[start:end])
            evidence.append(text[start:end])
        cursor = end
    evidence.append(text[cursor:])
    return RoleText("\n".join(subject), "".join(evidence), "\n".join(other))
