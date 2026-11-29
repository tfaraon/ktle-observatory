#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test du calcul de surface en eau (pipeline/lake_area.py).

La methode suit Rai et al. (2026). Les controles portent sur ce qui
peut fausser une serie de surfaces sans le moindre symptome :
  - bornes de fraction d'eau ;
  - filtre median : suppression du speckle sans erosion des rives ;
  - contrainte d'emprise remplacant le masque optique ;
  - sommation des scenes d'un meme passage et detection des passages
    partiels, qui se liraient sinon comme un assechement ;
  - propagation d'incertitude en somme quadratique.

Execution :  python tests/test_lake_area.py
"""

import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import lake_area as la  # noqa: E402

CELL = 100.0 * 100.0          # maille de 100 m -> 10 000 m2

# ── Bornes de fraction d'eau ─────────────────────────────────

frac = np.array([[0.0, 0.05, 0.5], [0.95, 1.0, np.nan]])
mask = la.water_mask(frac, frac_range=(0.1, None), median_size=0)
assert mask.tolist() == [[False, False, True], [True, True, False]], mask
# Une fraction de 1.0 est de l'eau libre franche : elle DOIT être retenue.
assert mask[1, 1]

# Sur le produit Raster, une borne haute à 0,99 couperait au milieu de la
# distribution de l'eau libre et en rejetterait la majeure partie, au
# hasard du bruit — d'où le tramage observé sur les cartes.
rng_f = np.random.default_rng(0)
open_water = np.clip(rng_f.normal(1.0, 0.03, (200, 200)), 0, 1.6)
kept_bounded = la.water_mask(open_water, frac_range=(0.1, 0.99),
                             median_size=0).mean()
kept_free = la.water_mask(open_water, frac_range=(0.1, None),
                          median_size=0).mean()
assert kept_bounded < 0.5, kept_bounded
assert kept_free > 0.99, kept_free

# Une borne haute reste possible pour écarter des valeurs aberrantes
absurd = np.full((40, 40), 1.8)
assert not la.water_mask(absurd, frac_range=(0.1, 1.3), median_size=0).any()
assert la.water_mask(absurd, frac_range=(0.1, None), median_size=0).all()

# Le défaut de configuration ne doit pas réintroduire la borne
assert la.DEFAULTS["water_frac_range"][1] is None

# Drapeau qualite
qual = np.array([[0, 3, 0], [1, 0, 0]])
mask_q = la.water_mask(np.full((2, 3), 0.5), qual, max_qual=1, median_size=0)
assert mask_q.tolist() == [[True, False, True], [True, True, True]]

# ── Filtre médian ────────────────────────────────────────────

# Un pixel isolé au milieu d'une zone sèche doit disparaître
speckle = np.zeros((9, 9), dtype=bool)
speckle[4, 4] = True
assert la.median_filter_mask(speckle, 5).sum() == 0, "speckle non supprimé"

# Un bloc d'eau franche doit survivre, sans être trop érodé
block = np.zeros((11, 11), dtype=bool)
block[3:8, 3:8] = True
kept = la.median_filter_mask(block, 5)
assert kept.sum() >= 9, f"bloc trop érodé : {kept.sum()} mailles"
assert kept[5, 5], "le cœur du bloc doit être conservé"

# Sans filtre, le speckle subsiste : le test précédent teste bien l'effet
assert la.median_filter_mask(speckle, 0).sum() == 1

# ── Surface ──────────────────────────────────────────────────

water_frac = np.full((10, 10), 0.8)
water_area = np.full((10, 10), CELL * 0.8)
res = la.area_from_arrays(water_area, water_frac, median_size=0)
assert res["n_cells"] == 100
assert abs(res["area_m2"] - 100 * CELL * 0.8) < 1e-6
assert res["uncert_m2"] is None

# Reconstitution à partir de la fraction quand water_area manque
res2 = la.area_from_arrays(None, water_frac, cell_area=CELL, median_size=0)
assert abs(res2["area_m2"] - res["area_m2"]) < 1e-6

# Somme quadratique des incertitudes
unc = np.full((10, 10), 30.0)
res3 = la.area_from_arrays(water_area, water_frac, uncert=unc, median_size=0)
assert abs(res3["uncert_m2"] - 30.0 * 10) < 1e-6, res3["uncert_m2"]

# Les mailles sèches ne contribuent pas
mixed_frac = np.where(np.indices((10, 10))[0] < 5, 0.8, 0.0)
mixed_area = mixed_frac * CELL
res4 = la.area_from_arrays(mixed_area, mixed_frac, median_size=0)
assert res4["n_cells"] == 50
assert abs(res4["area_m2"] - 50 * CELL * 0.8) < 1e-6

# ── Contrainte d'emprise ─────────────────────────────────────

# Emprise : un carré de 0,2° autour du lac
blon, blat = np.meshgrid(np.linspace(137.0, 137.2, 25),
                         np.linspace(-29.0, -28.8, 25))
boundary = np.column_stack([blon.ravel(), blat.ravel()])

# Granule couvrant largement au-delà
glon, glat = np.meshgrid(np.linspace(136.6, 137.6, 40),
                         np.linspace(-29.4, -28.4, 40))
inside = la.inside_boundary(glon, glat, boundary, tol_km=2.0)
assert inside.shape == glon.shape
# Seules les mailles proches du carré sont retenues
assert inside.sum() < glon.size / 2, inside.sum()
assert inside[np.argmin(np.abs(glat[:, 0] + 28.9)),
              np.argmin(np.abs(glon[0] - 137.1))], "le centre doit être inclus"
assert not inside[0, 0], "un coin éloigné doit être exclu"

# Sans emprise, aucune restriction
assert la.inside_boundary(glon, glat, None) is None

# La surface calculée dans l'emprise est inférieure à celle du granule
full = la.area_from_arrays(np.full(glon.shape, CELL),
                           np.full(glon.shape, 0.9), median_size=0)
clipped = la.area_from_arrays(np.full(glon.shape, CELL),
                              np.full(glon.shape, 0.9), inside=inside,
                              median_size=0)
assert clipped["area_m2"] < full["area_m2"]
assert clipped["n_cells"] == int(inside.sum())

# ── Assemblage des scènes ────────────────────────────────────
#
# La couverture est la part du domaine observée par un passage. Le
# dénominateur a toujours été le nombre de nœuds de la grille du
# modèle ; le numérateur, lui, comptait des mailles SWOT, bien plus
# fines. Le rapport montait jusqu'à 50 dans les données publiées, le
# drapeau « passage partiel » ne se déclenchait que deux fois sur cent
# deux, et le CSV exportait cette valeur sous l'en-tête
# coverage_fraction. Ce test passait pourtant, parce qu'il fournissait
# lui-même un numérateur et un dénominateur homogènes.

NODES = 625                         # nœuds du modèle dans l'emprise

scenes = [
    {"area_m2": 400e6, "uncert_m2": 3e6, "n_cells": 40000, "covered_cells": 300},
    {"area_m2": 510e6, "uncert_m2": 4e6, "n_cells": 51000, "covered_cells": 320},
]
combo = la.combine_scenes(scenes, boundary_cells=NODES, min_coverage=0.15)
assert abs(combo["area_km2"] - 910.0) < 1e-6, combo
# Somme quadratique : sqrt(3^2 + 4^2) = 5
assert abs(combo["uncert_km2"] - 5.0) < 1e-6, combo
assert combo["n_scenes"] == 2
assert combo["partial"] is False
assert abs(combo["coverage"] - 620 / 625) < 1e-4, combo

# Passage partiel : signalé plutôt que lu comme un assèchement
thin = [{"area_m2": 50e6, "uncert_m2": None, "n_cells": 5000,
         "covered_cells": 40}]
partial = la.combine_scenes(thin, boundary_cells=NODES, min_coverage=0.15)
assert partial["partial"] is True, partial
assert partial["uncert_km2"] is None
assert abs(partial["coverage"] - 40 / 625) < 1e-6

# Le seuil se lit des deux côtés
over = la.combine_scenes(
    [{"area_m2": 50e6, "uncert_m2": None, "n_cells": 5000, "covered_cells": 100}],
    boundary_cells=NODES, min_coverage=0.15)
assert over["partial"] is False, over

# Une couverture est une fraction. Deux passages du même jour peuvent
# voir les mêmes nœuds : leurs comptes s'ajoutent, le total non.
both = la.combine_scenes(
    [{"area_m2": 50e6, "uncert_m2": None, "n_cells": 5000, "covered_cells": 500},
     {"area_m2": 50e6, "uncert_m2": None, "n_cells": 5000, "covered_cells": 400}],
    boundary_cells=NODES, min_coverage=0.15)
assert both["coverage"] <= 1.0, both

# Sans emprise connue, aucune couverture ne peut être jugée
unknown = la.combine_scenes(thin, boundary_cells=None)
assert unknown["coverage"] is None and unknown["partial"] is False

# ── Le numérateur compte des nœuds, pas des mailles ──────────
#
# Une grille SWOT fine recouvrant quelques nœuds du modèle ne doit pas
# produire une couverture supérieure à ces nœuds : c'était tout le
# défaut.

nodes = np.column_stack([np.repeat(np.linspace(137.0, 137.2, 5), 5),
                         np.tile(np.linspace(-28.9, -28.7, 5), 5)])
fine_lon, fine_lat = np.meshgrid(np.linspace(137.0, 137.2, 60),
                                 np.linspace(-28.9, -28.7, 60))
mask, idx, ok = la.inside_boundary(fine_lon, fine_lat, nodes, with_index=True)
assert mask.shape == fine_lon.shape
matched = int(np.unique(idx[ok]).size)
assert matched <= len(nodes), (matched, len(nodes))
assert matched > 0
# Sans indices demandés, le comportement d'origine est conservé
assert la.inside_boundary(fine_lon, fine_lat, nodes).shape == fine_lon.shape
assert la.inside_boundary(fine_lon, fine_lat, None) is None
assert la.inside_boundary(fine_lon, fine_lat, None, with_index=True) == (None, None, None)

# ── Propagation d'incertitude (Eq. 10) ───────────────────────

# Les erreurs relatives se combinent en somme quadratique
assert abs(la.relative_volume_error(0.023, 0.151)
           - math.sqrt(0.023 ** 2 + 0.151 ** 2)) < 1e-12
# Ordres de grandeur de l'article : ~15 % puis ~23 %
low = la.relative_volume_error(0.023, 0.151)
high = la.relative_volume_error(0.1788, 0.151)
assert 0.14 < low < 0.16, low
assert 0.22 < high < 0.24, high
assert high > low

# ── Date extraite du nom de granule ──────────────────────────

name = ("SWOT_L2_HR_Raster_100m_UTM53J_N_x_x_x_020_394_102F_"
        "20260725T170200_20260725T170210_PID0_01.nc")
when = la.granule_datetime(name)
assert when is not None and when.strftime("%Y-%m-%d") == "2026-07-25", when
assert la.granule_datetime("readme.txt") is None

print("OK — filtres de fraction et de qualité, filtre médian, contrainte "
      "d'emprise, sommation des scènes, détection des passages partiels et "
      "propagation d'incertitude validés.")

# ══════════════════════════════════════════════════════════════
# Hygiene du repertoire de granules.
#
# Le dossier de telechargement contient des fichiers systeme macOS et,
# le cas echeant, des granules d'autres regions. Les premiers cassent
# la lecture, les seconds gonfleraient la surface s'ils n'etaient pas
# ecartes par l'emprise.
# ══════════════════════════════════════════════════════════════

import tempfile  # noqa: E402
import os  # noqa: E402

sys.path.insert(0, str(ROOT / "pipeline"))
from update_swot import list_nc_files  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    (root / "sub").mkdir()
    (root / "__MACOSX").mkdir()
    names = {
        "SWOT_L2_HR_Raster_100m_UTM53J_a.nc": True,
        "sub/SWOT_L2_HR_Raster_100m_UTM53J_b.nc": True,
        "._SWOT_L2_HR_Raster_100m_UTM53J_a.nc": False,   # AppleDouble
        "sub/._SWOT_L2_HR_Raster_100m_UTM53J_b.nc": False,
        ".hidden_100m.nc": False,
        "__MACOSX/SWOT_L2_HR_Raster_100m_c.nc": False,
        "SWOT_L2_HR_Raster_250m_d.nc": False,            # autre résolution
        "notes.txt": False,
    }
    for name in names:
        (root / name).write_bytes(b"x")

    found = {os.path.relpath(f, root) for f in list_nc_files(str(root), "100")}
    expected = {n for n, keep in names.items() if keep}
    assert found == expected, f"attendu {expected}, obtenu {found}"

    # Sans filtre de résolution, les 250 m entrent mais pas les parasites
    all_nc = {os.path.basename(f) for f in list_nc_files(str(root))}
    assert "SWOT_L2_HR_Raster_250m_d.nc" in all_nc
    assert not any(n.startswith("._") for n in all_nc)

print("OK — fichiers AppleDouble, dossiers cachés et __MACOSX écartés du "
      "listage des granules.")

# ══════════════════════════════════════════════════════════════
# Performance : rejets prealables et reprojection vectorisee.
#
# Reprojeter maille par maille coutait une quinzaine de secondes par
# granule ; sur des centaines de granules, l'essentiel du temps s'y
# passait. Ces controles garantissent que les raccourcis restent
# exacts — un rejet trop large ferait disparaitre de l'eau.
# ══════════════════════════════════════════════════════════════

sys.path.insert(0, str(ROOT / "pipeline"))
import geo as _geo  # noqa: E402

# ── Reprojection vectorisée identique à la version scalaire ──

xx, yy = np.meshgrid(np.linspace(673229, 797654, 40),
                     np.linspace(6778805, 6924813, 40))
vlon, vlat = _geo.utm_to_lonlat_array(xx, yy, 53)
worst = 0.0
for k in (0, 137, 799, xx.size - 1):
    slon, slat = _geo.utm_to_lonlat(float(xx.flat[k]), float(yy.flat[k]), 53)
    worst = max(worst, abs(slon - vlon.flat[k]), abs(slat - vlat.flat[k]))
assert worst < 1e-9, f"écart vectorisé/scalaire : {worst}"

# L'emprise doit retomber sur le lac
assert 136 < vlon.min() and vlon.max() < 139
assert -30 < vlat.min() and vlat.max() < -27

# ── Cadre de rejet ───────────────────────────────────────────

bi, bj = np.meshgrid(np.linspace(136.76, 138.06, 40),
                     np.linspace(-29.11, -27.77, 40))
lake_boundary = np.column_stack([bi.ravel(), bj.ravel()])

box53 = la.boundary_utm_bbox(lake_boundary, 53, pad=5000.0)
xmin, xmax, ymin, ymax = box53
# Le cadre doit contenir le domaine du modèle, avec sa marge
assert xmin < 673229 and xmax > 797654, box53
assert ymin < 6778805 and ymax > 6924813, box53
# ... sans être démesuré : moins de 50 km de marge au total
assert (xmax - xmin) < (797654 - 673229) + 60000, box53

# Mise en cache : le second appel doit rendre le même objet
assert la.boundary_utm_bbox(lake_boundary, 53, pad=5000.0) is box53

# Un autre fuseau projette le lac très loin : aucun granule réel n'y
# tombe, ce qui écarte les scènes d'autres régions.
box1 = la.boundary_utm_bbox(lake_boundary, 1)
assert box1[0] > 1e6 or box1[1] > 1e6, box1

# ── Découpage cohérent avec le cadre ─────────────────────────

x_axis = np.linspace(600000, 900000, 300)
y_axis = np.linspace(6700000, 7000000, 300)
kx = np.where((x_axis >= xmin) & (x_axis <= xmax))[0]
ky = np.where((y_axis >= ymin) & (y_axis <= ymax))[0]
assert kx.size and ky.size
# Le sous-bloc doit être nettement plus petit que la scène entière
assert kx.size * ky.size < 0.6 * x_axis.size * y_axis.size, (kx.size, ky.size)
# ... tout en couvrant l'intégralité du domaine du modèle
assert x_axis[kx[0]] <= 673229 and x_axis[kx[-1]] >= 797654

print("OK — reprojection vectorisée exacte, cadre de rejet couvrant le "
      "domaine sans excès, et mise en cache effective.")

# ══════════════════════════════════════════════════════════════
# Recouvrement entre passes.
#
# Les passes 394 et 435 imagent toutes deux le lac et peuvent tomber
# le meme jour. Sommer leurs surfaces comptait l'eau deux fois — un
# doublement silencieux, invisible sur la courbe.
# ══════════════════════════════════════════════════════════════

BOUNDS = (-29.2, -27.7, 136.7, 138.1)
gi, gj = np.meshgrid(np.linspace(137.0, 137.8, 120),
                     np.linspace(-29.0, -28.0, 120))
gfrac = np.full(gi.shape, 0.8)
garea = np.full(gi.shape, CELL)
gwet = gfrac > 0.1

one = la.new_accumulator(200)
la.accumulate_mask(one, gi, gj, gfrac, garea, gwet, BOUNDS)
solo, solo_cells = la.area_from_accumulator(one)

two = la.new_accumulator(200)
for _ in range(2):
    la.accumulate_mask(two, gi, gj, gfrac, garea, gwet, BOUNDS)
merged, merged_cells = la.area_from_accumulator(two)

assert abs(merged / solo - 1) < 0.02, (
    f"deux scènes identiques donnent {merged / solo:.2f}× la surface")
assert merged_cells == solo_cells
assert (two["scene"] > 1).sum() > 0, "le recouvrement doit être détecté"
assert (one["scene"] > 1).sum() == 0

# Deux scènes disjointes doivent, elles, s'additionner
left = gi < 137.4
right = ~left
sep = la.new_accumulator(200)
la.accumulate_mask(sep, gi, gj, gfrac, garea, gwet & left, BOUNDS)
la.accumulate_mask(sep, gi, gj, gfrac, garea, gwet & right, BOUNDS)
split, _ = la.area_from_accumulator(sep)
assert abs(split / solo - 1) < 0.05, (
    f"scènes disjointes : {split / solo:.2f}× au lieu de 1")
assert (sep["scene"] > 1).sum() == 0, "aucun recouvrement attendu"

# Une case vue en eau par une seule scène garde sa valeur entière
partial = la.new_accumulator(200)
la.accumulate_mask(partial, gi, gj, gfrac, garea, gwet, BOUNDS)
la.accumulate_mask(partial, gi, gj, gfrac, garea, gwet & left, BOUNDS)
mixed, _ = la.area_from_accumulator(partial)
assert abs(mixed / solo - 1) < 0.05, (
    "une scène partielle ne doit ni gonfler ni amputer la surface")

print("OK — recouvrement entre passes : plus de double comptage, "
      "scènes disjointes toujours additionnées.")

# ══════════════════════════════════════════════════════════════
# Grille du raster : isotrope, plus grossiere que la source.
#
# Une grille carree en NOMBRE de cases sur une emprise rectangulaire
# donne des mailles allongees. Le rapport entre le pas source (100 m) et
# le pas cible differe alors selon l'axe et, s'il n'est pas entier,
# certaines cases recoivent une maille source et d'autres deux : d'ou un
# moire diagonal sur la carte.
# ══════════════════════════════════════════════════════════════

BOX = (-29.04, -27.84, 136.93, 137.75)
ny_, nx_ = la.grid_shape(BOX, 300.0)

mid = math.radians((BOX[0] + BOX[1]) / 2)
height_m = (BOX[1] - BOX[0]) * 110540.0
width_m = (BOX[3] - BOX[2]) * 111320.0 * math.cos(mid)
cell_y = height_m / ny_
cell_x = width_m / nx_

# Mailles carrées à quelques pour cent près
assert abs(cell_x / cell_y - 1) < 0.05, (cell_x, cell_y)
assert 280 < cell_x < 320 and 280 < cell_y < 320, (cell_x, cell_y)

# Plus grossière que la source : chaque case reçoit plusieurs mailles
assert cell_x / 100.0 >= 2.5 and cell_y / 100.0 >= 2.5

# Une résolution plus fine donne plus de cases, et réciproquement
finer = la.grid_shape(BOX, 150.0)
assert finer[0] > ny_ and finer[1] > nx_
coarse = la.grid_shape(BOX, 600.0)
assert coarse[0] < ny_ and coarse[1] < nx_

# Plancher : une emprise minuscule ne doit pas donner une grille vide
tiny = la.grid_shape((-28.5, -28.49, 137.0, 137.01), 300.0)
assert tiny[0] >= 32 and tiny[1] >= 32

# L'accumulateur accepte une forme rectangulaire
acc_rect = la.new_accumulator((ny_, nx_))
assert acc_rect["frac"].shape == (ny_, nx_)
acc_sq = la.new_accumulator(64)
assert acc_sq["frac"].shape == (64, 64)

print("OK — grille isotrope, plus grossière que la source, sans rapport "
      "non entier générateur de moiré.")
