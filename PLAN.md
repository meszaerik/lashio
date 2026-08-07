# Lashio - Implementacios Terv

## Projekt Attekintes
A Lashio egy mobilra optimalizalt, elofizeteses webapp muszempilla szakembereknek es szalonoknak. A rendszer teljes arc, szemkozeli es oldal/profil fotok alapjan styling ajanlasokat es szerkesztheto lashmapeket keszit.

A termek legfontosabb erteke nem az altalanos AI-tudas, hanem a Dreamlashes oktatasi anyagokbol epitett, melyen elemzett es emberileg jovahagyott szakmai tudasbazis. Emiatt az elso fejlesztesi cel nem az elofizetes vagy a latvanyos app, hanem a szakmai mag bizonyitasa: PDF-ek, abrak, styling logika, lashmap szabalyok es jovahagyasi folyamat.

## Ellenorzott Tech Stack
Verzio ellenorzes: Context7 dokumentacio es csomagforrasok alapjan, 2026-06-28.

- **Nyelv**: Python 3.12+ a backendhez es AI feldolgozashoz
- **Backend keretrendszer**: FastAPI `0.138.1` - API, fajlfeltoltes, strukturalt JSON valaszok
- **Frontend keretrendszer**: Next.js `16.2.9` - mobil webapp / PWA felulet
- **Frontend nyelv**: TypeScript `6.0.3`
- **AI SDK**: OpenAI Python SDK `2.44.0` - kep- es szovegelemzes, strukturalt AI valaszok
- **PDF rendereles es feldolgozas**: PyMuPDF `1.27.2.3` - PDF oldalak kepekre renderelese, szoveg es oldaladatok
- **PDF szoveg/tartalom kinyeres**: pdfplumber `0.11.10` - szoveg, tablazatok, elrendezes ellenorzese
- **Adatvalidalas**: Pydantic `2.13.4` - API es AI valaszok strukturalt ellenorzese
- **Adatbazis lokalis prototipushoz**: SQLite - egyszeru indulashoz, nincs kulon szerver
- **Adatbazis eles verziohoz**: PostgreSQL - Hetzner VPS-en self-hosted modon
- **PostgreSQL driver**: psycopg `3.3.4`
- **Teszteles**: pytest `9.1.1`
- **Reverse proxy elesben**: Caddy - Hetzneren, Cloudflare mogott
- **Ikonok frontendben**: lucide-react `1.22.0`

## Egyszerusitesi Dontesek
Az elso fejlesztesi kor tudatosan nem probal mindent egyszerre megoldani.

- Nincs sajat machine learning modell az elejen.
- Nincs vektoros kereso az elso prototipusban; eloszor strukturalt adatbazis es egyszeru kereses eleg.
- Nincs teljes fizetesi rendszer az elso lokalis prototipusban.
- Nincs natív iOS/Android app; eloszor mobil webapp/PWA keszul.
- Nincs szabadon chatelo AI asszisztens, amig a szakmai dontesi motor nincs validalva.
- A PDF-ekbol kinyert szabalyok nem kerulhetnek eles tudasbazisba emberi jovahagyas nelkul.
- A lashmap ajanlo elso korben sablonvalaszto: az AI styling jellemzoket es indoklast ad, majd elore elkeszitett lashmap sablonokat rangsorol.
- A parhuzamos vendegkezelo SaaS integracio nem blokkolja az MVP-t; a Lashio belso vendegprofilja kesobb kulso azonositokkal kapcsolhato ossze.
- Eredeti vendegfoto nem marad meg tartosan: az elemzesi folyamat lezarasakor automatikusan torlodik. Tartosan csak strukturalt elemzes, lashmap, jegyzet es legfeljebb kis thumbnail marad.
- Vendegfoto nem hasznalhato AI trainingre vagy termekfejlesztesre; termekjavitasra csak szemelyhez nem kotheto, aggregalt vagy anonimizalt strukturalt elemzesi/lashmap adatok hasznalhatok.

## Aktualis MVP Cel
Az elso valoban bemutathato workflow:

- vendeg kivalasztasa vagy letrehozasa a Lashio belso vendegtaraban;
- fotok feltoltese es AI styling felismeres;
- eredeti fotok automatikus torlese az elemzesi folyamat lezarasakor;
- jovahagyott tudastar alapjan styling ajanlas;
- elore elkeszitett lashmap sablonok ajanlasa a sablontarbol;
- valasztott sablon szerkesztese;
- lashmap mentese vendeghez.

Ez az MVP bizonyitja, hogy a fotoelemzes, a szakmai tudasbazis, a sablontar es a vendeghez rendelt lashmap egyetlen osszefuggo workflow-kent mukodik.

## Projekt Struktura

```text
Dreamlashes_ONE/
├── SCOPE.md                         # Projekt scope
├── PROCESS.md                       # Mukodesi folyamat
├── DESIGN.md                        # Vizualis terv
├── PLAN.md                          # Implementacios terv
├── BUILD.md                         # Lepesrol lepesre epitesi utmutato
├── AGENTS.md                        # Projekt utmutato Codexnek es mas agenteknek
├── .env.example                     # Kornyezeti valtozok sablonja
├── backend/                         # Python FastAPI backend es AI feldolgozas
│   ├── app/
│   │   ├── main.py                  # FastAPI app belepesi pont
│   │   ├── config.py                # Beallitasok es env valtozok
│   │   ├── database.py              # SQLite/PostgreSQL kapcsolat
│   │   ├── models.py                # Pydantic modellek es adatstrukturak
│   │   ├── storage.py               # Fajltarolas, feltoltesek, PDF renderelt oldalak
│   │   ├── knowledge.py             # Tudasbazis muveletek
│   │   ├── lashmaps.py              # Lashmap adatmodell es generalasi logika
│   │   ├── ai.py                    # OpenAI integracio
│   │   └── routes/
│   │       ├── health.py            # Egeszsegellenorzes
│   │       ├── knowledge.py         # Belso tudasbazis admin API
│   │       ├── analyses.py          # Fotoelemzes es styling ajanlas API
│   │       ├── clients.py           # Vendegprofil API
│   │       └── templates.py         # Styling es lashmap sablon API
│   ├── scripts/
│   │   ├── ingest_pdfs.py           # Oktatasi PDF-ek feldolgozasa
│   │   └── seed_templates.py        # Alap sablonok betoltese
│   ├── requirements.txt             # Python fuggosegek
│   └── tests/                       # Backend tesztek
├── frontend/                        # Next.js mobil webapp / PWA
│   ├── app/
│   │   ├── layout.tsx               # Alap layout es tema
│   │   ├── page.tsx                 # Fooldal / Dashboard
│   │   ├── manifest.ts              # PWA manifest
│   │   ├── analysis/                # AI Styling Elemzes kepernyok
│   │   ├── library/                 # Styling & Lashmap Tar
│   │   ├── clients/                 # Vendegprofilok
│   │   ├── editor/                  # Lashmap Szerkeszto
│   │   └── account/                 # Fiok / Elofizetes
│   ├── components/                  # Ujrahasznalhato UI elemek
│   ├── lib/                         # API kliens es segedfuggvenyek
│   ├── package.json                 # Frontend fuggosegek
│   └── tests/                       # Frontend tesztek kesobb
├── data/                            # Lokalis fejlesztoi adatok
│   ├── dreamlashes.sqlite3          # Lokalis SQLite adatbazis
│   ├── uploads/                     # Atmeneti feltoltott tesztfotok es thumbnail elonezetek
│   ├── rendered-pages/              # PDF oldalak renderelt kepei
│   └── exports/                     # Lashmap exportok
├── knowledge/                       # Tudasbazis forras es kinyert anyag
│   ├── sources/                     # Oktatasi PDF-ek
│   ├── extracted/                   # AI altal kinyert nyers elemek
│   └── approved/                    # Jovahagyott szakmai szabalyok
└── docs/
    ├── deployment.md                # Hetzner/Cloudflare elesitesi terv
    └── data-model.md                # Adatmodell reszletes leirasa
```

## Adatmodell

### Felhasznalo Es Fiok
- **User**: nev, email, jelszo hash, szerepkor, aktiv allapot
- **Workspace**: egyeni szakember vagy szalon/studio fiok
- **Subscription**: csomag, statusz, ervenyesseg, limit mezok kesobbre

Az elso lokalis prototipusban ez egyszerusitett lehet, akar demo felhasznaloval.

### Vendegprofil
- **Client**: nev, email/telefon opcionalisan, megjegyzes, letrehozas datuma, kesobbi integraciohoz opcionalis `external_source`, `external_client_id`, `external_salon_id`, `integration_status` es `last_synced_at`
- A `name` nem lehet technikai egyedisegi kulcs, mert a vendegkezelo rendszerben is telefon/email vagy kulso rekordazonosito alapjan tortenik a vendeg ujrahasznositasa.
- **ClientPhoto / AnalysisPhoto**: vendeg, tipus: teljes arc / szemkozeli / oldal-profil / elotte / utana, atmeneti eredeti fajl utvonal az elemzes idejere, opcionalis thumbnail utvonal es metaadatok. Az elemzesi folyamat lezarasakor az eredeti fajl nem marad meg tartosan.
- **ClientNote**: konzultacios jegyzet, allergia, erzekenyseg, preferencia

### AI Elemzes
- **AnalysisSession**: vendeg, atmeneti feltoltott fotok, statusz, AI bizonyossagi szint, foto cleanup allapot
- **DetectedEyeFeatures**: szemforma, szemallas, szemhej, szemzug irany, szemoldok, orbitalis melyseg oldal/profil fotobol, pillaallomany becsles
- **StylingRecommendation**: ajanlott styling neve, indoklas, vendegbarat magyarazat, figyelmeztetesek, kapcsolodo tudasbazis szabalyok, ajanlott lashmap sablonok
- **AggregatedLearningSignal**: szemelyhez nem kotheto, aggregalt vagy anonimizalt szakmai jelzesek a rendszer javitasara, peldaul AI javaslat kontra emberi javitas, styling valasztas, lashmap zona/hossz/iv mintak es ujrafoto okok. Vendegfoto, nev, kontaktadat, fajlnev, pontos timestamp es vendegazonosito nem kerulhet bele.

### Lashmap
- **Lashmap**: nev, vendeg, styling tipus, verzio, jegyzet, forras: AI / sablon / kezi
- **LashmapZone**: zona sorszam, kezdo pont, vegpont, hossz mm-ben, iv, megjegyzes
- **LashmapTemplate**: styling tipus, szemforma, alap zonavalasztas, ajanlasi cimkek, figyelmeztetesek, mentheto sajat sablon

### Kulso Vendegkezelo Kapcsolat Kesobb
- **ExternalClientLink** vagy a `Client` opcionalis mezoi: kulso rendszer neve, kulso vendegazonosito, utolso szinkron ideje, kapcsolat statusza.
- A jelenlegi vendegkezelo app `salon_id` + `phone`, majd `email` alapjan keresi a meglevo vendegrekordot; ezt a Lashio kesobbi osszemosasi logikajanak is kovetnie kell.
- Az elso MVP-ben eleg a mezok es adatmodell iranyanak kijelolese; valodi API szinkron csak akkor jon, ha a vendegkezelo SaaS oldali API is stabil.

### Oktatasi Tudasbazis
- **SourceDocument**: PDF neve, verzio, oldalszam, feldolgozasi statusz
- **RenderedPage**: PDF oldal renderelt kepfajlja
- **ExtractedKnowledgeItem**: AI altal kinyert nyers szabaly vagy minta
- **ApprovedKnowledgeItem**: emberileg jovahagyott szakmai szabaly
- **KnowledgeReference**: forras PDF, oldalszam, rovid idezet vagy hivatkozas
- **EyeShapeGuide**: approved tudaselemekbol osszeallitott, szerkesztheto szemforma utmutato felismeresi, styling cel, ajanlott/kerulendo styling, iv, hosszlogika, hangsuly es figyelmeztetes mezokkel.
- **EyeShapeGuideKnowledgeLink**: kapcsolat az EyeShapeGuide es a jovahagyott PDF-eredetu tudaselemek kozott, hogy a 4.4 styling ajanlo ellenorzott szemforma utmutatokbol dolgozhasson.

## Epitesi Sorrend

### 1. Fazis: Projekt Alapok
- Git inicializalas es alap mappastruktura.
- Backend es frontend alap letrehozasa.
- `.env.example`, `AGENTS.md`, requirements es package fajlok.
- SQLite alapu lokalis adatbazis es alap modellek.
- Healthcheck API es ures mobil dashboard.

### 2. Fazis: Szakmai Tudasbazis Mag
- Oktatasi PDF-ek projektbe rendezese.
- PDF oldalak renderelese kepekre.
- Szoveg es oldal-metaadatok kinyerese.
- Tudaselem adatmodell letrehozasa.
- Belso admin lista: kinyert elemek, forras PDF, oldalszam, statusz.
- Emberi jovahagyasi workflow: ellenorzesre var, jovahagyva, javitando, elutasitva.

### 3. Fazis: Lashmap Es Styling Mag
- Styling tipusok es szemforma sablonok adatmodellje.
- Egyszeru lashmap adatmodell: zonak, hosszok, ivek.
- SVG vagy canvas alapu lashmap kirajzolas.
- Lashmap szerkesztes: zona, hossz, iv, jegyzet.
- Sablonbol lashmap inditasa es mentese.
- Sablontari lashmapek ajanlasi metaadatainak elokeszitese: styling tipus, szemforma, tiltott/ovatos esetek, pillaallomany jelzesek.

### 4. Fazis: AI Feldolgozas
- OpenAI integracio szerveroldalon, API kulcs csak backendben.
- PDF oldalkepek es szovegek AI-alapu elemzese strukturalt kimenettel.
- Styling szabalyok es lashmap mintak kinyerese ellenorzesre.
- Demo fotoelemzes strukturalt kimenettel.
- Eredeti vendegfotok automatikus torlese az elemzesi folyamat lezarasakor, opcionalis kis thumbnail generalasaval.
- Styling ajanlas jovahagyott tudasbazis alapjan.
- Lashmap sablonajanlas jovahagyott tudastar es sablon metaadatok alapjan.
- Kesobbi bovitmenykent strukturalt lashmap generalas, ha a sablonvalaszto workflow mar validalt.

### 5. Fazis: Mobil Webapp Felulet
- Lashio zoldes design rendszer.
- Vilagos es sotet mod.
- Fooldal / Dashboard.
- AI Styling Elemzes kepernyo.
- Styling ajanlasok kepernyo.
- Styling & Lashmap Tar.
- Vendegprofilok.
- Lashmap Szerkeszto.
- Belso Tudasbazis Admin.

### 6. Fazis: Lokalis Validalas Es Szakmai Ellenorzes
- A harom oktatasi PDF mely feldolgozasa.
- Styling reszek es abrak kulon ellenorzese.
- Szakmai szabalyok kezi jovahagyasa.
- Teszt esetek: kerek szem, kozel ulo szem, melyen ulo szem, lefele ivelo szem, megereszkedett szemhej.
- Lashmap kimenetek szakmai ellenorzese.

### 7. Fazis: Eles SaaS Elokeszites
- PostgreSQL adapter.
- Hetzner deployment terv.
- Caddy es Cloudflare beallitasok.
- Fajltarhely es backup strategia.
- Felhasznaloi fiokok es jogosultsagok.
- Elofizetesi rendszer elokeszitese.
- Vendegkezelo SaaS integracios szerzodes elokeszitese: kulso vendegazonosito, import/linkeles, alap visszaszinkronizalt metaadatok.

## Vibe Coding Szabalyok
- Egyszerre egy funkciot epitunk, utana tesztelunk es commitolunk.
- Nem epitunk olyat, amit a SCOPE.md nem tartalmaz.
- A szakmai tudastar pontossaga fontosabb, mint a gyors latvanyos app.
- Ha valami ket probalkozas utan sem mukodik, mas megkozelitest valasztunk.
- Az egyszeru megoldas mindig jobb, mint a bonyolult.
- A PDF/abra feldolgozasnal minden AI eredmeny emberi jovahagyasra var.
- API kulcs, token, jelszo es barmilyen secret nem kerulhet frontendbe vagy gitbe.
- A felhasznaloi es vendegfotok erzekeny adatnak szamitanak.
- Eredeti vendegfotot csak atmeneti feldolgozasi fajlkent kezelunk, es nem hasznalunk AI trainingre vagy termekfejlesztesre.
- Minden fontos dontest dokumentalunk az `AGENTS.md`, `PLAN.md` vagy `BUILD.md` fajlokban.

## Elso MVP Sikerkriterium
Az elso MVP akkor sikeres, ha:

- a rendszer beolvassa a harom oktatasi PDF-et;
- oldalakat tud renderelni kepkent;
- szoveges es vizualis styling elemeket tud kinyerni ellenorzesre;
- a kinyert szabalyok kezzel jovahagyhatok;
- legalabb nehany jovahagyott szabaly alapjan styling ajanlas keszul;
- egy stylingbol elore elkeszitett lashmap sablon ajanlhato;
- a valasztott sablon szerkesztheto lashmapkent megnyithato;
- a lashmap zonakbol, hosszakbol es ivekbol all, nem szabadkezes AI-keprol;
- a lashmap vendeghez mentheto es kesobb visszanyithato;
- a mobil webappban latszik a fooldal, tudasbazis admin, sablontar es lashmap szerkeszto alapmukodese.
