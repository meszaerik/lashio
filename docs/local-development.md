# Lashio - Local Development

Ez a projekt jelenlegi, bevalt lokalis inditasi rendje. Ezt hasznald minden uj fejlesztoi session elejen.

## Portok

- Frontend: `http://127.0.0.1:3002`
- Lashio backend: `http://127.0.0.1:8010`
- Elemzes oldal: `http://127.0.0.1:3002/elemzes`

Ne hasznald a `8000` portot Lashio backendhez. A gepen masik lokalis app is foglalhatja vagy ujraindithatja azt a portot.

## Secret kezeles

- OpenAI API kulcs nem kerulhet gitbe, `.env` fajlba vagy chatbe.
- Az OpenAI kulcsot csak backend oldalon hasznaljuk.
- Lokalis teszthez masold az aktualis OpenAI `sk-...` vagy `sk-proj-...` kulcsot a vagolapra, majd a backend indito script olvassa be `pbpaste`-tel.
- Ha egy kulcs lathatova valik terminalban vagy kepernyokepen, azt a kulcsot revoke-old az OpenAI dashboardon, es keszits ujat.

## Backend inditas

1. Masold ki az OpenAI API secret key-t az OpenAI dashboardrol.
2. Ne masolj utana semmi mast.
3. Terminalban:

```bash
cd /Users/mesza.erik/Desktop/Code/DreamLashes_ONE
bash backend/scripts/run_backend_with_clipboard_key.sh
```

A script:

- ellenorzi, hogy a vagolapon `sk-` vagy `sk-proj-` kezdetu kulcs van-e;
- nem irja ki a kulcsot;
- indulaskor lefuttatja az adatbazis sema frissiteset demo adat feluliras nelkul;
- `OPENAI_EYE_PHOTO_ANALYSIS_MODEL=gpt-5.5` modellel indul;
- `OPENAI_EYE_PHOTO_TIMEOUT_SECONDS=90` timeouttal futtatja a tobbkepes fotoelemzest;
- alapbol `127.0.0.1:8010` porton inditja a FastAPI backendet.

Sikeres indulasnal ilyesmit kell latni:

```text
Uvicorn running on http://127.0.0.1:8010
Application startup complete.
```

## Frontend inditas

Masik terminalban:

```bash
cd /Users/mesza.erik/Desktop/Code/DreamLashes_ONE/frontend
pnpm dev --hostname 127.0.0.1 --port 3002
```

Ezutan nyisd meg:

```text
http://127.0.0.1:3002/elemzes
```

## Fotoelemzes teszteles

Az elemzes oldalon:

1. `Workspace ID`: `1`
2. `Vendeg ID`: `1`
3. Tolts fel egy teljes arc fotot.
4. Tolts fel egy szemkozeli fotot.
5. Tolts fel egy oldal/profil fotot.
6. Kattints az `Elemzes inditasa` gombra.

Korlatozasok:

- egy foto legfeljebb 12 MB lehet;
- melyen ulo szem megitelesehez az oldal/profil foto kotelezo a szakmai validacios korben;
- a frontend kozvetlenul a `8010` backendnek kuldi a foto feltoltest;
- a Next dev szerver `32mb` proxy limitet hasznal, de a foto feltoltesnel nem erre tamaszkodunk.
- Termekdontes: az eredeti vendegfotok nem maradnak meg tartosan. A kovetkezo adatkezelesi implementacios feladat az elemzesi folyamat lezarasakor torteno automatikus eredeti-foto torles es a kis, metaadatmentes thumbnail elonezet.
- Vendegfoto nem hasznalhato AI trainingre, sajat modell tanitasara vagy termekfejlesztesre; fejleszteshez csak szemelyhez nem kotheto, aggregalt vagy anonimizalt strukturalt elemzesi/lashmap adatok hasznalhatok.

## Review workflow

Az AI eredmeny nem vegleges szakmai igazsag.

- `Ellenorzesre var`: AI lefutott, szakember meg nem validalta.
- `Jovahagyva`: az AI javaslata elfogadva.
- `Javitva`: a szakember felulirta az AI javaslatot.
- `Elutasitva`: az elemzes nem hasznalhato styling donteshez.

`Javitva` statusznal toltsd ki a `Javitott szemforma` mezot. A kesobbi styling donteshez ez fogja felulirni az AI altal javasolt szemformat.

## Validacios riport

Az `Elemzes` oldalon a fotoelemzes panel alatt latszik a validacios riport. Ez mutatja, hany elemzes var review-ra, hany lett javitva, hany ker uj fotot, hol van AI/ember elteres, es mely elemzesek indithatnak majd styling dontest.

A szakmai tesztkorhoz hasznald ezt a checklistet:

```text
docs/eye-photo-validation-checklist.md
```

## Gyors ellenorzes

Backend health:

```bash
curl http://127.0.0.1:8010/health
```

Frontend:

```bash
open http://127.0.0.1:3002/elemzes
```

Ha a `8000` porton kapsz valaszt, az nem feltetlenul Lashio. A Lashio backend celportja jelenleg `8010`.

## PDF tudaselem batch kinyeres

A valodi oktatasi PDF-ek mar regisztralt, renderelt es szovegkinyert oldalait a futo backend AI endpointjan keresztul lehet batch-ben elemezni. A demo admin workflow forrast a script alapbol kihagyja.

Szamold meg, hany valodi PDF-oldal var elemzesre:

```bash
cd /Users/mesza.erik/Desktop/Code/DreamLashes_ONE
backend/.venv/bin/python backend/scripts/analyze_pdf_pages.py --dry-run
```

Kis probakor:

```bash
backend/.venv/bin/python backend/scripts/analyze_pdf_pages.py --limit 2
```

Teljes futas:

```bash
backend/.venv/bin/python backend/scripts/analyze_pdf_pages.py
```

A script folytathato: alapbol kihagyja azokat az oldalakat, amelyekhez mar van `pdf_page_analysis` AI altal generalt tudaselem.
