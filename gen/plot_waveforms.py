"""Parse HSPICE .lis files and generate waveform PNG figures for the report.

Usage (run from project root):
    python3 gen/plot_waveforms.py

Outputs one PNG per testbench into sim/plots/:
    wave_input_buffer.png
    wave_array.png
    wave_column_block.png
    wave_row_block.png
    wave_control.png
    wave_replica.png
"""

import os
import re
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

ROOT     = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM_DIR  = os.path.join(ROOT, "sim")
PLOT_DIR = os.path.join(SIM_DIR, "plots")

os.makedirs(PLOT_DIR, exist_ok=True)

# --------------------------------------------------------------------------
# HSPICE number format parser
# --------------------------------------------------------------------------
# HSPICE prints numbers with SI suffixes: 1.00000p = 1e-12, 700.0000m = 0.7, etc.

_SI = {'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6,
       'm': 1e-3,  'k': 1e3,   'g': 1e9}

def _parse(s):
    s = s.strip()
    if not s or s in ('.', ''):
        return 0.0
    if s.lower().endswith('meg'):
        return float(s[:-3]) * 1e6
    if s[-1].lower() in _SI:
        return float(s[:-1]) * _SI[s[-1].lower()]
    return float(s)


# --------------------------------------------------------------------------
# .lis parser
# --------------------------------------------------------------------------

def parse_lis(path):
    """Return (time_array, {signal: array}) from all .print tran tables in a .lis.

    HSPICE .print output format per block:
        ****** transient analysis tnom= ... ******
        x
        <blank>
         time         voltage    voltage  ...    <- type header (skip)
                      in         out      ...    <- signal names (whitespace split)
            0.          0.       131.0143n       <- data rows (whitespace split)
            1.00000p  ...
        <blank line ends block>

    Multiple .print statements produce independent blocks; all are merged
    by appending their signals (time column is identical across blocks).
    """
    with open(path, 'r', errors='replace') as f:
        lines = f.readlines()

    # Find every type-header line ("  time    voltage   voltage ...").
    # This catches both primary blocks (after "****** transient analysis")
    # and HSPICE continuation blocks that share the same header pattern
    # but do NOT repeat the "transient analysis" banner.
    block_starts = [i for i, l in enumerate(lines)
                    if re.match(r'\s+time\s+voltage', l, re.IGNORECASE)]

    all_cols = {}
    time_arr = None

    for start in block_starts:
        type_hdr_idx = start

        # Signal names are on the next line; whitespace-split them.
        # The time column has no label in the name line (it's just spaces),
        # so splitting gives exactly the signal names in order.
        name_line = lines[type_hdr_idx + 1] if type_hdr_idx + 1 < len(lines) else ""
        sig_names = name_line.split()   # e.g. ['in', 'out']
        if not sig_names:
            continue

        # Read data rows: each row starts with time, then one value per signal.
        # Stop at the first blank line after data has started.
        rows = []
        for i in range(type_hdr_idx + 2, len(lines)):
            raw = lines[i]
            if not raw.strip():
                if rows:
                    break
                continue
            if re.match(r'\s*[-+0-9.]', raw):
                parts = raw.split()
                # first token = time, next len(sig_names) tokens = signal values
                if len(parts) >= 1 + len(sig_names):
                    try:
                        row = [_parse(p) for p in parts[:1 + len(sig_names)]]
                        rows.append(row)
                    except ValueError:
                        pass
            else:
                if rows:
                    break

        if not rows:
            continue

        arr = np.array(rows)
        t_col = arr[:, 0]

        if time_arr is None:
            time_arr = t_col

        for j, name in enumerate(sig_names):
            key = name.lower()
            if key not in all_cols:
                all_cols[key] = arr[:, j + 1]

    return time_arr, all_cols


# --------------------------------------------------------------------------
# Plot helpers
# --------------------------------------------------------------------------

COLORS = [
    "#1f77b4", "#d62728", "#2ca02c", "#ff7f0e",
    "#9467bd", "#8c564b", "#e377c2", "#17becf",
]

def make_fig(nrows, title, time_unit="ps", figsize=None):
    if figsize is None:
        figsize = (9, 1.55 * nrows + 0.8)
    fig, axes = plt.subplots(nrows, 1, figsize=figsize, sharex=True)
    if nrows == 1:
        axes = [axes]
    fig.suptitle(title, fontsize=11, fontweight="bold", y=1.01)
    axes[-1].set_xlabel(f"Time ({time_unit})", fontsize=9)
    return fig, axes


def plot_signal(ax, t, v, label, color, ylim=None, vdd=0.7):
    ax.plot(t, v, color=color, linewidth=1.1)
    ax.set_ylabel(label, fontsize=8, rotation=0, labelpad=54,
                  va="center", ha="right")
    lo = ylim[0] if ylim else min(-0.05, np.nanmin(v) - 0.02)
    hi = ylim[1] if ylim else max(vdd + 0.05, np.nanmax(v) + 0.02)
    ax.set_ylim(lo, hi)
    ax.yaxis.set_major_locator(ticker.MaxNLocator(3))
    ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.2f"))
    ax.tick_params(axis="both", labelsize=7)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.axhline(vdd / 2, color="gray", linewidth=0.5, linestyle="--", alpha=0.35)


def finish_fig(fig, path):
    plt.tight_layout(rect=[0.13, 0, 1, 1])
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  saved {os.path.relpath(path, ROOT)}")


def _get(cols, *keys):
    """Try multiple key variants and return the first match."""
    for k in keys:
        if k in cols:
            return cols[k]
    return None


# --------------------------------------------------------------------------
# Per-TB figure generators
# --------------------------------------------------------------------------

def plot_input_buffer(lis_path, out_path):
    t, cols = parse_lis(lis_path)
    if t is None:
        print("  SKIP tb_input_buffer: no .print data"); return

    t_plot = t * 1e12   # -> ps
    VDD = 0.7

    rows = [
        ("in",  "IN",  COLORS[0]),
        ("out", "OUT", COLORS[1]),
    ]
    fig, axes = make_fig(len(rows), "Task 0 — Input Buffer (50 ps edges)")
    for ax, (key, label, color) in zip(axes, rows):
        v = _get(cols, key, f"v({key})")
        if v is not None:
            plot_signal(ax, t_plot, v, label, color, ylim=(-0.05, VDD + 0.05))
    finish_fig(fig, out_path)


def plot_array(lis_path, out_path):
    t, cols = parse_lis(lis_path)
    if t is None:
        print("  SKIP tb_array: no .print data"); return

    t_plot = t * 1e12   # -> ps
    VDD = 0.7

    rows = [
        ("wl0",  "WL0\n(selected)",     COLORS[0]),
        ("bl0",  "BL0\n(cell-0=0)",     COLORS[1]),
        ("blb0", "BLb0",                COLORS[2]),
        ("bl1",  "BL1\n(cell-1=1)",     COLORS[3]),
        ("blb1", "BLb1",                COLORS[4]),
        ("bl2",  "BL2\n(non-disturb)",  COLORS[5]),
    ]
    fig, axes = make_fig(len(rows), "Task A — 6T Bitcell Array: Read & Non-Disturb (1 ns)")
    for ax, (key, label, color) in zip(axes, rows):
        v = _get(cols, key, f"v({key})")
        if v is not None:
            plot_signal(ax, t_plot, v, label, color, ylim=(-0.05, VDD + 0.05))
    finish_fig(fig, out_path)


def plot_column_block(lis_path, out_path):
    t, cols = parse_lis(lis_path)
    if t is None:
        print("  SKIP tb_column_block: no .print data"); return

    t_plot = t * 1e12   # -> ps
    VDD = 0.7

    # HSPICE lowercases hierarchical names; try variants
    sout_key = next((k for k in cols if "sout0" in k), None)
    q0_key   = next((k for k in cols if k in ("q0", "v(q0)")), None)

    rows = [
        ("pcb",     "PCB\n(precharge bar)", COLORS[0]),
        ("sae",     "SAE\n(sense amp en)",  COLORS[1]),
        ("clk_lat", "CLK_LAT",              COLORS[2]),
        ("wr_en",   "WR_EN",                COLORS[3]),
        ("bl0",     "BL0",                  COLORS[4]),
        ("blb0",    "BLb0",                 COLORS[5]),
    ]
    if sout_key:
        rows.append((sout_key, "SOUT0\n(SA out)", COLORS[6]))
    if q0_key:
        rows.append((q0_key, "Q0\n(data out)", COLORS[7]))

    fig, axes = make_fig(len(rows),
                          "Task B — Column Block: Read → Recharge → Write (1.5 ns)",
                          figsize=(9, 1.4 * len(rows) + 0.8))
    for ax, (key, label, color) in zip(axes, rows):
        v = _get(cols, key, f"v({key})")
        if v is not None:
            plot_signal(ax, t_plot, v, label, color, ylim=(-0.05, VDD + 0.05))
        else:
            ax.text(0.5, 0.5, f"'{key}' not in .lis", transform=ax.transAxes,
                    ha="center", va="center", fontsize=7, color="red")
    # Phase boundaries
    for ax in axes:
        ax.axvline(700, color="gray", lw=0.8, ls="--", alpha=0.5)
        ax.axvline(1000, color="gray", lw=0.8, ls="--", alpha=0.5)
    axes[0].text(350,  VDD * 0.82, "READ",      ha="center", fontsize=7, color="dimgray")
    axes[0].text(850,  VDD * 0.82, "RECHARGE",  ha="center", fontsize=7, color="dimgray")
    axes[0].text(1250, VDD * 0.82, "WRITE",     ha="center", fontsize=7, color="dimgray")
    finish_fig(fig, out_path)


def plot_row_block(lis_path, out_path):
    t, cols = parse_lis(lis_path)
    if t is None:
        print("  SKIP tb_row_block: no .print data"); return

    t_plot = t * 1e9   # -> ns
    VDD = 0.7

    rows = [
        ("en",   "EN",   COLORS[0]),
        ("wl0",  "WL0",  COLORS[1]),
        ("wl1",  "WL1",  COLORS[2]),
        ("wl63", "WL63", COLORS[3]),
    ]
    fig, axes = make_fig(len(rows),
                          "Task C — Row Decoder: Address Decode (4 × 1 ns cycles)",
                          time_unit="ns")
    for ax, (key, label, color) in zip(axes, rows):
        v = _get(cols, key, f"v({key})")
        if v is not None:
            plot_signal(ax, t_plot, v, label, color, ylim=(-0.05, VDD + 0.05))
    for ax in axes:
        for cyc_ns in [1, 2, 3]:
            ax.axvline(cyc_ns, color="gray", lw=0.8, ls="--", alpha=0.5)
    for i, lbl in enumerate(["addr=0", "addr=1", "addr=63", "EN=0"]):
        axes[0].text(i + 0.5, VDD * 0.85, lbl, ha="center", fontsize=7, color="dimgray")
    finish_fig(fig, out_path)


def plot_control(lis_path, out_path):
    t, cols = parse_lis(lis_path)
    if t is None:
        print("  SKIP tb_control: no .print data"); return

    t_plot = t * 1e9   # -> ns
    VDD = 0.7

    rows = [
        ("clk",     "CLK",     COLORS[0]),
        ("pcb",     "PCB",     COLORS[1]),
        ("en",      "EN",      COLORS[2]),
        ("sae",     "SAE",     COLORS[3]),
        ("wr_en",   "WR_EN",   COLORS[4]),
        ("clk_lat", "CLK_LAT", COLORS[5]),
    ]
    fig, axes = make_fig(len(rows),
                          "Task D — Control Block: Timing Chain (4 × 1 ns cycles)",
                          time_unit="ns")
    for ax, (key, label, color) in zip(axes, rows):
        v = _get(cols, key, f"v({key})")
        if v is not None:
            plot_signal(ax, t_plot, v, label, color, ylim=(-0.05, VDD + 0.05))
    for ax in axes:
        for cyc_ns in [1, 2, 3]:
            ax.axvline(cyc_ns, color="gray", lw=0.8, ls="--", alpha=0.5)
    for i, lbl in enumerate(["READ", "READ", "WRITE", "DISABLED"]):
        axes[0].text(i + 0.5, VDD * 0.85, lbl, ha="center", fontsize=7, color="dimgray")
    finish_fig(fig, out_path)


def plot_replica(lis_path, out_path):
    t, cols = parse_lis(lis_path)
    if t is None:
        print("  SKIP tb_replica: no .print data"); return

    t_plot = t * 1e9   # -> ns
    VDD = 0.7

    rows = [
        ("wl_rep",  "WL_REP",  COLORS[0]),
        ("bl_rep1", "BL_REP1", COLORS[1]),
        ("done1",   "DONE1",   COLORS[2]),
        ("clk",     "CLK",     COLORS[3]),
        ("en",      "EN",      COLORS[4]),
        ("sae",     "SAE",     COLORS[5]),
        ("wr_en",   "WR_EN",   COLORS[6]),
    ]
    fig, axes = make_fig(len(rows),
                          "Task E — Replica Column + Control Integration (5 ns)",
                          time_unit="ns", figsize=(9, 1.35 * len(rows) + 0.8))
    for ax, (key, label, color) in zip(axes, rows):
        v = _get(cols, key, f"v({key})")
        if v is not None:
            plot_signal(ax, t_plot, v, label, color, ylim=(-0.05, VDD + 0.05))
        else:
            ax.text(0.5, 0.5, f"'{key}' not in .lis", transform=ax.transAxes,
                    ha="center", va="center", fontsize=7, color="red")
    for ax in axes:
        ax.axvline(1.0, color="navy", lw=0.9, ls="-.", alpha=0.5)
    axes[0].text(0.5, VDD * 0.85, "Part 1:\nStandalone", ha="center",
                 fontsize=7, color="navy")
    axes[0].text(3.0, VDD * 0.85, "Part 2: Control integration", ha="center",
                 fontsize=7, color="navy")
    finish_fig(fig, out_path)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    jobs = [
        ("tb_input_buffer", plot_input_buffer, "wave_input_buffer.png"),
        ("tb_array",        plot_array,        "wave_array.png"),
        ("tb_column_block", plot_column_block, "wave_column_block.png"),
        ("tb_row_block",    plot_row_block,    "wave_row_block.png"),
        ("tb_control",      plot_control,      "wave_control.png"),
        ("tb_replica",      plot_replica,      "wave_replica.png"),
    ]

    any_missing = False
    for tb_name, _, _ in jobs:
        lis = os.path.join(SIM_DIR, f"{tb_name}.lis")
        if not os.path.exists(lis):
            print(f"  MISSING: {lis}")
            any_missing = True

    if any_missing:
        print("\nRun simulations first:  bash gen/run_sims.sh")
        return

    for tb_name, plot_fn, png_name in jobs:
        lis = os.path.join(SIM_DIR, f"{tb_name}.lis")
        out = os.path.join(PLOT_DIR, png_name)
        print(f"Plotting {tb_name} ...")
        try:
            plot_fn(lis, out)
        except Exception as e:
            import traceback
            print(f"  ERROR: {e}")
            traceback.print_exc()

    print(f"\nAll plots written to {os.path.relpath(PLOT_DIR, ROOT)}/")


if __name__ == "__main__":
    main()
