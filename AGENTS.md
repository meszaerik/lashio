# Dreamlashes ONE - Agent Utmutato

## Projekt
Dreamlashes ONE egy mobilra optimalizalt webapp/PWA muszempilla szakembereknek es szalonoknak. A rendszer fotoelemzesbol, sajat oktatasi anyagokra epulo szakmai tudasbazisbol, styling ajanlasbol es szerkesztheto lashmapekbol all.

## Forrasdokumentumok
Munka elott olvasd el ezeket:

- `SCOPE.md`
- `PROCESS.md`
- `DESIGN.md`
- `PLAN.md`
- `BUILD.md`

Ezek a projekt donteseinek forrasai. Ha a beszélgetes es a dokumentumok elternek, kerj pontosítast vagy frissitsd a megfelelo dokumentumot.

## Fontos Termekdontesek
- Eloszor lokalis szakmai prototipust epitunk.
- A PDF-ek es abrak mely elemzese az MVP magja.
- Az AI nem talalgathat altalanos tudasbol: csak strukturalt, jovahagyott szakmai tudasra tamaszkodhat.
- Minden PDF-bol kinyert szabaly alapbol `ellenorzesre var` statuszu.
- Eles ajanlas csak emberileg jovahagyott tudasbol keszulhet.
- Lashmapet nem szabadkezes AI-kepkent tarolunk, hanem strukturalt adatknt: zonak, hosszak, ivek, jegyzetek.
- Eloszor mobil webapp/PWA keszul, nem natív iOS/Android app.
- Eles infrastruktura iranya: Hetzner Cloud VPS, self-hosted PostgreSQL, Caddy, Cloudflare.

## Adatvedelem Es Biztonsag
- API kulcs, token, jelszo es barmilyen secret nem kerulhet gitbe.
- A valodi `.env` fajl lokalis marad.
- Vendegfotok, szemkozeli kepek, PDF-ek, renderelt PDF-oldalak es lokalis adatbazisok nem kerulhetnek gitbe.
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
Ezek a projekt felepulese soran pontosodnak.

```bash
# Backend kesobb
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Frontend kesobb
cd frontend
pnpm install
pnpm dev
```
