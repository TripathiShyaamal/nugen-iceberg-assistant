"""Tiny dependency-free BM25 retriever over the same Iceberg docs used for alignment."""
import math, pathlib, re
from collections import Counter

CORPUS = pathlib.Path(__file__).resolve().parent.parent / "corpus"
TOKEN = re.compile(r"[a-z0-9_.\-]+")


STOP = set("the a an of to in is and or for on with what how does do by be as it this that are from which".split())


def _tok(s):
    out = []
    for t in TOKEN.findall(s.lower()):
        t = t.strip(".-")
        if len(t) > 1 and t not in STOP:
            out.append(t)
            if "." in t or "-" in t:  # also index parts of dotted property names
                out += [x for x in re.split(r"[.\-]", t) if len(x) > 1]
    return out


def _chunks(words_per_chunk=220, overlap=40):
    out = []
    for f in sorted(CORPUS.glob("*.txt")):
        # split on markdown headings first, then window long sections
        for sec in re.split(r"\n(?=#{1,4} )", f.read_text()):
            w = sec.split()
            step = words_per_chunk - overlap
            for i in range(0, max(len(w) - overlap, 1), step):
                text = " ".join(w[i:i + words_per_chunk])
                if len(text) > 80:
                    out.append({"source": f.stem, "text": text})
    return out


class BM25:
    def __init__(self, k1=1.4, b=0.75):
        self.docs = _chunks()
        self.tf = [Counter(_tok(d["text"])) for d in self.docs]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / len(self.len)
        df = Counter(t for tf in self.tf for t in tf)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.k1, self.b = k1, b

    def search(self, query, k=4):
        q = _tok(query)
        scores = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            scores.append((s, i))
        scores.sort(reverse=True)
        return [dict(self.docs[i], score=round(s, 2)) for s, i in scores[:k] if s > 0]
