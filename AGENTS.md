# Lashio - Agent Utmutato

## Projekt
Lashio egy mobilra optimalizalt webapp/PWA muszempilla szakembereknek es szalonoknak. A rendszer fotoelemzesbol, sajat oktatasi anyagokra epulo szakmai tudasbazisbol, styling ajanlasbol es szerkesztheto lashmapekbol all. A Dreamlashes ONE a korabbi munkanev / lokalis projektnev.

## Forrasdokumentumok
Munka elott olvasd el ezeket:

- `SCOPE.md`
- `PROCESS.md`
- `DESIGN.md`
- `PLAN.md`
- `BUILD.md`
- `docs/local-development.md`

Ezek a projekt donteseinek forrasai. Ha a beszélgetes es a dokumentumok elternek, kerj pontosítast vagy frissitsd a megfelelo dokumentumot.

## Fontos Termekdontesek
- Publikus appnev: Lashio.
- Regisztralt domainek: `lashio.hu`, `lashio.eu`, `lashio.app`.
- Eloszor lokalis szakmai prototipust epitunk.
- A PDF-ek es abrak mely elemzese az MVP magja.
- Az AI nem talalgathat altalanos tudasbol: csak strukturalt, jovahagyott szakmai tudasra tamaszkodhat.
- Minden PDF-bol kinyert szabaly alapbol `ellenorzesre var` statuszu.
- Eles ajanlas csak emberileg jovahagyott tudasbol keszulhet.
- Lashmapet nem szabadkezes AI-kepkent tarolunk, hanem strukturalt adatknt: zonak, hosszak, ivek, jegyzetek.
- Eredeti vendegfoto csak atmeneti feldolgozasi fajl: az elemzesi folyamat lezarasakor automatikusan torlodik.
- Tartosan strukturalt elemzes, dontesi szemforma, lashmap, jegyzet es legfeljebb kis thumbnail maradhat.
- Vendegfoto nem hasznalhato AI trainingre, sajat modell tanitasara vagy termekfejlesztesre; erre csak szemelyhez nem kotheto, aggregalt vagy anonimizalt strukturalt elemzesi/lashmap adatok hasznalhatok.
- Eloszor mobil webapp/PWA keszul, nem natív iOS/Android app.
- Eles infrastruktura iranya: Hetzner Cloud VPS, self-hosted PostgreSQL, Caddy, Cloudflare.

## Adatvedelem Es Biztonsag
- API kulcs, token, jelszo es barmilyen secret nem kerulhet gitbe.
- A valodi `.env` fajl lokalis marad.
- Vendegfotok, szemkozeli kepek, PDF-ek, renderelt PDF-oldalak es lokalis adatbazisok nem kerulhetnek gitbe.
- Eredeti vendegfotok nem kerulhetnek tartos backupba vagy fejlesztesi/training adatkeszletbe.
- Az oktatasi PDF-ek sajat szakmai anyagok, alapbol lokalisan kezelendok.
- OpenAI API kulcs csak backend oldalon hasznalhato.

## Fejlesztesi Szabalyok
- A `BUILD.md` sorrendjet kovetjuk.
- Egyszerre egy feladatot epitunk.
- Minden mukodo allapot utan tesztelunk.
- Minden ellenorizheto, mukodo allapot utan commit keszul.
- Nem epitunk olyan funkciot, amely nincs a scope-ban.
- Egyszeru megoldast valassz, amig nem bizonyitottan kell bonyolultabb.
- Ha valami ket probalkozas utan sem mukodik, valts megkozelitest.

## Tervezett Stack
- Backend: Python 3.12+, FastAPI
- Frontend: Next.js, TypeScript, PWA
- AI: OpenAI API szerveroldalon
- PDF: PyMuPDF, pdfplumber
- Lokalis adatbazis: SQLite
- Eles adatbazis: PostgreSQL
- Teszteles: pytest

## Parancsok
Lokalis fejlesztesnel a reszletes, aktualis inditasi rend forrasa:

- `docs/local-development.md`

Rovid aktualis rend:

```bash
# Backend: OpenAI API key legyen a vagolapon, a script nem irja ki.
cd /Users/mesza.erik/Desktop/Code/DreamLashes_ONE
bash backend/scripts/run_backend_with_clipboard_key.sh

# Frontend kulon terminalban.
cd /Users/mesza.erik/Desktop/Code/DreamLashes_ONE/frontend
pnpm dev --hostname 127.0.0.1 --port 3002
```

Backend celport: `127.0.0.1:8010`. Frontend celport: `127.0.0.1:3002`.
Ne hasznald a `8000` portot DreamLashes backendhez, mert mas lokalis app foglalhatja.
