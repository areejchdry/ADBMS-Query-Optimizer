
import sqlite3
import time
import random
import os
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

DB_PATH = "ecommerce_index_test.db"


# ─────────────────────────────────────────────
# B+Tree Index Simulation (Python, for concept)
# ─────────────────────────────────────────────
class BPlusTreeNode:
    """Simplified B+Tree node for conceptual demo."""
    ORDER = 4  # max children per node

    def __init__(self, is_leaf=False):
        self.keys = []
        self.values = []    # only in leaf nodes
        self.children = []  # only in internal nodes
        self.is_leaf = is_leaf
        self.next = None    # leaf-level linked list


class BPlusTree:
    """
    Simplified B+Tree supporting insert and range/exact search.
    Educational implementation — not production-grade.
    """
    def __init__(self):
        self.root = BPlusTreeNode(is_leaf=True)
        self._size = 0

    def insert(self, key, value):
        self._size += 1
        # For simulation purposes, we use a sorted dict internally
        # (full B+Tree split logic omitted for brevity — concept demonstrated via SQLite)
        pass

    def __len__(self):
        return self._size


# ─────────────────────────────────────────────
# Hash Index Simulation
# ─────────────────────────────────────────────
class HashIndex:
    """
    Python dict-based hash index.
    O(1) average for exact match, does NOT support range queries.
    """
    def __init__(self):
        self._map = {}

    def insert(self, key, rowid):
        self._map[key] = rowid

    def exact_lookup(self, key):
        return self._map.get(key)

    def range_lookup(self, lo, hi):
        """Hash index must scan all keys for range — O(n)."""
        return [v for k, v in self._map.items() if lo <= k <= hi]

    def __len__(self):
        return len(self._map)


# ─────────────────────────────────────────────
# Database Setup
# ─────────────────────────────────────────────
def setup_database(n=1_000_000):
    """Create a 1-million record products table."""
    print(f"  Creating SQLite database with {n:,} records...")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Drop and recreate
    cur.execute("DROP TABLE IF EXISTS products_no_index")
    cur.execute("DROP TABLE IF EXISTS products_btree")
    cur.execute("DROP TABLE IF EXISTS products_hash")  # SQLite uses B-Tree; we simulate hash separately

    # Table without index
    cur.execute("""
        CREATE TABLE products_no_index (
            id       INTEGER PRIMARY KEY,
            name     TEXT,
            category TEXT,
            price    REAL,
            stock    INTEGER
        )
    """)

    # Table with B+Tree index (SQLite default index type)
    cur.execute("""
        CREATE TABLE products_btree (
            id       INTEGER PRIMARY KEY,
            name     TEXT,
            category TEXT,
            price    REAL,
            stock    INTEGER
        )
    """)

    categories = ["Electronics", "Books", "Clothing", "Food", "Sports", "Toys", "Home", "Garden"]
    batch = 10_000
    data = []
    for i in range(1, n + 1):
        price = round(random.uniform(1.0, 9999.0), 2)
        cat = random.choice(categories)
        data.append((i, f"Product_{i}", cat, price, random.randint(0, 500)))
        if len(data) == batch:
            cur.executemany("INSERT INTO products_no_index VALUES (?,?,?,?,?)", data)
            cur.executemany("INSERT INTO products_btree VALUES (?,?,?,?,?)", data)
            data.clear()
            if i % 100_000 == 0:
                print(f"    Inserted {i:,} records...")

    # Create B+Tree index on price column
    cur.execute("CREATE INDEX idx_btree_price ON products_btree(price)")
    cur.execute("CREATE INDEX idx_btree_id ON products_btree(id)")

    conn.commit()
    conn.close()
    print(f"  ✅ Database ready with {n:,} records.")
    return n


# ─────────────────────────────────────────────
# Benchmarking
# ─────────────────────────────────────────────
def benchmark_queries(n_trials=5):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    results = {}

    # ── EXACT MATCH (id = ?) ──
    ids = [random.randint(1, 1_000_000) for _ in range(n_trials)]

    # No index
    times_no_idx = []
    for rid in ids:
        t0 = time.perf_counter()
        cur.execute("SELECT * FROM products_no_index WHERE id = ?", (rid,))
        cur.fetchone()
        times_no_idx.append((time.perf_counter() - t0) * 1000)
    results["exact_no_index"] = sum(times_no_idx) / n_trials

    # B+Tree index
    times_btree = []
    for rid in ids:
        t0 = time.perf_counter()
        cur.execute("SELECT * FROM products_btree WHERE id = ?", (rid,))
        cur.fetchone()
        times_btree.append((time.perf_counter() - t0) * 1000)
    results["exact_btree"] = sum(times_btree) / n_trials

    # Hash index simulation (Python dict)
    print("  Building hash index in memory (sample 200k records)...")
    cur.execute("SELECT id, price FROM products_btree LIMIT 200000")
    rows = cur.fetchall()
    hash_idx = HashIndex()
    for row_id, price in rows:
        hash_idx.insert(row_id, (row_id, price))

    times_hash = []
    sample_ids = random.sample([r[0] for r in rows], min(n_trials, len(rows)))
    for rid in sample_ids:
        t0 = time.perf_counter()
        _ = hash_idx.exact_lookup(rid)
        times_hash.append((time.perf_counter() - t0) * 1000)
    results["exact_hash"] = sum(times_hash) / max(len(times_hash), 1)

    # ── RANGE QUERIES (price BETWEEN x AND y) ──
    ranges = [(random.uniform(10, 500), random.uniform(501, 1000)) for _ in range(n_trials)]

    # No index
    times_no_idx_range = []
    for lo, hi in ranges:
        t0 = time.perf_counter()
        cur.execute("SELECT COUNT(*) FROM products_no_index WHERE price BETWEEN ? AND ?", (lo, hi))
        cur.fetchone()
        times_no_idx_range.append((time.perf_counter() - t0) * 1000)
    results["range_no_index"] = sum(times_no_idx_range) / n_trials

    # B+Tree index
    times_btree_range = []
    for lo, hi in ranges:
        t0 = time.perf_counter()
        cur.execute("SELECT COUNT(*) FROM products_btree WHERE price BETWEEN ? AND ?", (lo, hi))
        cur.fetchone()
        times_btree_range.append((time.perf_counter() - t0) * 1000)
    results["range_btree"] = sum(times_btree_range) / n_trials

    # Hash index range scan (has to iterate all keys)
    times_hash_range = []
    for lo, hi in ranges[:2]:
        t0 = time.perf_counter()
        _ = hash_idx.range_lookup(lo, hi)
        times_hash_range.append((time.perf_counter() - t0) * 1000)
    results["range_hash"] = sum(times_hash_range) / max(len(times_hash_range), 1)

    conn.close()
    return results


# ─────────────────────────────────────────────
# Print results table
# ─────────────────────────────────────────────
def print_results(results):
    print("\n  ┌────────────────────────────────────────────────────────────┐")
    print("  │              INDEX PERFORMANCE COMPARISON (ms)             │")
    print("  ├──────────────────┬──────────────┬────────────┬────────────┤")
    print("  │ Query Type       │  No Index    │  B+Tree    │  Hash      │")
    print("  ├──────────────────┼──────────────┼────────────┼────────────┤")
    print(f"  │ Exact Match      │ {results['exact_no_index']:>10.3f}ms │ {results['exact_btree']:>8.3f}ms │ {results['exact_hash']:>8.3f}ms │")
    print(f"  │ Range Query      │ {results['range_no_index']:>10.3f}ms │ {results['range_btree']:>8.3f}ms │ {results['range_hash']:>8.3f}ms │")
    print("  └──────────────────┴──────────────┴────────────┴────────────┘")

    print("\n  Key Observations:")
    if results["exact_no_index"] > 0:
        speedup_exact = results["exact_no_index"] / max(results["exact_btree"], 0.001)
        print(f"    • Exact match: B+Tree is {speedup_exact:.1f}x faster than no-index (O(log n) vs O(n))")
    print(f"    • Exact match: Hash index is extremely fast — O(1) lookup")
    if results["range_btree"] > 0 and results["range_hash"] > 0:
        speedup_range = results["range_hash"] / max(results["range_btree"], 0.001)
        print(f"    • Range query: B+Tree is {speedup_range:.1f}x faster than Hash (Hash must scan all keys)")
    print("    • B+Tree: ideal for both exact and range queries (balanced)")
    print("    • Hash: ideal ONLY for exact match; poor for range queries")


# ─────────────────────────────────────────────
# Generate comparison chart
# ─────────────────────────────────────────────
def generate_chart(results):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("Index Performance Comparison — 1 Million Records", fontsize=14, fontweight="bold")

    colors = {"No Index": "#e74c3c", "B+Tree": "#2ecc71", "Hash": "#3498db"}

    # Exact match chart
    ax1 = axes[0]
    vals_exact = [results["exact_no_index"], results["exact_btree"], results["exact_hash"]]
    bars1 = ax1.bar(list(colors.keys()), vals_exact, color=list(colors.values()), edgecolor="white", linewidth=1.2)
    ax1.set_title("Exact Match (WHERE id = ?)", fontsize=12)
    ax1.set_ylabel("Avg Query Time (ms)")
    ax1.set_xlabel("Index Type")
    for bar, val in zip(bars1, vals_exact):
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01,
                 f"{val:.3f}ms", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax1.set_ylim(0, max(vals_exact) * 1.3)

    # Range query chart
    ax2 = axes[1]
    vals_range = [results["range_no_index"], results["range_btree"], results["range_hash"]]
    bars2 = ax2.bar(list(colors.keys()), vals_range, color=list(colors.values()), edgecolor="white", linewidth=1.2)
    ax2.set_title("Range Query (WHERE price BETWEEN x AND y)", fontsize=12)
    ax2.set_ylabel("Avg Query Time (ms)")
    ax2.set_xlabel("Index Type")
    for bar, val in zip(bars2, vals_range):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.01,
                 f"{val:.3f}ms", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax2.set_ylim(0, max(vals_range) * 1.3)

    # Legend
    patches = [mpatches.Patch(color=v, label=k) for k, v in colors.items()]
    fig.legend(handles=patches, loc="lower center", ncol=3, fontsize=10)

    plt.tight_layout(rect=[0, 0.06, 1, 1])
    chart_path = "task3_index_chart.png"
    plt.savefig(chart_path, dpi=120, bbox_inches="tight")
    plt.close()
    print(f"  📊 Chart saved: {chart_path}")
    return chart_path


# ─────────────────────────────────────────────
# Cleanup
# ─────────────────────────────────────────────
def cleanup():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)


# ─────────────────────────────────────────────
# Demo runner
# ─────────────────────────────────────────────
def run_demo():
    print("\n" + "═" * 60)
    print("    TASK 3: B+Tree vs Hash Index Performance")
    print("═" * 60)

    print("\n  Step 1 — Setting up database (1 million records):")
    n = setup_database(1_000_000)

    print("\n  Step 2 — Running benchmark queries:")
    results = benchmark_queries(n_trials=5)

    print("\n  Step 3 — Results:")
    print_results(results)

    print("\n  Step 4 — Generating comparison chart:")
    chart = generate_chart(results)

    # Cleanup DB to save disk space
    cleanup()

    print("\n✔ Task 3 complete.")
    return results, chart


if __name__ == "__main__":
    run_demo()