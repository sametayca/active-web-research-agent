"""
İki etiketleyicinin çift etiketleri arasındaki uyumu (Cohen κ) hesaplar.

Kullanım: python scripts/kappa.py etiket/S01_ciftler_samet.csv etiket/S01_ciftler_tugba.csv [...daha fazla çift]
Dosyalar ikişer ikişer eşlenir (1.-2., 3.-4., ...). Satırlar "cift_id" ile eşleştirilir.
BELIRSIZ veya boş etiketli çiftler κ dışında tutulur ve ayrıca sayılır.

İki κ raporlanır:
  - 3 sınıf: BAGIMLI_KOPYA / BAGIMLI_ATIF / BAGIMSIZ
  - 2 sınıf: bağımlı (KOPYA+ATIF) / BAGIMSIZ   -> tezdeki k+ hesabı bu ayrımı kullanır
"""
import sys
import csv
from collections import Counter
from typing import Dict, List, Tuple

GECERLI = {"BAGIMLI_KOPYA", "BAGIMLI_ATIF", "BAGIMSIZ"}


def cohen_kappa(a: List[str], b: List[str]) -> float:
    if len(a) != len(b) or not a:
        raise ValueError("etiket listeleri boş ya da eşit uzunlukta değil")
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    if pe == 1.0:
        return 1.0   # iki etiketleyici de tek bir sınıfı kullanmış ve tam uyumlu
    return (po - pe) / (1 - pe)


def ikili(e: str) -> str:
    return "BAGIMSIZ" if e == "BAGIMSIZ" else "BAGIMLI"


def oku(path: str) -> Dict[str, str]:
    with open(path, encoding="utf-8-sig") as fh:
        return {r["cift_id"]: (r.get("etiket") or "").strip().upper() for r in csv.DictReader(fh)}


def karsilastir(p1: str, p2: str) -> Tuple[List[str], List[str], Dict[str, int]]:
    e1, e2 = oku(p1), oku(p2)
    ortak = sorted(set(e1) & set(e2))
    a, b, say = [], [], Counter()
    for cid in ortak:
        x, y = e1[cid], e2[cid]
        if x in GECERLI and y in GECERLI:
            a.append(x)
            b.append(y)
        else:
            say["belirsiz_veya_bos"] += 1
    say["yalniz_birinde"] = len(set(e1) ^ set(e2))
    return a, b, say


def main(argv: List[str]):
    if len(argv) < 2 or len(argv) % 2:
        print(__doc__)
        sys.exit(1)
    A, B, toplam = [], [], Counter()
    for i in range(0, len(argv), 2):
        a, b, say = karsilastir(argv[i], argv[i + 1])
        A += a
        B += b
        toplam.update(say)
    if not A:
        print("Karşılaştırılabilir çift yok.")
        sys.exit(1)
    uyum = sum(x == y for x, y in zip(A, B)) / len(A)
    print(f"Karşılaştırılan çift: {len(A)}  (dışarıda kalan: {dict(toplam)})")
    print(f"Ham uyum: {uyum:.3f}")
    print(f"Cohen κ (3 sınıf): {cohen_kappa(A, B):.3f}")
    print(f"Cohen κ (bağımlı/bağımsız): {cohen_kappa([ikili(x) for x in A], [ikili(y) for y in B]):.3f}")
    print("Uyuşmazlıklar:", dict(Counter((x, y) for x, y in zip(A, B) if x != y)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
