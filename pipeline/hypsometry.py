#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Courbe hypsometrique du lac, deduite de la bathymetrie Delft3D.

Sert de controle INDEPENDANT des surfaces mesurees par SWOT. Les deux
chaines n'ont rien en commun : l'une compte des mailles detectees en
eau par un radar, l'autre integre une surface sous un niveau donne.
Un accord entre elles est un argument solide ; un desaccord localise
la cause.

Le fond est reconstitue depuis une sortie WAVE :

    fond = wlvl - depth

ou wlvl est le niveau du scenario, lu dans le nom de fichier, et depth
la profondeur d'eau simulee. Un seul scenario suffit.

    python pipeline/hypsometry.py
    python pipeline/hypsometry.py --level -12.9

ATTENTION AU REFERENTIEL : la bathymetrie du modele est en AHD, tandis
que la WSE SWOT est en EGM2008. Comparer les deux sans appliquer
scenarios.wlvl_offset introduit un biais systematique — c'est
precisement ce que ce controle permet aussi de mettre en evidence.
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline"))

import scenario_field as sfield  # noqa: E402

OUT_FILE = ROOT / "data" / "hypsometry.json"


def fill_gaps(a):
    """Comble les trous d'un tableau de coordonnees, par interpolation.

    Delft3D ecrit des sentinelles dans les mailles inactives, que la
    lecture convertit en NaN. Or np.gradient PROPAGE ces NaN a leurs
    voisines : une seule maille inactive suffit alors a priver de son
    aire toute la bordure du lac, et la somme devient NaN. La grille
    etant continue par construction, on reconstitue les valeurs
    manquantes le long de chaque ligne puis de chaque colonne.
    """
    out = np.array(a, dtype="float64", copy=True)
    for axis in (1, 0):
        moved = np.moveaxis(out, axis, -1)
        for row in moved.reshape(-1, moved.shape[-1]):
            bad = ~np.isfinite(row)
            if not bad.any() or bad.all():
                continue
            idx = np.arange(row.size)
            row[bad] = np.interp(idx[bad], idx[~bad], row[~bad])
        out = np.moveaxis(moved, -1, axis)
    return out


def cell_areas(xv, yv):
    """Aire de chaque maille d'une grille curviligne, en m2.

    L'aire vaut le produit vectoriel des deux vecteurs tangents a la
    grille : |dP/di x dP/dj|. Sur une grille reguliere cela redonne le
    produit des pas, et le calcul reste juste sur une grille tournee ou
    etiree.

    Les coordonnees sont completees au prealable : sans cela, les
    mailles bordant une zone inactive n'auraient pas d'aire.
    """
    fx, fy = fill_gaps(xv), fill_gaps(yv)
    dxi = np.gradient(fx, axis=1)
    dyi = np.gradient(fy, axis=1)
    dxj = np.gradient(fx, axis=0)
    dyj = np.gradient(fy, axis=0)
    return np.abs(dxi * dyj - dyi * dxj)


def bed_from_wave(path, wlvl):
    """Altitude du fond et aire des mailles, depuis une sortie WAVE."""
    ds = sfield.open_dataset(path)
    try:
        depth, _, _, _ = sfield._read_2d(ds, "depth", -1, 0)
        names = list(ds.variables)
        xname, yname, xv, yv, _, _ = sfield.read_coords(ds, names,
                                                        z_shape=depth.shape)
        if xname is None:
            raise ValueError("Coordinates not found in this WAVE output.")
    finally:
        ds.close()

    wet = np.isfinite(depth) & (depth > 0) & np.isfinite(xv) & np.isfinite(yv)
    bed = np.where(wet, wlvl - depth, np.nan)
    return bed, cell_areas(xv, yv), wet


CACHE_FILE = ROOT / "data" / "bathymetry.npz"


def _wave_entry(root=None, required=True):
    """Premier scenario de l'index disposant d'une sortie WAVE.

    Avec required=False, rend None plutot que de s'arreter : l'index
    designe des fichiers du disque externe des simulations, il n'est
    pas versionne, et un appelant qui dispose deja de son cache n'a
    aucun besoin de lui.
    """
    index_path = (root or ROOT) / "data" / "scenarios.json"
    if not index_path.exists():
        if not required:
            return None
        raise SystemExit("Index absent : lancez pipeline/scenario_index.py")
    with open(index_path, "r", encoding="utf-8") as f:
        idx = json.load(f)
    if idx.get("demo"):
        raise SystemExit("Index de démonstration : relancez "
                         "pipeline/scenario_index.py")
    entry = next((s for s in idx["scenarios"]
                  if (s.get("files") or {}).get("wave")), None)
    if entry is None:
        raise SystemExit("Aucune sortie WAVE dans l'index.")
    return entry


def load_bathymetry(cache_path=None, refresh=False):
    """Fond, aires et coordonnees du modele, avec mise en cache.

    La bathymetrie ne change jamais d'une execution a l'autre, mais la
    reconstituer exige de lire une sortie WAVE sur le disque externe des
    simulations. Elle est donc ecrite une fois dans data/bathymetry.npz ;
    les executions suivantes n'ont plus besoin du disque, comme le
    fichier compact en dispense deja le tableau de bord.

    Le cache est lie au scenario source : si l'index designe un autre
    fichier WAVE, il est reconstruit.
    """
    cache_path = Path(cache_path or CACHE_FILE)

    # Lire le cache avant l'index. Il porte sa propre cle source, donc
    # il se suffit : aller d'abord chercher l'index rendait la
    # bathymetrie inaccessible partout ou le disque des simulations ne
    # l'est pas, alors que le cache est justement la pour en dispenser.
    # C'est ce qui faisait echouer le rafraichissement SWOT chaque jour
    # a l'etape Water extent, sur « Index absent », alors que
    # data/bathymetry.npz etait bien present.
    cached = None
    if cache_path.exists() and not refresh:
        with np.load(cache_path, allow_pickle=False) as npz:
            cached = {"bed": npz["bed"], "areas": npz["areas"],
                      "xv": npz["xv"], "yv": npz["yv"],
                      "source": str(npz["source"]), "cached": True}

    entry = _wave_entry(required=cached is None)
    if entry is None:
        return cached
    key = entry["key"]
    if cached is not None and cached["source"] == key:
        return cached

    path = entry["files"]["wave"]
    if not Path(path).exists():
        root = Path(path).parts[:3]
        hint = ""
        if len(root) == 3 and root[1] == "Volumes":
            hint = (f"\nLe disque « {root[2]} » est-il monté ? La bathymétrie "
                    "n'est lue qu'une fois : ensuite, le cache data/"
                    "bathymetry.npz dispense de ce disque.")
        raise SystemExit(f"Sortie WAVE introuvable : {path}{hint}")

    bed, areas, _ = bed_from_wave(path, entry["params"]["wlvl"])
    ds = sfield.open_dataset(path)
    try:
        _, _, xv, yv, _, _ = sfield.read_coords(ds, list(ds.variables),
                                                z_shape=bed.shape)
    finally:
        ds.close()

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache_path, bed=bed, areas=areas, xv=xv, yv=yv,
                        source=np.array(key))
    print(f"Bathymétrie mise en cache : {cache_path}")
    return {"bed": bed, "areas": areas, "xv": xv, "yv": yv, "source": key,
            "cached": False}


def curve(bed, areas, levels):
    """Surface et volume en fonction du niveau."""
    out = []
    flat_bed = bed[np.isfinite(bed)]
    flat_area = areas[np.isfinite(bed)]
    for h in levels:
        under = flat_bed <= h
        area = float(flat_area[under].sum())
        volume = float((flat_area[under] * (h - flat_bed[under])).sum())
        out.append({"level_m": round(float(h), 2),
                    "area_km2": round(area / 1e6, 1),
                    "volume_km3": round(volume / 1e9, 4)})
    return out


def area_at(rows, level):
    """Surface interpolee au niveau demande."""
    xs = [r["level_m"] for r in rows]
    ys = [r["area_km2"] for r in rows]
    return float(np.interp(level, xs, ys))


def build(cfg, level=None, out_path=OUT_FILE):
    bathy = load_bathymetry()
    bed, areas = bathy["bed"], bathy["areas"]
    entry = {"key": bathy["source"]}
    print(f"Bathymétrie : {entry['key']}"
          + (" (cache)" if bathy["cached"] else ""))
    n = int(np.isfinite(bed).sum())
    print(f"  {n:,} mailles en eau · fond de {np.nanmin(bed):.2f} "
          f"à {np.nanmax(bed):.2f} m")

    lo = float(np.floor(np.nanmin(bed) * 2) / 2)
    hi = float(np.ceil(np.nanmax(bed) * 2) / 2)
    levels = np.arange(lo, hi + 0.25, 0.25)
    rows = curve(bed, areas, levels)

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": entry["key"],
        "note": "Bed reconstructed as (scenario level - simulated depth); "
                "the model bathymetry is in AHD whereas SWOT levels are in "
                "EGM2008 — apply scenarios.wlvl_offset before comparing",
        "n_cells": n,
        "curve": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print(f"\nJSON écrit : {out_path} ({len(rows)} niveaux)")

    for h in (-14.0, -13.5, -13.0, -12.5, -12.0, -11.0):
        if lo <= h <= hi:
            print(f"  {h:6.1f} m -> {area_at(rows, h):8.0f} km²")

    if level is not None:
        swot = area_at(rows, level)
        print(f"\nAu niveau observé {level:.2f} m : {swot:.0f} km² attendus "
              "par l'hypsométrie du modèle.")
        print("  Comparez à la surface mesurée par SWOT : un écart marqué "
              "signale\n  soit un décalage de datum, soit une "
              "sur-détection sur croûte de sel.")
    return payload


def main():
    parser = argparse.ArgumentParser(
        description="Courbe hypsométrique depuis la bathymétrie Delft3D")
    parser.add_argument("--config", default=str(ROOT / "config.yaml"))
    parser.add_argument("--level", type=float, default=None,
                        help="Niveau observé, pour comparaison directe")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    build(cfg, level=args.level)


if __name__ == "__main__":
    main()
