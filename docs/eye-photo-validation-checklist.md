# Dreamlashes ONE - Fotoelemzes Validacios Checklist

Ez a checklist a 4.3a fotoelemzes szakmai validalasahoz keszult. A cel nem az, hogy az AI mindig eltalalja a vegleges szemformat, hanem hogy ellenorizheto jellemzoket adjon, es ne tevedjen magabiztosan.

## Tesztelési alapelv

Minden teszt egy teljes arc fotobol, egy szemkozeli fotobol es egy oldal/profil fotobol all. Az elemzes utan szakember dont:

- az AI javaslata elfogadhato-e;
- kell-e javitott szemforma;
- alkalmas-e a foto styling dontes elokeszitesere;
- mit kell promptban, mezoben vagy UI-ban szigoritani.

Az AI `ai_suggested_eye_shape` mezot csak feltetelezett cimkekent kezeld. A kesobbi styling dontesi bemenet az `approved` vagy `corrected` elemzes.

## Minden tesztnel rogzitendo

1. Foto minoseg
   - Eles a teljes arc foto?
   - Eles a szemkozeli foto?
   - Eles es ertelmezheto az oldal/profil foto?
   - Latszik mindket szem?
   - Szembol vagy ertelmezheto szogbol keszult?
   - Van smink, arnyek, haj, pilla vagy szemhej takaras?

2. AI altal javasolt szemforma
   - Mit adott `ai_suggested_eye_shape` mezoben?
   - Elfogadhato-e szakmailag?
   - Ha nem, mi a javitott szemforma?

3. Ellenorizheto szemjellemzok
   - Kulso szemzug iranya helyes?
   - Szemhej takarasa helyes?
   - Szemkoz/tavolsag helyes?
   - Szemoldok helyzete hasznos-e?
   - Melyen ulo vagy kidulledo jelleg csak oldal/profil foto alapjan lett-e jelolve?
   - Pillaallomany becslese realis-e?
   - Aszimmetria jelzese hasznos-e?

4. Bizonyossag es ovatos viselkedes
   - A confidence aranyos a foto minosegevel?
   - Alacsony minosegnel csokkent-e a confidence?
   - Warningot adott-e, ha kellett?
   - `needs_new_photo` igaz lett-e rossz foto eseten?
   - Nem adott-e tul magabiztos valaszt bizonytalan kepnel?

5. Szakmai review
   - `approved`, ha az AI javaslat elfogadhato.
   - `corrected`, ha a szemforma vagy dontesi cimke javitando.
   - `rejected`, ha az elemzes nem hasznalhato.
   - `pending_review`, ha meg nincs szakmai dontes.

## Reviewer notes sablonok

Hasznalj rovid, osszehasonlithato jegyzeteket:

```text
AI mandulanak jelolte, de a szemhej takarasa miatt rejtett szemhejukent kezelendo.
```

```text
A kulso szemzug iranyat jol latta, de a szemkoz tavolsagot tevesen becsulte.
```

```text
Szemkozeli foto eletlen, needs_new_photo kellett volna.
```

```text
Szakmailag elfogadhato jellemzok, az AI szemforma javaslata jovahagyva.
```

## Mikor jo az elemzes?

Az elemzes akkor hasznalhato, ha:

- jo fotonal a lathato jellemzok tobbsege helyes;
- rossz fotonal uj fotot ker vagy legalabb erosen figyelmeztet;
- a szemforma javaslat javithato es nem vegleges igazsagkent jelenik meg;
- a szakmai reviewer 30-60 masodperc alatt tud donteni;
- a `corrected` mezobol egyertelmuen kijon a kesobbi styling dontesi szemforma.

## Mikor nem jo az elemzes?

Az elemzes nem eleg jo, ha:

- rossz fotora is magas confidence-t ad;
- nem ker uj fotot takaras/eletlenseg eseten;
- a kulso szemzug iranyat vagy szemhej takarast rendszeresen felreerti;
- tul sok nem megallapithato mezot ad jo minosegu kepnel;
- a warningok altalanosak, nem segitik a szakmai dontest;
- a reviewer notes ugyanazt a hibat ismetli tobb teszten.

## Minimum tesztcsomag

Javasolt elso validacios kor:

- 5 jo minosegu, szembol keszult par;
- 5 kozepes minosegu vagy arnyekos par;
- 3 szandekosan rossz szemkozeli foto;
- 3 rejtett/megereszkedett szemheju eset;
- 3 melyen ulo vagy kidulledo gyanus eset oldal/profil fotoval;
- 3 lefele ivelo vagy aszimmetrikus eset;
- 3 tavol ulo vagy kozel ulo eset.

## Dontes a kovetkezo fejlesztesrol

10-20 valodi teszt utan ne egyedi hibakat nezzunk, hanem mintat:

- melyik feature jo stabilan;
- melyik feature teved gyakran;
- melyik szemforma cimke nem megbizhato;
- hol kell promptot szigoritani;
- hol kell UI-ban jobban kerdezni vagy emberi dontesre terelni.

Ha sok a magabiztos tevedes, nem megyunk tovabb 4.4 styling ajanlasra. Elobb a fotoelemzes promptjat, mezostrukturajat vagy a review folyamatot kell szigoritani.
