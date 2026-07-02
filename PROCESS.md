# Dreamlashes ONE - Folyamat Leiras

## Attekintes
A Dreamlashes ONE egy mobilra optimalizalt, elofizeteses webapp muszempilla szakembereknek es szalonoknak. Fotok alapjan szemformat es styling szempontokat elemez, majd a Dreamlashes oktatasi anyagokbol epitett, jovahagyott szakmai tudasbazis alapjan stylingokat es lashmapeket ajanl.

Az app elso korben lokalis fejlesztoi prototipuskent indul, hogy a PDF-ek es abrak mely elemzese, a styling szabalyok kinyerese es a lashmap logika szakmailag validalhato legyen. Ezutan kovetkezik a felhos, elofizeteses verzio.

## Technikai Stack
- **Backend**: Python 3.12+ es FastAPI
- **Frontend**: Next.js mobil webapp / PWA
- **AI**: OpenAI API kep- es szovegelemzessel, strukturalt valaszokkal
- **Adatbazis**: lokalis prototipusban SQLite vagy helyi PostgreSQL; eles verzioban self-hosted PostgreSQL
- **Eles hosting**: Hetzner Cloud VPS, a Vendegkezelo projekt mintajara
- **Reverse proxy**: Caddy
- **Publikus edge reteg**: Cloudflare DNS, SSL, WAF, cache es rate limit
- **Fajltarolas**: prototipusban lokalis fajlrendszer; eles verzioban VPS fajltar vagy kulon objektumtarhely a fotoknak es PDF-eknek
- **Backup**: napi adatbazis mentest es fajlmentest kell kesziteni kulso tarhelyre; havi Hetzner snapshot javasolt
- **PDF feldolgozas**: PyMuPDF, pdfplumber, oldalrendereles kepekre, AI-alapu abraelemzes
- **Tudasbazis kereses**: prototipusban egyszeru keresheto adatbazis; kesobb vektoros kereses a nagyobb szakmai anyaghoz

## Infrastruktura Es Tarhely
Az eles rendszer a Vendegkezelo projekthez hasonlo Hetzner-felepitesre keszul:

- **Hetzner Cloud VPS** futtatja a backend szolgaltatast, a webapp kiszolgalasat es az adatbazist.
- **PostgreSQL nem publikus**, csak a backend eri el helyben vagy belso halozaton.
- **Caddy** fogadja a webes forgalmat es tovabbitja a megfelelo szolgaltatasnak.
- **Cloudflare** adja a DNS-t, HTTPS-t, WAF-ot, alap cache-t es kesobb a rate limitet.
- **Vendegfotok, szemkozeli kepek, oktatasi PDF-ek es renderelt PDF-oldalak** nem keverednek az adatbazisba, hanem fajltarban vannak, az adatbazis csak a fajlok metaadatait es eleresi utjat tarolja.
- **Backup strategia**: napi `pg_dump` az adatbazisrol, rendszeres fajlmentes a feltoltott kepekrol es tudastar anyagokrol, havi Hetzner snapshot.

A Dreamlashes appnal a tarhely fontosabb, mint a Vendegkezelonel, mert sok nagy meretu adat lesz: arc- es szemfotok, elotte/utana kepek, oktatasi PDF-ek, renderelt oldalkepek, AI-kivonatok es lashmap exportok. Ezert az elso eles verzional kulon donteni kell, hogy a fajlok a VPS-en maradjanak-e, vagy kulon objektumtarhelyre keruljenek.

## Mukodesi Folyamat

### 1. Inditas
A felhasznalo telefonon megnyitja az appot. A fooldalon modulokat lat:

- AI Styling Elemzes
- Styling & Lashmap Tar
- Vendegek / Profilok
- Lashmap Szerkeszto
- Styling Osszehasonlito
- Fiok / Elofizetes

A rendszer betolti a felhasznalo fiokjat, elofizetesi statuszat, a hozza tartozo vendegeket, sablonokat es mentett lashmapeket.

### 2. Belso Tudasbazis Epites
Ez nem vegfelhasznaloi funkcio, hanem fejlesztoi/admin folyamat.

A rendszer feldolgozza a projektben levo oktatasi PDF-eket:

- `Fox&eyeliner masolata.pdf`
- `Wet&KimK.pdf`
- `Alap+Volume+Stylingok oktatas.pdf`

A feldolgozas nem csak szovegkinyeres. A rendszer a PDF-oldalakat kepekre rendereli, es kulon elemzi az abrakat, styling peldakat, lashmap rajzokat, szemforma illusztraciokat es tablatartalmakat.

A kinyert elemek strukturalt formatumba kerulnek:

- styling kartya
- szemforma szabaly
- ajanlott styling
- kerulendo styling vagy iv
- lashmap sablon
- zona- es hosszlogika
- szakmai figyelmeztetes
- vendegbarat magyarazat
- forras PDF es oldalszam

Minden kinyert elem alapbol **ellenorzesre var** statuszba kerul. Te vagy egy kijelolt szakmai jovahagyo atnezi, javitja, jovahagyja vagy elutasitja. Az eles app csak jovahagyott tudasbazis elemet hasznalhat.

### 3. AI Styling Elemzes
A felhasznalo teljes arc fotot, szemkozeli fotot es oldal/profil fotot tolt fel vagy keszit. Az AI elemzi:

- szemformat
- szemallast es tavolsagot
- kulso szemzug iranyat
- szemhej allapotat
- orbitalis melyseget, kulonosen a melyen ulo vagy kidulledo szem jeleit oldal/profil fotobol
- szemoldok helyzetet
- termeszetes pillaallomany becsult suruseget, iranyat es teherbirasat
- lathato aszimmetriakat
- styling szempontokat es figyelmezteteseket

Ha a foto nem eleg eles, rossz szogbol keszult, takarasban van a szem, vagy nem alkalmas szakmai elemzesre, az app uj fotot ker. Melyen ulo szemrol oldal/profil foto nelkul nem adhat magabiztos dontest. Bizonytalan kepbol nem ad magabiztos szakmai dontest.

### 4. Styling Ajanlas
A rendszer a felismert jellemzoket osszeveti a jovahagyott Dreamlashes tudasbazissal. Tobb styling verziot ajanl, peldaul:

- Doll
- Cat Eye
- Squirrel
- Wet
- Lami
- Anime
- Fox
- Eyeliner

Minden ajanlashoz tartozik:

- rovid vizualis leiras
- szakmai indoklas
- vendegbarat magyarazat
- kinek elonyos
- mikor nem ajanlott
- forras vagy szabaly hivatkozas a belso tudasbazisbol

### 5. Lashmap Generalas
A felhasznalo kivalaszt egy stylingot. Az app ehhez strukturalt lashmap adatot general:

- zonak
- hosszok
- ivek
- rovid megjegyzesek
- esetleges figyelmeztetesek

Az AI nem szabadkezzel rajzol vegleges kepet. Strukturalt adatot ad vissza, az app pedig ezt stabilan kirajzolja SVG vagy canvas alapon. Igy a lashmap szerkesztheto, mentheto es ujrahasznalhato marad.

### 6. Lashmap Szerkesztes
A felhasznalo modositja:

- zonak hatarait
- hosszokat
- iveket
- sablonvariaciokat
- szakmai jegyzeteket

A kesz lashmap vendeghez mentheto. Egy vendeghez tobb lashmap verzio is tartozhat.

### 7. Vendegprofilok
A vendegprofil tarolja:

- alapadatok
- teljes arc fotok
- szemkozeli fotok
- elotte/utana kepek
- AI elemzesek
- styling ajanlasok
- mentett lashmapek
- kedvencek es valasztasok
- konzultacios jegyzetek
- allergia, erzekenyseg, preferencia vagy szakmai megjegyzes

### 8. Styling & Lashmap Tar
A sablontarban elore letrehozott es sajat sablonok vannak.

Styling tipus szerinti sablonok:

- Doll
- Cat Eye
- Squirrel
- Wet
- Lami
- Anime
- Fox
- Eyeliner

Szemforma szerinti sablonok:

- laposabb mandula
- kerekebb mandula
- kerek szem
- rejtett szemheju
- melyen ulo
- lefele ivelo
- tavol ulo
- kozel ulo
- kidulledo
- megereszkedett szemheju
- kicsi/keskeny szem
- aszimmetrikus szem
- alacsony szemoldok

### 9. Elofizetes
Az app teljesen fizetos. Lesz:

- egyeni szakember fiok
- szalon/studio fiok
- tobb szakember egy szalon alatt
- elofizetesi statusz
- csomag es jogosultsagkezeles

A prototipusban ez egyszerusitett lehet, az eles verzioban valodi fizetesi es jogosultsagi rendszerrel mukodik.

## AI Viselkedes
Az AI csak konkret feladatnal aktivizalodik:

- oktatasi PDF-ek mely elemzese
- styling abrak es lashmap mintak ertelmezese
- fotoelemzes
- styling ajanlas
- lashmap generalas
- vendegbarat magyarazat keszitese

Az AI minden fontos valasza strukturalt formatumu legyen. Peldaul:

- felismert szemforma
- bizonyossagi szint
- styling ajanlasok listaja
- szabalyhivatkozas
- lashmap zonak
- hosszok
- ivek
- figyelmeztetesek

Bizonytalan esetben az AI nem talalgat, hanem jelzi:

- alacsony bizonyossag
- szakmai ellenorzes szukseges
- uj foto szukseges
- nincs eleg jo egyezes a tudasbazisban

## Adatfolyam
- Oktatasi PDF-ek -> szoveg + renderelt oldalkepek -> AI elemzes -> ellenorzesre varo szabalyok -> jovahagyott tudasbazis.
- Felhasznaloi fotok -> AI felismeres -> strukturalt szem- es styling jellemzok -> tudasbazis kereses -> styling ajanlasok.
- Styling ajanlas -> lashmap adat -> vizualis kirajzolas -> szerkesztes -> mentes vendeghez.
- Vendegprofil -> fotok, elemzesek, lashmapek, jegyzetek es valasztasok.
- Elofizetes -> jogosultsagok -> modulok es funkciok elerhetosege.

## Hibakezeles
- Rossz foto eseten az app uj kepet ker.
- AI hiba eseten a folyamat ujraprobalhato.
- Nincs talalat eseten az app sablonokat ajanl, de jelzi, hogy nincs eleg biztos szakmai egyezes.
- Elofizetesi hiba eseten a felhasznalo ertheto magyar uzenetet kap.
- Tarhelyhiba eseten a felhasznalo ne veszitsen adatot; a feltoltest ujra lehessen probalni.
- Szemelyes es vendegfotokat biztonsagosan kell kezelni, mert erzekeny adatnak szamitanak.
