"""Query clean-up: store search engines choke on ®/™ symbols and long
spec strings, so searches are sanitized and - when nothing matches - retried
with a simplified brand+model form or with an embedded SKU/part-number
extracted from the query."""
from __future__ import annotations

import re

# characters that stores treat as separators inside a SKU (some engines
# tokenize on them, others require them stripped)
SKU_SEPARATORS = re.compile(r'[-_/.]')

# a "SKU-like" token: >=4 chars, mixes letters+digits OR is pure digits >=5,
# may contain separators. Deliberately loose so real SKUs like "910-006929",
# "VCG40608DFXPB1", "90YV0JC0-M0NA00", "M1605NAQ", "SKU123" all match.
SKU_TOKEN_RE = re.compile(r"""
    (?<![A-Za-z0-9])           # left boundary
    (?=[A-Za-z0-9\-_/.]{4,})   # min length 4
    (?:                        # must contain a digit somewhere
        [A-Za-z0-9\-_/.]*\d[A-Za-z0-9\-_/.]*
    )
    (?![A-Za-z0-9])            # right boundary
""", re.VERBOSE)


def sanitize(query: str) -> str:
    query = re.sub(r'[®™©�]', ' ', query)
    return re.sub(r'\s+', ' ', query).strip()


def is_sku_like(query: str) -> bool:
    """Single token that looks like a part number - alphanumeric with an
    optional dash/dot/slash, must contain a digit, min length 5."""
    query = sanitize(query)
    if ' ' in query or len(query) < 5:
        return False
    if not any(c.isdigit() for c in query):
        return False
    # allow letters, digits, and standard SKU separators only
    return bool(re.fullmatch(r'[A-Za-z0-9\-_/.]+', query))


def _sku_variants(sku: str) -> list[str]:
    """All the forms a store search might expect for a SKU."""
    variants = [sku]
    stripped = SKU_SEPARATORS.sub('', sku)
    spaced = SKU_SEPARATORS.sub(' ', sku).strip()
    for v in (stripped, spaced, sku.upper(), sku.lower(), stripped.upper()):
        if v and v not in variants:
            variants.append(v)
    return variants


def extract_skus(query: str) -> list[str]:
    """Pull SKU-like tokens out of a multi-word query. Useful when a user
    pastes "ASUS TUF F16 90YV0JC0-M0NA00" - the last token is the real SKU
    and searches match on it far better than the noisy full string."""
    query = sanitize(query)
    matches = SKU_TOKEN_RE.findall(query)
    skus = []
    for token in matches:
        # keep tokens that either contain a separator or mix letters+digits
        has_letter = any(c.isalpha() for c in token)
        has_digit = any(c.isdigit() for c in token)
        has_sep = bool(SKU_SEPARATORS.search(token))
        if has_sep or (has_letter and has_digit and len(token) >= 5):
            if token not in skus:
                skus.append(token)
    return skus


def candidates(query: str) -> list[str]:
    """Ordered list of query forms to try until a store matches. For a pure
    SKU: the SKU and its separator variants. For a multi-word query: the
    query itself, any embedded SKU tokens (they match better on strict
    engines), and a simplified brand+model form as a last fallback."""
    query = sanitize(query)
    cands: list[str] = []

    def add(candidate: str) -> None:
        if candidate and candidate.lower() not in (c.lower() for c in cands):
            cands.append(candidate)

    add(query)

    if is_sku_like(query):
        for v in _sku_variants(query):
            add(v)
        return cands

    # multi-word: try embedded SKU tokens BEFORE simplify(), then simplify
    for sku in extract_skus(query):
        for v in _sku_variants(sku):
            add(v)
    add(simplify(query))
    return cands


STOPWORDS = {'the', 'and', 'for', 'with', 'from', 'this', 'that', 'inch',
             'gen', 'new', 'pro', 'max', 'plus'}


def relevance_tokens(query: str) -> list[str]:
    """Lowercased fragments a returned product must plausibly contain to be
    considered a real match. For a SKU query: the SKU and its dash-stripped
    and spaced variants. For a multi-word query: the meaningful tokens
    (>=3 chars, minus common stopwords) of the sanitised query."""
    query = sanitize(query)
    if not query:
        return []
    if is_sku_like(query):
        low = query.lower()
        stripped = SKU_SEPARATORS.sub('', low)
        spaced = SKU_SEPARATORS.sub(' ', low).strip()
        out = [low]
        for v in (stripped, spaced):
            if v and v not in out:
                out.append(v)
        return out
    tokens = [t.lower() for t in query.split()]
    return [t for t in tokens if len(t) >= 3 and t not in STOPWORDS]


def simplify(query: str) -> str:
    """Keep tokens up to the first one containing a digit (usually the model
    number); that is what store search engines match best."""
    query = sanitize(query)
    tokens = query.split()
    if len(tokens) <= 3:
        return query
    for i, token in enumerate(tokens):
        if any(c.isdigit() for c in token):
            keep = min(max(i + 1, 2), 5)
            return ' '.join(tokens[:keep])
    return ' '.join(tokens[:4])
