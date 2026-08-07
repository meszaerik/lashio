# Lashio - Vizualis Terv

## Platform Es Framework
- **Tipus**: mobilra optimalizalt webapp / PWA
- **Frontend**: Next.js
- **Backend**: Python FastAPI
- **Indoklas**: telefonon app-szeru elmenyt ad, gyorsan fejlesztheto, kesobb konnyen bovitheto valodi mobilapp iranyba.

## Vizualis Irany
A Lashio vizualis vilaga a Dreamlashes es Dreamsalon markavilagara epul: premium, zoldes, tiszta, szakmai, de tovabbra is beauty hangulatu.

A termek sajat mixet kovet:

- fotoelemzesnel premium beauty elmeny
- lashmap szerkesztesnel Canva-szeru praktikus szerkesztes
- vendegprofiloknal letisztult szakmai archivum
- belso tudasbazisnal adminisztrativ, ellenorizheto, szabalykozpontu felulet

Legyen kapcsolhato:

- vilagos mod
- sotet mod

## Markaszinek
A szinek a Dreamsalon es Dreamlashes oldalak zoldes vilagabol indulnak ki.

### Fo Markaszinek
- **Lashio melyzold**: `#164D23` - fo markaelem, cimek, aktiv allapotok, elsodleges gombok
- **Sotet evergreen**: `#0F281A` - sotet mod hatter, premium feluletek
- **Friss zold akcent**: `#589442` - siker, jovahagyott szakmai szabaly, pozitiv AI-talalat
- **Sage zold**: `#DCE8DD` - vilagos hatterfeluletek, finom kiemelesek
- **Meleg pezsgoszin**: `#D8C6A8` - premium reszletek, jelolesek, nem dominans kiegeszito

## Szinpaletta

### Vilagos Mod
- **Hatter**: `#F7FAF6`
- **Feluletek / panelek**: `#FFFFFF`
- **Masodlagos felulet**: `#EEF4EE`
- **Fo szoveg**: `#132017`
- **Masodlagos szoveg**: `#647067`
- **Fo akcent**: `#164D23`
- **Masodlagos akcent**: `#589442`
- **Premium reszlet**: `#D8C6A8`
- **Figyelmeztetes**: `#B7791F`
- **Hiba**: `#B42318`
- **Vonalak**: `#DDE5DD`

### Sotet Mod
- **Hatter**: `#0F281A`
- **Feluletek / panelek**: `#152F20`
- **Masodlagos felulet**: `#1D3B29`
- **Fo szoveg**: `#F3F7F2`
- **Masodlagos szoveg**: `#B7C4B8`
- **Fo akcent**: `#8AC07A`
- **Masodlagos akcent**: `#589442`
- **Premium reszlet**: `#E2D1B3`
- **Figyelmeztetes**: `#E0A33A`
- **Hiba**: `#F97066`
- **Vonalak**: `#2C4B36`

## Tipografia
- **Font**: Inter vagy Geist
- **Focimek**: 24-28 px, felkover
- **Szekciocimek**: 18-20 px, felkover
- **Torzsszoveg**: 15-16 px
- **Kisebb metaadatok**: 12-13 px

A cel: premium, tiszta, szakmai, nem tul dekorativ. A szovegek legyenek jol olvashatok telefonon, kulonosen a styling magyarazatoknal es a szakmai figyelmezteteseknel.

## Navigacio
Mobilon also tab navigacio:

- Fooldal
- Elemzes
- Tar
- Vendegek
- Fiok

A Lashmap Szerkeszto es az Osszehasonlito belso kepernyokent nyilik, hogy az also menu ne legyen tulzsufolt.

## Kepernyok

### 1. Fooldal / Dashboard
- **Cel**: gyors belepes a fo modulokba.
- **Fo elemek**: modulvalaszto, legutobbi vendegek, legutobbi lashmapek, elofizetesi statusz, vilagos/sotet mod kapcsolo.
- **Elrendezes**: felul rovid udvozles es fiokstatusz, alatta nagy modul gombok, majd legutobbi munkak listaja.

### 2. AI Styling Elemzes
- **Cel**: fotok feltoltese vagy keszitese, majd szakmai elemzes inditasa.
- **Fo elemek**: teljes arc foto, szemkozeli foto, oldal/profil foto, foto-minoseg visszajelzes, elemzes inditasa.
- **Eredmeny**: szemforma, szemallas, szemhej allapot, orbitalis melyseg/profil jegyzet, pillaallomany, aszimmetria, figyelmeztetesek.
- **Adatkezelesi elv**: az eredeti fotok csak az elemzeshez szukseges atmeneti bemenetek; a felulet ne epitsen tartos fotoalbum elmenyre.

### 3. Styling Ajanlasok
- **Cel**: tobb styling verzio osszehasonlithato bemutatasa.
- **Fo elemek**: styling kartyak, nev, hatasleiras, szakmai indoklas, vendegbarat magyarazat, figyelmeztetes.
- **Muveletek**: osszehasonlitas, lashmap generalas, mentes vendeghez.

### 4. Lashmap Szerkeszto
- **Cel**: generalt vagy sablonbol valasztott lashmap modositasa.
- **Fo elemek**: nagy lashmap rajz, also eszkoztar ikonokkal, zonak, hosszok, ivek, jegyzet.
- **Elrendezes**: kozepen stabil meretu rajzfelulet, alul szerkeszto kontrollok, felul mentes es visszalepes.
- **Fontos**: a lashmap vizualisan stabil legyen, ne ugorjon szet akkor sem, ha hosszu megjegyzes vagy tobb zona van.

### 5. Styling & Lashmap Tar
- **Cel**: elore letrehozott es sajat sablonok bongeszese.
- **Szurok styling szerint**: Doll, Cat Eye, Squirrel, Wet, Lami, Anime, Fox, Eyeliner.
- **Szurok szemforma szerint**: mandula szem, kerek, rejtett szemheju, melyen ulo, lefele ivelo, tavol ulo, kozel ulo, kidulledo, megereszkedett szemheju, kicsi/keskeny, aszimmetrikus szem, alacsony szemoldok. A mandula altipusok csak az elemzesi eredmenyben jelennek meg felismeresi segedjelkent, nem kulon szurokent.
- **Sajat sablonok**: kulon fulon jelenjenek meg.

### 6. Vendegprofil
- **Cel**: egy vendeg teljes szakmai tortenetenek attekintese.
- **Fo elemek**: alapadatok, AI elemzesek, dontesi szemforma, mentett lashmapek, kedvencek, konzultacios jegyzetek es legfeljebb kis thumbnail elonezetek.
- **Elrendezes**: archivum jellegu, jol szkennelheto lista, keves dekoracioval.

### 7. Styling Osszehasonlito
- **Cel**: a vendeg es szakember tobb stylingot tudjon egymas mellett megerteni es kivalasztani.
- **Fo elemek**: 2-4 styling kartya, vizualis hatasleiras, vendegbarat magyarazat, kivalasztas gomb.
- **Mobil elrendezes**: lapozhato kartyak, nem tul szeles tablazat.

### 8. Belso Tudasbazis Admin
Ez nem vegfelhasznaloi modul.

- PDF-oldalak listaja
- renderelt oldalkepek
- kinyert szabalyok es styling mintak
- abraelemzes eredmenye
- statusz: ellenorzesre var, jovahagyva, javitando, elutasitva
- forras PDF es oldalszam
- jovahagyas csak szakmai ellenorzes utan

### 9. Fiok / Elofizetes
- **Cel**: elofizetes, fioktipus es beallitasok kezelese.
- **Fo elemek**: elofizetesi statusz, egyeni vagy szalon/studio fiok, szakemberek kezelese, vilagos/sotet mod, adatvedelmi tajekoztato, vendegadat export es torles.

## Interakciok
- A fo gombok a Lashio melyzold szint hasznaljak.
- A pozitiv szakmai eredmenyek es jovahagyott tudasbazis elemek friss zolddel jelennek meg.
- A figyelmeztetesek meleg borostyan szint kapnak, hogy ne keveredjenek a hibaallapottal.
- A hibaallapotok pirosak, de visszafogottak.
- Ikonokhoz lucide ikonok javasoltak: kamera, mentes, szerkesztes, osszehasonlitas, kereses, szuro, hold/nap modvaltohoz.
- Betoltesnel finom progress allapot jelenik meg.
- AI elemzesnel lepesenkenti statusz: foto ellenorzese, jellemzok felismerese, tudasbazis keresese, ajanlas keszitese.
- Hibaknal rovid, emberi magyar uzenet jelenjen meg.

## Layout Elvek
- Mobil first.
- Nincs landing page az app elejen; az elso kepernyo maga a hasznalhato dashboard.
- Nincs tulzsufolt dashboard.
- Nagy fotofeluletek az elemzesnel.
- Stabil meretu lashmap szerkesztofelulet.
- Vendegprofilnal archivum jellegu, jol szkennelheto lista.
- Kartyak csak ismetlodo elemekhez: styling ajanlasok, vendegek, sablonok.
- Ne legyen kartya kartyaban.
- A szakmai szovegek ne takarjak a fotot vagy lashmapet.
- A vilagos es sotet mod ugyanazt az informacios hierarchiat hasznalja.

## Stilus Osszefoglalo
A Lashio felulete legyen premium, zoldes, bizalmat epito es szakmailag komoly. A beauty jelleg a fotokban, finom reszletekben es elegans spacingben jelenjen meg, ne tulzott dekoracioban. A lashmap szerkeszto legyen praktikus es gyors, a vendegprofil pedig olyan, mint egy rendezett szakmai karton.
