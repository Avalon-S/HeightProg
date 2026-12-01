# AltiBench-FR: BD TOPO classes mapped to swissTLM3D classes

The question generator (`altibench/generate.py`) reads swissTLM3D class names. For the French tiles,
`altibench/fr/topo_layers.py` maps the BD TOPO classes to the swissTLM3D classes with the same meaning, so the answer
rules apply unchanged.

Source: IGN BD TOPO V3 (WFS layers `BDTOPO_V3:*`), Licence Ouverte Etalab 2.0.

## Building footprints (`batiment`)

First the state of the object (`etat_de_l_objet`):

| State | Mapped to |
|---|---|
| En construction | `Im Bau`: an uncertain footprint, as in Switzerland |
| En projet | not drawn (not built yet) |
| En ruine | `Ruine`: not a building, but a footprint (it still counts for the 2 m tree exclusion) |
| any other state (En service, …) | by `nature`, below |

Then the type (`nature`):

| nature | swissTLM3D class | Building |
|---|---|---|
| Indifférenciée | Gebaeude | yes |
| Industriel, agricole ou commercial | Gebaeude | yes |
| Château | Gebaeude | yes |
| Fort, blockhaus, casemate | Gebaeude | yes |
| Silo | Gebaeude | yes |
| Eglise, Religieux | Sakrales Gebaeude | yes |
| Chapelle | Kapelle | yes |
| Tour, donjon | Turm | yes |
| Serre | Treibhaus | yes |
| Tribune | Offenes Gebaeude | yes |
| Arc de triomphe, Arène ou théâtre antique, Monument, Moulin à vent, any other | `Andere` (the original name is kept) | no, but a footprint |

As in Switzerland, a building also needs a median object height of at least 2 m inside its footprint; footprints that
fail this check are uncertain footprints.

Tanks, silos and water towers of the separate layer `reservoir` are footprints of class `Lagertank` (the tank class of
swissTLM3D: a footprint, not a building); planned ones are not drawn.

## Water (`surface_hydrographique`)

| nature | Mapped to |
|---|---|
| Lac, Retenue, Plan d'eau de gravière, Plan d'eau de mine, Mare, Bassin, Réservoir-bassin, Mer, other names with "Plan d'eau" | Stehende Gewaesser (standing water) |
| Ecoulement naturel, Ecoulement canalisé, Canal, Estuaire, other names with "Ecoulement" | Fliessgewaesser (flowing water) |
| Glacier, névé, Marais and others | not water |

The sea is not part of `surface_hydrographique`. The high-water line (`limite_terre_mer` with `niveau` = Plus hautes
eaux) cuts the tile into parts; a part that touches the tile edge and has a median DTM of at most 1 m is sea and counts
as standing water, and the two-pixel-wide line itself joins the neighbouring sea.

## Bridges (excluded from trees)

The Swiss rule buffers road and rail lines that are bridges (KUNSTBAUTE) or lie above the ground (STUFE ≥ 1) by half
the nominal width plus 3 m. The French tiles use the same rule:

- `troncon_de_route` with `position_par_rapport_au_sol` > 0: buffer `largeur_de_chaussee` / 2 + 3 m; without a width,
  a 6 m road (the Swiss default for other roads);
- `troncon_de_voie_ferree` with `position_par_rapport_au_sol` > 0: buffer 5 m / 2 + 3 m (5 m per line in Switzerland);
- `construction_surfacique` with nature Pont: the polygon grown by 3 m.

## Rasterisation

As in `altibench/ch/rasterize_tlm.py`: a pixel belongs to a polygon when its centre lies inside it (even-odd rule,
inner rings are holes); the runs of every polygon are kept before any overwrite. Footprints are numbered in feature
order, and a later footprint overwrites an earlier one.

## Glaciers in the tile selection

In the keep rule of `altibench/fr/select_tiles.py` (objects ≥ 10% of the tile), pixels on a BD TOPO glacier or
permanent snow field (`surface_hydrographique` with a nature starting with Glacier) do not count as objects.
