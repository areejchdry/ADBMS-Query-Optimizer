
import sqlite3
import time
import random
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DB_PATH = "ecommerce_opt.db"

# ── Smaller but still realistic dataset ──
N_CUSTOMERS  = 5_000
N_PRODUCTS   = 500
N_ORDERS     = 20_000
N_ITEMS      = 60_000


# ─────────────────────────────────────────────
# Schema and Data Setup  (with progress output)
# ─────────────────────────────────────────────
def setup_schema():
    print("  Creating tables...", flush=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")   # faster writes
    conn.execute("PRAGMA synchronous=NORMAL") # faster writes
    cur = conn.cursor()

    cur.executescript("""
        DROP TABLE IF EXISTS customers;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS order_items;
        DROP TABLE IF EXISTS products;

        CREATE TABLE customers (
            customer_id   INTEGER PRIMARY KEY,
            name          TEXT,
            city          TEXT,
            signup_date   TEXT,
            tier          TEXT
        );
        CREATE TABLE products (
            product_id    INTEGER PRIMARY KEY,
            name          TEXT,
            category      TEXT,
            price         REAL
        );
        CREATE TABLE orders (
            order_id      INTEGER PRIMARY KEY,
            customer_id   INTEGER,
            order_date    TEXT,
            status        TEXT,
            total_amount  REAL
        );
        CREATE TABLE order_items (
            item_id       INTEGER PRIMARY KEY,
            order_id      INTEGER,
            product_id    INTEGER,
            quantity      INTEGER,
            unit_price    REAL
        );
    """)

    cities    = ["Lahore","Karachi","Islamabad","Rawalpindi","Faisalabad"]
    tiers     = ["gold","silver","bronze"]
    cats      = ["Electronics","Books","Clothing","Sports","Home"]
    statuses  = ["completed","pending","cancelled","refunded"]
    BATCH     = 5_000

    # ── customers ──
    print(f"  Inserting {N_CUSTOMERS:,} customers...", flush=True)
    rows = [(i, f"Customer_{i}", random.choice(cities),
             f"202{random.randint(0,4)}-{random.randint(1,12):02d}-{random.randint(1,28):02d}",
             random.choice(tiers))
            for i in range(1, N_CUSTOMERS+1)]
    cur.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", rows)

    # ── products ──
    print(f"  Inserting {N_PRODUCTS:,} products...", flush=True)
    rows = [(i, f"Product_{i}", random.choice(cats),
             round(random.uniform(5, 2000), 2))
            for i in range(1, N_PRODUCTS+1)]
    cur.executemany("INSERT INTO products VALUES (?,?,?,?)", rows)

    # ── orders (batched) ──
    print(f"  Inserting {N_ORDERS:,} orders...", flush=True)
    for start in range(1, N_ORDERS+1, BATCH):
        end = min(start + BATCH, N_ORDERS+1)
        rows = [(i, random.randint(1, N_CUSTOMERS),
                 f"202{random.randint(0,4)}-{random.randint(1,12):02d}-{random.randint(1,28):02d}",
                 random.choice(statuses),
                 round(random.uniform(20, 5000), 2))
                for i in range(start, end)]
        cur.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", rows)
        print(f"    orders: {min(end-1, N_ORDERS):,}/{N_ORDERS:,}", flush=True)

    # ── order items (batched) ──
    print(f"  Inserting {N_ITEMS:,} order items...", flush=True)
    for start in range(1, N_ITEMS+1, BATCH):
        end = min(start + BATCH, N_ITEMS+1)
        rows = [(i, random.randint(1, N_ORDERS), random.randint(1, N_PRODUCTS),
                 random.randint(1, 5), round(random.uniform(5, 2000), 2))
                for i in range(start, end)]
        cur.executemany("INSERT INTO order_items VALUES (?,?,?,?,?)", rows)
        print(f"    items: {min(end-1, N_ITEMS):,}/{N_ITEMS:,}", flush=True)

    conn.commit()
    conn.close()
    print(f"\n  ✅ Database ready: {N_CUSTOMERS:,} customers | {N_PRODUCTS:,} products | "
          f"{N_ORDERS:,} orders | {N_ITEMS:,} items", flush=True)


# ─────────────────────────────────────────────
# Helper: time a query
# ─────────────────────────────────────────────
def time_query(cur, sql, params=(), n=2):
    """Run query n times and return average ms."""
    times = []
    for run in range(n):
        t0 = time.perf_counter()
        cur.execute(sql, params)
        cur.fetchall()
        elapsed = (time.perf_counter() - t0) * 1000
        times.append(elapsed)
        print(f"    run {run+1}/{n}: {elapsed:.1f}ms", flush=True)
    return sum(times) / n


# ─────────────────────────────────────────────
# EXPLAIN QUERY PLAN
# ─────────────────────────────────────────────
def explain(cur, sql, label=""):
    print(f"\n  EXPLAIN PLAN — {label}:")
    cur.execute(f"EXPLAIN QUERY PLAN {sql}")
    for row in cur.fetchall():
        print(f"    {row}")


# ─────────────────────────────────────────────
# Query 1: Revenue by Category
# JOIN + GROUP BY + HAVING — no index vs indexed
# ─────────────────────────────────────────────
def query1(cur):
    print("\n  ── Query 1: Revenue by Category (JOIN + GROUP BY + HAVING) ──")

    q = """
        SELECT p.category,
               SUM(oi.quantity * oi.unit_price) AS revenue
        FROM orders o
        JOIN order_items oi ON o.order_id  = oi.order_id
        JOIN products    p  ON oi.product_id = p.product_id
        WHERE o.status = 'completed'
        GROUP BY p.category
        HAVING SUM(oi.quantity * oi.unit_price) > 10000
        ORDER BY revenue DESC
    """

    explain(cur, q, "BEFORE index")
    print("  Timing BEFORE indexes (full table scan):")
    t_before = time_query(cur, q, n=2)

    print("  Creating indexes...", flush=True)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ord_status   ON orders(status)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_oi_order     ON order_items(order_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_oi_product   ON order_items(product_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_prod_id_cat  ON products(product_id, category)")
    print("  ✅ Indexes created.")

    explain(cur, q, "AFTER index")
    print("  Timing AFTER indexes:")
    t_after = time_query(cur, q, n=2)

    speedup = t_before / max(t_after, 0.1)
    print(f"  📈 Speedup: {speedup:.1f}x  ({t_before:.1f}ms → {t_after:.1f}ms)")
    return t_before, t_after, "Revenue by Category\n(JOIN+GROUP BY+HAVING)"


# ─────────────────────────────────────────────
# Query 2: Top Customers — Correlated Subquery → CTE
# THE slow one — run each version only ONCE
# ─────────────────────────────────────────────
def query2(cur):
    print("\n  ── Query 2: Top Customers (Correlated Subquery → CTE) ──")
    print("  Note: correlated subquery is intentionally slow to demonstrate the problem.")

    q_before = """
        SELECT c.customer_id, c.name,
               (SELECT SUM(o2.total_amount)
                FROM orders o2
                WHERE o2.customer_id = c.customer_id
                  AND o2.status = 'completed') AS total_spent
        FROM customers c
        WHERE (SELECT COUNT(*)
               FROM orders o3
               WHERE o3.customer_id = c.customer_id
                 AND o3.status = 'completed') >= 2
        ORDER BY total_spent DESC
        LIMIT 20
    """
    explain(cur, q_before, "Correlated subquery BEFORE")
    print("  Timing correlated subquery (runs once — it is slow by design):", flush=True)
    t_before = time_query(cur, q_before, n=1)   # ← only 1 run

    q_after = """
        WITH cust_stats AS (
            SELECT customer_id,
                   SUM(total_amount) AS total_spent,
                   COUNT(*)          AS order_count
            FROM orders
            WHERE status = 'completed'
            GROUP BY customer_id
            HAVING COUNT(*) >= 2
        )
        SELECT c.customer_id, c.name, cs.total_spent
        FROM customers c
        JOIN cust_stats cs ON c.customer_id = cs.customer_id
        ORDER BY cs.total_spent DESC
        LIMIT 20
    """
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ord_cust ON orders(customer_id, status, total_amount)")
    explain(cur, q_after, "CTE AFTER")
    print("  Timing CTE version:", flush=True)
    t_after = time_query(cur, q_after, n=2)

    speedup = t_before / max(t_after, 0.1)
    print(f"  📈 Speedup: {speedup:.1f}x  ({t_before:.1f}ms → {t_after:.1f}ms)")
    return t_before, t_after, "Top Customers\n(Correlated → CTE)"


# ─────────────────────────────────────────────
# Query 3: Monthly Sales Aggregation
# strftime on un-indexed date vs composite index
# ─────────────────────────────────────────────
def query3(cur):
    print("\n  ── Query 3: Monthly Sales by Category (Date Aggregation) ──")

    q = """
        SELECT strftime('%Y-%m', o.order_date) AS month,
               p.category,
               COUNT(DISTINCT o.order_id)      AS num_orders,
               SUM(oi.quantity)                AS units_sold,
               ROUND(AVG(oi.unit_price), 2)    AS avg_price
        FROM orders o
        JOIN order_items oi ON o.order_id    = oi.order_id
        JOIN products    p  ON oi.product_id = p.product_id
        GROUP BY month, p.category
        ORDER BY month DESC, units_sold DESC
    """

    # Drop date index if exists (for clean before timing)
    cur.execute("DROP INDEX IF EXISTS idx_ord_date")

    explain(cur, q, "BEFORE date index")
    print("  Timing BEFORE date index:", flush=True)
    t_before = time_query(cur, q, n=2)

    cur.execute("CREATE INDEX IF NOT EXISTS idx_ord_date ON orders(order_date, order_id)")
    explain(cur, q, "AFTER date index")
    print("  Timing AFTER date index:", flush=True)
    t_after = time_query(cur, q, n=2)

    speedup = t_before / max(t_after, 0.1)
    print(f"  📈 Speedup: {speedup:.1f}x  ({t_before:.1f}ms → {t_after:.1f}ms)")
    return t_before, t_after, "Monthly Sales\n(Date Index)"


# ─────────────────────────────────────────────
# Print summary table
# ─────────────────────────────────────────────
def print_results(results):
    print("\n  ╔══════════════════════════════════════════════════════════════╗")
    print("  ║          QUERY OPTIMIZATION SUMMARY (milliseconds)         ║")
    print("  ╠══════════════════════╦═════════════╦═════════════╦══════════╣")
    print("  ║ Query                ║  Before     ║  After      ║ Speedup  ║")
    print("  ╠══════════════════════╬═════════════╬═════════════╬══════════╣")
    for t_before, t_after, label in results:
        short = label.split("\n")[0]
        speedup = t_before / max(t_after, 0.1)
        print(f"  ║ {short:<20} ║ {t_before:>9.1f}ms ║ {t_after:>9.1f}ms ║ {speedup:>5.1f}x  ║")
    print("  ╚══════════════════════╩═════════════╩═════════════╩══════════╝")

    print("\n  Optimization techniques used:")
    print("    Q1: B+Tree indexes on JOIN columns → avoids full scans")
    print("    Q2: CTE pre-aggregates once vs correlated subquery reruns per row")
    print("    Q3: Composite date index for ORDER BY + GROUP BY on date column")


# ─────────────────────────────────────────────
# Chart
# ─────────────────────────────────────────────
def generate_chart(results):
    labels  = [r[2] for r in results]
    befores = [r[0] for r in results]
    afters  = [r[1] for r in results]
    speedups = [b / max(a, 0.1) for b, a in zip(befores, afters)]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    fig.patch.set_facecolor("#0d1117")

    # ── Bar chart ──
    ax1.set_facecolor("#161b22")
    x = list(range(len(labels)))
    w = 0.38
    bars_b = ax1.bar([i - w/2 for i in x], befores, w,
                     label="Before", color="#ff6b6b", alpha=0.92, zorder=3)
    bars_a = ax1.bar([i + w/2 for i in x], afters,  w,
                     label="After",  color="#39ff14", alpha=0.92, zorder=3)

    ax1.set_title("Execution Time: Before vs After Optimization",
                  color="white", fontsize=12, fontweight="bold", pad=12)
    ax1.set_ylabel("Time (ms)", color="#8b949e")
    ax1.set_xticks(x)
    ax1.set_xticklabels([l.replace("\n", "\n") for l in labels],
                        color="white", fontsize=9)
    ax1.tick_params(colors="#8b949e")
    ax1.spines[:].set_color("#21262d")
    ax1.yaxis.label.set_color("#8b949e")
    ax1.grid(axis="y", color="#21262d", zorder=0)
    ax1.legend(facecolor="#161b22", labelcolor="white", fontsize=9)

    # value labels on bars
    for bar in bars_b:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2, h + max(befores)*0.01,
                 f"{h:.0f}", ha="center", va="bottom", color="#ff6b6b", fontsize=8)
    for bar in bars_a:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2, h + max(befores)*0.01,
                 f"{h:.0f}", ha="center", va="bottom", color="#39ff14", fontsize=8)

    # ── Speedup bar chart ──
    ax2.set_facecolor("#161b22")
    colors_sp = ["#00d4ff", "#a855f7", "#ffd700"]
    bars_sp = ax2.bar(x, speedups, color=colors_sp[:len(x)], alpha=0.9, zorder=3,
                      edgecolor="#0d1117", linewidth=1.2)
    ax2.axhline(y=3, color="#ff6b6b", linestyle="--", linewidth=1.5,
                label="3x target", zorder=4)
    ax2.set_title("Speedup Multiplier per Query",
                  color="white", fontsize=12, fontweight="bold", pad=12)
    ax2.set_ylabel("Speedup (x times faster)", color="#8b949e")
    ax2.set_xticks(x)
    ax2.set_xticklabels([l.replace("\n", "\n") for l in labels],
                        color="white", fontsize=9)
    ax2.tick_params(colors="#8b949e")
    ax2.spines[:].set_color("#21262d")
    ax2.yaxis.label.set_color("#8b949e")
    ax2.grid(axis="y", color="#21262d", zorder=0)
    ax2.legend(facecolor="#161b22", labelcolor="white", fontsize=9)

    for bar, sp in zip(bars_sp, speedups):
        ax2.text(bar.get_x() + bar.get_width()/2,
                 bar.get_height() + max(speedups)*0.02,
                 f"{sp:.1f}×", ha="center", va="bottom",
                 color="white", fontsize=11, fontweight="bold")

    plt.tight_layout(pad=2.5)
    chart_path = "task4_optimization_chart.png"
    plt.savefig(chart_path, dpi=130, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close()
    print(f"  📊 Chart saved: {chart_path}")
    return chart_path


# ─────────────────────────────────────────────
# Cleanup
# ─────────────────────────────────────────────
def cleanup():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print("  🗑  Temp database cleaned up.")


# ─────────────────────────────────────────────
# Demo runner
# ─────────────────────────────────────────────
def run_demo():
    print("\n" + "═"*60)
    print("    TASK 4: Query Optimization")
    print("═"*60)
    print(f"  Dataset: {N_CUSTOMERS:,} customers | {N_PRODUCTS:,} products | "
          f"{N_ORDERS:,} orders | {N_ITEMS:,} items")

    print("\n  Step 1 — Building database (this takes ~10–20 seconds)...")
    t0 = time.perf_counter()
    setup_schema()
    print(f"  ⏱  Database built in {time.perf_counter()-t0:.1f}s")

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA cache_size=-32000")  # 32MB cache for faster queries
    cur = conn.cursor()

    print("\n  Step 2 — Running benchmark queries...")

    r1 = query1(cur);  conn.commit()
    r2 = query2(cur);  conn.commit()
    r3 = query3(cur);  conn.commit()
    conn.close()

    results = [r1, r2, r3]

    print("\n  Step 3 — Summary:")
    print_results(results)

    print("\n  Step 4 — Generating chart...")
    chart = generate_chart(results)

    cleanup()
    print("\n✔ Task 4 complete.")
    return results, chart


if __name__ == "__main__":
    run_demo()