# Lashio - Epitesi Utmutato

## Hogyan Hasznald Ezt A Dokumentumot
Ez a fajl lepesrol lepesre leirja, hogyan epul fel a Lashio. Minden lepes egy onallo feladat: elvegezzuk, teszteljuk, es csak utana lepunk tovabb.

A sorrend szandekosan ugy keszult, hogy eloszor a szakmai mag bizonyuljon mukodokepesnek: PDF-ek, styling abrak, tudasbazis, jovahagyas, lashmap logika. Az elofizeteses SaaS resz csak akkor jon, ha ez a mag mar megbizhato.

Az aktualis elso termekcel: a styling felismero eredmenyebol a rendszer a sablontar elore elkeszitett lashmapjeit ajanlja, a valasztott sablont szerkesztheto lashmapkent nyitja meg, majd vendeghez menti. A kulso vendegkezelo SaaS integracio kesobbi fazis, nem az elso workflow elofeltetele.

## Lokalis Fejlesztoi Inditas

Az aktualis, bevalt lokalis inditasi rend a `docs/local-development.md` fajlban van.

Rovid osszefoglalo:

- backend: `bash backend/scripts/run_backend_with_clipboard_key.sh`
- backend port: `127.0.0.1:8010`
- frontend: `pnpm dev --hostname 127.0.0.1 --port 3002`
- elemzes oldal: `http://127.0.0.1:3002/elemzes`

OpenAI API kulcs nem kerulhet gitbe, `.env` fajlba vagy chatbe. A backend indito script a vagolaprol olvassa be a kulcsot, es nem irja ki.

## 1. Fazis: Projekt Alapok

### 1.1 Projekt struktura es Git alapok
- [x] Git inicializalas a `Dreamlashes_ONE` mappaban
- [x] `backend/`, `frontend/`, `data/`, `knowledge/`, `docs/` mappak letrehozasa
- [x] `AGENTS.md` letrehozasa projektleirassal es fejlesztesi szabalyokkal
- [x] `.env.example` letrehozasa API kulcsok es beallitasok sablonjaval
- [x] `.gitignore` letrehozasa, amely kizarja a `.env`, adatbazis, feltoltott fotok es renderelt PDF-kepek fajljait

**Ellenorzes**: a projekt mappastrukturaja tiszta, a dokumentumok megvannak, es a secret/adat fajlok nem kerulnek gitbe.

### 1.2 Backend alap letrehozasa
- [x] Python virtualis kornyezet letrehozasa
- [x] `backend/requirements.txt` letrehozasa az ellenorzott fuggosegekkel
- [x] FastAPI app alap letrehozasa `backend/app/main.py` fajlban
- [x] `GET /health` endpoint letrehozasa
- [x] Alap konfiguracio `backend/app/config.py` fajlban

**Ellenorzes**: a backend elindul, es a `/health` endpoint `{"ok": true}` valaszt ad.

### 1.3 Frontend alap letrehozasa
- [x] Next.js app letrehozasa `frontend/` mappaban
- [x] TypeScript bekapcsolasa
- [x] PWA manifest alap letrehozasa
- [x] Alap layout es mobil viewport beallitasa
- [x] Ures dashboard oldal megjelenitese

**Ellenorzes**: a frontend elindul, telefon meretu nezetben megjelenik egy ures Lashio dashboard.

### 1.4 Lokalis adatbazis es alap modellek
- [x] SQLite adatbazis helyenek kijelolese: `data/dreamlashes.sqlite3`
- [x] Alap tabla/modellek: user, workspace, client, photo, analysis, lashmap, knowledge item
- [x] Egyszeru adatbazis inicializalo script
- [x] Tesztadat letrehozasa egy demo felhasznaloval es egy demo vendeggel

**Ellenorzes**: az adatbazis letrejon, a demo adatok bekerulnek, es egyszeru lekerdezessel olvashatok.

## 2. Fazis: Szakmai Tudasbazis Mag

### 2.1 Oktatasi PDF-ek rendezese
- [x] `knowledge/sources/` mappa letrehozasa
- [x] A harom oktatasi PDF athelyezese vagy hivatkozasa ebbe a mappaba
- [x] `SourceDocument` rekordok letrehozasa a PDF-ekhez
- [x] Oldalszam es fajlmeret rogzites

**Ellenorzes**: a rendszer latja mindharom PDF-et, es ki tudja listazni nev, oldalszam es statusz alapjan.

### 2.2 PDF oldalak renderelese kepekre
- [x] PyMuPDF alapu renderelo script letrehozasa
- [x] Minden PDF oldal PNG kepkent mentese `data/rendered-pages/` ala
- [x] Renderelt oldal rekordok mentese adatbazisba
- [x] Hiba kezeles serult vagy nem olvashato oldalnal

**Ellenorzes**: legalabb 5 oldal PDF-enkent kepkent megnyithato, eles es olvashato.

### 2.3 PDF szoveg es oldaladat kinyerese
- [x] pdfplumber alapu szovegkinyeres letrehozasa
- [x] Oldalankenti szoveg mentese
- [x] Egyszeru tisztitas: felesleges sortoresek, tul nagy betukozok, ures oldalak jelolese
- [x] Forras PDF es oldalszam megtartasa minden elemnel
- [x] Kinyert szoveg kapcsolasa a renderelt oldal rekordjahoz

**Ellenorzes**: a rendszer ki tudja listazni egy PDF adott oldalanak szoveget es a hozza tartozo renderelt kepet.

### 2.4 Tudaselem adatmodell es admin lista
- [x] `ExtractedKnowledgeItem` modell letrehozasa
- [x] Statuszok: ellenorzesre var, jovahagyva, javitando, elutasitva
- [x] Tipusok: styling szabaly, szemforma szabaly, lashmap minta, iv ajanlas, figyelmeztetes
- [x] Backend API a tudaselemek listazasara es szuresere
- [x] Frontend admin lista a tudaselemekhez

**Ellenorzes**: az admin feluleten latszanak a kinyert elemek, szurhetoek statusz es tipus alapjan.

### 2.5 Emberi jovahagyasi workflow
- [x] Tudaselem reszletezo nezet
- [x] Forras PDF oldal kepenek megjelenitese
- [x] Kinyert szabaly szerkesztheto szovegmezokkel
- [x] Jovahagyas, javitando, elutasitas muveletek
- [x] Jovahagyott elemek kulon listaja
- [x] Jovahagyott tudaselemek coverage riportja a 4.4 styling ajanlas minimum tudastipusaihoz
- [x] Jovahagyott tudastar keresheto API-ja es admin kereso nezete a 4.4 dontesi alap elokeszitesehez
- [x] Admin review checklist a jovahagyott tudastar szakmai ellenorzesehez: `docs/approved-knowledge-admin-checklist.md`
- [x] Admin review queue riport a hianyzo idezetek, rovid/gyenge approved elemek, duplikacio gyanuk es nyitott review statuszok listazasahoz
- [x] Tudaselem reszletezo oldali admin checklist panel javasolt statusz irannyal
- [x] Admin review queue kovetkezo teendo navigacioja listabol es reszletezo oldalrol
- [x] Tudaselem review jegyzet mező az approved / needs_revision / rejected dontes indoklasahoz

**Ellenorzes**: egy kinyert szabaly jovahagyhato, es utana csak jovahagyott statuszban hasznalhato a dontesi logikaban.

## 3. Fazis: Lashmap Es Styling Mag

### 3.1 Styling es szemforma sablonok
- [x] Styling tipusok rogzítese: Doll, Cat Eye, Squirrel, Wet, Lami, Anime, Fox, Eyeliner
- [x] Szemforma tipusok rogzítese a SCOPE.md alapjan
- [x] Sablon rekordok letrehozasa styling es szemforma szerint
- [x] Sablontar API es frontend lista

**Ellenorzes**: a sablontarban lehet styling es szemforma szerint szurni.

### 3.2 Lashmap adatmodell
- [x] `Lashmap` es `LashmapZone` modellek letrehozasa
- [x] Zona, hossz, iv es jegyzet mezok rogzítese
- [x] Egy alap lashmap pelda letrehozasa
- [x] Lashmap mentese vendeghez

**Ellenorzes**: egy vendeghez mentheto egy tobb zonas lashmap, es ujranyitaskor ugyanazok az adatok jelennek meg.

### 3.3 Lashmap kirajzolas
- [x] SVG vagy canvas alapu lashmap rajzkomponens
- [x] Zonavonalak es hosszak megjelenitese
- [x] Ivek megjelenitese zonankent
- [x] Stabil meret mobil nezetben

**Ellenorzes**: ugyanaz a lashmap adat mindig ugyanazt a rajzot adja, es mobilon nem csuszik szet.

### 3.4 Lashmap szerkesztes
- [x] Zona hatar modositasa
- [x] Hossz modositasa
- [x] Iv modositasa
- [x] Jegyzet szerkesztese
- [x] Mentes vendeghez es mentes sablonkent

**Ellenorzes**: egy generalt vagy sablonbol inditott lashmap kezzel modositva mentheto es kesobb visszatoltheto.

## 4. Fazis: AI Feldolgozas

### 4.1 OpenAI backend integracio
- [x] OpenAI API kulcs csak backend oldalon
- [x] AI kliens letrehozasa `backend/app/ai.py` fajlban
- [x] Strukturalt Pydantic valaszmodellek az AI kimenetekhez
- [x] AI hiba es timeout kezeles

**Ellenorzes**: egy egyszeru teszt prompt strukturalt JSON/Pydantic valaszt ad, es hiba eseten ertheto backend hiba keletkezik.

### 4.1a AI usage es quota alap
- [x] AI hivasok workspace szintu naplozasa
- [x] Tokenhasznalat, becsult koltseg es credit metadata tarolasa
- [x] Havi credit keret summary backend endpointon

**Ellenorzes**: egy AI hivas usage eventet ir, es workspace szinten latszik az aktualis havi credit felhasznalas.

### 4.2 PDF es abra AI elemzes
- [x] Egy PDF oldal szovegenek es kepenek elkuldese AI elemzesre
- [x] Styling szabalyok kinyerese strukturalt formatumban
- [x] Lashmap minta vagy abra felismeresenek jelolese
- [x] Forras PDF es oldalszam kotelezo mentese
- [x] AI kimenet mindig ellenorzesre var statuszba kerul
- [x] Valodi oktatasi PDF-ek folytathato batch elemzo scriptje demo forras kihagyasaval

**Ellenorzes**: egy styling oldalbol letrejon legalabb egy ellenorzesre varo tudaselem, forrasoldallal egyutt.

### 4.3 Fotoelemzes prototipus
- [x] Teljes arc foto feltoltese
- [x] Szemkozeli foto feltoltese
- [x] Oldal/profil foto feltoltese a melyen ulo vagy kidulledo szem ovatosabb megitelesehez
- [x] AI altal visszaadott szemjellemzok strukturalt modellje
- [x] Bizonyossagi szint es figyelmeztetesek
- [x] Rossz foto eseten uj kep kerese
- [x] Usage/quota naplozas `eye_photo_analysis` feature alatt

**Ellenorzes**: egy tesztfotohoz letrejon egy elemzesi rekord szemforma, szemallas es figyelmeztetes mezokkel.

### 4.3a Fotoelemzes szakmai validalasa
- [x] Az AI szemforma csak feltetelezett cimke: `ai_suggested_eye_shape`
- [x] Emberi javitas mezoi: `human_corrected_eye_shape`, `reviewer_notes`
- [x] Review statuszok: `pending_review`, `approved`, `corrected`, `rejected`
- [x] Fotoelemzes alapbol `pending_review` statuszba kerul
- [x] Backend muvelet az elemzes jovahagyasara, javitasara vagy elutasitasara
- [x] Kesobbi styling donteshez a javitott szemforma felulirja az AI javaslatot
- [x] `needs_new_photo` eseten a styling ajanlas inditasa blokkolt marad
- [x] Styling ajanlas `approved` vagy `corrected` elemzesbol indulhat; nagyon magas confidence es warning nelkuli eset csak ovatos fallback
- [x] Validacios riport az elemzesek review statuszarol, blokkolasrol es AI/ember elteresekrol
- [x] Szakmai teszt checklist: `docs/eye-photo-validation-checklist.md`

**Ellenorzes**: a fotoelemzes nem tekinti vegleges igazsagnak az AI szemforma-cimket, es szakember altal javithato/jovahagyhato dontesi bemenetet ad.

### 4.3b Adatminimalista fotokezeles
- [ ] Eredeti teljes arc, szemkozeli es oldal/profil fotok automatikus torlese az elemzesi folyamat lezarasakor
- [ ] Kis, metaadatmentes thumbnail generalasa az elemzes/vendegprofil elonezetehez
- [ ] Vendegfoto fajlnev, EXIF/GPS es eszkozmetaadat ne maradjon tartos elemzesi vagy tanulasi adatban
- [ ] Vendegfoto ne legyen felhasznalhato AI trainingre, sajat modell tanitasara vagy termekfejlesztesre
- [ ] Szemelyhez nem kotheto, aggregalt vagy anonimizalt strukturalt elemzesi/lashmap jelzesek elokeszitese kesobbi rendszerjavitashoz

**Ellenorzes**: az elemzesi folyamat lezarasakor az eredeti kepfajlok eltunnek a tartos tarhelyrol, a vendegprofilon csak strukturalt elemzes, lashmap adat es legfeljebb kis thumbnail marad.

### 4.4 Styling ajanlas jovahagyott tudasbol
- [x] Szemforma utmutato admin reteg: EyeShapeGuide adatmodell, CRUD, approved tudaselem kapcsolas
- [x] Felismert szemjellemzok osszevetese jovahagyott szabalyokkal
- [x] Tobb styling ajanlas letrehozasa
- [x] Szakmai indoklas es vendegbarat magyarazat
- [x] Alacsony bizonyossag jelzese

**Ellenorzes**: az app csak jovahagyott tudasbol ajanl stylingot, es latszik, melyik szabalyra tamaszkodott.

### 4.5 Lashmap generalas AI ajanlasbol
- [x] Kivalasztott styling alapjan lashmap adat generalasa
- [x] Zonalista, hosszak es ivek visszaadasa
- [x] Figyelmeztetesek es jegyzetek mentese
- [x] Generalt lashmap megnyitasa szerkesztoben

**Ellenorzes**: egy styling ajanlasbol szerkesztheto lashmap lesz, amely nem kepkent, hanem strukturalt adatkent tarolodik.

### 4.6 Styling felismerobol sablonajanlo MVP osszekotes
- [x] Reszletes sprint terv: `docs/styling-template-recommendation-plan.md`
- [x] `lashmap_templates` bovites valodi zonavazzal: `zones_json`, `is_asymmetric`, `left_zones_json`
- [x] Sablon ajanlasi metaadatok rogzitese: `recommendation_tags_json`, `caution_tags_json`, `avoid_tags_json`
- [x] `lashmaps` belso nyomkovetesi mezok: `source_template_id`, `source_analysis_id`
- [x] Beepitett sablon seed frissitese ugy, hogy minden styling + szemforma par kapjon indulo zonakat
- [x] Fotoelemzes eredmenyenek normalizalasa sablonkereso bemenetre: szemforma, styling cel, szemhej, szemzug irany, orbitalis melyseg, pillaallomany, figyelmeztetesek
- [x] Uj backend modul: `template_recommendations.py`
- [x] Sablontari lashmapek pontozasa styling tipus, szemforma, guide ajanlas es caution tagek szerint
- [x] Ovatossagi szabalyok alkalmazasa: mikor ne ajanljon cat/fox/eyeliner/lifting jellegu sablont vagy mikor kerjen szakmai ellenorzest
- [x] Uj API endpoint: `POST /ai/eye-photos/analyses/{analysis_id}/lashmap-template-recommendations`
- [x] 3-5 relevans lashmap sablon ajanlasa rovid szakmai es vendegbarat indoklassal
- [x] Frontend elemzes oldalon `Lashmap draft` helyett `Sablonok ajanlasa` workflow
- [x] Ajanlott sablonkartyak: nev, illeszkedes, indoklas, figyelmeztetes, rovid zonavaz
- [x] Valasztott sablon mentese vendeghez `source=template`, majd szerkeszto megnyitasa
- [x] Backend tesztek: exact match, avoid/caution, zonak nelkuli sablon, blocked elemzes, mentett lashmap visszanyitas
- [ ] Manualis frontend teszt: fotoelemzes -> review -> styling ajanlas -> sablonajanlas -> mentes -> szerkeszto

**Ellenorzes**: egy fotoelemzes utan a felhasznalo nem ures szerkesztobe erkezik, hanem relevans sablonajanlatokat kap, valaszt, szerkeszt, majd vendeghez ment.

## 5. Fazis: Mobil Webapp Felulet

### 5.1 Lashio design rendszer
- [ ] Vilagos es sotet tema beallitasa
- [ ] Lashio zold paletta alkalmazasa
- [ ] Tipografia es spacing beallitasa
- [ ] Lucide ikonok hasznalata
- [ ] Also mobil navigacio

**Ellenorzes**: a felulet megfelel a DESIGN.md markaszineinek, es a tema kapcsolhato.

### 5.2 Fooldal / Dashboard
- [ ] Modul gombok: Elemzes, Tar, Vendegek, Fiok
- [ ] Legutobbi vendegek
- [ ] Legutobbi lashmapek
- [ ] Erofizetesi statusz helye

**Ellenorzes**: telefon meretu nezetben a dashboard attekintheto es nem zsufolt.

### 5.3 AI Styling Elemzes kepernyo
- [x] Vendegvalaszto es gyors vendegfelvetel a technikai Vendeg ID mezo helyett
- [ ] Teljes arc foto feltolto
- [ ] Szemkozeli foto feltolto
- [ ] Foto minoseg es statusz jelzes
- [ ] Elemzes inditasa
- [ ] Eredmenyek megjelenitese

**Ellenorzes**: a felhasznalo vegig tud menni a foto feltoltes -> elemzes -> eredmeny folyamaton.

### 5.4 Styling ajanlasok es osszehasonlito
- [ ] Styling ajanlas kartyak
- [ ] Szakmai indoklas
- [ ] Vendegbarat magyarazat
- [ ] Osszehasonlito nezet 2-4 stylinghoz
- [ ] Lashmap sablonajanlas gomb

**Ellenorzes**: tobb styling egymas mellett ertelmezheto, es egy valasztott stylingbol sablontari lashmap ajanlas indithato.

### 5.5 Vendegprofilok
- [x] Vendeg lista
- [x] Vendeg adatlap
- [x] Vendegkezelo integracios mezok: `external_source`, `external_client_id`, `external_salon_id`, `integration_status`, `last_synced_at`
- [x] Azonos nevu vendegek engedese, mert a kesobbi osszemosas kulso ID / telefon / email alapjan tortenik
- [x] AI elemzesek listaja
- [x] Lashmapek listaja
- [x] Jegyzetek
- [ ] Elemzesekhez tartozo kis thumbnail elonezetek listaja, eredeti fotok letoltese nelkul

**Ellenorzes**: egy vendeghez tobb lashmap es tobb strukturalt elemzes mentheto; eredeti fotok nem maradnak meg tartos vendegkarton-mellekletkent.

### 5.6 Styling & Lashmap Tar
- [ ] Styling szerinti szurok
- [ ] Szemforma szerinti szurok
- [ ] Sajat sablonok ful
- [ ] Sablon megnyitasa szerkesztoben
- [ ] Sablon ajanlasi metaadatok megjelenitese: kinek jo, mikor ovatos, milyen szemformahoz valo
- [ ] Sablon masolasa vendeghez uj lashmapkent

**Ellenorzes**: a sablontarbol valasztott lashmap szerkesztheto es mentheto.

## 6. Fazis: Lokalis Validalas

### 6.1 PDF-ek mely szakmai feldolgozasa
- [ ] Mindharom oktatasi PDF teljes feldolgozasa
- [ ] Styling reszek kulon jelolese
- [ ] Abra- es lashmap oldalak kulon ellenorzese
- [ ] Kinyert szabalyok kezi atnezese

**Ellenorzes**: minden fontos styling oldalhoz tartozik ellenorzott vagy javitando tudasbazis elem.

### 6.2 Szakmai tesztesetek
- [ ] Kerek szem teszteset
- [ ] Kozel ulo szem teszteset
- [ ] Tavol ulo szem teszteset
- [ ] Lefele ivelo szem teszteset
- [ ] Melyen ulo szem teszteset
- [ ] Megereszkedett szemhej teszteset
- [ ] Aszimmetrikus szem teszteset

**Ellenorzes**: minden tesztesethez szakmailag elfogadhato styling ajanlas es lashmap keszul.

### 6.3 Biztonsagi es adatkezelesi ellenorzes
- [ ] API kulcs nincs frontendben
- [ ] Feltoltott fotok nem kerulnek gitbe
- [ ] Az elemzesi folyamat lezarasakor az eredeti vendegfotok automatikusan torlodnek
- [ ] Vendegfoto nem kerul AI trainingbe vagy termekfejlesztesi adatba
- [ ] Aggregalt/anonimizalt rendszerjavitasi adatok nem tartalmaznak nevet, kontaktadatot, vendegazonositot, fajlnevet vagy pontos timestampet
- [ ] `.env` nincs gitben
- [ ] Vendegadatok, strukturalt elemzesek, lashmapek es thumbnail elonezetek exportalhatoak vagy torolhetoek kesobbi GDPR igenyekhez

**Ellenorzes**: nincs secret vagy erzekeny foto a verziozott fajlok kozott, es nincs tartos eredeti vendegfoto-archivum.

## 7. Fazis: Eles SaaS Elokeszites

### 7.1 PostgreSQL adapter
- [ ] SQLite mellett PostgreSQL kapcsolat
- [ ] Migracios script vagy schema fajl
- [ ] Tesztadatok Postgres alatt
- [ ] Backend indulas `DATABASE_URL` alapjan

**Ellenorzes**: ugyanazok a fo muveletek mukodnek SQLite es PostgreSQL alatt.

### 7.2 Hetzner deployment terv
- [ ] `docs/deployment.md` reszletes Hetzner terv
- [ ] Caddy reverse proxy konfiguracio
- [ ] Cloudflare DNS/SSL/WAF iranyelvek
- [ ] Backup terv: adatbazis, tudastar fajlok, exportok es thumbnail elonezetek; eredeti vendegfotok nelkul
- [ ] Snapshot terv

**Ellenorzes**: egy fejleszto a deployment dokumentum alapjan fel tudja allitani az eles kornyezetet.

### 7.3 Fiokok, jogosultsagok es elofizetes
- [ ] Egyeni szakember fiok
- [ ] Szalon/studio fiok
- [ ] Szalonon beluli szakember szerepek
- [ ] Elofizetesi statusz adatmodell
- [ ] Fizetesi szolgaltato kivalasztasa kesobbi lepesben

**Ellenorzes**: a rendszer meg tudja kulonboztetni az egyeni es szalon fiokot, es tud elofizetesi statuszt tarolni.

### 7.4 Vendegkezelo SaaS integracio elokeszitese
- [ ] Lashio `Client` rekord opcionalis kulso azonositoinak veglegesitese: `external_source`, `external_client_id`
- [ ] Eldonteni, melyik rendszer az igazsagforras az alap vendegadatokra
- [ ] Minimalis integracios szerzodes dokumentalasa: vendeg import/linkeles, Lashio lashmap link visszaadasa, utolso styling metaadat
- [ ] API vagy webhook irany kivalasztasa a vendegkezelo SaaS aktualis architekturaja alapjan
- [ ] Integracios hiba es szetkapcsolas viselkedesenek leirasa

**Ellenorzes**: a Lashio belso vendegprofil onalloan mukodik, de kesobb egyertelmuen osszekotheto a vendegkezelo SaaS rekordjaival.

## 8. Fazis: Vegso Csiszolas

### 8.1 Tesztek es regresszio
- [ ] Backend unit tesztek
- [ ] API tesztek
- [ ] Lashmap adatmodell tesztek
- [ ] PDF feldolgozasi tesztek
- [ ] Alap frontend manualis teszt mobil nezetben

**Ellenorzes**: a fo tesztek lefutnak, es a kritikus folyamatok nem tornek el.

### 8.2 UI finomitas
- [ ] DESIGN.md szerinti szinek ellenorzese
- [ ] Vilagos/sotet mod ellenorzese
- [ ] Mobil nezet ellenorzese
- [ ] Szovegek nem lognak ki gombokbol vagy kartyakbol
- [ ] Lashmap szerkeszto stabil meretu

**Ellenorzes**: a felulet mobilon es desktop keskeny nezetben is professzionalis.

### 8.3 Vegso MVP ellenorzes
- [ ] PDF feldolgozas mukodik
- [ ] Tudaselem jovahagyas mukodik
- [ ] Styling ajanlas jovahagyott tudason alapul
- [ ] Styling felismeresbol sablontari lashmap ajanlas keszul
- [ ] Valasztott sablonbol lashmap szerkesztes mukodik
- [ ] Vendeghez mentes mukodik
- [ ] Alap dashboard es modulok mukodnek

**Ellenorzes**: a Lashio elso prototipusa vegigmutathato egy valodi szakmai demon.
