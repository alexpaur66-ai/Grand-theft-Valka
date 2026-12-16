# Five view references for the Anděl stop and glass corner

Links only. No image files or downloads belong in this folder. Each row of
[view-references.csv](view-references.csv) is a Wikimedia Commons file page
chosen for recognising the Plzeňská tram stop and the Zlatý Anděl glass
corner on a driver's approach from the west.

## Method and limits

The rows come from the Commons metadata list
`open-data/commons/zlaty-andel-plzenska-files.csv` (fetched 2026-12-16,
see that folder's SOURCE.md). The choice uses only the file's title,
description, date and coordinates. No image content was viewed, so nothing
here says what a picture shows beyond what its description states. The file
pages themselves were not opened for this change.

Viewpoint is the weak point. Commons has no direction field. Only the title
of row 2 gives one (toward Lidická). For all others the direction is
unknown, and the camera position is unknown. Confirm on the file page
before using a row as a view match.

## Attribution

Each file keeps the licence and author in the table. Reuse needs the
author credit, a link to the file page and the licence link, plus a note of
any changes. CC BY-SA 3.0 (row 4) also requires the same licence on adapted
material. CC BY 4.0 (rows 1 to 3) needs credit only. CC0 (row 5) needs no
credit, but the file page is still recorded. The file page is the authority
for the licence; recheck it before reuse.

## Excluded

- **Assemblageprague.jpg**: a derivative "combination from commons
  pictures", marked public domain but with unclear source images and
  licences. Do not use.
- **Smíchov, Nádražní 23, Zlatý Anděl.jpg** and **Smíchov, Zlatý Anděl,
  vstup do stanice metra Anděl.jpg**: coordinates near lat 50.038 are about
  3.7 km south of Anděl (about 50.072). Their coordinates are not used.
- Files with no direction or location in the description (for example the
  tram-portrait photographs) were ranked below the five.

Tests: `python3 -I -m unittest` from this folder
