# Dreamlashes ONE - Scope

## Attekintes
- Egymondatos osszefoglalo: elofizeteses mobilalkalmazas muszempilla szakembereknek es szalonoknak, amely foto alapjan styling ajanlasokat, egyszeru lashmapeket, sablonokat es vendeghez mentheto szakmai archivumot ad.

## Fo Funkciok
- **Fooldal / Dashboard:** innen indul minden modul.
- **AI Styling Elemzes:** teljes arc foto, szemkozeli foto es oldal/profil foto alapjan szemforma, aranyok, orbitalis melyseg, pillaallomany, stiluskarakter, figyelmeztetesek es vendegpreferenciak elemzese.
- **Szakmai Tudasbazis:** az app a projektben levo oktatasi PDF-ekbol kivonatolt es szakmailag ellenorzott szabalyokra, styling leirasokra, szemforma ajanlasokra es lashmap mintakra tamaszkodik.
- **Styling ajanlasok:** tobb ajanlott verzio, peldaul termeszetesebb, nyitottabb, cicasabb/lifting, latvanyosabb.
- **Lashmap generalas:** elso verzioban egyszeru lashmap zonakkal es hosszokkal.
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
- A felhasznalo kivalaszt egy verziot, majd lashmapet general.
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
- **Lashmap rajzolas:** az AI ne szabadkezzel rajzoljon, hanem strukturalt lashmap adatot adjon vissza, peldaul zonak, hosszak, ivek es megjegyzesek. Az app ezt stabilan, vektorosan vagy canvas alapon rajzolja be.
- **Szakmai ellenorzes:** az oktatasi anyagbol kinyert szabalyokat es sablonokat eles hasznalat elott szakembernek kell validalnia, mert a PDF-kivonatolas es a vizualis AI onmagaban tevedhet.
- **Kesobbi fejlesztes:** ha sok valodi, cimkezett vendegfoto es elkeszult styling gyulik ossze, ebbol kesobb pontosabb sajat felismero modell vagy finomhangolt osztalyozo keszulhet.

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
