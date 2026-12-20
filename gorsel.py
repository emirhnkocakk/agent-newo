"""Habere görsel bulur (yapay zekâ kullanmaz, ücretsiz).

Önce oyunun Steam'deki resmî görseli; Steam'de yoksa haberin kendi sayfasındaki kapak görseli."""
from __future__ import annotations

import io
import re
import unicodedata
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup
from PIL import Image

from etkilesim import steam_bilgisi
from kaynaklar import getir
from ortak import log

ROMEN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9",
         "x": "10", "xi": "11", "xii": "12", "xiii": "13", "xiv": "14", "xv": "15", "xvi": "16"}
EN_FAZLA_HATA = 3        # Steam üst üste bu kadar hata verirse bu çalışmada görsel aranmaz

EN_AZ_GENISLIK = 500     # daha küçüğü X'te bulanık durur (çoğu zaman da site logosudur)
EN_FAZLA_KENAR = 1920
# Haber ajanslarının fotoğrafları izinsiz kullanılamaz; bunlar asla alınmaz
AJANSLAR = re.compile(r"getty|reuters|associated press|\bAFP\b|shutterstock|alamy|bloomberg|istock", re.I)

_kimlikler: dict[str, list[str]] = {}
_hata = 0


def ad_normal(ad: str) -> str:
    """'KINGDOM HEARTS IV' ve 'Kingdom Hearts 4' aynı sayılsın diye adı sadeleştirir."""
    ad = re.sub(r"[™®©]", "", ad or "")
    ad = unicodedata.normalize("NFKD", ad).encode("ascii", "ignore").decode().lower()
    ad = re.sub(r"['’]", "", ad)
    return " ".join(ROMEN.get(k, k) for k in re.findall(r"[a-z0-9]+", ad))


def steam_kimlikleri(oyun: str) -> list[str]:
    """Adı BİREBİR eşleşen Steam kayıtları. Benzer adlar alınmaz: yanlış oyunun görseli gitmesin."""
    hedef = ad_normal(oyun)
    if hedef not in _kimlikler:
        r = getir(f"https://store.steampowered.com/api/storesearch/?term={quote(oyun)}&cc=us&l=english")
        _kimlikler[hedef] = [str(k["id"]) for k in r.json().get("items", [])
                             if ad_normal(k.get("name", "")) == hedef][:2]
    return _kimlikler[hedef]


def haber_gorseli(oyun: str | None) -> str | None:
    """Görsel adresi; bulunamazsa None (haber o zaman görselsiz gönderilir)."""
    global _hata
    if not oyun or not ad_normal(oyun) or _hata >= EN_FAZLA_HATA:
        return None
    try:
        for kimlik in steam_kimlikleri(oyun):
            bilgi = steam_bilgisi(kimlik)
            if bilgi:
                _hata = 0
                return bilgi["gorsel"]
        _hata = 0
    except Exception as e:
        _hata += 1
        log.info("Haber görseli alınamadı (%s): %s", oyun, e)
    return None


def _kapak_adresi(url: str) -> str | None:
    """Haber sayfasının paylaşım (og:image) görseli; ajans fotoğrafıysa None."""
    sayfa = BeautifulSoup(getir(url).text, "lxml")
    etiket = sayfa.find("meta", property="og:image") or sayfa.find("meta", attrs={"name": "twitter:image"})
    adres = (etiket.get("content") or "").strip() if etiket else ""
    # İlk "Image credit" satırı kapak görselininkidir
    kredi = re.search(r"(?:image|photo) credit:?\s*([^)\n]{2,120})", sayfa.get_text(" "), re.I)
    if not adres or AJANSLAR.search(adres) or (kredi and AJANSLAR.search(kredi.group(1))):
        return None
    return urljoin(url, adres)


def kapak_gorseli(url: str, rss_gorseli: str | None = None) -> tuple[str, bytes] | None:
    """Haberin kapak görseli: (adres, jpeg). Bulunamazsa, çok küçükse ya da ajans fotoğrafıysa None."""
    try:
        if rss_gorseli:  # sitenin RSS'te kendi verdiği görsel; küçük boyu yerine büyüğü istenir
            adres = None if AJANSLAR.search(rss_gorseli) else re.sub(r"([?&]w=)\d+", r"\g<1>1200", rss_gorseli)
        else:
            adres = _kapak_adresi(url)
        if not adres:
            return None
        resim = Image.open(io.BytesIO(getir(adres).content))
        if resim.width < EN_AZ_GENISLIK or not 0.4 < resim.width / resim.height < 3:
            return None
        if resim.mode != "RGB":  # saydam yerler siyah değil beyaz olsun
            resim = resim.convert("RGBA")
            zemin = Image.new("RGB", resim.size, "white")
            zemin.paste(resim, mask=resim.getchannel("A"))
            resim = zemin
        resim.thumbnail((EN_FAZLA_KENAR, EN_FAZLA_KENAR))
        cikti = io.BytesIO()
        resim.save(cikti, "JPEG", quality=90)
        return adres, cikti.getvalue()
    except Exception as e:
        log.info("Kapak görseli alınamadı (%s): %s", url, e)
        return None
