# Lashio - Scope

## Attekintes
- Egymondatos osszefoglalo: a Lashio elofizeteses mobilalkalmazas muszempilla szakembereknek es szalonoknak, amely foto alapjan styling jellemzoket ismer fel, elore elkeszitett lashmap sablonokat ajanl, es vendeghez mentheto szakmai archivumot ad.

## Marka Es Domain Dontesek
- A publikus appnev: **Lashio**.
- A regisztralt domainek: `lashio.hu`, `lashio.eu`, `lashio.app`.
- A Dreamlashes ONE a korabbi munkanev / lokalis projektnev, nem a publikus appnev.
- A Dreamlashes nev a szakmai oktatasi anyagok es hattermarca jelolesere megmaradhat, amig kulon markadontes nem irja felul.

## Elso MVP Fokusz
- Az elso mukodo termekcel nem a teljes SaaS rendszer, hanem a szakmai mag bizonyitasa: fotoelemzesbol styling felismeres, ebbol sablontari lashmap ajanlas, majd a valasztott lashmap mentese vendeghez.
- A lashmap ajanlo elso korben nem szabadon general uj rajzot, hanem az elore elkeszitett es szakmailag jovahagyott sablonok kozul valaszt vagy rangsorol.
- A valasztott sablon szerkesztheto lashmap draftta alakul, amely zonakat, hosszakat, iveket es jegyzeteket tartalmaz.
- A kesz lashmap egy belso Lashio vendegprofilhoz mentheto; kesobb ez a vendeg osszekotheto kulso vendegkezelo SaaS rekorddal.

## Fo Funkciok
- **Fooldal / Dashboard:** innen indul minden modul.
- **AI Styling Elemzes:** teljes arc foto, szemkozeli foto es oldal/profil foto alapjan szemforma, aranyok, orbitalis melyseg, pillaallomany, stiluskarakter, figyelmeztetesek es vendegpreferenciak elemzese.
- **Szakmai Tudasbazis:** az app a projektben levo oktatasi PDF-ekbol kivonatolt es szakmailag ellenorzott szabalyokra, styling leirasokra, szemforma ajanlasokra es lashmap mintakra tamaszkodik.
- **Styling ajanlasok:** tobb ajanlott verzio, peldaul termeszetesebb, nyitottabb, cicasabb/lifting, latvanyosabb, minden ajanlasnal jovahagyott szakmai tudasra tamaszkodva.
- **Lashmap ajanlas sablonbol:** elso verzioban az app a Styling & Lashmap Tar elore elkeszitett lashmapjei kozul ajanl, nem teljesen uj, szabadkezes AI-rajzot keszit.
- **Lashmap Szerkeszto:** zonak, hosszok, ivek, sablonvariaciok es jegyzetek modositasa; mentes vendeghez.
- **Styling & Lashmap Tar:** elore elkeszitett sablonok styling tipus es szemforma szerint.
- **Sajat sablonok:** a felhasznalo sajat lashmapet menthet sablonkent.
- **Vendegprofilok:** alapadatok, AI elemzesek, dontesi szemforma, tobb mentett lashmap, kedvencek/valasztasok, konzultacios jegyzetek es legfeljebb kis thumbnail elonezetek; eredeti vendegfotok nem maradnak meg tartosan.
- **Styling osszehasonlito:** vendeg es szakember tobb stylingot tud egymas mellett osszehasonlitani.
- **Elofizetes / Fiok:** teljesen fizetos app, egyeni szakember es szalon/studio fiokokkal.

## Adatminimalizalas Es Fotokezeles
- Az eredeti vendegfotok csak atmeneti feldolgozasi fajlok: a rendszer a fotoelemzes utan automatikusan torli oket.
- Tartosan a strukturalt szakmai eredmeny marad: szemforma, szemjellemzok, dontesi alap, review statusz, styling ajanlas, lashmap adat, jegyzetek es szukseg eseten kis, metaadatmentes thumbnail.
- Nincs kulon "fotok megorzese" kapcsolo es nincs valaszthato foto-megorzesi ido az MVP-ben.
- Nincs kulon consent naplo az MVP-ben; a felulet rovid, ertheto adatkezelesi tajekoztatoval jelzi, hogy a fotok csak az elemzeshez kellenek es utana torlodnek.
- Vendegfoto nem hasznalhato AI trainingre, sajat modell tanitasara vagy termekfejlesztesre.
- A termek fejlesztesere csak szemelyhez nem kotheto, aggregalt vagy anonimizalt strukturalt elemzesi es lashmap adatok hasznalhatok, peldaul AI-javaslat kontra emberi javitas, styling valasztas, lashmap zona/hossz/iv mintak es ujrafoto okok.

## Hasznalati Folyamat
- A felhasznalo megnyitja az appot, es a fooldalon modult valaszt.
- AI elemzesnel teljes arc fotot, szemkozeli fotot es oldal/profil fotot tolt fel vagy keszit.
- Az app elemzi a szemformat, szemallast, pillaallomanyt, arc/stilus karaktert, ellenjavallatokat es preferenciakat.
- Az elemzesi folyamat lezarasakor az eredeti fotok torlodnek; a vendegprofilban a strukturalt elemzes es legfeljebb kis thumbnail marad.
- Az AI nem altalanos ChatGPT-tudasbol dont, hanem a strukturalt szakmai tudasbazisbol keri le az adott szemformahoz, pillaallomanyhoz es vendegpreferenciahoz illo szabalyokat.
- Tobb styling verziot ajanl, rovid szakmai indoklassal.
- A felhasznalo kivalaszt egy styling iranyt, majd az app hozzaillo lashmap sablonokat ajanl a sablontarbol.
- A felhasznalo kivalaszt egy sablont, amely szerkesztheto lashmap draftkent nyilik meg.
- A lashmap szerkesztheto: zonak, hosszok, ivek, variaciok, jegyzetek.
- A kesz lashmap vendeghez mentheto, egy vendeghez tobb verzio is tartozhat.
- A sablontarbol kulon is lehet stylingot vagy lashmapet valasztani, majd modositani es menteni.
- A styling osszehasonlitoban a vendeg konnyebben megerti es kivalasztja a kivant iranyt.

## Sablontar
- **Styling tipusok:** Doll, Cat Eye, Squirrel, Wet, Lami, Anime, Fox, Eyeliner.
- **Szemforma sablonok:** mandula szem, kerek, rejtett szemheju, melyen ulo, lefele ivelo, tavol ulo, kozel ulo, kidulledo, megereszkedett szemheju, kicsi/keskeny, aszimmetrikus szem, alacsony szemoldok. A laposabb, szabalyos/normal es kerekebb mandula csak AI-felismeresi segedjel, nem kulon szakmai szabaly- vagy sablonkategoria.
- **Sajat sablonok:** felhasznalo altal mentett lashmapek.

## Oktatasi Anyagok Es AI Dontesi Logika
- **Forrasanyagok:** `Fox&eyeliner masolata.pdf`, `Wet&KimK.pdf`, `Alap+Volume+Stylingok oktatas.pdf`.
- **Cel:** az app ne talalgasson, hanem a sajat oktatasi anyagokbol epulo szakmai szabalyok alapjan ajanljon stylingot es generaljon lashmapet.
- **Feldolgozas:** a PDF-ekbol ki kell nyerni a styling tipusokat, szemforma-jellemzoket, ajanlott/kerulendo iveket, hossz- es zonaelveket, kontraindikaciokat, valamint a lashmap mintakat.
- **Strukturalt tudas:** a kinyert anyagokat gepileg hasznalhato formatumba kell rendezni: styling kartya, szemforma szabaly, lashmap sablon, figyelmeztetes, indoklas, forrasoldal.
- **AI mukodes:** a kepfelismero resz merheto jellemzoket ad vissza, peldaul szemforma, szemallastavolsag, kulso szemzug iranya, szemhej allapota, orbitalis melyseg oldal/profil fotobol, pillairany es pillaallomany becslese. A dontesi logika ezekhez keresi ki a megfelelo szakmai szabalyokat.
- **Lashmap rajzolas:** az AI ne szabadkezzel rajzoljon. Elso korben sablonokat ajanl es indokol, kesobb pedig ha general is lashmapet, azt strukturalt adatkent adja vissza: zonak, hosszak, ivek es megjegyzesek. Az app ezt stabilan, vektorosan vagy canvas alapon rajzolja be.
- **Szakmai ellenorzes:** az oktatasi anyagbol kinyert szabalyokat es sablonokat eles hasznalat elott szakembernek kell validalnia, mert a PDF-kivonatolas es a vizualis AI onmagaban tevedhet.
- **Kesobbi fejlesztes:** a rendszer javitasa nem vendegfotok megtartasara epul. Kesobb az anonimizalt vagy aggregalt strukturalt elemzesi adatokbol lehet pontosabb dontesi szabalyokat, sablonajanlasi mintakat vagy minosegellenorzesi logikat kesziteni.

## Vendegkezelo SaaS Integracio Kesobbi Iranya
- A Lashio sajat belso vendegprofilt tart, mert a lashmapek, strukturalt elemzesek es szakmai jegyzetek a Lashio szakmai workflow reszei.
- Kesobb a belso vendegprofil osszekotheto a parhuzamosan fejlesztett vendegkezelo SaaS vendegrekordjaval.
- Az integracio tervezett modja: a Lashio oldalon tarolunk kulso rendszer azonositot, peldaul `external_client_id` es `external_source`, igy egy vendeg osszekapcsolhato, de a Lashio nem fugg indulaskor a masik rendszertol.
- A vendeg neve nem integracios azonosito. Az osszekapcsolas sorrendje kesobb: kulso vendeg ID, majd ugyanazon workspace/szalon alatt telefon, majd email; nev csak emberi ellenorzesi jel.
- A vendegkezelo SaaS adhatja a vendeg alapadatait, idopont- es kommunikacios kontextusat; a Lashio visszaadhatja az utolso styling iranyt, lashmap linket, datumot vagy szakmai osszefoglalot.
- Az elso MVP-ben nincs eles integracio: eloszor a belso vendeghez mentesnek kell stabilan mukodnie.

## Referenciak
- **Funkcio referencia:** YouCam Makeup es Canva kombinacioja.
- **Dizajn referencia:** sajat mix: fotoelemzesnel beauty-app elmeny, lashmap szerkesztesnel Canva-szeru egyszeruseg, vendegprofilnal letisztult szakmai archivum.

## Fo Kulonbsegek
- Nem altalanos filter app, hanem muszempilla-specifikus szakmai dontestamogato.
- Nem csak vizualis probalgatas, hanem indokolt styling ajanlas.
- Nem a generikus AI tudasan mulik a szakmai minoseg, hanem a sajat oktatasi anyagokra epulo ellenorzott tudasbazison.
- Segiti a vendegkommunikaciot: a vendeg erti, miert ajanlott egy styling.
- Szakemberi archivumkent is mukodik: vendegek, strukturalt elemzesek, lashmapek, jegyzetek es kis elonezetek.

## Scope-on Kivul
- Elso korben nincs teljesen halado lashmap logika minden technikai adattal.
- Nincs kulon vendeg es szakember mod; egy kozos appelmeny keszul.
- Nem altalanos szepsegapp, csak muszempilla stylingra fokuszal.
- Ingyenes/freemium modell nincs az elso uzleti verzioban.
- Nem eleg a PDF-eket nyersen betenni egy promptba; az elso verzio resze a szakmai anyag strukturalt feldolgozasa es validalasa.
- Az elso MVP-ben nincs kotelezo, eles kapcsolat a kulso vendegkezelo SaaS rendszerrel; ez integracios kovetkezo fazis.
- Az elso MVP-ben nincs eredeti vendegfoto-archivum, nincs foto-megorzesi kapcsolo, es nincs vendegfotokra epulo AI training vagy termekfejlesztes.
