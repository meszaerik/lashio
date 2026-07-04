# Dreamlashes ONE - Jovahagyott Tudastar Admin Checklist

Ez a checklist a kinyert tudaselemek szakmai/admin ellenorzesehez keszult. A cel nem uj szakmai igazsag kitalalasa, hanem a PDF-ekbol mar kinyert tudas rendezett, keresheto es csak emberileg jovahagyott dontesi alapra szukitese.

Ez meg nem 4.4 styling ajanlas. Ez a 4.4 dontesi alapjanak elokeszitese.

## Ellenorzesi alapelv

Minden tudaselemnel a reviewer azt donti el, hogy az elem:

- pontosan koveti-e a forras PDF tartalmat;
- eleg konkret-e ahhoz, hogy kesobb styling dontesben hasznalhato legyen;
- nem mond-e tobbet, mint amit a forrasoldal alatamaszt;
- jo tipusba kerult-e;
- tartalmaz-e forras PDF-et, oldalszamot es ellenorizheto idezetet.

Az app kesobb csak `approved` statuszu tudaselembol dolgozhat. A `pending_review`, `needs_revision` es `rejected` elemek nem lehetnek eles styling ajanlas alapjai.

## Minden tudaselemnel ellenorizendo

1. Forras es visszakereshetoseg
   - Megvan a forras PDF neve?
   - Megvan a helyes oldalszam?
   - A renderelt PDF-oldal megnyithato es olvashato?
   - A `source_quote` tenyleg azon az oldalon szerepel?
   - A tudaselem visszakeresheto az admin keresoben cim, torzs vagy idezet alapjan?

2. Tipus
   - `styling_rule`, ha styling hatasrol, formai logikarol vagy ajanlasi elvrol szol.
   - `eye_shape_rule`, ha szemforma vagy szemallasi jellemzo kezelese a lenyeg.
   - `curl_recommendation`, ha iv vagy ivvalasztasi elv a lenyeg.
   - `lashmap_pattern`, ha zonak, hosszak, map vagy konkret lashmap minta szerepel.
   - `warning`, ha kontraindikacio, ovatos hasznalat vagy kerulendo megoldas a lenyeg.

3. Szakmai tartalom
   - A cim roviden es pontosan leirja a szabaly lenyeget?
   - A torzs konkret, nem altalanos szepsegipari megfogalmazas?
   - Van benne dontesi feltetel: mikor igaz, kinek jo, mikor nem jo?
   - Nem keveredik ossze styling tipus, szemforma, iv es lashmap logika?
   - Nem allit olyat, amit a forras PDF nem mond ki vagy nem tamaszt ala?

4. Hasznalhatosag 4.4 elott
   - Egy kesobbi algoritmus el tudja donteni, mikor alkalmazza?
   - Van benne eleg konkret kulcsszo szemformara, stylingra, ivre vagy warningra?
   - Nem tul hosszu vagy tobb kulon szabaly osszekeverve?
   - Ha tobb szabaly van benne, szet kell-e bontani kulon elemekre?
   - Ha tul homalyos, `needs_revision` statuszt kapjon.

5. Biztonsag es szakmai ovatos viselkedes
   - Nem ajanl-e eros stylingot olyan esetben, ahol warning kellene?
   - Jeloli-e, ha a szabaly csak bizonyos szemformanal vagy pillairanynal igaz?
   - Nem hagy-e ki fontos ellenjavallatot?
   - Deep-set/kidulledo szemhez nem kovetkeztet-e frontalis kepbol tul magabiztosan?
   - Nem helyettesiti-e a szakmai dontest altalanos AI-szoveggel?

6. Duplikacio es utkozes
   - Van-e mar nagyon hasonlo approved elem?
   - Ha van hasonlo elem, kiegesziti vagy ellentmond neki?
   - Ugyanarra a szemformara/stylingra nincs-e ket ellentetes approved allitas?
   - Utkuzes eseten egyik elem se menjen automatikusan approved statuszba.

## Statusz dontesi szabaly

- `approved`: a forras alapjan ellenorzott, konkret, kesobb dontesi alapkent hasznalhato.
- `needs_revision`: a tartalom jo irany, de pontositas, szetbontas, idezet vagy tipus javitas kell.
- `rejected`: a kivonat hibas, forras nelkuli, felreertett vagy nem hasznalhato szakmai donteshez.
- `pending_review`: meg nem volt szakmai/admin dontes.

A statusz mentesekor a `review_notes` mezobe roviden keruljon be, hogy miert maradt approved, mit kell javitani, vagy miert lett rejected.

## Reviewer notes sablonok

Hasznalj rovid, osszehasonlithato jegyzeteket:

```text
Forrasoldal alapjan helyes, kesobbi styling dontesben hasznalhato.
```

```text
Jo irany, de ket kulon szabaly keveredik: styling hatas es warning. Szetszedendo.
```

```text
Az idezet nem tamasztja ala a cimben szereplo allitast.
```

```text
Tipus javitando: nem styling_rule, hanem curl_recommendation.
```

```text
Utkozik egy mar jovahagyott elemmel, szakmai dontes kell.
```

## Minimum 4.4 elotti admin kor

A 4.4 styling ajanlas elott legalabb ezek legyenek atnezve:

- minden `approved` elem ujraellenorzese forras PDF es oldalszam alapjan;
- minimum egy approved elem minden kotelezo tipusbol:
  - `styling_rule`
  - `eye_shape_rule`
  - `curl_recommendation`
  - `warning`
- legalabb 5-10 konkret szemforma/styling parhoz kapcsolodo szabaly;
- minden warning kulon ellenorzese;
- minden iv ajanlas kulon ellenorzese;
- duplikalt vagy ellentmondo approved elemek listazasa;
- tul altalanos elemek visszaminositese `needs_revision` statuszra;
- forras nelkuli vagy gyenge idezetu elemek visszaminositese.

## Mikor lehet tovabblepni 4.4-re?

Csak akkor, ha:

- a coverage riport szerint nincs hianyzo minimum tudastipus;
- az approved tudastar keresoben visszakereshetoek a legfontosabb szabalyok;
- minden approved elemnek van forras PDF-je es oldalszama;
- nincs ismert, feloldatlan ellentmondas az approved elemek kozott;
- a szakember elfogadja, hogy ezekbol mar keszulhet ovatos, forrashivatkozasos styling ajanlas.

Ha ezek kozul barmelyik hianyzik, nem megyunk tovabb 4.4 styling ajanlasra. Elobb a tudastar review-t kell befejezni.
