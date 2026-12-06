"""M5 kenar kuralları için birim testleri (çevrimdışı, ağ gerektirmez)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.m5_dependency_graph import DependencyGraphM5, atif_bul, atif_yapilan_ajanslar

AJANS_METNI = ("Çaykur Genel Müdürlüğü 2026 yılı yaş çay alım fiyatını kilogram başına 32 lira olarak "
               "açıkladı. Fiyat, üreticilerin beklentisinin altında kaldı ve sezon mayıs ayında başlayacak. ") * 6


def m5():
    return DependencyGraphM5(jaccard_thresh=0.6)


# --- Atıf kalıpları -------------------------------------------------------
def test_tr_ajans_atfi():
    assert atif_bul("Anadolu Ajansının haberine göre fiyat açıklandı.", "Anadolu Ajansı")
    assert atif_bul("AA muhabirinin aldığı bilgiye göre", "AA")
    assert atif_bul("Fiyat, AA'ya göre 32 lira oldu.", "AA")


def test_en_atif():
    assert atif_bul("According to NASA, the telescope detected CO2.", "NASA")
    assert atif_bul("Reuters reported on Monday that", "Reuters")


def test_ad_gecmesi_atif_degil():
    # Ö7'deki hata: kurum/ürün adının geçmesi atıf sayılıyordu
    assert atif_bul("Python 3.13 adds an experimental free-threaded build.", "python") is None
    assert atif_bul("The NASA telescope captured the spectrum.", "NASA") is None


def test_kisaltma_kucuk_harf_eslesmez():
    assert atif_bul("bir aa göre değil", "AA") is None


def test_ajans_listesi():
    assert set(atif_yapilan_ajanslar("DHA'nın haberine göre kaza sabah oldu.")) == {"dha.com.tr"}


# --- Grafik kuralları -----------------------------------------------------
def test_k2_kopya_haber_tek_kume():
    docs = [{"id": "a", "url": "https://site-a.com/x", "text": AJANS_METNI},
            {"id": "b", "url": "https://site-b.com/y", "text": AJANS_METNI + " Ek bir cümle."}]
    g = m5().build_graph(docs)
    assert g["independent_cluster_count"] == 1
    assert g["edges"][0]["relation"] == "K2_LexicalReuse"


def test_k4_ad_gecmesi_birlestirmez():
    docs = [{"id": "doc", "url": "https://docs.python.org/3/whatsnew/3.13.html",
             "text": "Python 3.13 introduces an experimental free-threaded mode. " * 20},
            {"id": "blog", "url": "https://blog.example.com/gil",
             "text": "I tried the new Python build without the GIL on my laptop and measured speed. " * 20}]
    assert m5().build_graph(docs)["independent_cluster_count"] == 2


def test_k4_baglanti_ve_yon():
    docs = [{"id": "kaynak", "url": "https://www.jpl.nasa.gov/news/webb", "text": "Webb detected CO2. " * 30},
            {"id": "blog", "url": "https://planetary.org/a", "text": "A summary of the result. " * 30,
             "outlink_domains": ["nasa.gov"]}]
    g = m5().build_graph(docs)
    assert g["independent_cluster_count"] == 1
    assert g["edges"][0]["direction"] == [["blog", "kaynak"]]
    assert g["clusters"][0]["root_source"] == "kaynak"


def test_ortak_ajans_koku():
    docs = [{"id": "a", "url": "https://haber-a.com/1", "text": "AA muhabirinin aktardığına göre çay fiyatı 32 lira. " * 10},
            {"id": "b", "url": "https://haber-b.com/2", "text": "Anadolu Ajansına göre yeni fiyat üreticiyi üzdü. " * 10}]
    g = m5().build_graph(docs)
    assert g["independent_cluster_count"] == 1
    assert g["edges"][0]["relation"] == "K4_SharedAgency"
    assert g["clusters"][0]["external_agency_root"] == "aa.com.tr"


def test_k1_ayni_yayinci():
    docs = [{"id": "a", "url": "https://www.haberturk.com/a", "text": "birinci haber metni " * 30},
            {"id": "b", "url": "https://www.haberturk.com/b", "text": "tamamen farklı ikinci içerik " * 30}]
    g = m5().build_graph(docs)
    assert g["edges"][0]["relation"] == "K1_Publisher"
