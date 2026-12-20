"""Günaydın gönderisi: her sabah, o günün ilk haberlerinden önce, sıcak bir oyun görseli + kısa selam.

Görsel, aşağıdaki sakin ve renkli oyunlardan birinin Steam sayfasından gelir; metni Claude yazar.
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta

import etkilesim
import telegram_bot as tg
import yapay_zeka as yz
from kaynaklar import getir
from ortak import GUN_ADLARI, iso, isodan, log, meta_al, meta_yaz, simdi

# Sabaha yakışan oyunlar ve elle seçilmiş aydınlık kareleri.
# Steam numarası: (ad, [ekran görüntüsü dosya adının ilk 12 karakteri])
OYUNLAR = {
    "413150": ("Stardew Valley", ["b887651a93b0", "4fa0866709ed"]),
    "1055540": ("A Short Hike", ["f2123fea859e", "0e864bf975bb", "a22817e259c4"]),
    "383870": ("Firewatch", ["80432f2d4f41", "c7e16bc8d5a6", "eb64648f2944"]),
    "638230": ("Journey", ["d4c7bfb15df7", "040366eaf8bd"]),
    "384190": ("ABZU", ["47a6412b8413", "9ad3c0fba255"]),
    "1455840": ("Dorfromantik", ["a49e5fcc5301", "7ea026a23427"]),
    "1291340": ("Townscaper", ["989ff1808d94", "fcd697b91c82", "07f2bedd6f51"]),
    "1135690": ("Unpacking", ["9b358510285a", "e0be82259f40"]),
    "433340": ("Slime Rancher", ["5339a74c4563"]),
    "227300": ("Euro Truck Simulator 2", ["e040f74641ac", "edbff61a062a"]),
    "292030": ("The Witcher 3", ["f7f564ecedd0", "19c03c2b997d"]),
    "275850": ("No Man's Sky", ["6c2ddcffe192", "d4884d4d208b"]),
    "1551360": ("Forza Horizon 5", ["00f009017438"]),
    "255710": ("Cities: Skylines", ["0754001c88ad"]),
    "703080": ("Planet Zoo", ["fac76f23b1b6", "6a247086e998"]),
    "1172620": ("Sea of Thieves", ["ec623c77d75d"]),
    "683320": ("GRIS", ["a155ad5423e1", "62883bfa8a34"]),
    "1337010": ("Alba: A Wildlife Adventure", ["042f8b0fd51f", "36f4c381c6c0"]),
    "1868140": ("DAVE THE DIVER", ["7c86a17d545b", "bc9150385c6f"]),
    "1290000": ("PowerWash Simulator", ["29593230c1bb", "49aeb7a55284"]),
    "2198150": ("Tiny Glade", ["1a98b0d5e811", "83248b45f143"]),
}
SON_OYUN_SAYISI = 12      # aynı oyun bu kadar sabah geçmeden gelmez
SON_GORSEL_SAYISI = 30
SON_METIN_SAYISI = 14


def _gorsel_bul(appid: str, kare: str) -> str | None:
    """Seçilmiş karenin güncel adresi; oyun o kareyi Steam'den kaldırdıysa None."""
    r = getir(f"https://store.steampowered.com/api/appdetails?appids={appid}&filters=screenshots")
    ekran = ((r.json().get(appid) or {}).get("data") or {}).get("screenshots") or []
    return next((s["path_full"] for s in ekran if kare in s.get("path_full", "")), None)


def oyun_sec(con) -> dict:
    oyunlar = etkilesim._liste_al(con, "gunaydin:son_oyunlar")
    kareler = etkilesim._liste_al(con, "gunaydin:son_gorseller")
    adaylar = [(a, k) for a, (_, ks) in OYUNLAR.items() if a not in oyunlar for k in ks]
    random.shuffle(adaylar)
    adaylar.sort(key=lambda x: x[1] in kareler)  # kullanılmamış kareler önce
    for appid, kare in adaylar[:8]:
        try:
            adres = _gorsel_bul(appid, kare)
        except Exception as e:
            log.info("Steam görseli alınamadı (%s): %s", OYUNLAR[appid][0], e)
            continue
        if adres:
            return {"appid": appid, "ad": OYUNLAR[appid][0], "gorsel": adres, "kare": kare}
    raise RuntimeError("Günaydın gönderisi için oyun görseli bulunamadı")


def gonder(con, ayar: dict, kaydet: bool = True) -> dict:
    g = ayar.get("gunaydin", {}) or {}
    oyun = oyun_sec(con)
    onceki = etkilesim._liste_al(con, "gunaydin:son_metinler")
    konular = etkilesim._liste_al(con, "gunaydin:son_konular")
    konu = random.choice([k for k in yz.GUNAYDIN_KONULARI if k not in konular] or yz.GUNAYDIN_KONULARI)
    tweet = yz.gunaydin_metni(oyun["ad"], GUN_ADLARI[simdi().weekday()], onceki,
                              ayar["yapay_zeka"]["model"], g.get("uslup", ""), konu)
    tg.etkilesim_gonder(oyun, tweet, "☀️ <b>Günaydın gönderisi</b>")
    if kaydet:
        meta_yaz(con, "gunaydin:son_konular", json.dumps((konular + [konu])[-7:], ensure_ascii=False))
        oyunlar = etkilesim._liste_al(con, "gunaydin:son_oyunlar") + [oyun["appid"]]
        meta_yaz(con, "gunaydin:son_oyunlar", json.dumps(oyunlar[-SON_OYUN_SAYISI:]))
        kareler = etkilesim._liste_al(con, "gunaydin:son_gorseller") + [oyun["kare"]]
        meta_yaz(con, "gunaydin:son_gorseller", json.dumps(kareler[-SON_GORSEL_SAYISI:]))
        meta_yaz(con, "gunaydin:son_metinler",
                 json.dumps((onceki + [tweet])[-SON_METIN_SAYISI:], ensure_ascii=False))
    log.info("Günaydın gönderisi gönderildi: %s", oyun["ad"])
    return {"oyun": oyun, "tweet": tweet}


def zamani_geldi_mi(con, ayar: dict, an: datetime) -> bool:
    """Günde bir kez, `saat` ile `en_gec` arasında. Newo o arada hiç çalışmadıysa o gün atlanır."""
    g = ayar.get("gunaydin", {}) or {}
    if not g.get("aktif", False):
        return False
    if not str(g.get("saat", "07:30")) <= f"{an:%H:%M}" <= str(g.get("en_gec", "11:00")):
        return False
    if meta_al(con, "gunaydin:son") == f"{an:%Y-%m-%d}":
        return False
    tekrar = meta_al(con, "gunaydin:sonraki")
    return not (tekrar and an < isodan(tekrar))


def zamanliysa_gonder(con, ayar: dict, an: datetime) -> None:
    if not zamani_geldi_mi(con, ayar, an):
        return
    try:
        gonder(con, ayar)
        meta_yaz(con, "gunaydin:son", f"{an:%Y-%m-%d}")
    except Exception as e:  # selam gidemedi diye haberler durmasın
        log.error("Günaydın gönderisi gönderilemedi: %s", e)
        meta_yaz(con, "gunaydin:sonraki", iso(an + timedelta(minutes=15)))
