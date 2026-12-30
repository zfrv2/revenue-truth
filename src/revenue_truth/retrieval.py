"""Hybrid document search: exact words (BM25) and vectors, joined by reciprocal rank fusion.

The vectors are LSA (TF-IDF reduced by SVD), because it runs offline with no download. It is a stand-in:
on AWS, `embed` would call an embedding model on Bedrock and nothing else here would change.
"""
import math
import re
import sqlite3
from collections import Counter

import sqlite_vec
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from . import ROOT

WORD = re.compile(r"[a-z0-9]+")
STOP = set("a an and are be by can do does for from how i if in is it may not of on or our should that the this to "
           "was we what when which who why will with you".split())


def words(text: str) -> list[str]:
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in WORD.findall(text.lower()) if w not in STOP]


def load_chunks() -> list[dict]:
    """One chunk per section: each section answers one question, so it is the natural unit to cite."""
    chunks = []
    for path in sorted((ROOT / "knowledge").glob("*.md")):
        head, *sections = path.read_text().split("\n## ")
        for s in sections:
            title, body = s.split("\n", 1)
            chunks.append(dict(id=f"{path.stem}#{re.sub('[^a-z0-9]+', '-', title.lower()).strip('-')}",
                               title=title.strip(), text=body.strip()))
    return chunks


class Search:
    def __init__(self, dims: int = 24):
        self.chunks = load_chunks()
        docs = [c["title"] + ". " + c["title"] + ". " + c["text"] for c in self.chunks]
        # BM25
        self.tf = [Counter(words(d)) for d in docs]
        self.avg = sum(sum(t.values()) for t in self.tf) / len(docs)
        df = Counter(w for t in self.tf for w in t)
        self.idf = {w: math.log(1 + (len(docs) - n + .5) / (n + .5)) for w, n in df.items()}
        # Vectors
        self.tfidf = TfidfVectorizer(tokenizer=words, token_pattern=None, lowercase=False, sublinear_tf=True)
        self.svd = TruncatedSVD(min(dims, len(docs) - 1), random_state=0)
        vectors = normalize(self.svd.fit_transform(self.tfidf.fit_transform(docs)))
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.execute(f"create virtual table v using vec0(e float[{vectors.shape[1]}])")
        for i, e in enumerate(vectors):
            self.db.execute("insert into v(rowid, e) values (?, ?)", (i, e.astype("float32").tobytes()))

    def embed(self, text: str) -> bytes:
        return normalize(self.svd.transform(self.tfidf.transform([text])))[0].astype("float32").tobytes()

    def by_words(self, q: str, k: int = 10) -> list[tuple[int, float]]:
        scores = []
        for i, t in enumerate(self.tf):
            size = sum(t.values())
            s = sum(self.idf[w] * t[w] * 2.2 / (t[w] + 1.2 * (.25 + .75 * size / self.avg)) for w in words(q) if w in t)
            if s:
                scores.append((i, s))
        return sorted(scores, key=lambda x: -x[1])[:k]

    def by_vector(self, q: str, k: int = 10) -> list[tuple[int, float]]:
        if not any(w in self.tfidf.vocabulary_ for w in words(q)):
            return []
        return [(i, -d) for i, d in self.db.execute(
            "select rowid, distance from v where e match ? and k = ? order by distance", (self.embed(q), k))]

    def search(self, q: str, k: int = 3, mode: str = "hybrid", min_words_score: float = 2.5) -> list[dict]:
        a, b = self.by_words(q), self.by_vector(q)
        if mode == "hybrid":
            # No useful word match at all means the documents do not cover it: return nothing, do not guess.
            if not a or a[0][1] < min_words_score:
                return []
            fused = Counter()
            for ranking in (a, b):
                for rank, (i, _) in enumerate(ranking):
                    fused[i] += 1 / (60 + rank)
            ranked = [i for i, _ in fused.most_common(k)]
        else:
            ranked = [i for i, _ in (a if mode == "words" else b)[:k]]
        return [self.chunks[i] for i in ranked]
