import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build


def test_buduje_strone_glowna_pl():
    written = build.build()
    index = build.OUT / "index.html"
    assert index in written
    html = index.read_text("utf-8")
    assert "Kidalu" in html
    assert '<html lang="pl"' in html


def test_logo_naglowka_ma_alt_z_marka():
    """Znak marki w nagłówku jest obrazkiem — jedynym nośnikiem nazwy marki dla
    czytnika ekranu jest atrybut alt na <img>, nie sam fakt wystąpienia słowa
    "Kidalu" gdziekolwiek w HTML (np. w <title>)."""
    build.build()
    index = build.OUT / "index.html"
    html = index.read_text("utf-8")

    m = re.search(r'<a class="brand"[^>]*>.*?<img([^>]*)>', html, re.S)
    assert m, "nie znaleziono obrazka logo w bloku .brand nagłówka"

    img_attrs = m.group(1)
    alt_m = re.search(r'alt="([^"]*)"', img_attrs)
    assert alt_m, "obrazek logo nie ma w ogóle atrybutu alt"
    assert alt_m.group(1).strip(), "atrybut alt obrazka logo jest pusty"
    assert "Kidalu" in alt_m.group(1), "atrybut alt obrazka logo nie zawiera nazwy marki"


def test_nie_zostawia_starej_marki():
    build.build()
    for path in build.OUT.rglob("*.html"):
        assert "Mądre Dzieciaki" not in path.read_text("utf-8"), path


def test_build_czysci_katalog_wyjsciowy():
    """Weryfikuje, że build() usuwa sierotę z poprzedniej kompilacji przed regenerowaniem."""
    # Utwórz katalog wyjściowy i sierotę
    build.OUT.mkdir(parents=True, exist_ok=True)
    orphan = build.OUT / "orphan.html"
    orphan.write_text("<p>Stara strona</p>", "utf-8")
    assert orphan.exists()

    # Uruchom build()
    build.build()

    # Sprawdź że sierota zniknęła
    assert not orphan.exists(), "Sierota powinna być usunięta"

    # Sprawdź że nowa strona została wygenerowana
    index = build.OUT / "index.html"
    assert index.exists(), "docs/index.html powinien istnieć"


def test_generuje_trzy_wersje_jezykowe():
    build.build()
    assert (build.OUT / "index.html").exists()
    assert (build.OUT / "de" / "index.html").exists()
    assert (build.OUT / "en" / "index.html").exists()


def test_slugi_roznia_sie_miedzy_jezykami():
    pl = build.page_urls(build.load_lang("pl"), "pl")
    de = build.page_urls(build.load_lang("de"), "de")
    en = build.page_urls(build.load_lang("en"), "en")
    assert pl["czytanie"] == "/czytanie-sylabami/"
    assert de["czytanie"] == "/de/lesen-nach-silben/"
    assert en["czytanie"] == "/en/reading-by-syllables/"
    assert pl["literki_docs"] == "/literki-i-cyferki/dokumenty/"
    assert de["literki_docs"] == "/de/buchstaben-und-zahlen/dokumente/"
    assert en["literki_docs"] == "/en/letters-and-numbers/legal/"


def test_hreflang_wskazuje_istniejace_strony():
    # Docelowa domena produkcyjna, zahardkodowana tutaj celowo — NIE brać jej
    # z build.SITE_HOST. Ten test ma wykryć pomyłkę w samej stałej, więc nie
    # może porównywać wyniku z tą samą wartością, która go wyprodukowała.
    EXPECTED_SITE_HOST = "https://kidalu.com"

    # Osobna, krótka asercja pinująca stałą produkcyjną — jeśli ktoś ją
    # zmieni (przez pomyłkę albo świadomie), to pęknie tutaj, w oczywistym
    # miejscu, zamiast dopiero w postaci błędnych adresów w wynikach wyszukiwania.
    assert build.SITE_HOST == EXPECTED_SITE_HOST

    build.build()
    html = (build.OUT / "index.html").read_text("utf-8")

    alternates = build.alternates("home")

    # Sprawdzenie każdego języka z alternates
    for lang, url in alternates.items():
        expected_href = f"{EXPECTED_SITE_HOST}{url}"
        expected_tag = f'<link rel="alternate" hreflang="{lang}" href="{expected_href}">'
        assert expected_tag in html, f"Brak znacznika hreflang dla {lang} z adresem {expected_href}"
        target = build.OUT / url.strip("/") / "index.html" if url.strip("/") else build.OUT / "index.html"
        assert target.exists(), f"hreflang {lang} wskazuje na nieistniejący {target}"

    # Sprawdzenie x-default — musi być obecny tylko jeśli 'pl' istnieje
    if 'pl' in alternates:
        pl_url = alternates['pl']
        expected_xdef_href = f"{EXPECTED_SITE_HOST}{pl_url}"
        expected_xdef_tag = f'<link rel="alternate" hreflang="x-default" href="{expected_xdef_href}">'
        assert expected_xdef_tag in html, f"Brak poprawnego znacznika x-default z adresem {expected_xdef_href}"
    else:
        # x-default nie powinien być renderowany jeśli polskiej wersji nie ma
        assert 'hreflang="x-default"' not in html, "x-default powinien być renderowany tylko gdy 'pl' istnieje w alternates"


def test_podstrony_aplikacji_we_wszystkich_jezykach():
    build.build()
    for lang in build.available_langs():
        urls = build.page_urls(build.load_lang(lang), lang)
        for key in ("czytanie", "literki"):
            target = build.OUT / urls[key].strip("/") / "index.html"
            assert target.exists(), target


def test_podstrona_linkuje_do_wlasciwej_aplikacji_w_play():
    # Identyfikatory pakietów są wpisane tutaj dosłownie (nie przez build.APPS
    # ani build.play_url) — inaczej test porównywałby wynik sam ze sobą i nie
    # wykryłby zamiany kluczy miejscami w APPS.
    CZYTANIE_ID = "id=com.readbysyllables.app"
    LITERKI_ID = "id=com.literkiicyferki.app"

    build.build()
    for lang in build.available_langs():
        urls = build.page_urls(build.load_lang(lang), lang)

        czytanie_target = build.OUT / urls["czytanie"].strip("/") / "index.html"
        literki_target = build.OUT / urls["literki"].strip("/") / "index.html"
        czytanie = czytanie_target.read_text("utf-8")
        literki = literki_target.read_text("utf-8")

        assert CZYTANIE_ID in czytanie, f"{czytanie_target} nie linkuje do właściwej aplikacji"
        assert LITERKI_ID not in czytanie, f"{czytanie_target} linkuje też do drugiej aplikacji"

        assert LITERKI_ID in literki, f"{literki_target} nie linkuje do właściwej aplikacji"
        assert CZYTANIE_ID not in literki, f"{literki_target} linkuje też do drugiej aplikacji"


PLAY_URLS = [
    "czytanie-sylabami/dokumenty",
    "literki-i-cyferki/dokumenty",
]


def test_adresy_wymagane_przez_play_istnieja():
    build.build()
    for rel in PLAY_URLS:
        target = build.OUT / rel / "index.html"
        assert target.exists(), f"{rel} to adres podany w Play Console"


def test_dokument_zawiera_polityke_prywatnosci():
    build.build()
    html = (build.OUT / "czytanie-sylabami" / "dokumenty" / "index.html").read_text("utf-8")
    assert "Polityka prywatności" in html
    assert "administratorem danych" in html
    # Dokumenty podają jeden adres Kidalu zamiast prywatnych skrzynek współadministratorów.
    for app_key in DOC_ANCHORS:
        for lang in build.doc_langs(app_key):
            doc = _page(build.page_urls(build.load_lang(lang), lang)[f"{app_key}_docs"])
            assert f'href="mailto:{build.SUPPORT_EMAIL}"' in doc, (app_key, lang)
            assert "@gmail.com" not in doc, (app_key, lang)


# Zakładki dokumentów adresuje się kotwicą, a te adresy trafiły do Google Play
# (m.in. URL usuwania danych) i do App Store Connect. Zmiana identyfikatora
# sekcji psuje zapisany adres po cichu — stąd ten spis, pinowany dosłownie.
DOC_ANCHORS = {
    "czytanie": ["privacy", "terms", "about", "delete"],
    "literki": ["privacy", "about", "teachers", "deletion"],
    "kolorowanka": ["privacy", "about", "deletion"],
    "audiobajki": ["privacy", "terms", "about", "delete"],
}


def test_zakladki_dokumentow_maja_stabilne_kotwice():
    build.build()
    for app_key, anchors in DOC_ANCHORS.items():
        for lang in build.doc_langs(app_key):
            urls = build.page_urls(build.load_lang(lang), lang)
            html = _page(urls[f"{app_key}_docs"])
            ids = re.findall(r'class="doc-section" id="([^"]+)"', html)
            assert ids == anchors, (app_key, lang, ids)
            for a in anchors:
                assert f'<a href="#{a}">' in html, (app_key, lang, a)


# Aplikacja „Nauka czytania sylabami" nie ma kont, logowania, ról ani
# subskrypcji — a jej dokumenty prawne opisywały je do 21 września 2026.
# Recenzent Apple i rodzice czytają te strony, więc pilnujemy, żeby stare
# twierdzenia nie wróciły przy kolejnej edycji.
#
# Uwaga przy dopisywaniu: fraza musi być taka, żeby nie dało się jej napisać
# w zdaniu ZAPRZECZAJĄCYM. „Einladungscode" odpadło, bo nowy dokument mówi
# „keine Einladungscodes" — i test wywracał się na prawdziwym zdaniu.
NIEPRAWDZIWE_W_DOKUMENTACH_CZYTANIA = [
    "Google Sign-In", "Facebook Login",            # wiersze w tabeli usług
    "Premium",                                     # subskrypcja Premium, wszystkie języki
    "Rodzaje kont", "Account types", "Kontoarten",
    "Rejestracja i konto", "Registration and account", "Registrierung und Konto",
    "Strefa zagrożenia", "Danger zone",
    "Usuwanie konta", "Deleting your account", "Konto löschen in der App",
]

# Odwrotna strona tej samej monety: dokument ma wprost mówić, że kont nie ma.
BRAK_KONT_W_DOKUMENTACH_CZYTANIA = {
    "pl": "nie ma kont",
    "en": "has no accounts",
    "de": "keine Konten",
}


def test_dokumenty_czytania_nie_opisuja_kont_ani_subskrypcji():
    build.build()
    for lang in build.doc_langs("czytanie"):
        urls = build.page_urls(build.load_lang(lang), lang)
        html = _page(urls["czytanie_docs"])
        for fraza in NIEPRAWDZIWE_W_DOKUMENTACH_CZYTANIA:
            assert fraza not in html, (lang, fraza)
        assert BRAK_KONT_W_DOKUMENTACH_CZYTANIA[lang] in html, lang


def test_strony_aplikacji_czytanie_nie_obiecuja_konta():
    """Kafelek „Prywatność" na podstronie aplikacji też twierdził, że konto
    zakłada rodzic. Aplikacja kont nie ma — sprawdzamy same dane wejściowe,
    żeby test nie zależał od układu szablonu."""
    for lang in build.available_langs():
        app = build.load_lang(lang)["apps"]["czytanie"]
        tekst = " ".join(app["privacy"] + app["facts"])
        for fraza in ("Konto zakłada", "creates the account", "Das Konto legt"):
            assert fraza not in tekst, (lang, fraza)


def test_niemiecka_wersja_literek_zachowana():
    build.build()
    target = build.OUT / "de" / "buchstaben-und-zahlen" / "dokumente" / "index.html"
    assert target.exists()
    assert "Datenschutzerklärung" in target.read_text("utf-8")


def test_strona_dokumentow_i_hreflang_tylko_gdy_istnieje_przeklad():
    """Strona dokumentów i jej alternatywy hreflang mają istnieć dokładnie dla
    tych języków, dla których jest plik content/docs/<app>.<lang>.html."""
    build.build()
    for lang in build.available_langs():
        for app_key in build.apps_for(lang):
            urls = build.page_urls(build.load_lang(lang), lang)
            target = build.OUT / urls[f"{app_key}_docs"].strip("/") / "index.html"
            exists = build.doc_path(app_key, lang).exists()
            assert target.exists() == exists, target
            assert (lang in build.alternates(f"{app_key}_docs")) == exists, (app_key, lang)


def test_kontakt_we_wszystkich_jezykach():
    build.build()
    for lang in build.available_langs():
        urls = build.page_urls(build.load_lang(lang), lang)
        assert (build.OUT / urls["kontakt"].strip("/") / "index.html").exists()


def test_cname_i_nojekyll():
    build.build()
    assert (build.OUT / "CNAME").read_text("utf-8").strip() == "kidalu.com"
    assert (build.OUT / ".nojekyll").exists()


def test_sitemap_wymienia_kazda_wygenerowana_strone():
    written = build.build()
    sitemap = _sitemaps()
    strony = [p for p in written if p.name == "index.html"]
    assert len(strony) > 0
    for p in strony:
        rel = p.parent.relative_to(build.OUT).as_posix()
        url = build.SITE_HOST + ("/" if rel == "." else f"/{rel}/")
        assert f"<loc>{url}</loc>" in sitemap, url


# --- SEO: sitemap z lastmod i alternatywami językowymi, dane strukturalne ---

import json


def _sitemaps() -> str:
    """Złączona treść sitemap wszystkich języków (sitemap.xml to indeks)."""
    return "".join((build.OUT / f).read_text("utf-8") for f in ("sitemap-pl.xml", "sitemap-de.xml", "sitemap-en.xml") if (build.OUT / f).exists())


def _sitemap_entry(sitemap: str, url: str) -> str:
    """Wycinek <url>…</url> dla danego adresu."""
    m = re.search(rf"<url>\s*<loc>{re.escape(url)}</loc>(.*?)</url>", sitemap, re.S)
    assert m, f"brak wpisu {url} w sitemap.xml"
    return m.group(1)


def test_sitemap_ma_lastmod_w_formacie_daty():
    build.build()
    sitemap = _sitemaps()
    entries = re.findall(r"<url>.*?</url>", sitemap, re.S)
    assert entries
    for e in entries:
        assert re.search(r"<lastmod>\d{4}-\d{2}-\d{2}</lastmod>", e), e


def test_sitemap_wymienia_alternatywy_jezykowe():
    build.build()
    sitemap = _sitemaps()
    assert 'xmlns:xhtml="http://www.w3.org/1999/xhtml"' in sitemap

    home = _sitemap_entry(sitemap, "https://kidalu.com/")
    for lang, href in (("pl", "https://kidalu.com/"),
                       ("de", "https://kidalu.com/de/"),
                       ("en", "https://kidalu.com/en/"),
                       ("x-default", "https://kidalu.com/")):
        tag = f'<xhtml:link rel="alternate" hreflang="{lang}" href="{href}"/>'
        assert tag in home, f"strona główna: brak {tag}"

    # Ta sama lista alternatyw ma być w wersji DE — Google wymaga, żeby
    # każda strona z grupy wskazywała na wszystkie pozostałe.
    de_home = _sitemap_entry(sitemap, "https://kidalu.com/de/")
    assert 'hreflang="pl" href="https://kidalu.com/"' in de_home
    assert 'hreflang="en" href="https://kidalu.com/en/"' in de_home


def test_sitemap_nie_wymysla_alternatyw_dla_brakujacych_tlumaczen():
    build.build()
    sitemap = _sitemaps()
    for app_key in build.APPS:
        if not build.doc_langs(app_key):
            continue  # aplikacja bez dokumentów nie ma strony, więc nie ma też wpisu
        pl_url = build.page_urls(build.load_lang("pl"), "pl")[f"{app_key}_docs"]
        entry = _sitemap_entry(sitemap, f"https://kidalu.com{pl_url}")
        for lang in build.available_langs():
            present = f'hreflang="{lang}"' in entry
            assert present == build.doc_path(app_key, lang).exists(), (app_key, lang)


def _jsonld(html: str) -> list[dict]:
    blocks = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert blocks, "brak bloku JSON-LD"
    return [json.loads(b) for b in blocks]


def test_strona_glowna_ma_dane_strukturalne_organizacji():
    build.build()
    html = (build.OUT / "index.html").read_text("utf-8")
    types = {d["@type"]: d for d in _jsonld(html)}
    assert "Organization" in types
    assert types["Organization"]["name"] == "Kidalu"
    assert types["Organization"]["url"] == "https://kidalu.com/"
    assert "WebSite" in types
    assert types["WebSite"]["inLanguage"] == "pl"


def test_podstrona_aplikacji_ma_dane_strukturalne_aplikacji():
    build.build()
    html = (build.OUT / "literki-i-cyferki" / "index.html").read_text("utf-8")
    types = {d["@type"]: d for d in _jsonld(html)}
    app = types["MobileApplication"]
    assert app["name"] == "Literki i Cyferki"
    assert app["operatingSystem"] == "Android, iOS"
    assert app["applicationCategory"] == "EducationalApplication"
    assert app["installUrl"].endswith("id=com.literkiicyferki.app")
    assert app["url"] == "https://kidalu.com/literki-i-cyferki/"
    assert app["inLanguage"] == "pl"

    # Strona kontaktu nie jest aplikacją
    kontakt = (build.OUT / "kontakt" / "index.html").read_text("utf-8")
    assert "MobileApplication" not in kontakt


# --- przycisk App Store, za flagą APP_STORE_LIVE ---

APP_STORE_ID_URLS = {
    "literki": "https://apps.apple.com/app/id6814286876",
    "czytanie": "https://apps.apple.com/app/id6814530037",
    "kolorowanka": "https://apps.apple.com/app/id6819872781",
    "audiobajki": "https://apps.apple.com/pl/app/id6841183201",
}


def test_app_store_dla_wszystkich_aplikacji():
    """Apple zaakceptowało trzy pierwsze aplikacje: każda ich podstrona ma przycisk
    Google Play i App Store oraz obie platformy w danych strukturalnych. Bajki do
    słuchania czekają na produkcję w Google Play i nie mają wersji na iOS."""
    assert build.PLAY_LIVE == set(APP_STORE_ID_URLS), "ten test opisuje dzisiejszy stan sklepów"
    assert build.APP_STORE_LIVE == set(APP_STORE_ID_URLS), "ten test opisuje dzisiejszy stan sklepów"
    build.build()
    labels = {l: build.load_lang(l)["app_page"] for l in build.available_langs()}
    for lang in build.available_langs():
        urls = build.page_urls(build.load_lang(lang), lang)
        for app_key in (k for k in APP_STORE_ID_URLS if k in build.apps_for(lang)):
            html = _page(urls[app_key])
            assert f'<a class="play" href="{build.play_url(app_key)}">{labels[lang]["play"]}</a>' in html, (app_key, lang)
            assert f'<a class="play" href="{APP_STORE_ID_URLS[app_key]}">{labels[lang]["app_store"]}</a>' in html, (app_key, lang)
            assert "play--soon" not in html, (app_key, lang)
            types = {d["@type"]: d for d in _jsonld(html)}
            assert types["MobileApplication"]["operatingSystem"] == "Android, iOS", (app_key, lang)


def test_przycisk_app_store_wedlug_flagi():
    """Dopisanie klucza do APP_STORE_LIVE dodaje drugi przycisk w stylu „Pobierz
    z Google Play" i obie platformy w danych strukturalnych — niezależnie, której
    aplikacji dotyczy. Druga aplikacja, poza zbiorem, zostaje wyłącznie na Androidzie."""
    labels = {l: build.load_lang(l)["app_page"]["app_store"] for l in build.available_langs()}
    original = set(build.APP_STORE_LIVE)
    for app_key, other_key in (("literki", "czytanie"), ("czytanie", "literki")):
        build.APP_STORE_LIVE.clear()
        build.APP_STORE_LIVE.add(app_key)
        try:
            build.build()
            for lang in build.available_langs():
                urls = build.page_urls(build.load_lang(lang), lang)
                html = _page(urls[app_key])
                assert f'<a class="play" href="{APP_STORE_ID_URLS[app_key]}">{labels[lang]}</a>' in html, (app_key, lang)
                types = {d["@type"]: d for d in _jsonld(html)}
                assert types["MobileApplication"]["operatingSystem"] == "Android, iOS", (app_key, lang)

                other_html = _page(urls[other_key])
                assert "apps.apple.com" not in other_html, (other_key, lang)
                types_other = {d["@type"]: d for d in _jsonld(other_html)}
                assert types_other["MobileApplication"]["operatingSystem"] == "Android", (other_key, lang)
        finally:
            build.APP_STORE_LIVE.clear()
            build.APP_STORE_LIVE.update(original)
            build.build()


def test_o_kidalu_pokazuje_autorow_ze_zdjeciami_i_app_store():
    build.build()
    for lang in build.available_langs():
        c = build.load_lang(lang)
        html = _page(build.page_urls(c, lang)["o_nas"])
        for member in build.TEAM.values():
            assert f'alt="{member["name"]}"' in html, (lang, member["name"])
            assert (build.ASSETS / member["photo"]).exists(), member["photo"]
            assert f'href="{member["linkedin"]}"' in html, (lang, member["name"])
        for app_key in (k for k in APP_STORE_ID_URLS if k in build.apps_for(lang)):
            assert f'href="{APP_STORE_ID_URLS[app_key]}"' in html, (lang, app_key)


def test_kontakt_ma_jeden_adres_bez_prywatnych_skrzynek():
    build.build()
    for lang in build.available_langs():
        html = _page(build.page_urls(build.load_lang(lang), lang)["kontakt"])
        assert f'href="mailto:{build.SUPPORT_EMAIL}"' in html, lang
        assert html.count("mailto:") == 1, lang
        assert "@gmail.com" not in html, lang


def test_og_locale_w_pelnym_formacie():
    build.build()
    pl = (build.OUT / "index.html").read_text("utf-8")
    de = (build.OUT / "de" / "index.html").read_text("utf-8")
    en = (build.OUT / "en" / "index.html").read_text("utf-8")
    assert '<meta property="og:locale" content="pl_PL">' in pl
    assert '<meta property="og:locale" content="de_DE">' in de
    assert '<meta property="og:locale" content="en_US">' in en
    assert '<meta property="og:locale:alternate" content="de_DE">' in pl
    assert '<meta property="og:image:width" content="1200">' in pl


# --- podstrona „O Kidalu", powiązanie z Google Play, strona 404 ---

PLAY_DEV_URL = "https://play.google.com/store/apps/developer?id=Kidalu"


def test_o_kidalu_we_wszystkich_jezykach_i_w_sitemapie():
    build.build()
    sitemap = _sitemaps()
    expected = {
        "pl": "/o-kidalu/",
        "de": "/ueber-kidalu/",
        "en": "/about-kidalu/",
    }
    for lang, slug in expected.items():
        urls = build.page_urls(build.load_lang(lang), lang)
        assert urls["o_nas"].endswith(slug), urls["o_nas"]
        target = build.OUT / urls["o_nas"].strip("/") / "index.html"
        assert target.exists(), target
        html = target.read_text("utf-8")
        assert "<h1>" in html and "Kidalu" in html
        assert f"<loc>{build.SITE_HOST}{urls['o_nas']}</loc>" in sitemap

    pl = _sitemap_entry(sitemap, "https://kidalu.com/o-kidalu/")
    assert 'hreflang="de" href="https://kidalu.com/de/ueber-kidalu/"' in pl
    assert 'hreflang="en" href="https://kidalu.com/en/about-kidalu/"' in pl


def test_nawigacja_ma_zakladke_o_kidalu():
    build.build()
    html = (build.OUT / "index.html").read_text("utf-8")
    nav = re.search(r'<nav class="topnav".*?</nav>', html, re.S).group(0)
    assert 'href="/o-kidalu/"' in nav
    about = (build.OUT / "o-kidalu" / "index.html").read_text("utf-8")
    nav = re.search(r'<nav class="topnav".*?</nav>', about, re.S).group(0)
    assert re.search(r'href="/o-kidalu/"[^>]*aria-current="page"', nav)


def test_organizacja_powiazana_z_profilem_w_google_play():
    build.build()
    for rel in ("index.html", "de/index.html", "kontakt/index.html"):
        html = (build.OUT / rel).read_text("utf-8")
        org = next(d for d in _jsonld(html) if d["@type"] == "Organization")
        assert PLAY_DEV_URL in org["sameAs"], rel
        foot = re.search(r'<footer class="site-foot">.*?</footer>', html, re.S).group(0)
        assert PLAY_DEV_URL in foot, rel


def test_strona_404_istnieje_i_nie_jest_indeksowana():
    build.build()
    page = build.OUT / "404.html"
    assert page.exists(), "GitHub Pages serwuje 404.html z korzenia"
    html = page.read_text("utf-8")
    assert '<meta name="robots" content="noindex">' in html
    assert 'rel="canonical"' not in html
    assert 'rel="alternate"' not in html
    assert 'href="/"' in html and 'href="/de/"' in html and 'href="/en/"' in html
    # 404 nie trafia do sitemapy
    assert "404" not in _sitemaps()


# --- poradnik (blog) ---

def test_poradnik_ma_indeks_i_artykuly_po_polsku():
    build.build()
    urls = build.page_urls(build.load_lang("pl"), "pl")
    assert urls["poradnik"] == "/poradnik/"
    index = build.OUT / "poradnik" / "index.html"
    assert index.exists()
    html = index.read_text("utf-8")
    articles = build.articles("pl")
    assert len(articles) >= 3, "poradnik startuje z co najmniej trzema artykułami"
    for a in articles:
        assert a.url.startswith("/poradnik/")
        assert f'href="{a.url}"' in html, f"indeks nie linkuje do {a.url}"
        page = build.OUT / a.url.strip("/") / "index.html"
        assert page.exists(), page
        body = page.read_text("utf-8")
        assert f"<h1>{a.title}</h1>" in body
        assert f'<meta name="description" content="{a.description}">' in body


def test_artykul_ma_dane_strukturalne_article():
    build.build()
    a = build.articles("pl")[0]
    html = (build.OUT / a.url.strip("/") / "index.html").read_text("utf-8")
    types = {d["@type"]: d for d in _jsonld(html)}
    art = types["Article"]
    assert art["headline"] == a.title
    assert art["inLanguage"] == "pl"
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", art["datePublished"])
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", art["dateModified"])
    assert art["author"]["@type"] == "Organization"
    assert art["mainEntityOfPage"] == f"https://kidalu.com{a.url}"
    assert "BreadcrumbList" in types
    crumbs = types["BreadcrumbList"]["itemListElement"]
    assert crumbs[-1]["name"] == a.title
    assert crumbs[0]["item"] == "https://kidalu.com/"


def test_artykuly_i_indeks_poradnika_sa_w_sitemapie():
    build.build()
    sitemap = _sitemaps()
    assert "<loc>https://kidalu.com/poradnik/</loc>" in sitemap
    for a in build.articles("pl"):
        entry = _sitemap_entry(sitemap, f"https://kidalu.com{a.url}")
        assert f'hreflang="pl" href="https://kidalu.com{a.url}"' in entry
        # artykuł bez tłumaczenia nie dostaje zmyślonych alternatyw
        for l in ("de", "en"):
            if l not in a.translations:
                assert f'hreflang="{l}"' not in entry


def test_poradnik_w_nawigacji_tylko_gdy_ma_artykuly():
    build.build()
    for lang in build.available_langs():
        urls = build.page_urls(build.load_lang(lang), lang)
        home = build.OUT / urls["home"].strip("/") / "index.html"
        nav = re.search(r'<nav class="topnav".*?</nav>', home.read_text("utf-8"), re.S).group(0)
        if build.articles(lang):
            assert f'href="{urls["poradnik"]}"' in nav, lang
            assert (build.OUT / urls["poradnik"].strip("/") / "index.html").exists()
        else:
            assert f'href="{urls["poradnik"]}"' not in nav, lang
            assert not (build.OUT / urls["poradnik"].strip("/") / "index.html").exists()


def test_artykul_linkuje_do_aplikacji_i_ma_date():
    """Każdy artykuł kończy się odnośnikiem do aplikacji — po to jest poradnik."""
    build.build()
    for a in build.articles("pl"):
        html = (build.OUT / a.url.strip("/") / "index.html").read_text("utf-8")
        assert re.search(r'href="/(czytanie-sylabami|literki-i-cyferki)/"', html), a.url
        assert re.search(r'<time datetime="\d{4}-\d{2}-\d{2}"', html), a.url


def test_tag_weryfikacyjny_bing_na_stronie_glownej():
    build.build()
    html = (build.OUT / "index.html").read_text("utf-8")
    assert '<meta name="msvalidate.01" content="284E4F1B23AF02D0B0517E29AAC31E74">' in html


def test_profile_spoleczne_w_sameas_i_stopce():
    build.build()
    yt = "https://www.youtube.com/@KidaluOfficial"
    fb = "https://www.facebook.com/profile.php?id=61593516255677"
    for rel in ("index.html", "en/index.html", "poradnik/index.html"):
        html = (build.OUT / rel).read_text("utf-8")
        org = next(d for d in _jsonld(html) if d["@type"] == "Organization")
        assert yt in org["sameAs"] and fb in org["sameAs"], rel
        foot = re.search(r'<footer class="site-foot">.*?</footer>', html, re.S).group(0)
        assert f'href="{yt}"' in foot and f'href="{fb}"' in foot, rel


def _font_faces(css: str) -> list[dict]:
    """Bloki @font-face z arkusza: rodzina, adres pliku i cała treść bloku."""
    faces = []
    for block in re.findall(r"@font-face\s*\{(.*?)\}", css, re.S):
        family = re.search(r"font-family:\s*'?([^;']+)'?", block).group(1)
        url = re.search(r"url\(([^)]+)\)", block).group(1)
        faces.append({"family": family, "url": url, "block": block})
    return faces


def test_font_naglowkow_ma_polskie_i_niemieckie_znaki():
    """Fredoka z Google Fonts nie miała ą, ć, ę, ń, ó, ś, ź, ż — nagłówki z polskimi
    literami rozpadały się na dwa kroje. Fonty są teraz nasze, więc pilnujemy tego
    na samych plikach: zestaw Baloo 2 ma mieć glif dla każdej z tych liter."""
    from fontTools.ttLib import TTFont

    build.build()
    css_path = build.OUT / "assets" / "css" / "site.css"
    css = css_path.read_text("utf-8")
    assert "Fredoka" not in css
    cmap: set[int] = set()
    for face in _font_faces(css):
        if face["family"] == "Baloo 2":
            cmap |= set(TTFont(css_path.parent / face["url"].split("?")[0]).getBestCmap())
    for ch in "ąćęłńóśźżĄĆĘŁŃÓŚŹŻäöüßÄÖÜ":
        assert ord(ch) in cmap, f"Baloo 2 nie ma znaku {ch}"


def test_fonty_sa_serwowane_z_wlasnej_domeny():
    """Google Fonts przekazuje adres IP odwiedzającego do Google, a ich arkusz
    blokował renderowanie nagłówka o prawie sekundę. Strona ma się bez nich obejść."""
    build.build()
    for page in build.OUT.rglob("*.html"):
        html = page.read_text("utf-8")
        assert "fonts.googleapis.com" not in html and "fonts.gstatic.com" not in html, page
    css_path = build.OUT / "assets" / "css" / "site.css"
    faces = _font_faces(css_path.read_text("utf-8"))
    assert {f["family"] for f in faces} >= {"Baloo 2", "Nunito"}
    for face in faces:
        assert face["url"].startswith("../fonts/"), face["url"]
        assert (css_path.parent / face["url"].split("?")[0]).exists(), face["url"]
        assert "font-display:swap" in face["block"].replace(" ", ""), face["family"]


def test_font_naglowkow_jest_wczytywany_z_wyprzedzeniem():
    """preload pomaga tylko wtedy, gdy adres z odciskiem jest identyczny z tym
    w arkuszu — inaczej przeglądarka pobierze ten sam plik dwa razy."""
    build.build()
    html = (build.OUT / "index.html").read_text("utf-8")
    css = (build.OUT / "assets" / "css" / "site.css").read_text("utf-8")
    preloads = re.findall(
        r'<link rel="preload" href="([^"]+)" as="font" type="font/woff2" crossorigin>', html)
    assert preloads, "brak preloadu fontu"
    in_css = {f["family"]: set() for f in _font_faces(css)}
    for f in _font_faces(css):
        in_css[f["family"]].add("/assets/" + f["url"].removeprefix("../"))
    for href in preloads:
        assert any(href in urls for urls in in_css.values()), href
    assert any(href in in_css["Baloo 2"] for href in preloads), "nagłówki (Baloo 2) bez preloadu"


def test_sitemap_xml_jest_indeksem_z_plikiem_na_jezyk():
    build.build()
    index = (build.OUT / "sitemap.xml").read_text("utf-8")
    assert "<sitemapindex" in index
    for lang in ("pl", "de", "en"):
        assert f"<loc>https://kidalu.com/sitemap-{lang}.xml</loc>" in index
        child = (build.OUT / f"sitemap-{lang}.xml").read_text("utf-8")
        assert "<urlset" in child
        prefix = "https://kidalu.com/" if lang == "pl" else f"https://kidalu.com/{lang}/"
        for loc in re.findall(r"<loc>(.*?)</loc>", child):
            assert loc.startswith(prefix), (lang, loc)
            if lang == "pl":
                assert not loc.startswith(("https://kidalu.com/de/", "https://kidalu.com/en/")), loc
    assert re.search(r"<lastmod>\d{4}-\d{2}-\d{2}</lastmod>", index)
    # 404 nie trafia do żadnej sitemapy
    assert "404" not in _sitemaps()


# --- SEO: tytuły i opisy, tekst na stronie głównej, linkowanie poradnika ---

from html import unescape as html_unescape

from markupsafe import escape


def _page(url: str) -> str:
    return (build.OUT / url.strip("/") / "index.html").read_text("utf-8")


def test_opisy_i_tytuly_strony_glownej_i_aplikacji_mieszcza_sie_w_wynikach():
    """Opis o długości hasła („Dziecko czyta samo, sylaba po sylabie.") Google i tak
    podmienia na przypadkowy wycinek strony. 110–160 znaków mieści się w wyniku
    wyszukiwania w całości, tytuł do 65 znaków zwykle też."""
    build.build()
    for lang in build.available_langs():
        urls = build.page_urls(build.load_lang(lang), lang)
        for key in ("home", "czytanie", "literki"):
            html = _page(urls[key])
            desc = html_unescape(re.search(r'<meta name="description" content="([^"]*)">', html).group(1))
            assert 110 <= len(desc) <= 160, (lang, key, len(desc), desc)
            title = html_unescape(re.search(r"<title>(.*?)</title>", html).group(1))
            assert len(title) <= 65, (lang, key, len(title), title)


def test_podstrona_aplikacji_ma_wlasny_tytul_i_opis():
    """Nazwa aplikacji zostaje w nagłówku, ale tytuł i opis celują w to, co rodzice
    wpisują w wyszukiwarkę — dlatego są osobnymi polami, a nie nazwą i hasłem."""
    build.build()
    for lang in build.available_langs():
        c = build.load_lang(lang)
        urls = build.page_urls(c, lang)
        for key in build.apps_for(lang):
            html = _page(urls[key])
            app = c["apps"][key]
            assert f"<title>{escape(app['seo_title'])}</title>" in html, (lang, key)
            assert f'<meta name="description" content="{escape(app["description"])}">' in html, (lang, key)
            assert f"<h1>{escape(app['name'])}</h1>" in html, (lang, key)


def _headers_blocks(text: str) -> dict[str, list[str]]:
    """Plik _headers Cloudflare Pages: ścieżka od początku wiersza, nagłówki wcięte pod nią."""
    blocks: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0].isspace():
            blocks[current].append(line.strip())
        else:
            current = line.strip()
            blocks[current] = []
    return blocks


def test_naglowki_dla_cloudflare_pages():
    """Cloudflare Pages czyta docs/_headers. Pliki w /assets/ mają w adresie odcisk
    treści (?v=), więc mogą leżeć w cache przeglądarki rok. GitHub Pages dawał
    wszystkiemu 10 minut."""
    build.build()
    blocks = _headers_blocks((build.OUT / "_headers").read_text("utf-8"))
    assert "Cache-Control: public, max-age=31536000, immutable" in blocks["/assets/*"]
    assert "X-Content-Type-Options: nosniff" in blocks["/*"]
    assert "Referrer-Policy: strict-origin-when-cross-origin" in blocks["/*"]


def test_kazdy_adres_do_assets_ma_odcisk_tresci():
    """Roczny cache jest bezpieczny tylko wtedy, gdy zmiana pliku zmienia jego adres.
    Adres bez ?v= zostałby u odwiedzających w starej wersji na rok."""
    build.build()
    bez_odcisku = []
    for page in build.OUT.rglob("*.html"):
        html = page.read_text("utf-8")
        for url in re.findall(r'(?:https://kidalu\.com)?(/assets/[^"\'\s,)]+)', html):
            if "?v=" not in url:
                bez_odcisku.append((page.relative_to(build.OUT).as_posix(), url))
    css = (build.OUT / "assets" / "css" / "site.css").read_text("utf-8")
    for url in re.findall(r"url\(([^)]+)\)", css):
        url = url.strip("'\"")  # url("data:...") w cudzysłowie to też obrazek osadzony
        if not url.startswith("data:") and "?v=" not in url:
            bez_odcisku.append(("assets/css/site.css", url))
    assert not bez_odcisku, bez_odcisku


def test_artykul_poleca_inne_artykuly_w_tym_samym_jezyku():
    build.build()
    for lang in build.available_langs():
        posts = build.articles(lang)
        all_urls = {p.url for p in posts}
        for a in posts:
            html = _page(a.url)
            m = re.search(r'<section class="[^"]*post-related[^"]*".*?</section>', html, re.S)
            assert m, f"{a.url}: brak sekcji „Przeczytaj też”"
            related = set(re.findall(r'href="([^"]+)"', m.group(0))) & all_urls
            assert a.url not in related, f"{a.url} poleca sam siebie"
            assert len(related) == min(3, len(posts) - 1), (a.url, related)


def test_artykul_linkuje_w_tresci_do_stron_w_swoim_jezyku():
    """Sam przycisk pod artykułem to za mało: odnośniki w treści pokazują Google,
    które strony są ze sobą powiązane, i prowadzą czytelnika dalej."""
    build.build()
    for lang in build.available_langs():
        for a in build.articles(lang):
            html = _page(a.url)
            body = re.search(r'<div class="wrap docs post-body">(.*?)</div>', html, re.S).group(1)
            links = [h for h in re.findall(r'href="([^"]+)"', body) if h.startswith("/")]
            assert len(links) >= 2, (a.url, links)
            for h in links:
                assert h != a.url, f"{a.url} linkuje sam do siebie"
                if lang == build.DEFAULT_LANG:
                    assert not h.startswith(("/de/", "/en/")), (a.url, h)
                else:
                    assert h.startswith(f"/{lang}/"), (a.url, h)


# --- Bajki do słuchania: tylko po polsku, przed publikacją w Google Play ---

def test_bajki_do_sluchania_tylko_w_polskiej_wersji():
    """Bajki są czytane po polsku, więc podstrona, domek w lesie i dokumenty
    istnieją tylko w polskiej wersji strony — niemiecka i angielska ich nie
    pokazują ani nie podają w hreflang."""
    build.build()
    pl = build.page_urls(build.load_lang("pl"), "pl")
    assert pl["audiobajki"] == "/bajki-do-sluchania/"
    assert pl["audiobajki_docs"] == "/bajki-do-sluchania/dokumenty/"
    page = _page(pl["audiobajki"])
    # od 12.2026 w Google Play i App Store: dwa przyciski zamiast „Wkrótce”
    assert "play--soon" not in page
    assert f'href="{build.play_url("audiobajki")}"' in page
    assert 'href="https://apps.apple.com/pl/app/id6841183201"' in page
    assert "MobileApplication" in page
    assert 'href="/bajki-do-sluchania/dokumenty/"' in page
    assert 'class="grove-slot grove-slot--audiobajki"' in _page(pl["home"])
    assert 'href="/bajki-do-sluchania/dokumenty/"' in _page(pl["kontakt"])  # stopka
    for lang in ("de", "en"):
        assert "audiobajki" not in build.apps_for(lang)
        urls = build.page_urls(build.load_lang(lang), lang)
        assert "audiobajki" not in urls
        assert "grove-slot--audiobajki" not in _page(urls["home"]), lang
        assert "bajki-do-sluchania" not in _page(urls["home"]), lang
    assert build.alternates("audiobajki") == {"pl": "/bajki-do-sluchania/"}
    assert not (build.OUT / "de" / "bajki-do-sluchania").exists()
