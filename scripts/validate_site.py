#!/usr/bin/env python3
"""Static pre-deployment checks for the Indisch Beeldarchief."""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

from build_knil_weapons_index import build_index as build_knil_weapons_index

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
ARCHIVE_INDEX = ROOT / "assets" / "nationaal-archief.json"
RIJKSMUSEUM_INDEX = ROOT / "assets" / "rijksmuseum.json"
KNIL_WEAPONS_INDEX = ROOT / "assets" / "knil-bewapening.json"
PASSPORT_PAGE = ROOT / "research" / "paspoortaanvragen.html"
PASSPORT_DIR = ROOT / "assets" / "paspoortaanvragen" / "originelen"
PASSPORT_MANIFEST = ROOT / "assets" / "paspoortaanvragen" / "manifest.json"
GENEALOGY_PAGE = ROOT / "research" / "familie-birsak-genealogie.html"
POW_TRANSCRIPT = ROOT / "research" / "krijgsgevangenen-bronnen.md"
BATTALION_PAGE = ROOT / "research" / "15e-bataljon-tjikoedapateuh.html"

EXPECTED_CBG_SCANS = (
    "NL-HaCBG_1796_B13299.jpg", "NL-HaCBG_1796_B13305.jpg",
    "NL-HaCBG_1796_B13307.jpg", "NL-HaCBG_1796_B13311.jpg",
    "NL-HaCBG_1796_B13317.jpg", "NL-HaCBG_1796_B13323.jpg",
    "NL-HaCBG_1796_B13325.jpg", "NL-HaCBG_1796_B13333.jpg",
    "NL-HaCBG_1796_B13369.jpg", "NL-HaCBG_1796_S05373.jpg",
    "NL-HaCBG_1796_S18889.jpg", "NL-HaCBG_1796_S18895.jpg",
    "NL-HaCBG_1796_S18925.jpg", "NL-HaCBG_1796_S19075.jpg",
    "NL-HaCBG_1796_T02255.jpg", "RNL-HaCBG_1796_B13361.jpg",
)

FAMILY_ASSETS = {
    "assets/family/IMG_5108.jpeg": {
        "size": 166524,
        "sha256": "2807b2f5048ca65df0026d02c8449f411fb9415c7f9871403fc1d0024a4893fb",
    },
    "assets/family/IMG_5107.jpeg": {
        "size": 259653,
        "sha256": "9766e8a2e8a0976a8c00ee522474aa352322909d5acd4ab0186d969a1bff3ccb",
    },
}

class SiteParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.links: list[str] = []
        self.title_seen = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = dict(attrs)
        if data.get("id"):
            self.ids.append(data["id"] or "")
        if tag == "a" and data.get("href"):
            self.links.append(data["href"] or "")
        if tag == "title":
            self.title_seen = True

def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)

def main() -> None:
    if not INDEX.is_file():
        fail("index.html ontbreekt")
    if not ARCHIVE_INDEX.is_file():
        fail("Nationaal Archief metadata-index ontbreekt")
    if not RIJKSMUSEUM_INDEX.is_file():
        fail("Rijksmuseum-foto-index ontbreekt")
    if not KNIL_WEAPONS_INDEX.is_file():
        fail("KNIL-bewapeningsindex ontbreekt")
    for relative, expected in FAMILY_ASSETS.items():
        asset = ROOT / relative
        if not asset.is_file():
            fail(f"Originele familiefoto ontbreekt: {relative}")
        data = asset.read_bytes()
        if len(data) != expected["size"]:
            fail(f"Bestandsgrootte originele familiefoto wijkt af: {relative}")
        if __import__("hashlib").sha256(data).hexdigest() != expected["sha256"]:
            fail(f"SHA-256 originele familiefoto wijkt af: {relative}")
        if not data.startswith(bytes.fromhex("ffd8ff")):
            fail(f"Originele familiefoto is geen geldige JPEG: {relative}")


    if not PASSPORT_PAGE.is_file() or not PASSPORT_MANIFEST.is_file():
        fail("Paspoortregister of CBG-manifest ontbreekt")
    if not (ROOT / "assets" / "ambtenaren" / "NL-HaNA_2.10.36.21_17_0151.jpg").is_file():
        fail("Nieuwe scan Stamkaarten Oost-Indische ambtenaren ontbreekt")
    if not (ROOT / "assets" / "burgerlijke-stand" / "NL-HaHGA_0335-01_1866_0044.jpg").is_file():
        fail("Nieuwe scan burgerlijke stand ontbreekt")
    if not (ROOT / "assets" / "ambtenaren" / "varianten" / "NL-HaNA_2.10.36.21_17_0151-groot.jpg").is_file():
        fail("Alternatieve weergave van de ambtenarenstamkaart ontbreekt")
    if (ROOT / "assets" / "family" / "NL-HaNA_2.10.36.21_17_0151-groot.jpg").exists():
        fail("Ambtenarenstamkaart staat nog in de familiefotomap")
    for name in EXPECTED_CBG_SCANS:
        asset = PASSPORT_DIR / name
        if not asset.is_file():
            fail(f"CBG-scan ontbreekt in originelen/: {name}")
        if not asset.read_bytes().startswith(bytes.fromhex("ffd8ff")):
            fail(f"CBG-scan is geen geldige JPEG: {name}")
    manifest = json.loads(PASSPORT_MANIFEST.read_text(encoding="utf-8"))
    manifest_names = [Path(item["file"]).name for item in manifest.get("files", [])]
    if len(manifest_names) != 52:
        fail(f"CBG-manifest moet exact 52 unieke scanbestanden bevatten; gevonden: {len(manifest_names)}")
    if len(set(manifest_names)) != len(manifest_names):
        fail("CBG-manifest bevat dubbele bestandsnamen")
    stored_scan_names = {path.name for path in PASSPORT_DIR.glob("*.jpg")}
    if set(manifest_names) != stored_scan_names:
        missing = sorted(stored_scan_names - set(manifest_names))
        absent = sorted(set(manifest_names) - stored_scan_names)
        fail(f"CBG-manifest en originelen-map verschillen; niet in manifest: {missing}; niet opgeslagen: {absent}")
    for name in manifest_names:
        asset = PASSPORT_DIR / name
        if not asset.is_file() or not asset.read_bytes().startswith(bytes.fromhex("ffd8ff")):
            fail(f"CBG-manifest verwijst naar ontbrekende of ongeldige JPEG: {name}")
    if not set(EXPECTED_CBG_SCANS).issubset(set(manifest_names)):
        fail("CBG-manifest mist een of meer eerder vastgelegde kernscans")
    privacy_review = manifest.get("publicationReview", {})
    if privacy_review.get("status") != "not-independently-verified" or privacy_review.get("checkedAgainstIndividualCBGRecords") is not False:
        fail("CBG-publicatiestatus moet als niet individueel geverifieerd worden gemarkeerd")
    if not privacy_review.get("source", "").startswith("https://cbg.nl/"):
        fail("CBG-privacycontrole mist de officiële bron")
    if any((ROOT / "assets" / "family").glob("NL-HaCBG_*.jpg")) or any((ROOT / name).exists() for name in (
        "NL-HaCBG_1796_B13305.jpg", "NL-HaCBG_1796_B13369 2.jpg",
        "NL-HaCBG_1796_S05373.jpg", "NL-HaCBG_1796_S18889 2.jpg",
        "NL-HaCBG_1796_S18925 2.jpg", "NL-HaCBG_1796_S19075.jpg",
        "NL-HaCBG_1796_T02255.jpg",
    )):
        fail("CBG-scans staan nog op een verkeerde locatie of als rootduplicaat")
    passport_source = PASSPORT_PAGE.read_text(encoding="utf-8")
    for name in manifest_names:
        if f"../assets/paspoortaanvragen/originelen/{name}" not in passport_source:
            fail(f"Paspoortgalerij toont de CBG-scan niet: {name}")
    if len(re.findall(r'<article class="scan-card">', passport_source)) != 52:
        fail("Paspoortgalerij moet exact 52 scan-kaarten bevatten")
    for card in re.findall(r'<article class="scan-card">(.*?)</article>', passport_source, flags=re.S):
        link = re.search(r'<a[^>]+href="([^"]+)"[^>]*>\s*<img[^>]+src="([^"]+)"', card, flags=re.S)
        if not link or link.group(1) != link.group(2):
            fail("Elke scan-kaart moet rechtstreeks naar exact dezelfde afbeelding linken")
    genealogy_source = GENEALOGY_PAGE.read_text(encoding="utf-8")
    for term in ("IMG_5110.jpeg", "Janssen"):
        if term not in genealogy_source:
            fail(f"Genealogisch dossier mist genealogische uploadbevinding: {term}")
    pow_source = POW_TRANSCRIPT.read_text(encoding="utf-8")
    for term in ("Jacobus Marinus", "57511", "57512", "24812", "97757", "96687", "123508"):
        if term not in pow_source:
            fail(f"POW-transcriptie mist Birsak-vermelding: {term}")
    battalion_source = BATTALION_PAGE.read_text(encoding="utf-8")
    for term in ("57511", "57512", "123508", "Nederlandsche krijgsgevangenen"):
        if term not in battalion_source:
            fail(f"KNIL-dossier mist militaire namenopgave: {term}")
    if "krijgsgevangenen-bronnen.md" not in battalion_source:
        fail("KNIL-dossier linkt niet naar de nieuwe krijgsgevangenenbron")
    for page in (INDEX, PASSPORT_PAGE, GENEALOGY_PAGE, BATTALION_PAGE):
        html = page.read_text(encoding="utf-8")
        for target in re.findall(r'(?:src|href)="([^"]+\.(?:jpeg|jpg|png|webp))"', html, flags=re.I):
            if target.startswith(("http://", "https://", "data:")):
                continue
            local_target = (page.parent / target.split("#", 1)[0]).resolve()
            if not local_target.is_file():
                fail(f"Niet-bestaand lokaal afbeeldingspad in {page.relative_to(ROOT)}: {target}")

    source = INDEX.read_text(encoding="utf-8")
    parser = SiteParser()
    try:
        parser.feed(source)
        parser.close()
    except Exception as exc:
        fail(f"HTML parserfout: {exc}")

    duplicates = sorted({item for item in parser.ids if parser.ids.count(item) > 1})
    if duplicates:
        fail("Dubbele id-attributen: " + ", ".join(duplicates))

    required_ids = (
        "main", "nav", "results", "q", "period", "topic", "more",
        "places", "bandungTopics", "naArchive", "naResults", "naCount", "naMore",
        "naSnapshotNote", "rmArchive", "rmResults", "rmCount", "rmSnapshotNote", "rmMore",
    )
    for required in required_ids:
        if required not in parser.ids:
            fail(f"Verplicht element ontbreekt: #{required}")

    if not parser.title_seen or "<title>" not in source:
        fail("Paginatitel ontbreekt")

    for view in ("home", "indies", "java", "bandung", "knil", "bersiap", "daily"):
        if f'data-view="{view}"' not in source:
            fail(f"Navigatiesectie ontbreekt: {view}")
    for place in ("bandung", "batavia", "bogor", "semarang", "surabaya", "yogyakarta", "malang", "other"):
        if f'data-place="{place}"' not in source:
            fail(f"Java-plaatsfilter ontbreekt: {place}")

    if "https://commons.wikimedia.org/w/api.php" not in source:
        fail("Wikimedia Commons API-endpoint ontbreekt")
    if "function isReusableCommonsLicense(meta)" not in source or "if (!isReusableCommonsLicense(meta)) continue;" not in source:
        fail("Wikimedia-afbeeldingen worden niet geblokkeerd zonder expliciete herbruikbare licentie")
    if "function commonsLicenseUrl(meta)" not in source or "creativecommons.org/publicdomain/zero/1.0/" not in source:
        fail("Rechtencontrole mist de expliciete CC0-allowlist")
    if "filetype:bitmap" not in source or "info.mime" not in source:
        fail("Zoekfunctie filtert niet aantoonbaar op beeldbestanden")
    if "meta?.DateTime?.value" in source:
        fail("Uploaddatum mag niet als historische opnamedatum worden gebruikt")
    if "DateTimeOriginal" not in source or "Opnamedatering niet vermeld in bron" not in source:
        fail("Expliciete historische datering en onbekende datum moeten worden onderscheiden")
    if '<option value="1800-1959" selected>' not in source:
        fail("De standaardweergave moet de historische periode 1800–1959 gebruiken")
    if "function isRelevantHistoricalPhoto" not in source or "isRelevantHistoricalPhoto(page,meta,year)" not in source:
        fail("Historische beeldrelevantie wordt niet per resultaat gecontroleerd")
    if "if(year===null)return range==='1800-1959'" not in source:
        fail("Ongedateerde bestanden moeten via inhoudelijke relevantie kunnen worden toegelaten")
    if "if(year===null&&!historicalContext.test(text))return false;" not in source:
        fail("Ongedateerde beelden moeten een expliciete historische contextverwijzing bevatten")
    if "year>=1800&&year<=1959)return year" not in source:
        fail("Opnamedatering moet worden begrensd tot 1800–1959")
    if "return base+" not in source or "filetype:bitmap" not in source:
        fail("Commons-zoekquery moet de bronzoekterm ongewijzigd doorgeven")
    if "|letter|lettre|envelope|postcard" not in source:
        fail("Niet-fotografische poststukken moeten uit de fotogalerij worden geweerd")
    if "topics.includes('decolonization')" not in source or "year<1945||year>1950" not in source:
        fail("Bersiap-rubriek moet inhoudelijke onderwerpclassificatie en de periode 1945–1950 combineren")
    for term in ("marechaussee", "veldpolitie", "klewang", "karabijn", "infanterie", "artillerie", "garnizoen"):
        if term not in source.lower():
            fail(f"KNIL-zoekselectie mist historische militaire terminologie: {term}")
    for term in ("pemuda", "pemoeda", "laskar", "tentara keamanan rakyat", "politionele actie", "agresi militer", "linggadjati", "renville"):
        if term not in source.lower():
            fail(f"Bersiap/dekolonisatie-zoekselectie mist historische terminologie: {term}")
    for term in ("ml-knil", "militaire luchtvaart", "heiho", "gurkha", "bataljon"):
        if term not in source.lower():
            fail(f"KNIL-zoekselectie mist termen uit de Indische kampwoordenlijst: {term}")
    for term in ("nica", "rapwi", "apwi", "amacab", "seac", "tentara keamanan rakjat", "badan keamanan rakjat"):
        if term not in source.lower():
            fail(f"Bersiap-zoekselectie mist termen uit de Indische kampwoordenlijst: {term}")
    for term in ("cultuurstelsel", "ethische politiek", "batig slot", "slavernij", "adat", "repatriëring", "peta", "nefis", "mariniersbrigade", "stoottroepen", "tijgerbrigade", "madioen-opstand", "renville-overeenkomst", "soevereiniteitsoverdracht", "soerakarta", "djocja", "preanger", "batik", "gamelan", "wajang", "krakatau", "lahar", "nootmuskaat", "kpm", "knilm"):
        if term not in source.lower():
            fail(f"Nedindie thematische zoekselectie mist een term uit de LINKS-directory: {term}")
    if "data-place=\"all\"" not in source or "let view='home',place='all'" not in source:
        fail("Java moet standaard alle Java-plaatsen tonen, niet uitsluitend Bandoeng")
    if "const topicFilterToArchive" not in source or "place==='other'?'other-java':place" not in source:
        fail("Archief-index mist de expliciete onderwerp- of plaatsfacetfilters")
    if "naVisibleCount+=12" not in source or "id=\"naMore\"" not in source:
        fail("Nationaal Archief-records moeten in pagina's doorzoekbaar blijven")
    if ".filters select{width:100%;max-width:100%;min-width:0}" not in source:
        fail("Mobiele datumfilters moeten binnen de viewport blijven")
    if "/\\b(wordmark|logo|map of|coat of arms|rank insignia|book cover" not in source:
        fail("Niet-fotografische illustraties en publicaties worden niet aantoonbaar uitgesloten")
    if "match(/(?:18|19|20)\\d{2}/)" not in source:
        fail("Datumparser voor Nationaal Archief-records ontbreekt of is onjuist")
    if "const seenFiles=new Set()" not in source or "foundThisLoad < 8 && batches < 8" not in source:
        fail("Zoeken moet duplicaten voorkomen en lege zoekpagina’s automatisch overslaan")
    if "AbortController" not in source or "data.continue" not in source:
        fail("Abort/continuation afhandeling ontbreekt")
    if "const UI_STATE_KEY='indisch-beeldarchief-ui-state-v1'" not in source or "function restoreUiState()" not in source:
        fail("Actief tabblad en filters moeten na browserrefresh worden hersteld")
    if "restoreUiState();syncView();" not in source or "saveUiState()" not in source:
        fail("Navigatie- en filterstatus wordt niet vóór de eerste beeldzoekopdracht hersteld en opgeslagen")
    if "img.crossOrigin='anonymous'" in source:
        fail("Externe foto-CDN mag niet onnodig met CORS-modus worden geladen")
    if "img.loading='lazy'" not in source or "cache:'no-store'" not in source:
        fail("Galerijfoto's moeten pas bij naderen/scrollen laden en filterwijzigingen moeten verse bronresultaten aanvragen")
    if "batches < 8" not in source:
        fail("Fotoselectie moet voldoende bronpagina's doorzoeken bij beperkte filterresultaten")
    if "textContent" not in source:
        fail("Veilige DOM-tekstweergave ontbreekt")
    if "assets/nationaal-archief.json" not in source:
        fail("Lokale Nationaal Archief index wordt niet geladen")
    if "view/collection/kitlvphotos" in source:
        fail("Verouderde KITLV-collectie-URL is nog aanwezig")
    if not any(link.startswith("https://") for link in parser.links):
        fail("Geen veilige HTTPS-bronlinks gevonden")
    for source_url in (
        "https://digitalcollections.universiteitleiden.nl/imagecollection-kitlv",
        "https://hetutrechtsarchief.nl/over-ons/nieuws/ruim-5-000-fotos-uit-voormalig-nederlands-indie-online-beschikbaar",
        "https://beeldbank.nimh.nl/",
        "https://collectie.wereldmuseum.nl/",
        "https://zoeken.nieuweinstituut.nl/nl/zoeken-op-het-portaal",
        "https://data.rijksmuseum.nl/docs/search",
        "https://www.europeana.eu/en/search",
        "https://www.delpher.nl/",
    ):
        if source_url not in source:
            fail(f"Primaire collectiebron ontbreekt: {source_url}")

    if "assets/family/IMG_5108.jpeg" not in source or "assets/family/IMG_5107.jpeg" not in source:
        fail("Familiepagina verwijst niet naar de originele foto's")
    # Family-research editorial and evidence consistency checks.
    if "function loadIndexWhenApproached" not in source:
        fail("Auxiliary archive indexes must be deferred until their sections approach the viewport")
    if "loadIndexWhenApproached('naResults',loadNationaalArchiefIndex)" not in source or "loadIndexWhenApproached('knilWeapons',loadKnilWeaponsIndex)" not in source or "loadIndexWhenApproached('rmArchive'" not in source:
        fail("Nationaal Archief, KNIL and Rijksmuseum index loaders are not all guarded by the viewport observer")
    if "loadRijksmuseumIndex().then(()=>load(true))" in source or "loadNationaalArchiefIndex();loadKnilWeaponsIndex();" in source:
        fail("Auxiliary indexes are still fetched eagerly at startup")

    try:
        genealogy = GENEALOGY_PAGE.read_text(encoding="utf-8")
        children_page = (ROOT / "research" / "kinderen-ernanie-caroline-birsak.html").read_text(encoding="utf-8")
        descendants_page = (ROOT / "research" / "kleinkinderen-ernanie-caroline-birsak.html").read_text(encoding="utf-8")
        ifa_page = (ROOT / "research" / "ifa-birsak-dossier.html").read_text(encoding="utf-8")
        military_page = BATTALION_PAGE.read_text(encoding="utf-8")
        passport_page = PASSPORT_PAGE.read_text(encoding="utf-8")
    except Exception as exc:
        fail(f"Familieonderzoeksdossier kan niet worden gelezen: {exc}")

    story_pos = genealogy.find('<section aria-labelledby="verhaal">')
    sources_pos = genealogy.find('<section aria-labelledby="verdieping">')
    status_pos = genealogy.find('<section aria-labelledby="archiefstand">')
    if min(story_pos, sources_pos, status_pos) < 0 or not (story_pos < sources_pos < status_pos):
        fail("Het familieverhaal moet vóór bronnen en onderzoeksadministratie staan")
    if "Versie 18 november 2026" in genealogy or "Nieuwe primaire zoekingangen" in genealogy:
        fail("De genealogiepagina bevat nog een verouderde versie-/bronnenintroductie")
    if "Hubert als zoon van Ernanie is door de gebruiker als familierelatie bevestigd" in genealogy:
        fail("Huberts primaire oudervermelding B13333 is nog niet verwerkt in de genealogie")

    family_lead = source.find('<div class="family-story-lead">')
    family_photos = source.find('<h3>Familiefoto’s en familieherinneringen</h3>')
    if family_lead < 0 or family_photos < 0 or family_lead > family_photos:
        fail("De familieverhaalinleiding moet vóór de familiefoto's staan")

    for required in ("Margaretha Frederika Birsak", "Lucie Theresia Birsak",
                     "Arnold Wilhelm Birsak", "Hubert Manuel", "Alfride Hendrik Birsak",
                     "Franciscus Alexander Birsak", "Travilla Caroline Ernanie Birsak",
                     "Ernest Carl Jacobus Birsak"):
        if required not in children_page:
            fail(f"Actueel gezinsdossier mist persoon of bewijsstatus: {required}")
    if "ten minste zes kinderen geïdentificeerd" in children_page.lower():
        fail("Gezinsdossier bevat nog de verouderde minimumtelling van zes kinderen")
    if any(name not in descendants_page for name in ("Helène Birsak", "Harrie Birsak", "Ronnie Birsak")):
        fail("De drie door de familie genoemde kinderen van Hubert ontbreken in het nakomelingendossier")
    if "Peter Birsak" not in descendants_page or "Peter Alexander Birsak" not in descendants_page:
        fail("De twee afzonderlijke Peter Birsak-identiteiten zijn niet onderscheiden")
    if "<h2>Bronbestand en leeswijzer</h2>" not in ifa_page or ifa_page.find("<h2>1. Belangrijkste bevinding") > ifa_page.find("<h2>Bronbestand en leeswijzer</h2>"):
        fail("De IFA-analyse moet met familiebevindingen beginnen en bronmethodiek afsluiten")
    if "<h1>Hubert Manuel Birsak" not in military_page or military_page.find("<h2>De oorlogsjaren en de terugkeer</h2>") > military_page.find("<h2>Originele documenten"):
        fail("Het militaire dossier moet met Huberts verhaal beginnen vóór de scans")
    if "ten minste zes kinderen geïdentificeerd" in passport_page.lower():
        fail("Paspoortregister bevat nog verouderde zes-kindertelling")
    if "<h3>Hendrik Birsak</h3>" in passport_page and "Alfride Hendrik Birsak" not in passport_page:
        fail("Alfride Hendrik is verward met de afzonderlijke militaire Hendrik Birsak")

    if "assets/family/birsak-woning.jpg" in source or "assets/family/birsak-familieportret.jpg" in source:
        fail("Verouderde verkleinde familiefoto's worden nog gebruikt")

    if "assets/rijksmuseum.json" not in source or "function renderRijksmuseumRecords" not in source:
        fail("Rijksmuseum Linked Art-index wordt niet door de website geïntegreerd")
    if "assets/knil-bewapening.json" not in source or "function renderKnilWeaponsRecords" not in source or "loadIndexWhenApproached('knilWeapons',loadKnilWeaponsIndex)" not in source:
        fail("KNIL-bewapeningsindex wordt niet in de website geïntegreerd")
    if 'id="knilWeapons"' not in source or 'id="knilWeaponsMore"' not in source:
        fail("KNIL-bewapeningssectie of paginering ontbreekt")
    if "RM_IMAGE_RIGHTS.has(record.imageRightsUrl)" not in source:
        fail("De browser moet de beeldlicentie expliciet allowlisten vóór een afbeelding wordt getoond")
    if "loadRijksmuseumIndex()" not in source:
        fail("Rijksmuseum-foto-index wordt niet geïnitialiseerd")
    if "function addRijksmuseumGalleryCard(record)" not in source or "function appendRightsClearedRijksmuseumImages()" not in source:
        fail("Rechtenveilige Rijksmuseum-foto's worden niet geïntegreerd in de hoofdgalerij")
    if "RM_IMAGE_RIGHTS.has(record.imageRightsUrl)" not in source or "appendRightsClearedRijksmuseumImages();" not in source:
        fail("Hoofdgalerij moet alleen expliciet vrijgegeven Rijksmuseum-beelden toevoegen na laden en zoeken")


    try:
        archive = json.loads(ARCHIVE_INDEX.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Nationaal Archief JSON is ongeldig: {exc}")
    records = archive.get("records", [])
    if archive.get("schemaVersion") != 2:
        fail("Nationaal Archief-index mist schemaVersion 2 en de classificatievelden")
    if not isinstance(records, list) or len(records) < 20:
        fail("Nationaal Archief-index bevat minder dan 20 records")
    allowed_topics = {"knil", "military", "decolonization", "bersiap", "society", "architecture", "transport", "culture", "landscape"}
    allowed_places = {"java", "bandung", "batavia", "bogor", "semarang", "surabaya", "yogyakarta", "malang", "other-java", "sumatra", "other-islands"}
    if len({record.get("uri") for record in records}) != len(records):
        fail("Nationaal Archief-index bevat dubbele permanente record-URL's")
    if archive.get("count") != len(records):
        fail("Nationaal Archief-index telling komt niet overeen met het aantal records")
    if any(record.get("image") or record.get("thumbnail") or record.get("imageUrl") for record in records):
        fail("Nationaal Archief-record bevat een afbeelding terwijl rechtenstatus niet vooraf per beeld is vrijgegeven")
    try:
        rijksmuseum = json.loads(RIJKSMUSEUM_INDEX.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Rijksmuseum JSON is ongeldig: {exc}")
    rm_records = rijksmuseum.get("records", [])
    if rijksmuseum.get("schemaVersion") != 1:
        fail("Rijksmuseum-index mist schemaVersion 1")
    if not isinstance(rm_records, list) or len(rm_records) < 20:
        fail("Rijksmuseum-index bevat minder dan 20 foto-objecten")
    if rijksmuseum.get("count") != len(rm_records):
        fail("Rijksmuseum-index telling komt niet overeen met het aantal objectrecords")
    rm_allowed_rights = {
        "https://creativecommons.org/publicdomain/mark/1.0/",
        "https://creativecommons.org/publicdomain/zero/1.0/",
    }
    if len({record.get("id") for record in rm_records}) != len(rm_records):
        fail("Rijksmuseum-index bevat dubbele object-ID's")
    rm_image_count = 0
    for record in rm_records:
        if record.get("recordType") != "photograph":
            fail("Rijksmuseum-index bevat een object dat niet als foto is geclassificeerd")
        if not str(record.get("objectUrl", "")).startswith("https://id.rijksmuseum.nl/"):
            fail("Rijksmuseum-record mist een permanent Linked Art-object-ID")
        if not isinstance(record.get("topics"), list) or not isinstance(record.get("places"), list):
            fail("Rijksmuseum-record mist onderwerp- of plaatslabels")
        if not set(record["topics"]).issubset(allowed_topics):
            fail("Onbekend onderwerp-label in Rijksmuseum-index")
        if not set(record["places"]).issubset(allowed_places):
            fail("Onbekend plaats-label in Rijksmuseum-index")
        if record.get("imageUrl"):
            rm_image_count += 1
            if not str(record["imageUrl"]).startswith("https://iiif.micr.io/"):
                fail("Rijksmuseum-afbeelding is geen geverifieerde IIIF-micr.io URL")
            if record.get("imageRightsUrl") not in rm_allowed_rights:
                fail("Rijksmuseum-afbeelding mist expliciete Public Domain Mark/CC0-beeldrechten")
        elif record.get("imageRightsUrl") in rm_allowed_rights and record.get("imageUnavailableReason") is None:
            fail("Rijksmuseum-record zonder beeldlink bevat tegenstrijdige rechtenmetadata")
    if rijksmuseum.get("imageCount") != rm_image_count:
        fail("Rijksmuseum-index imageCount komt niet overeen met het aantal rechtenveilige beelden")
    if rijksmuseum.get("metadataOnlyCount") != sum(1 for record in rm_records if not record.get("imageUrl")):
        fail("Rijksmuseum metadataOnlyCount komt niet overeen met de records zonder beeld")
    if rijksmuseum.get("imageCount") + rijksmuseum.get("metadataOnlyCount") != len(rm_records):
        fail("Rijksmuseum beeld- en metadata-only telling dekt niet alle records")

    for record in records:
        if not record.get("uri", "").startswith("http://proxy.handle.net/10648/"):
            fail("Nationaal Archief-record mist een permanente handle-URL")
        if not record.get("description"):
            fail("Nationaal Archief-record mist een beschrijving")
        if "thumbnail" in record or "image" in record:
            fail("Rechten-onzekere Nationaal Archief-afbeelding wordt onterecht als thumbnail opgeslagen")
        if not isinstance(record.get("topics"), list) or not isinstance(record.get("places"), list):
            fail("Nationaal Archief-record mist onderwerp- of plaatslabels")
        if not set(record["topics"]).issubset(allowed_topics):
            fail("Onbekend onderwerp-label in Nationaal Archief-index")
        if not set(record["places"]).issubset(allowed_places):
            fail("Onbekend plaats-label in Nationaal Archief-index")
        if "bersiap" in record["topics"] and not re.search(r"\bbersiap\b", record["description"], re.I):
            fail("Bersiap-label mag alleen verschijnen wanneer de bronbeschrijving deze term gebruikt")

    try:
        knil_weapons = json.loads(KNIL_WEAPONS_INDEX.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"KNIL-bewapeningsindex JSON is ongeldig: {exc}")
    weapon_records = knil_weapons.get("records", [])
    expected_weapons = build_knil_weapons_index(archive)
    if knil_weapons != expected_weapons:
        fail("KNIL-bewapeningsindex is niet reproduceerbaar uit de actuele Nationaal Archief-snapshot")
    if knil_weapons.get("schemaVersion") != 1 or knil_weapons.get("sourceSnapshot") != archive.get("snapshotDate"):
        fail("KNIL-bewapeningsindex mist schema of verwijst niet naar dezelfde Nationaal Archief-snapshot")
    na_by_uri = {r.get("uri"): r for r in records}
    if len({r.get("uri") for r in weapon_records}) != len(weapon_records):
        fail("KNIL-bewapeningsindex bevat dubbele bron-URI's")
    for record in weapon_records:
        original = na_by_uri.get(record.get("uri"))
        if not original or original.get("description") != record.get("description") or original.get("rights") != record.get("rights"):
            fail("KNIL-bewapeningsrecord is niet exact herleidbaar naar de gekoppelde Nationaal Archief-snapshot")
        if record.get("rights") != "http://rightsstatements.org/page/CNE/1.0/":
            fail("KNIL-bewapeningsrecord mist de oorspronkelijke snapshot-rechtenstatus")
        if record.get("primaryRightsStatus") != "Publiek Domein" or record.get("reuseAllowed") is not True or record.get("downloadAvailable") is not True:
            fail("KNIL-bewapeningsrecord mist de individueel gecontroleerde primaire rechtenstatus")
        if not str(record.get("rightsEvidenceUrl", "")).startswith("https://www.nationaalarchief.nl/onderzoeken/fotocollectie/") or record.get("primaryRightsCheckedAt") != "2026-11-13":
            fail("KNIL-bewapeningsrecord mist de primaire rechtenbron of controledatum")
        if record.get("imagePublished") is not False or record.get("imageUrl") or record.get("thumbnail"):
            fail("KNIL-bronindex mag zonder afzonderlijke beeldintegratie geen beeldbestand publiceren")
    rights_audit = knil_weapons.get("primaryRightsAudit", {})
    if rights_audit.get("checkedRecords") != len(weapon_records) or rights_audit.get("downloadAvailableRecords") != len(weapon_records):
        fail("KNIL-rechtenaudit dekt niet alle records in de index")
        if not str(record.get("uri", "")).startswith("http://proxy.handle.net/10648/"):
            fail("KNIL-bewapeningsrecord mist permanente Nationaal Archief-Handle")

    scripts = re.findall(r"<script>(.*?)</script>", source, flags=re.DOTALL | re.IGNORECASE)
    if not scripts:
        fail("Inline JavaScript ontbreekt")
    if not any("loadIndexWhenApproached('naResults',loadNationaalArchiefIndex)" in block for block in scripts):
        fail("Nationaal Archief-index wordt niet geïnitialiseerd")

    required_search_terms = ("viewTerms", "Nederlandsche Oost-Indiën", "gouvernement", "interneringskamp", "krijgsgevangenkamp", "Kempeitai", "Tjimahi", "Soekaboemi", "Tasikmalaja", "Tjilatjap", "Tjihapit", "Technische Hoogeschool", "Soekamiskin", "Depot Mobiele Artillerie", "romusha", "waroeng", "Vreemde Oosterlingen", "rubberplantage", "Atjeh", "Koetaradja", "VOC", "gouverneur-generaal", "Kempeitai", "ML-KNIL", "marechaussee", "klewang", "pemoeda", "BKR", "RAPWI")
    for term in required_search_terms:
        if term.lower() not in source.lower():
            fail(f"Historische zoekterminologie ontbreekt in de tabselecties: {term}")

    print(
        f"PASS: HTML geparsed; {len(parser.ids)} IDs; {len(parser.links)} bronlinks; "
        f"{len(records)} Nationaal Archief-records; {len(rm_records)} Rijksmuseum-foto-objecten "
        f"({rm_image_count} expliciet rechtenveilige beelden); {len(weapon_records)} KNIL-bewapeningsrecords; "
        "interface-, rechten-, herkomst- en datumcontroles aanwezig."
    )
    print("NOTE: Dit is een statische contractcheck. Browser-, performance- en visuele tests worden apart uitgevoerd.")

if __name__ == "__main__":
    main()
