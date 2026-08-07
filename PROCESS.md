# Lashio - Folyamat Leiras

## Attekintes
A Lashio egy mobilra optimalizalt, elofizeteses webapp muszempilla szakembereknek es szalonoknak. Fotok alapjan szemformat es styling szempontokat elemez, majd a Dreamlashes oktatasi anyagokbol epitett, jovahagyott szakmai tudasbazis alapjan styling iranyokat es elore elkeszitett lashmap sablonokat ajanl.

Az app elso korben lokalis fejlesztoi prototipuskent indul, hogy a PDF-ek es abrak mely elemzese, a styling szabalyok kinyerese es a lashmap logika szakmailag validalhato legyen. Ezutan kovetkezik a felhos, elofizeteses verzio.

## Technikai Stack
- **Backend**: Python 3.12+ es FastAPI
- **Frontend**: Next.js mobil webapp / PWA
- **AI**: OpenAI API kep- es szovegelemzessel, strukturalt valaszokkal
- **Adatbazis**: lokalis prototipusban SQLite vagy helyi PostgreSQL; eles verzioban self-hosted PostgreSQL
- **Eles hosting**: Hetzner Cloud VPS, a Vendegkezelo projekt mintajara
- **Reverse proxy**: Caddy
- **Publikus edge reteg**: Cloudflare DNS, SSL, WAF, cache es rate limit
- **Fajltarolas**: prototipusban lokalis fajlrendszer; eles verzioban VPS fajltar vagy kulon objektumtarhely az oktatasi PDF-eknek, renderelt oldalaknak, exportoknak es kis thumbnail elonezeteknek. Eredeti vendegfotot csak atmeneti feldolgozasi fajlkent tarolunk.
- **Backup**: napi adatbazis mentest es fajlmentest kell kesziteni kulso tarhelyre; havi Hetzner snapshot javasolt. Eredeti vendegfotok nem reszei a tartos backup celadatnak.
- **PDF feldolgozas**: PyMuPDF, pdfplumber, oldalrendereles kepekre, AI-alapu abraelemzes
- **Tudasbazis kereses**: prototipusban egyszeru keresheto adatbazis; kesobb vektoros kereses a nagyobb szakmai anyaghoz

## Infrastruktura Es Tarhely
Az eles rendszer a Vendegkezelo projekthez hasonlo Hetzner-felepitesre keszul:

- **Hetzner Cloud VPS** futtatja a backend szolgaltatast, a webapp kiszolgalasat es az adatbazist.
- **PostgreSQL nem publikus**, csak a backend eri el helyben vagy belso halozaton.
- **Caddy** fogadja a webes forgalmat es tovabbitja a megfelelo szolgaltatasnak.
- **Cloudflare** adja a DNS-t, HTTPS-t, WAF-ot, alap cache-t es kesobb a rate limitet.
- **Oktatasi PDF-ek, renderelt PDF-oldalak, exportok es kis thumbnail elonezetek** nem keverednek az adatbazisba, hanem fajltarban vannak, az adatbazis csak a fajlok metaadatait es eleresi utjat tarolja.
- **Vendegfotok** csak az AI elemzes idejere kerulhetnek atmeneti tarhelyre. Az elemzesi folyamat lezarasakor az eredeti teljes arc, szemkozeli es oldal/profil fotok automatikusan torlodnek.
- **Backup strategia**: napi `pg_dump` az adatbazisrol, rendszeres fajlmentes a tudastar anyagokrol, exportokrol es thumbnail elonezetekrol, havi Hetzner snapshot. Eredeti vendegfotot nem kell es nem szabad tartos backupban orizni.

A Lashio appnal a tarhely fontosabb, mint a Vendegkezelonel, de az MVP tarhelystrategia adatminimalizalasra epul. A nagy eredeti vendegfotok nem maradnak meg; tartosan az adatbazisban levo strukturalt elemzesek, lashmapek, a tudastar anyagok, renderelt PDF-oldalak, exportok es legfeljebb kis thumbnail elonezetek novelik a tarhelyet.

## Elso Mukodo Workflow
Az elso korben bizonyitando workflow:

- vendeg kivalasztasa vagy gyors belso vendeg letrehozasa;
- teljes arc, szemkozeli es oldal/profil foto feltoltese;
- AI-alapu styling jellemzok felismerese strukturalt formaban;
- eredeti feltoltott fotok automatikus torlese az elemzesi folyamat lezarasakor;
- jovahagyott szakmai tudastar alapjan styling iranyok ajanlasa;
- az ajanlott styling iranyhoz illo lashmap sablonok rangsorolasa a sablontarbol;
- valasztott sablon megnyitasa szerkesztheto lashmapkent;
- lashmap mentese a Lashio vendegprofilhoz.

Ebben a workflow-ban a sablonvalasztas az alapertelmezett. Szabad AI-lashmap generalas csak kesobbi, ellenorzott bovitmenykent johet, ha a sablontari logika mar megbizhato.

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
A felhasznalo teljes arc fotot, szemkozeli fotot es oldal/profil fotot tolt fel vagy keszit. Ezek a kepek atmeneti feldolgozasi bemenetek, nem tartos vendegkarton-mellekletek. A felulet roviden jelzi, hogy az eredeti fotok csak az elemzeshez kellenek, utana torlodnek, es nem kerulnek AI trainingbe vagy termekfejlesztesi adatba. Az AI elemzi:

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

Az elemzesi folyamat lezarasakor az eredeti feltoltott fotok torlodnek. Tartosan csak a strukturalt elemzes, a szakmai review dontes, a styling/lashmap adatok es szukseg eseten egy kis, metaadatmentes thumbnail maradnak.

### 4. Styling Ajanlas
A rendszer a felismert jellemzoket osszeveti a jovahagyott Lashio szakmai tudasbazissal. Tobb styling verziot ajanl, peldaul:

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

### 5. Lashmap Sablonajanlas
A felhasznalo kivalaszt egy stylingot. Az app ehhez nem szabadon rajzol uj lashmapet, hanem a Styling & Lashmap Tar elore elkeszitett sablonjai kozul ajanl. A rangsorolas szempontjai:

- felismert vagy szakember altal javitott szemforma;
- styling tipus;
- szemhej es szemzug irany;
- orbitalis melyseg vagy figyelmeztetes;
- pillaallomany becsult terhelhetosege;
- jovahagyott szakmai szabalyok.

Az ajanlott sablonhoz tartozik:

- miert illik a vendeghez;
- mikor kell ovatosan hasznalni;
- melyik jovahagyott szakmai szabaly tamasztja ala;
- milyen kezdeti zonakat, hosszokat es iveket tartalmaz.

### 6. Lashmap Szerkesztes
A valasztott sablon szerkesztheto lashmap draftkent nyilik meg:

- zonak
- hosszok
- ivek
- rovid megjegyzesek
- esetleges figyelmeztetesek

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
- AI elemzesek
- dontesi szemforma es review allapot
- styling ajanlasok
- mentett lashmapek
- kedvencek es valasztasok
- konzultacios jegyzetek
- allergia, erzekenyseg, preferencia vagy szakmai megjegyzes
- legfeljebb kis thumbnail elonezetek, eredeti fotok nelkul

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

- mandula szem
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

A laposabb, szabalyos/normal es kerekebb mandula az AI-felismerest segito altipus, de ugyanarra a mandula szem szakmai szabalyra es sablonlogikara fut vissza.

### 9. Vendegkezelo SaaS Integracio Kesobb
Az elso lokalis prototipusban a Lashio sajat belso vendegprofilokat hasznal. Ez szandekos, mert a styling elemzes, lashmap es szakmai jegyzet Lashio-specifikus adat.

Kesobb a parhuzamosan fejlesztett vendegkezelo SaaS integracioval:

- a vendeg alapadatai atvehetok vagy osszekapcsolhatok;
- a Lashio vendegprofil tarolhat kulso azonositot, peldaul `external_client_id`;
- a lashmapek es styling osszefoglalok linkkent vagy rovid metaadatkent visszakerulhetnek a vendegkezelo rendszerbe;
- a ket rendszer kozotti kapcsolat API-n vagy webhookon keresztul epulhet.

Az integracio nem elofeltetele az elso MVP-nek. Eloszor a belso vendeghez mentesnek, sablonajanlasnak es lashmap szerkesztesnek kell stabilan mukodnie.

### 10. Elofizetes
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
- Felhasznaloi fotok -> atmeneti feldolgozas -> AI felismeres -> strukturalt szem- es styling jellemzok -> eredeti fotok torlese -> tudasbazis kereses -> styling ajanlasok.
- Styling ajanlas -> sablontari lashmap ajanlas -> valasztott sablon masolasa szerkesztheto lashmap adatba -> vizualis kirajzolas -> szerkesztes -> mentes vendeghez.
- Vendegprofil -> strukturalt elemzesek, ajanlott sablonok, lashmapek, jegyzetek, valasztasok es legfeljebb thumbnail elonezetek.
- Termekfejlesztes -> szemelyhez nem kotheto, aggregalt vagy anonimizalt strukturalt elemzesi/lashmap adatok; vendegfoto nem hasznalhato AI trainingre vagy termekfejlesztesre.
- Kesobbi integracio -> Lashio belso vendegprofil es kulso vendegkezelo rekord osszekapcsolasa kulso azonositokkal.
- Elofizetes -> jogosultsagok -> modulok es funkciok elerhetosege.

## Hibakezeles
- Rossz foto eseten az app uj kepet ker.
- AI hiba eseten a folyamat ujraprobalhato.
- Nincs talalat eseten az app sablonokat ajanl, de jelzi, hogy nincs eleg biztos szakmai egyezes.
- Elofizetesi hiba eseten a felhasznalo ertheto magyar uzenetet kap.
- Tarhelyhiba eseten a felhasznalo ne veszitsen adatot; az atmeneti feltoltest ujra lehessen probalni.
- Szemelyes adatokat es atmeneti vendegfotokat biztonsagosan kell kezelni. Az eredeti vendegfotok az elemzesi folyamat lezarasakor torlodnek, es nem hasznalhatok AI trainingre vagy termekfejlesztesre.
