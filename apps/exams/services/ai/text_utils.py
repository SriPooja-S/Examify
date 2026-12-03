"""
Tier 1 NLP Utilities — Lightweight, CPU-only, zero-GPU text processing.
Uses rapidfuzz (installed) with difflib fallback, stopword filtering,
lightweight stemming, automatic acronym extraction, CS synonym map,
and pure-Python TF-IDF cosine similarity for multi-line explanations.
"""
import math
import re
from collections import Counter
from typing import List, Set

try:
    from rapidfuzz import fuzz as _rf_fuzz
    HAS_RAPIDFUZZ = True
except ImportError:
    import difflib
    HAS_RAPIDFUZZ = False


STOPWORDS: Set[str] = {
    'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
    'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'from', 'as',
    'and', 'or', 'but', 'if', 'then', 'than', 'that', 'this', 'these',
    'those', 'it', 'its', 'into', 'about', 'can', 'could', 'will', 'would',
    'should', 'may', 'might', 'do', 'does', 'did', 'has', 'have', 'had',
    'which', 'who', 'whom', 'what', 'where', 'when', 'why', 'how', 'so',
    'such', 'very', 'also', 'used', 'using', 'called', 'known', 'between',
    'through', 'their', 'they', 'them', 'we', 'our', 'you', 'your',
}

# Expanded CS, Software Systems, Data Science, TCS, and Cyber Security synonym map
SYNONYM_MAP = {
    'machine learning': ['ml', 'statistical learning'],
    'artificial intelligence': ['ai'],
    'deep learning': ['dl'],
    'natural language processing': ['nlp'],
    'database': ['db', 'data store', 'data storage'],
    'database management system': ['dbms', 'database management systems'],
    'relational database management system': ['rdbms'],
    'operating system': ['os'],
    'object oriented programming': ['oop', 'oops', 'object-oriented programming', 'object-oriented'],
    'hypertext markup language': ['html'],
    'cascading style sheets': ['css'],
    'primary key': ['pk'],
    'foreign key': ['fk'],
    'candidate key': ['ck'],
    'structured query language': ['sql'],
    'application programming interface': ['api'],
    'central processing unit': ['cpu', 'processor'],
    'graphics processing unit': ['gpu'],
    'random access memory': ['ram', 'main memory'],
    'read only memory': ['rom'],
    'local area network': ['lan'],
    'wide area network': ['wan'],
    'world wide web': ['www', 'web'],
    'transmission control protocol': ['tcp'],
    'internet protocol': ['ip'],
    'hypertext transfer protocol': ['http'],
    'domain name system': ['dns'],
    'dynamic host configuration protocol': ['dhcp'],
    'third normal form': ['3nf'],
    'second normal form': ['2nf'],
    'first normal form': ['1nf'],
    'boyce codd normal form': ['bcnf'],
    'data structures and algorithms': ['dsa'],
    'depth first search': ['dfs'],
    'breadth first search': ['bfs'],
    'binary search tree': ['bst'],
    'first in first out': ['fifo'],
    'last in first out': ['lifo'],
    'deterministic finite automaton': ['dfa', 'deterministic finite automata'],
    'nondeterministic finite automaton': ['nfa', 'nondeterministic finite automata'],
    'context free grammar': ['cfg'],
    'turing machine': ['tm'],
    'public key infrastructure': ['pki'],
    'transport layer security': ['tls'],
    'secure sockets layer': ['ssl'],
    'distributed denial of service': ['ddos'],
    'denial of service': ['dos'],
    'cross site scripting': ['xss'],
    'sql injection': ['sqli'],
    'multi factor authentication': ['mfa', '2fa'],
    'role based access control': ['rbac'],
    'software development life cycle': ['sdlc'],
    'model view controller': ['mvc'],
    'model view template': ['mvt'],
    'representational state transfer': ['rest', 'restful'],
    'continuous integration': ['ci'],
    'javascript object notation': ['json'],
}

_SUFFIXES = (
    'izations', 'ization', 'ational', 'fulness', 'ousness', 'iveness',
    'encies', 'ancies', 'ements', 'ments', 'ities', 'iness', 'ingly',
    'ating', 'ation', 'ition', 'ences', 'ances', 'ables', 'ibles',
    'ies', 'ing', 'ied', 'ion', 'ity', 'ive', 'ous', 'ful', 'ism',
    'ist', 'ment', 'ness', 'able', 'ible', 'ed', 'er', 'es', 'ly', 's',
)


def normalize(text: str) -> str:
    """Lowercase, remove punctuation (keeping alphanumeric/spaces), collapse whitespace."""
    if not text:
        return ''
    text = text.lower().strip()
    text = re.sub(r'[-_/]+', ' ', text)
    text = re.sub(r'[^\w\s]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def light_stem(word: str) -> str:
    """Lightweight deterministic suffix stemmer (no external corpus required)."""
    if len(word) <= 3:
        return word
    for suffix in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            stem = word[:-len(suffix)]
            if suffix == 'ies':
                return stem + 'y'
            return stem
    return word


def tokenize_content_words(text: str) -> List[str]:
    """Extract normalized non-stopword tokens."""
    norm = normalize(text)
    if not norm:
        return []
    return [w for w in norm.split() if w not in STOPWORDS and len(w) > 1]


def stem_tokens(tokens: List[str]) -> List[str]:
    return [light_stem(t) for t in tokens]


def fuzzy_ratio(a: str, b: str) -> float:
    """Character-level similarity ratio in [0.0, 1.0]."""
    if not a or not b:
        return 0.0
    if HAS_RAPIDFUZZ:
        return _rf_fuzz.ratio(a, b) / 100.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def token_sort_ratio(a: str, b: str) -> float:
    """Word-order-insensitive similarity ratio in [0.0, 1.0]."""
    if not a or not b:
        return 0.0
    if HAS_RAPIDFUZZ:
        return _rf_fuzz.token_sort_ratio(a, b) / 100.0
    return difflib.SequenceMatcher(None, ' '.join(sorted(a.split())), ' '.join(sorted(b.split()))).ratio()


def extract_acronym(phrase: str) -> str:
    """Extract acronym from a multi-word phrase, e.g. 'Machine Learning' -> 'ml'."""
    words = [w for w in normalize(phrase).split() if w not in {'of', 'the', 'and', 'in', 'for', 'to', 'a', 'an'}]
    if len(words) < 2:
        return ''
    return ''.join(w[0] for w in words if w)


def is_synonym_or_acronym(student_norm: str, correct_norm: str) -> bool:
    """Check built-in CS synonym map AND automatic acronym equivalence."""
    if not student_norm or not correct_norm:
        return False

    # 1. Explicit synonym map lookup
    for canonical, synonyms in SYNONYM_MAP.items():
        all_forms = {normalize(canonical)} | {normalize(s) for s in synonyms}
        if correct_norm in all_forms and student_norm in all_forms:
            return True

    # 2. Automatic acronym check (bidirectional, e.g. "Machine Learning" <-> "ML")
    correct_acro = extract_acronym(correct_norm)
    if correct_acro and len(correct_acro) >= 2 and student_norm == correct_acro:
        return True
    student_acro = extract_acronym(student_norm)
    if student_acro and len(student_acro) >= 2 and correct_norm == student_acro:
        return True

    return False


def tfidf_cosine_similarity(text_a: str, text_b: str) -> float:
    """
    Pure-Python cosine similarity over stemmed content words with sublinear TF weighting.
    Ideal for CPU-only conceptual comparison of multi-line explanations.
    """
    tokens_a = stem_tokens(tokenize_content_words(text_a))
    tokens_b = stem_tokens(tokenize_content_words(text_b))
    if not tokens_a or not tokens_b:
        return 0.0

    cnt_a = Counter(tokens_a)
    cnt_b = Counter(tokens_b)
    vocab = set(cnt_a.keys()) | set(cnt_b.keys())

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for term in vocab:
        wa = (1.0 + math.log(cnt_a[term])) if cnt_a[term] > 0 else 0.0
        wb = (1.0 + math.log(cnt_b[term])) if cnt_b[term] > 0 else 0.0
        dot += wa * wb
        norm_a += wa * wa
        norm_b += wb * wb

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))
