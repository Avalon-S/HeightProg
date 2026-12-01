# AltiBench answer rules

Every answer is computed by `altibench/generate.py` from the reference layers only (LiDAR surface and terrain models,
the reference sky view factor and the topographic vector data); no model is involved. The same code generates
AltiBench-CH (swisstopo data) and AltiBench-FR (IGN data, with the classes of `altibench/fr/CLASS_MAP.md`).

## 1. Definitions

- **Grid**: every tile has 1000 × 1000 pixels at 1 m per pixel and covers 1 km × 1 km. Object height = DSM − DTM.
- **Buildings**: footprints of the classes Gebaeude, Hochhaus, Sakrales Gebaeude, Kapelle, Sakraler Turm, Turm,
  Offenes Gebaeude, Flugdach and Treibhaus (roofed and above ground) whose median object height inside the footprint is
  at least 2 m, so that the LiDAR confirms them. The building mask is the union of these footprints.
- **Uncertain footprints**: footprints of these classes that fail the check, and every footprint under construction
  (Im Bau). A building question does not use a region that contains any uncertain pixel.
- **Single buildings** (for counting): 4-connected components of the building mask, so buildings whose roofs touch
  count as one; components below 20 m² are ignored. Stepped buildings have one footprint per level and neighbouring
  houses in old towns overlap, so one footprint is not one building.
- **Trees**: pixels that satisfy all of the following, after which connected patches below 5 m² are removed:
  - object height above 2.5 m;
  - more than 2 m from any footprint (of any class);
  - not on a road or rail bridge. Bridges are line segments with KUNSTBAUTE Bruecke, Bruecke mit Treppe, Gedeckte
    Bruecke or Steg, or with STUFE ≥ 1, buffered by half the nominal road width plus 3 m.
- **Sky view factor (SVF)**: the reference SVF (UMEP, 153 sky patches, computed from the 1 m DSM).
- **Slope**: the DTM smoothed by a 5 × 5 mean filter, central differences, in degrees.
- **Water**: the standing and flowing water areas of the topographic data.

## 2. Regions, points and wording

- **Regions** are squares with a side drawn uniformly from 10%, 15%, 20%, 25% and 30% of the tile (100–300 m). Their
  coordinates are integer percentages, i.e. multiples of 10 pixels. The regions of one question do not overlap.
- **Points** are percentages with one decimal, i.e. exact to one pixel.
- **Question text follows Geo3DVQA**:
  - one region: `[xmin%, ymin%, xmax%, ymax%]`, followed by the coordinate note and `Region size: W×H pixels`;
  - several regions: `A: [xmin=..%, ymin=..%, xmax=..%, ymax=..%]`, followed by `Please choose from: Region A …`;
  - points: `Point (x%, y%)`;
  - orderings: `Region A, Region B, Region C`.
- **Two fixed lines in every question**: the image scale (1 km × 1 km, 1 m per pixel) and a `Definition:` line that
  states in plain words how the answer is computed.
- **Question sentence**: one of the 3–5 wordings per type in `altibench/phrasings.json`, drawn with the question's own
  random stream.
- **Margins**: points and regions of the sky view types (the whole building for best_solar_roof) keep at least 100 m
  from the tile edge, since the SVF of a tile cannot see obstacles outside it. Regions of lowest_ground,
  order_by_slope and ground_elevation contain at most 10% water, since a lake surface is not ground.

## 3. Question types

| Type | Question | Answer | How the answer is computed | Sampling condition | Correct if |
|---|---|---|---|---|---|
| mean_building_height | mean height of the buildings above the ground | number, whole m | mean object height over the building pixels of the region | buildings cover ≥ 15% of the region | error ≤ max(2 m, 20%) |
| tallest_building | height of the tallest building | number, whole m | for every footprint of ≥ 50 m² at least half inside the region, the median object height inside it; the largest of these | ≥ 3 such footprints | error ≤ max(2 m, 20%) |
| mean_tree_height | mean height of the trees | number, whole m | mean object height over the tree pixels of the region | trees cover ≥ 20% of the region | error ≤ max(2 m, 20%) |
| tree_cover | share covered by tree canopy | number, % in steps of 10 | share of tree pixels | balanced over the cover bands 0–20 / 20–40 / 40–60 / 60–100% | error ≤ 10 points |
| building_cover | share covered by buildings | number, % in steps of 10 | share of building pixels | balanced over the same four bands | error ≤ 10 points |
| most_built_up_region | region with the largest building share | choice of 4 | region with the largest building cover | lead ≥ 10 points | exact |
| building_count | number of separate buildings | number, whole | single buildings at least half inside the region | 3–40 buildings; no building 30–70% inside (no border ambiguity) | error ≤ max(1, 20%) |
| largest_building_volume | region with the largest building volume | choice of 4 | sum of object height over the building pixels (m³) | first ≥ 1.25 × second | exact |
| svf_at_point | sky view factor at a point | number, one decimal | mean SVF of the 3 × 3 window around the point | SVF std ≤ 0.05 in the 5 × 5 window; balanced over the SVF bands 0–0.2 / … / 0.8–1.0 | error ≤ 0.1 |
| most_open_sky | region with the most open sky | choice of 4 | region with the largest mean SVF | lead ≥ 0.05 | exact |
| best_solar_roof | building best suited for solar panels | choice of 4 points, one on each building | largest mean SVF over the roof (the building eroded by one pixel) | buildings ≥ 100 m², the point at the pixel farthest from the building edge; lead ≥ 0.05 | exact |
| lowest_ground | region with the lowest ground | choice of 4 | region with the lowest mean DTM | lowest ≥ 5 m below the second lowest | exact |
| order_by_slope | regions ordered from steepest to flattest | ordering of 3 | mean slope, descending | neighbours ≥ 3° apart | exact order |
| ground_elevation | mean elevation of the ground above sea level | number, steps of 10 m | mean DTM of the region | 5 tiles per area, one question each | error ≤ 10% |
| line_of_sight | can a person at one point see a person at another | yes / no | eyes 1.6 m above the ground; the DSM is sampled every 0.5 m along the sight line (2 m left out at both ends); largest clearance below −0.5 m is "Yes", above 1 m is "No", in between the pair is not used | both points on open ground (object height < 0.5 m, more than 2 m from footprints, not on water), 50–300 m apart; one "Yes" and one "No" per tile | exact |

Answers are always judged against the exact reference value; the rounding requested in the question only fixes the
answer format. The scorer is `altibench/score.py`.

## 4. Sampling and counts

- **Slots**: two questions per type and tile (one for building_cover and one for most_built_up_region), and five tiles
  per area for ground_elevation. A slot stays empty when no candidate meets its sampling condition after 3,000 draws.
- **Random streams**: every slot has its own streams, seeded by (tile, type, slot), so that a change to one type leaves
  every other question as it is.
- **Balance**: correct options are spread evenly over the positions, and line_of_sight has as many "Yes" as "No".
- **Metrics**: accuracy per type; accuracy over all questions (main metric) and the mean over types, with a 95%
  interval from a bootstrap over tiles (10,000 resamples, seed 0).

## 5. Composite types

`altibench/composite_types.py` adds four composite types that no prompt, metric note or development question contains, with the same
regions, margins and checks (one question per type and tile):

| Type | Answer | Score of a region | Sampling condition |
|---|---|---|---|
| largest_tree_volume | choice of 4 | sum of object height over the tree pixels | first ≥ 1.25 × second |
| building_minus_tree_cover | choice of 4 | building share minus tree share | lead ≥ 0.10 |
| building_tree_height_ratio | choice of 4 | mean building height / mean tree height | first ≥ 1.25 × second; buildings and trees each cover ≥ 10% |
| order_by_svf_minus_slope | ordering of 3 | mean SVF − 0.02 × mean slope (degrees), descending | neighbours ≥ 0.05 apart |
