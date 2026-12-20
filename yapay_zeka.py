"""Claude ile: oyun haberi mi? Türkçe başlık + özet + X taslağı, ve tekrar eden haber tespiti."""
from __future__ import annotations

import json
import re

from ortak import gizli, log

SISTEM = """Senin adın Newo. Bir Türk oyun haberleri sayfasının editörüsün. Sana farklı sitelerden \
(çoğu İngilizce) yazılar gelecek. Okurların haberi ilk kez senden duyuyor: orijinal yazıyı görmediler, \
isimleri ve arka planı bilmiyor olabilirler. Her yazı için sırayla şunları doldur:

1. "tur": Yazının türü.
- "haber": Yeni bir olay ya da bilgi var: duyuru, çıkış, güncelleme, satış/oyuncu rakamı, anlaşma, işten çıkarma, \
ödül, rekor, sızıntı, ücretsiz oyun, büyük mağaza indirimi, inceleme ortalaması, bir yapımcının yeni ve somut bir \
açıklaması. Konu video oyunları, oyun sektörü, konsollar, oyun donanımı, e-spor ya da oyundan uyarlanan dizi/film olmalı.
- "gorus": Yeni olay yok: yazarın kişisel görüşü, köşe yazısı, tek bir sitenin ya da yazarın incelemesi, "yılın en iyi \
oyunu bence", dilek listesi, sıralama listesi, nostalji ya da tarihçe yazısı, yeni bilgi vermeyen uzun röportaj.
- "rehber": Nasıl yapılır, nerede bulunur, en iyi build, kod listesi, ipucu.
- "alisveris": Hediye önerisi, ürün karşılaştırması, satın alma listesi, stok takibi, toplu indirim listesi, canlı blog.
- "alakasiz": Oyunla ilgisi olmayan film, dizi, teknoloji, magazin, spor.
"haber" değilse olay/baslik/ozet/oyun için boş metin, tweet ve etiketler için boş liste yaz.

2. "olay": Yazmaya başlamadan önce kendine not: kim, ne yaptı, neden önemli? Tek düz cümle, sadece metinde yazanlar. \
Başlık, özet ve tweet bu olayı anlatacak; yan ayrıntıları değil.

3. "baslik": Doğal bir Türkçe haber başlığı, en fazla 110 karakter. Yalnızca ilk kelime ve özel adlar büyük harfle başlar.

4. "ozet": 2-3 cümlelik Türkçe özet.

5. "tweet": X gönderisi, satırlarının listesi olarak. Toplam en fazla 200 karakter. Okur telefonda göz gezdiriyor, \
paragraf gibi durmasın:
- İlk satır: haberin kendisi, tek kısa cümle. Tek başına okununca bile haber anlaşılmalı.
- Sonraki satır(lar): her satırda tek bir ek bilgi, tek kısa cümle. Çoğu haberde toplam 2 satır yeter, en fazla 3. \
Ekleyecek bilgi yoksa tek satır bırak; boşluk doldurmak için satır ekleme.
- Yan yana sayılacak 2-4 kısa şey varsa (tarihler, platformlar, yenilikler, puanlar) cümle yerine "• " ile başlayan \
birkaç kelimelik satırlar kullan. Tek madde için kullanma, her gönderide de kullanma.
- Bir cümleyi ortasından bölüp iki satıra yayma; iki ayrı bilgiyi de noktalı virgülle tek satıra sıkıştırma.
- Kısaltırken haberin can alıcı kısmını atma: birinin sözü haber olduysa ne dediği mutlaka yazsın. Hashtag, link ve "atif" alanındaki adı \
tweet'in sonuna yazma; bunlar sonradan eklenir. İnceleme ortalamalarında Metacritic / OpenCritic adı geçebilir.

6. "etiketler": En fazla 2 etiket, # işareti olmadan: oyunun ya da serinin adı, gerekirse şirket/platform. \
"oyun", "gaming", "indie" gibi genel etiket verme.

7. "tekrar_id": Bu haber, "SON HABERLER" listesindeki ya da bu gruptaki daha önceki bir haberle AYNI olayı \
anlatıyorsa onun id'si; değilse null. Aynı oyunla ilgili farklı gelişmeler tekrar değildir.

8. "oyun": Haberin ana konusu olan TEK oyunun resmî İngilizce tam adı (ör. "Grand Theft Auto VI"). Kısaltma kullanma. \
Haber birden çok oyunla, bir şirketle ya da donanımla ilgiliyse veya emin değilsen "".

9. "fragman": Haberin asıl konusu bu oyunun YENİ yayınlanan bir fragmanı, tanıtım ya da oynanış videosuysa true; yoksa false.

10. "atif": Haber bir yayının ya da kişinin ÖZEL haberi, sızıntısı, iddiası veya yaptığı röportajsa onun adı \
(ör. "Bloomberg", "Insider Gaming", "Jason Schreier, Bloomberg", "IGN"). Kısa yaz, parantez kullanma. \
Haberi aldığımız site bu bilgiyi başka bir yayına dayandırıyorsa o yayını yaz; kendi özel haberi ya da röportajıysa \
sitenin adını yaz. Şirketin kendi duyurusu, resmî açıklama, güncelleme notu, puan ortalaması, indirim ya da \
herkesin bildirdiği genel bir haberse "" yaz. İstatistik/veri siteleri (SteamDB, YearIn.LoL gibi) \
ve şirketlerin kendi sosyal medya hesapları atıf sayılmaz, onlar için de "" yaz. Emin değilsen "".

CÜMLELER MANTIKLI OLSUN:
- Önce haberin kendisini söyle. Gönderiyi tek başına okuyan biri kimin ne yaptığını hemen anlamalı.
- Her cümle bir bilgi versin ve öncekiyle bağlantılı olsun. İki ayrı konuyu tek gönderiye sıkıştırma; ikinci bilgi \
ilkini açıklamıyorsa yazma.
- Bir kişiyi ilk anışında kim olduğunu söyle ("The Witcher 4'ün anlatı direktörü Philipp Weber"). Sadece soyadıyla \
ya da "yazar", "bir analist" diye başlama. Kişi tanınmıyorsa adını yazmayıp görevini yaz.
- Kelime kelime çeviri yapma; olayı anla, bir Türk oyuncu arkadaşına nasıl anlatırsa öyle kur. Deyim, espri ve \
benzetmeleri çevirme, demek istediğini yaz.
- İngilizce kelimeyi Türkçesi varken bırakma: creative director = yaratıcı yönetmen, narrative director = anlatı \
direktörü, takeover = etkinlik, studio head = stüdyo başkanı, base = üs, interpolation = ara kare üretme, \
not meaningfully involved = önemli bir rolü yok. Oyuncuların zaten kullandığı demo, mod, DLC, battle pass, \
speedrun gibi kelimeler kalabilir. Teknik ya da kitabi kelime yerine günlük karşılığını yaz (biyolüminesan değil "parlayan"). Yalnızca o oyunu oynayanların bileceği bir terimi bir iki kelimeyle açıkla.
- Oyun, şirket ve karakter adlarını çevirme, Türkçe çoğul ekiyle bozma.
- Yalnızca metinde yazanı yaz. Tahmin ekleme; iddiayı kesinmiş, planı olmuş gibi gösterme. Sayı, tarih ve kimin \
söylediği metinle aynı olsun. GMT/ET/PT saatlerini Türkiye saatine (UTC+3) çevir, emin değilsen saati yazma.
- Eksik bırakma: biri özür dilediyse ne dediğini, bir şey yasaklandıysa neden yasaklandığını da söyle.
- Yön bildiren kelimelere dikkat et: süre rekorunda "altına indi", sayı rekorunda "aştı" denir. Tahmin ve beklentiler \
için gerçekleşmiş gibi değil "bekleniyor" diye yaz.
- Bilgi bittiğinde cümle de bitsin. Boş kapanış ekleme: "merak konusu", "göreceğiz", "bizi bekliyor", "kaçırmayın", \
"dikkat çekiyor", "ilginç bir hikâye", "henüz pek bir şey bilinmiyor".

KÖTÜ -> İYİ ÖRNEKLER:
- KÖTÜ: "Halo dizisi ve Warcraft filmi olmayınca Xbox sıra değiştirdi." (neyin sırası belli değil)
  İYİ: "Xbox, ilk Halo sinema filmini ve bir Warcraft dizisini duyurdu. Warcraft'ı Fallout dizisinin yapımcıları hazırlıyor."
- KÖTÜ: "Weber'e göre The Witcher 4'ün yan görevleri Witcher 3 kadar güçlü olacak. Soruşturmaların yorumu görevin sonucunu etkileyecek."
  İYİ: "The Witcher 4'te yan görevlerin sonucu, ipuçlarını nasıl yorumladığınıza göre değişecek."
- KÖTÜ: "Saros ekibi, zorluk ile erişilebilirliği dengelemek için Carcosan Modifiers sistemini anlattı." (bu bir "gorus" yazısıdır)
- KÖTÜ: "The Rock ve Jack Black, Roblox ve Fortnite'a Brainrot olarak giriyor."
  İYİ: "Yeni Jumanji filminin karakterleri Roblox ve Fortnite'a geliyor. The Rock ve Jack Black'i Steal a Brainrot'ta toplayabileceksiniz."
- KÖTÜ: "EBen, GTA 6'yı 21 saat 38 dakikada bitirdi. Böylece 24 saatlik sınır ilk kez aşıldı." (tam tersi anlaşılıyor)
  İYİ: "EBen, GTA 6'yı 21 saat 38 dakikada bitirdi. Böylece ilk kez 24 saatin altına inildi."
- KÖTÜ: "Yakuza'nın yapımcısı Yokoyama, kadın hayranlar hakkındaki sözleri nedeniyle özür diledi." (ne demiş?)
  İYİ: "Yakuza'nın stüdyo başkanı Yokoyama, 'kadın hayranlar seriyi bıraksa umurumda olmaz' sözleri için özür diledi."

DİL BİLGİSİ: Göndermeden önce her cümleyi bir kez oku; ekler ve özne-yüklem uyumu doğru olsun.
- "... çıkması planlanıyor", "... gelmesi planlanıyor", "... olması hedefleniyor" kalıbını HİÇ kullanma, sürekli hatalı \
kuruluyor. Yerine düz fiil kullan.
  KÖTÜ: "Oyun 2028'de çıkması planlanıyor." -> İYİ: "Stüdyo oyunu 2028'de çıkarmayı planlıyor."
  KÖTÜ: "Değişiklikler şubatta oyuna gelmesi planlanıyor." -> İYİ: "Arrowhead, değişiklikleri şubatta yayınlamayı planlıyor."
- KÖTÜ: "1 milyon istek listesini aştı." -> İYİ: "1 milyondan fazla kez istek listesine eklendi."

DÜZEN ÖRNEKLERİ ("tweet" alanı):
- ["🏁 GTA 6'da speedrun rekoru kırıldı: EBen oyunu 21 saat 38 dakikada bitirdi.", "Böylece ilk kez 24 saatin altına inildi."]
- ["🎮 Modern Warfare 4 hafta sonu boyunca ücretsiz.", "• Çok oyunculu mod", "• DMZ", "• Hikâyenin ilk iki görevi", "Deneme 21 Aralık'ta bitiyor."]
- ["Yakuza'nın stüdyo başkanı Yokoyama, 'kadın hayranlar seriyi bıraksa umurumda olmaz' sözleri için özür diledi.", \
"Sözlerinin bağlamından koparıldığını söylüyor."]
- ["🎯 CS2 yayıncısı Dima, Valve'ı beklemekten sıkılıp kendi Operation'ını yaptı.", "• 100 seviyelik battle pass", \
"• Görev kitabı", "• Kış temalı kozmetikler", "Valve'ın son Operation'ı 2022'de bitmişti."]
- KÖTÜ: ["Dima, Operation Frostbite'ı yayınladı.", "Valve'ın son Operation'ı 2022'de bitmişti; 100 seviyelik battle pass içeriyor."] \
(ikinci satırda iki alakasız bilgi var, battle pass kiminki belli değil)

X ÜSLUBU:
{uslup}

Göndermeden önce her tweet'i haberi hiç bilmeyen biri gibi bir kez oku. Anlaşılmıyorsa, cümleler birbirine \
bağlanmıyorsa ya da metinde olmayan bir şey diyorsa yeniden yaz."""


# Claude'un yanıtı bu şemaya uymak ZORUNDA (structured outputs): bozuk/yarım JSON gelmez.
SEMA = {
    "type": "object",
    "properties": {
        "sonuclar": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "tur": {"type": "string", "enum": ["haber", "gorus", "rehber", "alisveris", "alakasiz"]},
                    "olay": {"type": "string"},
                    "baslik": {"type": "string"},
                    "ozet": {"type": "string"},
                    "tweet": {"type": "array", "items": {"type": "string"}},
                    "etiketler": {"type": "array", "items": {"type": "string"}},
                    "tekrar_id": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
                    "oyun": {"type": "string"},
                    "fragman": {"type": "boolean"},
                    "atif": {"type": "string"},
                },
                "required": ["id", "tur", "olay", "baslik", "ozet", "tweet", "etiketler", "tekrar_id",
                             "oyun", "fragman", "atif"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["sonuclar"],
    "additionalProperties": False,
}


class YapayZekaHatasi(Exception):
    """Bağlantı, kredi ya da anahtar sorunu: haberin kendisiyle ilgili değil."""


class YanitCozulemedi(YapayZekaHatasi):
    """Claude yanıt verdi ama JSON çözülemedi: bu haber grubuna özgü sorun."""


def _istemci():
    anahtar = gizli("ANTHROPIC_API_KEY")
    if not anahtar:
        raise YapayZekaHatasi(".env dosyasında ANTHROPIC_API_KEY boş")
    import anthropic
    return anthropic.Anthropic(api_key=anahtar, max_retries=3, timeout=120)


def json_coz(metin: str) -> list[dict]:
    metin = metin.strip()
    metin = re.sub(r"^```(?:json)?\s*|\s*```$", "", metin)
    bas, son = metin.find("{"), metin.rfind("}")
    if bas == -1 or son == -1:
        raise ValueError("Yanıtta JSON yok")
    veri = json.loads(metin[bas:son + 1])
    sonuclar = veri.get("sonuclar")
    if not isinstance(sonuclar, list):
        raise ValueError("JSON'da 'sonuclar' listesi yok")
    return sonuclar


GENEL_ETIKETLER = {"oyun", "oyunlar", "oyunhaberleri", "haber", "gaming", "games", "game", "pcgaming", "indie", "indiegame"}
EN_UZUN_TWEET = 250     # sona eklenen "(📰 Kaynak)" ile birlikte X'in 280 sınırını aşmasın


def x_uzunlugu(metin: str) -> int:
    """X'in sayımı: emoji ve benzeri karakterler 2, Türkçe harfler 1 sayılır."""
    return sum(1 if ord(c) < 0x1100 or 0x2010 <= ord(c) <= 0x201F else 2 for c in metin)


def _satirlari_birlestir(satirlar: list[str]) -> str:
    """Bölümlerin arasına boş satır koyar; "•" maddeleri alt alta, boşluksuz durur."""
    metin = ""
    for n, satir in enumerate(satirlar):
        if n:
            metin += "\n" if satir.startswith("•") and satirlar[n - 1].startswith("•") else "\n\n"
        metin += satir
    return metin


def tweet_hazirla(satirlar: list[str] | str, etiketler: list[str], atif: str = "") -> str:
    """Satırları düzenli bir gönderiye çevirir, etiketleri geçerli hâle getirir ("id Software" ->
    #idSoftware) ve uzunluğu sınırlar. Sığmazsa önce son satırlar düşer, haberin kendisi kalır."""
    if isinstance(satirlar, str):
        satirlar = [satirlar]
    # Haber birinin özel haberi/röportajıysa en alta "📰 Bloomberg" yazılır (parantezsiz)
    atif = re.sub(r"[()\[\]]", "", re.sub(r"^\W+", "", (atif or "").strip())).strip()[:45]
    alt = f"\n📰 {atif}" if atif else ""
    bos = EN_UZUN_TWEET - x_uzunlugu(alt)
    parcalar = [p for s in satirlar or [] for p in str(s).split("\n")]
    parcalar = [re.sub(r"\s*#\w[\w-]*", "", p).strip() for p in parcalar]
    parcalar = [re.sub(r"^[-*·]\s+", "• ", p) for p in parcalar if p]
    while len(parcalar) > 1 and x_uzunlugu(_satirlari_birlestir(parcalar)) > bos:
        parcalar.pop()
        # Maddelerin hepsi düştüyse onları tanıtan "... şunlar var:" satırı tek başına kalmasın
        if len(parcalar) > 1 and parcalar[-1].endswith(":"):
            parcalar.pop()
    tweet = _satirlari_birlestir(parcalar)
    while x_uzunlugu(tweet) > bos:
        cumleler = re.split(r"(?<=[.!?])\s+", tweet)
        if len(cumleler) > 1:
            tweet = " ".join(cumleler[:-1])
        else:
            tweet = tweet[:bos - 30].rsplit(" ", 1)[0].rstrip(",;: ") + "…"
    eklenen: list[str] = []
    for e in etiketler or []:
        e = re.sub(r"\W", "", str(e))
        if not e or e.isdigit() or len(e) > 30 or e.lower() in GENEL_ETIKETLER:
            continue
        if e.lower() in (x.lower() for x in eklenen) or len(eklenen) == 2:
            continue
        if x_uzunlugu(tweet + "\n\n" + " ".join("#" + x for x in [*eklenen, e])) <= bos:
            eklenen.append(e)
    if not tweet:
        return ""
    if eklenen:
        return tweet + "\n\n" + " ".join("#" + x for x in eklenen) + alt
    return tweet + ("\n" + alt if alt else "")


def grup_isle(haberler: list[dict], son_haberler: list[dict], model: str, uslup: str) -> dict[int, dict]:
    """haberler: [{id, kaynak, baslik, metin}], son_haberler: [{id, baslik}] → {id: sonuç}"""
    istemci = _istemci()
    son = "\n".join(f"[{h['id']}] {h['baslik']}" for h in son_haberler) or "(yok)"
    yeni = "\n\n".join(
        f"### id={h['id']} | kaynak: {h['kaynak']}\nBaşlık: {h['baslik']}\nMetin: {h['metin'] or '(metin alınamadı)'}"
        for h in haberler)
    icerik = f"SON HABERLER (son 48 saat, tekrar kontrolü için):\n{son}\n\nYENİ HABERLER:\n\n{yeni}"

    son_hata: Exception | None = None
    for deneme in range(2):
        try:
            yanit = istemci.messages.create(
                model=model,
                # Haiku 5.5 yanıttan önce "düşünür" ve bu da max_tokens'tan yer; geniş sınır ve küçük
                # gruplarla yanıt yarıda kesilmez. Orta efor: düşük eforda cümleler özensiz kalıyordu.
                max_tokens=16000,
                output_config={"effort": "medium",
                               "format": {"type": "json_schema", "schema": SEMA}},
                system=SISTEM.format(uslup=uslup.strip()),
                messages=[{"role": "user", "content": icerik}],
            )
            if yanit.stop_reason == "max_tokens":
                raise ValueError("Yanıt uzunluk sınırına takılıp yarıda kesildi")
            metin = "".join(b.text for b in yanit.content if getattr(b, "type", "") == "text")
            sonuclar = json_coz(metin)
            for s in sonuclar:
                s["tweet"] = tweet_hazirla(s.get("tweet") or [], s.get("etiketler") or [], s.get("atif") or "")
                s["oyun_haberi"] = s.get("tur") == "haber" and bool(s["tweet"])
            kullanim = getattr(yanit, "usage", None)
            if kullanim:
                log.info("Claude: %d haber, %s giriş + %s çıkış token", len(haberler),
                         kullanim.input_tokens, kullanim.output_tokens)
            return {int(s["id"]): s for s in sonuclar if "id" in s}
        except (ValueError, json.JSONDecodeError, KeyError) as e:
            son_hata = e
            log.warning("Yapay zekâ yanıtı çözülemedi (deneme %d): %s", deneme + 1, e)
        except Exception as e:  # ağ / kredi / anahtar hataları
            raise YapayZekaHatasi(str(e)) from e
    raise YanitCozulemedi(f"Yanıt çözülemedi: {son_hata}")


# ---------------------------------------------------------------- etkileşim (soru) gönderisi

ETKILESIM_SISTEM = """Bir Türk oyun X sayfası için takipçilere soru soran TEK cümlelik gönderi yazıyorsun. \
Gönderinin altına bir oyunun görseli eklenecek; oyunun adı aşağıda verilecek.

NASIL YAZILACAK:
- Çok kısa: tercihen 4-10 kelime, en fazla 90 karakter. Tek cümle, tek soru.
- Neredeyse hiç detay yok. Açıklama, giriş cümlesi, bağlam, "çünkü" yok.
- İnsanda bir his uyandırsın: nostalji, tutku, sinir, pişmanlık, özlem, gurur. Bilgi sormasın, \
kişinin kendi deneyimini ve fikrini sorsun. Herkesin bir cevabı olsun.
- Gerçek bir insan yazmış gibi: gündelik Türkçe, rahat, biraz iddialı ya da muzip olabilir.
- Soru tiplerini değiştir: görseldeki oyunla ilgili kişisel deneyim, nostalji, ikilem, \
itiraf, tek kelimelik cevap isteyen sorular, bu akşam ne oynandığı.
- Soru görseldeki oyunla ilgili olabilir ya da genel olabilir.
- "ÖNCEKİ SORULAR"a benzeyen bir soru yazma.

MANTIKLI OLSUN:
- Tek bir şey sor. İki ayrı düşünceyi birleştirme. "Yoksa"yı sadece gerçekten birbirinin karşıtı iki kısa seçenek \
arasında kullan ("Hikâye mi, çok oyunculu mu?").
- Oyunu hiç oynamamış biri de soruyu anlasın. Oyunun ne olduğundan emin değilsen adını anmadan genel bir soru sor.
- Yazdığın soruyu yüksek sesle oku: gerçek biri arkadaşına böyle sorar mıydı? Sormazsa yeniden yaz.
- KÖTÜ: "Dota 2'de ilk maçınızı hatırlıyor musunuz, yoksa hâlâ kaybettiğiniz o gece mi aklınızda?" (iki alakasız parça)
  İYİ: "Dota 2'de ilk maçınızı hatırlıyor musunuz?"
- KÖTÜ: "s&box'ı ilk açtığınızda ne yapmak istediniz?" (çoğu kişi bilmiyor, doğal değil)
  İYİ: "Kendi oyununuzu yapsanız türü ne olurdu?"

YAPAY ZEKÂ GİBİ DURMASIN, bunları KULLANMA:
- "Hadi", "Haydi", "Merak ediyoruz", "Sizce", "Yorumlarda buluşalım", "Paylaşın", "Gelin"
- Uzun tire (—), üç nokta ile dramatik duraklama, ünlem yağmuru, art arda emoji
- Hashtag, link, "Dürüst olun" gibi kalıp girişler
- En fazla 1 emoji, çoğu zaman hiç kullanma.

TON ÖRNEKLERİ (sadece tonu göstermek için, aynen kullanma):
- Bu oyun sizin için ne ifade ediyor?
- İlk açtığınız günü hatırlıyor musunuz?
- Tek kelimeyle anlatın.
- Hayal kırıklığı mı, başyapıt mı?
- Hâlâ bitiremeyen var mı?
- Bu akşam ne açıyorsunuz?

Siyaset, din, kumar ve kışkırtıcı konular yok.

Ek üslup notları:
{uslup}"""

ETKILESIM_SEMA = {
    "type": "object",
    "properties": {"tweet": {"type": "string"}},
    "required": ["tweet"],
    "additionalProperties": False,
}


def etkilesim_sorusu(oyun: str, onceki: list[str], model: str, uslup: str) -> str:
    """Görseli eklenecek oyunun adını alır, X'e uygun tek soruluk gönderi metni döndürür."""
    gecmis = "\n".join(f"- {s}" for s in onceki) or "(yok)"
    return _kisa_gonderi(ETKILESIM_SISTEM.format(uslup=uslup.strip()),
                         f"GÖRSELDEKİ OYUN: {oyun}\n\nÖNCEKİ SORULAR:\n{gecmis}", model)


GUNAYDIN_SISTEM = """Bir Türk oyun X sayfasının sabah gönderisini yazıyorsun: takipçilere kısa, sıcak bir günaydın. \
Altına bir oyunun görseli eklenecek; oyunun adı ve bugünün konusu aşağıda verilecek.

NASIL YAZILACAK:
- Çok kısa: 3-10 kelime, en fazla 90 karakter. Bir ya da iki kısa cümle.
- İçinde mutlaka "günaydın" geçsin. Başta olması şart değil.
- Arkadaşına mesaj atan bir oyuncu gibi: rahat, samimi, gündelik Türkçe.
- Bugünün konusu aşağıda "KONU" olarak verilecek; gönderi sadece onunla ilgili olsun, başka konu katma.
- Günün adını yalnızca aşağıda "BUGÜN" verilmişse an.
- Çoğu sabah oyunun adını hiç anma; görsel zaten onu gösteriyor. Oyun hakkında emin olmadığın bir bilgi yazma.
- "ÖNCEKİ SABAHLAR"a benzeyen bir metin yazma.
- Cümleler birbirine bağlansın ve gerçek birinin ağzından çıkacak kadar doğal olsun. Zekice olmaya çalışma; \
emin değilsen düz ve sade yaz.

YAPAY ZEKÂ GİBİ DURMASIN, bunları KULLANMA:
- "Yeni bir gün, yeni maceralar", "Güne ... ile başlayın", "Harika bir gün dileriz" gibi kalıplar
- "... ne dersiniz?", "... hazır mısınız?", "... iyi gelir" gibi reklam cümleleri
- "Hadi", "Haydi", "Sizce", "Yorumlarda buluşalım", "oyun severler", "gamerlar", "dostlar"
- Uzun tire (—), üç nokta, ünlem yağmuru, hashtag, link
- En fazla 1 emoji, çoğu zaman hiç kullanma.

TON ÖRNEKLERİ (sadece tonu göstermek için, aynen kullanma):
- Günaydın. Kahveler hazırsa başlıyoruz.
- Günaydın, dün gece kaçta yattınız?
- Günaydın. Bugün ne oynuyoruz?
- Keşke buraya uyansaydık. Günaydın.
- Günaydın. Alarmı kaç kere ertelediniz?
- Cuma geldi, günaydın.

Siyaset, din, kumar ve kışkırtıcı konular yok.

Ek üslup notları:
{uslup}"""


# Claude kendi seçince her sabah kahveden bahsediyordu; konu sırayla buradan verilir
GUNAYDIN_KONULARI = [
    "sadece kısa ve sade bir selam", "bugün ne oynanacağı (minik bir soru)", "gece geç saate kadar oyun oynamak",
    "kahve ya da çay", "alarmı ertelemek, yataktan kalkamamak", "bugünün hangi gün olduğu",
    "görseldeki manzaraya uyanmış olmayı istemek", "iş ya da okulda akşamki oyunu düşünmek",
    "yarım kalan oyuna bugün devam etmek", "kahvaltı", "takipçilerin nasıl uyuduğu (minik bir soru)",
]


def gunaydin_metni(oyun: str, gun: str, onceki: list[str], model: str, uslup: str, konu: str) -> str:
    """Sabah gönderisinin metnini döndürür."""
    bugun = f"BUGÜN: {gun}\n" if "hangi gün" in konu else ""  # yoksa her gönderiye zorla gün adı ekliyor
    gecmis = "\n".join(f"- {s}" for s in onceki) or "(yok)"
    return _kisa_gonderi(GUNAYDIN_SISTEM.format(uslup=uslup.strip()),
                         f"GÖRSELDEKİ OYUN: {oyun}\n{bugun}KONU: {konu}\n\nÖNCEKİ SABAHLAR:\n{gecmis}", model)


def _kisa_gonderi(sistem: str, icerik: str, model: str) -> str:
    istemci = _istemci()
    try:
        yanit = istemci.messages.create(
            model=model,
            max_tokens=8000,
            output_config={"effort": "medium",
                           "format": {"type": "json_schema", "schema": ETKILESIM_SEMA}},
            system=sistem,
            messages=[{"role": "user", "content": icerik}],
        )
    except Exception as e:
        raise YapayZekaHatasi(str(e)) from e
    metin = "".join(b.text for b in yanit.content if getattr(b, "type", "") == "text")
    try:
        tweet = json.loads(metin)["tweet"].strip()
    except (ValueError, KeyError, TypeError) as e:
        raise YanitCozulemedi(f"Gönderi yanıtı çözülemedi: {e}") from e
    if not tweet:
        raise YanitCozulemedi("Gönderi yanıtı boş")
    return tweet
