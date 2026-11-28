#!/usr/bin/env python3
"""Analyse der Original-Exporte aus nids_research.expose_study.run_expose.

Eingaben: metrics.csv, gruppen_fpr.csv, optional manifest.json.
Die Analyse ist explorativ und BEDINGT auf den einmaligen festen Flow-Pool-Split.
Es werden weder unabhaengige Netzwerkaufzeichnungen noch unabh. Flows behauptet.

Aufruf:
    python analyse_iforest.py --run-dir results/expose_runs/<UTC_RUN>
    python analyse_iforest.py --metrics X/metrics.csv --groups X/gruppen_fpr.csv --out X/auswertung
"""
from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

MAIN = "Hauptversuch_M0_kalibriert"
RECAL = "Passend_rekalibriert"
MIXTURES = ("M0", "M1", "M2", "M3")
GROUPS = ("web", "dns", "other")
WEIGHTS = {
    "M0": {"web": .60, "dns": .20, "other": .20},
    "M1": {"web": .80, "dns": .10, "other": .10},
    "M2": {"web": .40, "dns": .40, "other": .20},
    "M3": {"web": .40, "dns": .10, "other": .50},
}
KEYS = ["seed", "target_fpr", "test_mix"]
ALPHA = .05


def require_columns(frame: pd.DataFrame, expected: list[str], filename: str) -> None:
    missing = sorted(set(expected) - set(frame.columns))
    if missing:
        raise ValueError(f"{filename}: Spalten fehlen {missing}. Vorhanden: {list(frame.columns)}")


def require_unique(frame: pd.DataFrame, keys: list[str], name: str) -> None:
    duplicates = frame[frame.duplicated(keys, keep=False)]
    if not duplicates.empty:
        raise ValueError(f"{name}: doppelte Eintraege fuer {keys}:\n{duplicates[keys].head(8)}")


def holm(pvals: np.ndarray) -> np.ndarray:
    """Holm-Adjustierung mit korrekter monotoner Abschneidung."""
    p = np.asarray(pvals, dtype=float)
    out = np.full(p.shape, np.nan)
    # Fehlende/degenerierte Tests zaehlen konservativ als p=1 zur vollen Familiengroesse.
    valid = np.flatnonzero(np.isfinite(p))
    order = valid[np.argsort(p[valid])]
    running = 0.0
    for i, idx in enumerate(order):
        running = max(running, (len(p) - i) * p[idx])
        out[idx] = min(1.0, running)
    return out


def paired_stat(delta_pp: np.ndarray, label: str, rng: np.random.Generator, bootstrap: int, delta_fp: np.ndarray) -> dict:
    d = np.asarray(delta_pp, dtype=float)
    if len(d) < 2 or not np.all(np.isfinite(d)):
        raise ValueError(f"{label}: mindestens 2 endliche, gepaarte Seed-Werte erforderlich")
    n, mean, sd = len(d), float(d.mean()), float(d.std(ddof=1))
    se = sd / np.sqrt(n)
    critical = float(stats.t.ppf(1.0 - ALPHA/2, n-1))
    if sd > 0:
        t_res = stats.ttest_1samp(d, popmean=0.0)
        t_stat, p_t = float(t_res.statistic), float(t_res.pvalue)
    else:
        t_stat, p_t = np.nan, np.nan  # degenerierte Stichprobe: kein t-Modell
    delta_fp = np.asarray(delta_fp, dtype=np.int64)
    if not np.allclose(d, delta_fp / 50, rtol=0, atol=1e-10):
        raise ValueError("FP-Differenzen stimmen nicht mit PP-Differenzen überein")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=UserWarning)
        if np.all(d == 0):
            p_w = 1.0
        else:
            try:
                p_w = float(stats.wilcoxon(delta_fp, zero_method="wilcox", alternative="two-sided", method="auto").pvalue)
            except ValueError:
                p_w = np.nan
    boots = rng.choice(d, size=(bootstrap, n), replace=True).mean(axis=1)
    ci_boot = np.quantile(boots, [.025, .975])
    return {
        "label": label, "n_seeds": n,
        "mean_delta_pp": mean, "sd_delta_pp": sd, "se_delta_pp": float(se),
        "ci_t_low_pp": mean-critical*se, "ci_t_high_pp": mean+critical*se,
        "ci_boot_low_pp": float(ci_boot[0]), "ci_boot_high_pp": float(ci_boot[1]),
        "t_stat": t_stat, "p_t": p_t, "p_wilcoxon": p_w,
        "n_positive": int((d>0).sum()), "n_negative": int((d<0).sum()),
        "n_zero": int((d==0).sum()), "min_delta_pp": float(d.min()),
        "max_delta_pp": float(d.max())
    }


def plot_four(main: pd.DataFrame, differences: pd.DataFrame, recal: pd.DataFrame, out: Path) -> None:
    # Jede Abbildung hat eine eigene Figure; keine vorgetaeuschten Datenpunkte.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    targets = sorted(main.target_fpr.unique())
    for target in targets:
        fig, ax = plt.subplots(figsize=(7.5, 4.5))
        vals = [100 * main.loc[(main.target_fpr == target) & (main.test_mix == m), "test_fpr"].to_numpy() for m in MIXTURES]
        ax.boxplot(vals, showmeans=True)
        ax.set_xticks(range(1, len(MIXTURES)+1), MIXTURES)
        ax.axhline(target * 100, linestyle="--", label=f"Ziel-FPR {target:.0%}")
        ax.set(xlabel="Testmischung", ylabel="FPR (%)", title=f"FPR ueber Seeds, Ziel {target:.0%}")
        ax.legend(loc="best")
        fig.tight_layout()
        fig.savefig(out / f"abb_fpr_{int(target*100)}prozent.png", dpi=180)
        plt.close(fig)

    if not differences.empty:
        fig, ax = plt.subplots(figsize=(8, 4.5))
        positions = []
        labels = []
        data = []
        for t in targets:
            for mix in MIXTURES[1:]:
                v = differences.loc[(differences.target_fpr == t) & (differences.test_mix == mix), "delta_pp"].to_numpy()
                if len(v):
                    data.append(v); labels.append(f"{mix}\n{t:.0%}"); positions.append(len(positions) + 1)
        if data:
            ax.boxplot(data, positions=positions, showmeans=True)
            ax.set_xticks(positions, labels)
            ax.axhline(0, linestyle="--")
            ax.set(xlabel="Testmischung und Zielwert", ylabel="FPR(Mk) - FPR(M0) (PP)", title="Gepaarte Unterschiede je Seed")
            fig.tight_layout()
            fig.savefig(out / "abb_gepaarte_differenzen.png", dpi=180)
        plt.close(fig)

    if not recal.empty:
        fig, ax = plt.subplots(figsize=(9, 4.5))
        summary = recal.groupby(["target_fpr", "test_mix"], as_index=False)[["dev_before_pp", "dev_after_pp"]].mean()
        ticks = [f"{r.test_mix}\n{r.target_fpr:.0%}" for r in summary.itertuples()]
        x = np.arange(len(summary))
        ax.bar(x-.2, summary.dev_before_pp.to_numpy(), width=.4, label="Vorher: |FPR - Ziel|")
        ax.bar(x+.2, summary.dev_after_pp.to_numpy(), width=.4, label="Nachher: |FPR - Ziel|")
        ax.set_xticks(x, ticks)
        ax.set(xlabel="Mischung / Zielwert", ylabel="Mittlere absolute Abweichung (PP)", title="Rekalibrierung, paarweise verglichen")
        ax.legend()
        fig.tight_layout()
        fig.savefig(out / "abb_rekalibrierung.png", dpi=180)
        plt.close(fig)


def run(metrics_file: Path, groups_file: Path, out: Path, n_boot: int) -> None:
    m = pd.read_csv(metrics_file)
    g = pd.read_csv(groups_file)
    require_columns(m, ["seed", "experiment", "calibration_mix", "test_mix", "target_fpr", "test_fpr", "fp", "test_n", "threshold"], str(metrics_file))
    require_columns(g, ["seed", "experiment", "calibration_mix", "test_mix", "target_fpr", "group", "n", "fp", "fpr"], str(groups_file))
    if not (m.target_fpr.between(0, 1).all() and m.test_fpr.between(0, 1).all()):
        raise ValueError("target_fpr/test_fpr muessen Anteile zwischen 0 und 1 sein")
    if not set(m.test_mix).issubset(MIXTURES):
        raise ValueError(f"Unerwartete Mischungen: {set(m.test_mix) - set(MIXTURES)}")
    if not set(g.group).issubset(GROUPS):
        raise ValueError(f"Unerwartete Gruppennamen: {set(g.group) - set(GROUPS)}")
    if (g.n <= 0).any() or (g.fp < 0).any() or (g.fp > g.n).any():
        raise ValueError("Ungueltige FP/N-Werte in gruppen_fpr.csv")
    if (m.test_n <= 0).any() or (m.fp < 0).any() or (m.fp > m.test_n).any():
        raise ValueError("Ungueltige FP/N-Werte in metrics.csv")
    require_unique(m, ["experiment", "calibration_mix", *KEYS], "metrics")
    require_unique(g, ["experiment", "calibration_mix", *KEYS, "group"], "gruppen_fpr")
    if not np.allclose(m.test_fpr.to_numpy(), (m.fp / m.test_n).to_numpy(), atol=1e-9):
        raise ValueError("metrics.csv: test_fpr != fp/test_n")
    if not np.allclose(g.fpr.to_numpy(), (g.fp / g.n).to_numpy(), atol=1e-9):
        raise ValueError("gruppen_fpr.csv: fpr != fp/n")

    main = m[(m.experiment == MAIN) & (m.calibration_mix == "M0")].copy()
    if main.empty:
        raise ValueError(f"Keine Hauptversuch-Daten mit experiment={MAIN} und calibration_mix=M0")
    require_unique(main, KEYS, "Hauptversuch")
    recal = m[m.experiment == RECAL].copy()
    if not recal.empty and (recal.calibration_mix != recal.test_mix).any():
        raise ValueError("Rekalibrierung: calibration_mix muss test_mix entsprechen")
    require_unique(recal, KEYS, "Rekalibrierung")
    main_seeds = sorted(main.seed.unique())
    if len(main_seeds) != 10:
        warnings.warn(f"Es wurden {len(main_seeds)} Seeds gefunden; PDF nennt 10. Ergebnisse nicht automatisch gleichsetzen.")
    targets = sorted(main.target_fpr.unique())
    expected = pd.MultiIndex.from_product([main_seeds, targets, MIXTURES], names=KEYS)
    actual = pd.MultiIndex.from_frame(main[KEYS])
    if len(actual) != len(expected) or not actual.is_unique or len(expected.difference(actual)):
        raise ValueError("Hauptversuch unvollstaendig: es fehlen Kombinationen aus Seed, Zielwert oder Mischung")

    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2026)
    main["fpr_pp"] = 100 * main.test_fpr
    desc = (main.groupby(["target_fpr", "test_mix"], as_index=False)
            .agg(n_seeds=("seed", "nunique"), mean_fpr_pp=("fpr_pp", "mean"),
                 sd_fpr_pp=("fpr_pp", "std"), min_fpr_pp=("fpr_pp", "min"),
                 max_fpr_pp=("fpr_pp", "max")))
    desc["delta_vs_target_pp"] = desc.mean_fpr_pp - 100 * desc.target_fpr
    desc.to_csv(out / "deskriptiv.csv", index=False)

    if not (m.test_n == 5000).all():
        raise ValueError("Diese auditierte Auswertung setzt 5000 Testflows voraus")
    base = main[main.test_mix == "M0"][["seed", "target_fpr", "fpr_pp", "fp"]].rename(columns={"fpr_pp": "fpr_m0_pp", "fp": "fp_m0"})
    diff = main[main.test_mix != "M0"].merge(base, on=["seed", "target_fpr"], how="left", validate="many_to_one")
    if diff.fpr_m0_pp.isna().any():
        raise ValueError("Fehlende M0-Paarung fuer M1/M2/M3")
    diff["delta_pp"] = diff.fpr_pp - diff.fpr_m0_pp
    diff["delta_fp"] = diff.fp - diff.fp_m0
    diff[["seed", "target_fpr", "test_mix", "fpr_m0_pp", "fpr_pp", "delta_pp"]].to_csv(out / "gepaarte_rohwerte.csv", index=False)
    pairs = []
    for (t, mix), sub in diff.groupby(["target_fpr", "test_mix"], sort=True):
        s = paired_stat(sub.sort_values("seed").delta_pp.to_numpy(), f"{mix}-M0 @ {t:.0%}", rng, n_boot, sub.sort_values("seed").delta_fp.to_numpy())
        pairs.append({"target_fpr": t, "test_mix": mix, **s})
    pair_df = pd.DataFrame(pairs)
    pair_df["p_t_holm_6"] = holm(pair_df.p_t.to_numpy())
    pair_df["p_wilcoxon_holm_6"] = holm(pair_df.p_wilcoxon.to_numpy())
    pair_df.to_csv(out / "gepaarte_vergleiche.csv", index=False)

    # Rekalibrierung steht in ZUSÄTZLICHEN ZEILEN, nicht in einer fpr_recal-Spalte!
    joined = main[main.test_mix != "M0"].merge(
        recal[["seed", "target_fpr", "test_mix", "test_fpr", "fp", "test_n"]].rename(
            columns={"test_fpr": "recal_fpr", "fp": "recal_fp", "test_n": "recal_n"}),
        on=KEYS, how="left", validate="one_to_one")
    full_recal = len(recal) > 0 and not joined.recal_fpr.isna().any()
    if not full_recal:
        warnings.warn("Rekalibrierung nicht vollstaendig vorhanden. Keine Vorher/Nachher-Inferenz erstellt.")
        recal_seed = pd.DataFrame()
        recal_stats = pd.DataFrame()
    else:
        if (joined.test_n != joined.recal_n).any():
            raise ValueError("Rekalibrierung hat abweichende Testgroessen")
        recal_seed = joined[["seed", "target_fpr", "test_mix", "test_fpr", "recal_fpr"]].copy()
        recal_seed["dev_before_pp"] = 100 * abs(recal_seed.test_fpr - recal_seed.target_fpr)
        recal_seed["dev_after_pp"] = 100 * abs(recal_seed.recal_fpr - recal_seed.target_fpr)
        recal_seed["improvement_pp"] = recal_seed.dev_before_pp - recal_seed.dev_after_pp
        target_fp = np.rint(joined.target_fpr * joined.test_n).astype(int)
        if not np.allclose(target_fp, joined.target_fpr * joined.test_n):
            raise ValueError("Ziel-FP nicht ganzzahlig")
        recal_seed["delta_fp"] = abs(joined.fp-target_fp) - abs(joined.recal_fp-target_fp)
        recal_seed.to_csv(out / "rekalibrierung_rohwerte.csv", index=False)
        recal_list = []
        for (t, mix), sub in recal_seed.groupby(["target_fpr", "test_mix"]):
            s = paired_stat(sub.sort_values("seed").improvement_pp.to_numpy(), f"Rekal {mix} @ {t:.0%}", rng, n_boot, sub.sort_values("seed").delta_fp.to_numpy())
            recal_list.append({"target_fpr": t, "test_mix": mix,
                               "mean_before_pp": float((100*sub.test_fpr).mean()),
                               "mean_after_pp": float((100*sub.recal_fpr).mean()),
                               "sd_before_pp": float((100*sub.test_fpr).std(ddof=1)),
                               "sd_after_pp": float((100*sub.recal_fpr).std(ddof=1)),
                               **s})
        recal_stats = pd.DataFrame(recal_list)
        recal_stats["p_t_holm_6"] = holm(recal_stats.p_t.to_numpy())
        recal_stats["p_wilcoxon_holm_6"] = holm(recal_stats.p_wilcoxon.to_numpy())
        recal_stats.to_csv(out / "rekalibrierung_vergleiche.csv", index=False)

    # Konsistenzprüfung pro Seed/Mischung/Ziel/Experiment; Summe Gruppen-FP = Gesamt-FP.
    grouped = (g.groupby(["experiment", "calibration_mix", *KEYS], as_index=False)
               .agg(fp_groups=("fp", "sum"), n_groups=("n", "sum"), group_count=("group", "nunique")))
    match = m.merge(grouped, on=["experiment", "calibration_mix", *KEYS], how="left", validate="one_to_one")
    if match.fp_groups.isna().any() or (match.group_count != 3).any():
        raise ValueError("Gruppendaten fehlen fuer einen oder mehrere metrics-Eintraege")
    if ((match.fp != match.fp_groups) | (match.test_n != match.n_groups)).any():
        raise ValueError("Gruppen-FP/N stimmen nicht mit Gesamt-FP/N ueberein")
    # Nur Hauptversuch fuer die Gruppenbeschreibung. Keine Vermischung der Schwellen.
    gg = g[(g.experiment == MAIN) & (g.calibration_mix == "M0")].copy()
    gg["fpr_pp"] = 100 * gg.fpr
    group_summary = (gg.groupby(["target_fpr", "test_mix", "group"], as_index=False)
                     .agg(n_seeds=("seed", "nunique"), fp_sum_repeated=("fp", "sum"),
                          n_sum_repeated=("n", "sum"), fp_mean_per_seed=("fp", "mean"),
                          fp_min_per_seed=("fp", "min"), fp_max_per_seed=("fp", "max"),
                          n_per_seed=("n", "first"), mean_fpr_pp=("fpr_pp", "mean"),
                          sd_fpr_pp=("fpr_pp", "std"), min_fpr_pp=("fpr_pp", "min"),
                          max_fpr_pp=("fpr_pp", "max")))
    group_summary["rate_repeated_pp"] = 100 * group_summary.fp_sum_repeated / group_summary.n_sum_repeated
    group_summary.to_csv(out / "gruppen_zusammenfassung.csv", index=False)
    gg[["seed", "target_fpr", "test_mix", "group", "n", "fp", "fpr_pp"]].to_csv(out / "gruppen_rohwerte.csv", index=False)

    # Der gewichtete Zusammenhang innerhalb DESSELBEN Test-Samples ist eine Identität,
    # deshalb nur Integritätskontrolle, KEIN unabhängiger Modelltest.
    for _, row in grouped.iterrows():
        if row["experiment"] == MAIN:
            sub = gg[(gg.seed == row["seed"]) & (gg.target_fpr == row["target_fpr"]) & (gg.test_mix == row["test_mix"])]
            n_total = sub.n.sum()
            for _, sr in sub.iterrows():
                target_share = WEIGHTS[row["test_mix"]][sr["group"]]
                if not np.isclose(sr["n"] / n_total, target_share, atol=1/n_total):
                    raise ValueError(f"Gruppenmischung stimmt nicht fuer {row['test_mix']}")

    plot_four(main, diff, recal_seed, out)
    note = {
        "source_files": {"metrics": str(metrics_file), "gruppen_fpr": str(groups_file)},
        "original_export_schema": "nids_research.expose_study.run_expose",
        "statistical_scope": "Explorativ, bedingt auf festen poolstratifizierten Flow-Split (split_seed=2026)",
        "paired_test_unit": "Ein Seed-Lauf (gemeinsames Modell/Schwelle, verschiedene Testmischungen)",
        "sample_dependence": "Ueberlappende Testflows moeglich; dieselben festen Pools ueber Wiederholungen",
        "confidence_intervals": "95 % t-Intervalle und Bootstrap-Perzentilintervalle ueber Seed-Differenzen; keine block- oder cross-dataset-Intervalle",
        "multiple_testing": "Holm separat je Testverfahren (t/Wilcoxon) und je Familie (sechs Haupt- bzw. sechs Rekalibrierungsvergleiche)",
        "wilcoxon": "Ganzzahlige FP-Differenzen bzw. Differenzen absoluter FP-Zielabweichungen; 5000 Testflows",
        "group_counts": "FP/N ueber Wiederholungen sind wiederholte Ziehungen, nicht einzigartige Flows",
        "caution": "Keine Signifikanzbehauptung oder Datenuebertragung auf unabhaengige Netze ohne weitere Validierung",
        "num_seeds": len(main_seeds), "targets": targets, "num_bootstrap": n_boot,
        "recalibration_complete": bool(full_recal),
    }
    (out / "HINWEISE.json").write_text(json.dumps(note, indent=2, ensure_ascii=False), encoding="utf8")
    print(f"Analyse gespeichert unter: {out}")
    print("\nGepaarte Hauptvergleiche (Differenz in PP):")
    print(pair_df[["target_fpr", "test_mix", "n_seeds", "mean_delta_pp", "ci_t_low_pp", "ci_t_high_pp", "p_t", "p_t_holm_6"]].to_string(index=False))
    if full_recal:
        print("\nRekalibrierung: positive Verbesserung in PP")
        print(recal_stats[["target_fpr", "test_mix", "mean_delta_pp", "ci_t_low_pp", "ci_t_high_pp", "p_t_holm_6"]].to_string(index=False))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir", type=Path, default=None)
    p.add_argument("--metrics", type=Path, default=None)
    p.add_argument("--groups", type=Path, default=None)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--bootstrap", type=int, default=10000)
    args = p.parse_args()
    if args.run_dir is None and (args.metrics is None or args.groups is None):
        p.error("Entweder --run-dir oder --metrics UND --groups angeben")
    if args.bootstrap < 100:
        p.error("--bootstrap muss mindestens 100 sein")
    m = args.metrics or args.run_dir / "metrics.csv"
    g = args.groups or args.run_dir / "gruppen_fpr.csv"
    o = args.out or (args.run_dir or m.parent) / "auswertung"
    run(m, g, o, args.bootstrap)


if __name__ == "__main__":
    main()
