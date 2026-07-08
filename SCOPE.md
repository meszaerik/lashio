# Dreamlashes ONE - Scope

## Attekintes
- Egymondatos osszefoglalo: elofizeteses mobilalkalmazas muszempilla szakembereknek es szalonoknak, amely foto alapjan styling jellemzoket ismer fel, elore elkeszitett lashmap sablonokat ajanl, es vendeghez mentheto szakmai archivumot ad.

## Elso MVP Fokusz
- Az elso mukodo termekcel nem a teljes SaaS rendszer, hanem a szakmai mag bizonyitasa: fotoelemzesbol styling felismeres, ebbol sablontari lashmap ajanlas, majd a valasztott lashmap mentese vendeghez.
- A lashmap ajanlo elso korben nem szabadon general uj rajzot, hanem az elore elkeszitett es szakmailag jovahagyott sablonok kozul valaszt vagy rangsorol.
- A valasztott sablon szerkesztheto lashmap draftta alakul, amely zonakat, hosszakat, iveket es jegyzeteket tartalmaz.
- A kesz lashmap egy belso Dreamlashes vendegprofilhoz mentheto; kesobb ez a vendeg osszekotheto kulso vendegkezelo SaaS rekorddal.

## Fo Funkciok
- **Fooldal / Dashboard:** innen indul minden modul.
- **AI Styling Elemzes:** teljes arc foto, szemkozeli foto es oldal/profil foto alapjan szemforma, aranyok, orbitalis melyseg, pillaallomany, stiluskarakter, figyelmeztetesek es vendegpreferenciak elemzese.
- **Szakmai Tudasbazis:** az app a projektben levo oktatasi PDF-ekbol kivonatolt es szakmailag ellenorzott szabalyokra, styling leirasokra, szemforma ajanlasokra es lashmap mintakra tamaszkodik.
- **Styling ajanlasok:** tobb ajanlott verzio, peldaul termeszetesebb, nyitottabb, cicasabb/lifting, latvanyosabb, minden ajanlasnal jovahagyott szakmai tudasra tamaszkodva.
- **Lashmap ajanlas sablonbol:** elso verzioban az app a Styling & Lashmap Tar elore elkeszitett lashmapjei kozul ajanl, nem teljesen uj, szabadkezes AI-rajzot keszit.
- **Lashmap Szerkeszto:** zonak, hosszok, ivek, sablonvariaciok es jegyzetek modositasa; mentes vendeghez.
- **Styling & Lashmap Tar:** elore elkeszitett sablonok styling tipus es szemforma szerint.
- **Sajat sablonok:** a felhasznalo sajat lashmapet menthet sablonkent.
- **Vendegprofilok:** alapadatok, fotok, AI elemzesek, tobb mentett lashmap, kedvencek/valasztasok, konzultacios jegyzetek.
- **Styling osszehasonlito:** vendeg es szakember tobb stylingot tud egymas mellett osszehasonlitani.
- **Elofizetes / Fiok:** teljesen fizetos app, egyeni szakember es szalon/studio fiokokkal.

## Hasznalati Folyamat
- A felhasznalo megnyitja az appot, es a fooldalon modult valaszt.
- AI elemzesnel teljes arc fotot, szemkozeli fotot es oldal/profil fotot tolt fel vagy keszit.
- Az app elemzi a szemformat, szemallast, pillaallomanyt, arc/stilus karaktert, ellenjavallatokat es preferenciakat.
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
- **Szemforma sablonok:** laposabb mandula, kerekebb mandula, kerek, rejtett szemheju, melyen ulo, lefele ivelo, tavol ulo, kozel ulo, kidulledo, megereszkedett szemheju, kicsi/keskeny, aszimmetrikus szem, alacsony szemoldok.
- **Sajat sablonok:** felhasznalo altal mentett lashmapek.

## Oktatasi Anyagok Es AI Dontesi Logika
- **Forrasanyagok:** `Fox&eyeliner masolata.pdf`, `Wet&KimK.pdf`, `Alap+Volume+Stylingok oktatas.pdf`.
- **Cel:** az app ne talalgasson, hanem a sajat oktatasi anyagokbol epulo szakmai szabalyok alapjan ajanljon stylingot es generaljon lashmapet.
- **Feldolgozas:** a PDF-ekbol ki kell nyerni a styling tipusokat, szemforma-jellemzoket, ajanlott/kerulendo iveket, hossz- es zonaelveket, kontraindikaciokat, valamint a lashmap mintakat.
- **Strukturalt tudas:** a kinyert anyagokat gepileg hasznalhato formatumba kell rendezni: styling kartya, szemforma szabaly, lashmap sablon, figyelmeztetes, indoklas, forrasoldal.
- **AI mukodes:** a kepfelismero resz merheto jellemzoket ad vissza, peldaul szemforma, szemallastavolsag, kulso szemzug iranya, szemhej allapota, orbitalis melyseg oldal/profil fotobol, pillairany es pillaallomany becslese. A dontesi logika ezekhez keresi ki a megfelelo szakmai szabalyokat.
- **Lashmap rajzolas:** az AI ne szabadkezzel rajzoljon. Elso korben sablonokat ajanl es indokol, kesobb pedig ha general is lashmapet, azt strukturalt adatkent adja vissza: zonak, hosszak, ivek es megjegyzesek. Az app ezt stabilan, vektorosan vagy canvas alapon rajzolja be.
- **Szakmai ellenorzes:** az oktatasi anyagbol kinyert szabalyokat es sablonokat eles hasznalat elott szakembernek kell validalnia, mert a PDF-kivonatolas es a vizualis AI onmagaban tevedhet.
- **Kesobbi fejlesztes:** ha sok valodi, cimkezett vendegfoto es elkeszult styling gyulik ossze, ebbol kesobb pontosabb sajat felismero modell vagy finomhangolt osztalyozo keszulhet.

## Vendegkezelo SaaS Integracio Kesobbi Iranya
- A Dreamlashes ONE sajat belso vendegprofilt tart, mert a lashmapek, fotok, elemzesek es szakmai jegyzetek a Dreamlashes szakmai workflow reszei.
- Kesobb a belso vendegprofil osszekotheto a parhuzamosan fejlesztett vendegkezelo SaaS vendegrekordjaval.
- Az integracio tervezett modja: a Dreamlashes oldalon tarolunk kulso rendszer azonositot, peldaul `external_client_id` es `external_source`, igy egy vendeg osszekapcsolhato, de a Dreamlashes nem fugg indulaskor a masik rendszertol.
- A vendeg neve nem integracios azonosito. Az osszekapcsolas sorrendje kesobb: kulso vendeg ID, majd ugyanazon workspace/szalon alatt telefon, majd email; nev csak emberi ellenorzesi jel.
- A vendegkezelo SaaS adhatja a vendeg alapadatait, idopont- es kommunikacios kontextusat; a Dreamlashes visszaadhatja az utolso styling iranyt, lashmap linket, datumot vagy szakmai osszefoglalot.
- Az elso MVP-ben nincs eles integracio: eloszor a belso vendeghez mentesnek kell stabilan mukodnie.

## Referenciak
- **Funkcio referencia:** YouCam Makeup es Canva kombinacioja.
- **Dizajn referencia:** sajat mix: fotoelemzesnel beauty-app elmeny, lashmap szerkesztesnel Canva-szeru egyszeruseg, vendegprofilnal letisztult szakmai archivum.

## Fo Kulonbsegek
- Nem altalanos filter app, hanem muszempilla-specifikus szakmai dontestamogato.
- Nem csak vizualis probalgatas, hanem indokolt styling ajanlas.
- Nem a generikus AI tudasan mulik a szakmai minoseg, hanem a sajat oktatasi anyagokra epulo ellenorzott tudasbazison.
- Segiti a vendegkommunikaciot: a vendeg erti, miert ajanlott egy styling.
- Szakemberi archivumkent is mukodik: vendegek, fotok, lashmapek, jegyzetek.

## Scope-on Kivul
- Elso korben nincs teljesen halado lashmap logika minden technikai adattal.
- Nincs kulon vendeg es szakember mod; egy kozos appelmeny keszul.
- Nem altalanos szepsegapp, csak muszempilla stylingra fokuszal.
- Ingyenes/freemium modell nincs az elso uzleti verzioban.
- Nem eleg a PDF-eket nyersen betenni egy promptba; az elso verzio resze a szakmai anyag strukturalt feldolgozasa es validalasa.
- Az elso MVP-ben nincs kotelezo, eles kapcsolat a kulso vendegkezelo SaaS rendszerrel; ez integracios kovetkezo fazis.
