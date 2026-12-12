"""Small deterministic topic matcher. Call ONLY after the existing safety gate.

Topics do not represent severity and cannot change or close an alert.
"""
import re

MAX_TEXT_LENGTH = 4000
# Priority resolves overlapping topics; this is demo behaviour, not clinical triage.
PATTERNS = (
    ('overwhelmed', r"\b(?:can(?:not| t) cope|overwhelmed|too much to (?:do|handle))\b"),
    ('alone', r'\b(?:no one helps(?: me)?|nobody helps(?: me)?|no support)\b'),
    ('baby_feeding', r'\b(?:feeding|breastfeed\w*|latch\w*|feed the baby)\b'),
    ('physical', r'\b(?:pain|painful|stitches|headache|sore)\b'),
    ('low_mood', r'\b(?:sad|empty|low mood|feel(?:ing)? low)\b'),
    ('worried', r'\b(?:worr\w*|anxious|anxiety)\b'),
    ('tired', r'\b(?:tired|exhausted|haven t slept|have not slept|cannot sleep|can t sleep)\b'),
    ('alone', r'\b(?:alone|lonely)\b'),
    ('positive', r'\b(?:better|happy|enjoyed|fine|good day)\b'),
)


def _negated(prefix):
    words = prefix.split()[-4:]
    return any(word in {'not', 'never', 'without', 'no'} for word in words) or 'no longer' in ' '.join(words)


def classify(text):
    if not isinstance(text, str) or len(text) > MAX_TEXT_LENGTH:
        return 'unclear'
    for contraction, expanded in [("don't", 'do not'), ("didn't", 'did not'), ("isn't", 'is not'), ("wasn't", 'was not'), ("aren't", 'are not')]:
        text = text.lower().replace('’', "'").replace(contraction, expanded)
    text = re.sub(r'\bcan\s+not\b', 'cannot', text)
    clean = re.sub(r"[^a-z\s,.!?;]", ' ', text.lower().replace('’', "'")).strip()
    if not re.search(r'[a-z]{2}', clean):
        return 'unclear'
    # Split at contrast/conjunction boundaries to avoid negating a later topic.
    clauses = re.split(r'[,.!?;]|\b(?:but|and|however)\b', clean)
    for intent, pattern in PATTERNS:
        for clause in clauses:
            # Topic context only; this does not affect safety gate decisions.
            if re.search(r'\b(?:had|was|were|felt)\b', clause) and re.search(r'\b(?:last week|yesterday|previously|before)\b', clause) and not re.search(r'\b(?:now|today|still|worse)\b', clause):
                continue
            for match in re.finditer(pattern, clause):
                prefix = clause[:match.start()]
                if (re.search(r'\b(?:my (?:sister|mother|friend|husband|baby)|she|he|they)\b', prefix)
                        and not re.search(r'\b(?:making me|makes me)\b', prefix)):
                    continue
                if not _negated(clause[:match.start()]):
                    return intent
    return 'neutral'
