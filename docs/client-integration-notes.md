# Lashio - Vendegkezelo integracios jegyzet

## Attekintes

A Lashio belso vendegprofilja szakmai rekord: fotoelemzesek,
lashmapek, styling dontesek es konzultacios jegyzetek tartoznak hozza. A
parhuzamosan fejlesztett vendegkezelo rendszer a szalon CRM es foglalasi
rekord forrasa.

Az MVP-ben nincs eles szinkron, de a Lashio vendegmodell mar ugy epul,
hogy kesobb osszekapcsolhato legyen a vendegkezelo rekordjaival.

## Vendegkezelo jelenlegi vendegmodellje

A vendegkezelo appban a vendegrekord fo mezoi:

- `salon_id`
- `name`
- `phone`
- `email`
- `notes`
- `discount_percent`
- `birth_date`
- `name_day`
- `gender`
- `category`
- `online_booking_blocked`
- `lash_allergy`

A foglalasi flow telefon, majd email alapjan keres meglevo vendegrekordot a
szalonon belul. Ha talalat van, ugyanazt a vendeg ID-t hasznalja tovabb; ha
nincs, uj vendeg jon letre.

## Lashio integracios dontesek

- A Lashio oldalon a `name` nem lehet egyedi azonosito. Ket azonos nevu
  vendeg teljesen valid eset.
- A stabil kulso kapcsolat mezoi: `external_source`, `external_client_id`,
  `external_salon_id`.
- A kapcsolat allapota kulon mezo: `integration_status`.
- Az utolso ismert szinkron idopontja: `last_synced_at`.
- A kesobbi automatikus parositas sorrendje:
  1. `external_source + external_client_id`
  2. azonos workspace/szalon alatt `phone`
  3. azonos workspace/szalon alatt `email`
  4. nev csak emberi ellenorzesi jel, nem automatikus azonosito

## Adathatar

A vendegkezelo marad a foglalasi es CRM alapadatok forrasa. A Lashio
nem duplikalja teljesen a CRM-et, csak annyi kontakt es integracios adatot
tarol, amennyi a szakmai lashmap workflow-hoz es a kesobbi osszekapcsolashoz
szukseges.

Eredeti vendegfoto nem megy at a vendegkezelo rendszerbe es a Lashio sem orzi
tartosan. A ket rendszer kozott kesobb is csak szakmai metaadatok, lashmap
linkek, styling osszefoglalok es szukseges azonositok mozoghatnak.
