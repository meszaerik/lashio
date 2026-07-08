# Styling felismero -> sablonajanlo MVP terv

## Cel
Az elso kovetkezo fejlesztesi kor celja, hogy a mar mukodo fotoelemzes es styling ajanlas utan az app ne ures vagy AI-altal szabadon osszerakott lashmap draftot adjon, hanem a sablontar elore elkeszitett lashmapjei kozul ajanljon 3-5 relevans opciot, majd a valasztott sablont vendeghez mentse szerkesztheto lashmapkent.

## Mi van mar kesz
- Fotoelemzes backend es frontend workflow.
- Szakmai review kapu: approved / corrected elemzesbol indulhat styling dontes.
- EyeShapeGuide-alapu styling ajanlas jovahagyott tudaselemekbol.
- `lashmap_templates` tabla es `/templates/lashmaps` lista endpoint.
- Mentheto `lashmaps` adatmodell zonakkal, ivekkel, hosszakkal.
- Lashmap szerkeszto es stabil SVG elonezet.
- Frontend elemzes oldalon styling ajanlas -> lashmap letrehozas -> szerkeszto megnyitasa flow.

## Mi hianyzik meg
- A bepitett lashmap sablonoknak meg nincs valodi `zones_json` mezos zonavazuk, csak leiro metaadataik vannak.
- Nincs sablonpontozas, amely elemzes + styling ajanlas alapjan rangsorolja a sablonokat.
- Nincs kulon response modell az ajanlott sablonokra: miert illik, mikor ovatos, milyen score-t kapott, milyen zonakkal indul.
- A frontend meg `lashmap-draft` endpointot hiv, amely jelenleg styling profilbol epit zonavazat, nem konkret sablont masol.
- A mentett lashmap nem tarolja strukturaltan, melyik elemzesbol es melyik sablonbol indult.

## Nincs szukseg uj fuggosegre
- Backend: a meglevo FastAPI, Pydantic es SQLite eleg.
- Frontend: a meglevo Next.js + TypeScript + `fetch` eleg.
- AI: ehhez a lepeshez nem kell uj OpenAI hivas. A sablonajanlo deterministicusan dolgozzon a mar elkeszult fotoelemzesbol, styling ajanlasbol es approved guide-okbol.

## Adatmodell modositas

### `lashmap_templates`
Hozzaadando mezok:

- `zones_json` - a sablon jobb szemre ervenyes fozonai, `LashmapZone[]` formatumban.
- `is_asymmetric` - alapbol `0`, kesobb aszimmetrikus sablonokhoz.
- `left_zones_json` - opcionalis bal szem zonavaz.
- `recommendation_tags_json` - egyszeru cimkek, peldaul `["lifting", "soft_outer", "short_inner"]`.
- `caution_tags_json` - mikor ovatos, peldaul `["downturned_outer_corner", "weak_lashes"]`.
- `avoid_tags_json` - mikor ne ajanlja, peldaul `["strong_downturned", "very_weak_outer_lashes"]`.

### `lashmaps`
Hozzaadando opcionalis nyomkovetesi mezok:

- `source_template_id`
- `source_analysis_id`

Ezek nem integracios mezok, csak belso szakmai audit: latszodjon, melyik sablonbol es elemzesbol indult a mentett lashmap.

## Backend feladatok

### 1. Sablon zonavaz
- `LashmapTemplate` modell bovites zonavaz mezokkel.
- SQLite schema migration kompatibilisen, `ALTER TABLE` ellenorzesekkel.
- Demo/built-in sablon seed frissitese: minden styling + szemforma sablon kapjon indulo zonakat.
- A seed ne toroljon felhasznaloi sajat lashmapeket.

### 2. Sablonajanlo modellek
Uj Pydantic modellek:

- `LashmapTemplateRecommendationRequest`
- `LashmapTemplateRecommendationOption`
- `LashmapTemplateRecommendationResponse`

Az opcio tartalmazza:

- `rank`
- `score`
- `template_id`
- `template_name`
- `styling_type`
- `eye_shape_type`
- `rationale`
- `guest_explanation`
- `warnings`
- `zones`
- `is_asymmetric`
- `left_zones`

### 3. Pontozasi logika
Uj modul javasolt neve: `backend/app/template_recommendations.py`.

Pontozas MVP-ben:

- pontos styling egyezes: nagy pozitiv pont;
- pontos szemforma egyezes: nagy pozitiv pont;
- EyeShapeGuide recommended styling egyezes: pozitiv pont;
- avoid styling egyezes: eros levonas vagy caution;
- fotoelemzes warning / pillaallomany / szemzug szovegek alapjan caution tag egyezes: levonas es figyelmeztetes;
- zonakkal nem rendelkezo sablon nem ajanlhato elesen;
- top 3-5 sablon visszaadasa.

Fontos: ez legyen egyszeru, olvashato scoring, nem ML modell.

### 4. API endpoint
Javasolt endpoint:

```text
POST /ai/eye-photos/analyses/{analysis_id}/lashmap-template-recommendations
```

Ez:

- ellenorzi a styling readiness kaput;
- letrehozza vagy ujrahasznalja a guide-alapu styling ajanlast;
- rangsorolja a sablontari lashmapeket;
- visszaadja a top opciokat indoklassal es zonakkal.

### 5. Sablonbol mentett lashmap
Ket egyszeru megoldas kozul az MVP-ben az egyszerubb legyen:

- a frontend az ajanlott opcio zonavazat `POST /lashmaps` endpointon menti;
- `source` erteke `template`;
- `source_template_id` es `source_analysis_id` bekerul, ha a schema mar tartalmazza;
- a mentett lashmap szerkesztobe nyilik.

Kesobb lehet kulon `POST /lashmaps/from-template` endpoint, ha tobb audit vagy jogosultsagi logika kell.

## Frontend feladatok

### 1. Elemzes oldal
- A styling kartyan a gomb szovege: `Sablonok ajanlasa`.
- A `lashmap-draft` hivas helyett az uj sablonajanlo endpoint hivasa.
- Az ajanlott sablonok listaja jelenjen meg a styling ajanlas alatt.
- Minden sablonkartyan latszodjon: nev, score/illeszkedes, miert illik, figyelmeztetes, fo zonak roviden.
- Gomb: `Sablon mentese vendeghez`.

### 2. Mentes utan
- A valasztott sablonbol `POST /api/lashmaps` hivas keszul.
- Siker utan automatikus navigacio: `/lashmaps/{id}`.
- A szerkesztoben a lashmap source `Sablon` legyen.

### 3. Sablontar
- A sablonkartya mutassa, hogy a sablon mar valodi zonavazat tartalmaz-e.
- Kesobb johet mini lashmap preview, de az MVP-ben eleg a zonak rovid lista.

## Tesztek

### Backend unit/API
- Exact styling + exact szemforma sablon legyen az elso.
- Avoid styling ne keruljon ready ajanlasba, csak caution/fallback.
- Zonak nelkuli sablon ne legyen mentheto ajanlas.
- `needs_new_photo` vagy rejected elemzes blokkolja a sablonajanlast.
- A valasztott sablonbol mentett lashmap `source=template`, es visszanyitva ugyanazokat a zonakat adja.

### Frontend manual
- Elemzes feltoltes demo vendeggel.
- Review approved vagy corrected.
- Styling ajanlas.
- Sablonajanlas.
- Sablon mentese vendeghez.
- Szerkeszto megnyilik, zonak latszanak, modositas mentheto.

## Szakmai input, ami meg kell
Az MVP technikailag el tud indulni generikus bepitett zonavazakkal, de szakmailag jobb lesz, ha legalabb 8-12 indulo sablont kezzel priorizalunk:

- styling tipus: Doll, Cat Eye, Squirrel, Wet, Lami, Anime, Fox, Eyeliner;
- szemforma: legalabb kerek, rejtett szemheju, lefele ivelo, melyen ulo, kozel ulo, tavol ulo;
- minden sablonhoz: zonak, hosszok, iv, mikor ovatos, mikor tilos/kerulendo.

Ha nincs meg kezzel minden, a fejlesztes indulhat seedelt technikai sablonokkal, de ezek `szakmai ellenorzes szukseges` jelzest kapjanak.

## Elfogadasi kriterium
Az MVP resz akkor kesz, ha egy teszt fotoelemzesbol a felhasznalo vegig tud menni ezen a lancolaton:

```text
fotoelemzes -> review -> styling ajanlas -> sablonajanlas -> sablon mentese vendeghez -> lashmap szerkeszto
```

A lashmap strukturalt adatkent tarolodik, nem kepkent, es a forrasa sablonkent kovetheto.
