

import time
import threading
import random
from collections import defaultdict
from datetime import datetime


# ═══════════════════════════════════════════════════════
# PART 1 — Lock-Based Protocol
# ═══════════════════════════════════════════════════════

class LockManager:
    """
    Shared (S) and Exclusive (X) locks.
    Compatibility:
        Held↓ / Req→   S     X
           S          YES    NO
           X          NO     NO
    """
    def __init__(self):
        self._locks    = {}      # item → {"mode": "S"|"X", "holders": set()}
        self._wait_for = {}      # txn_id → item it is waiting on
        self._mu       = threading.Lock()
        self.log       = []
        self._aborted  = set()   # txns that were killed by deadlock resolution

    def _ts(self):
        return datetime.now().strftime("%H:%M:%S.%f")[:-3]

    def _log(self, msg):
        entry = f"[{self._ts()}] {msg}"
        self.log.append(entry)
        print(f"  {entry}")

    # ── Acquire ─────────────────────────────────────
    def acquire(self, txn_id, item, mode, timeout=3.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if txn_id in self._aborted:
                self._log(f"T{txn_id} ACQUIRE {item} SKIPPED — transaction was aborted by deadlock resolver")
                return False

            with self._mu:
                state = self._locks.get(item)

                # No lock held → grant
                if state is None:
                    self._locks[item] = {"mode": mode, "holders": {txn_id}}
                    self._wait_for.pop(txn_id, None)
                    self._log(f"T{txn_id} acquired {mode}-lock on [{item}] ✅")
                    return True

                held_mode = state["mode"]
                holders   = state["holders"]

                # Already holds it
                if txn_id in holders:
                    if held_mode == "X" or mode == "S":
                        return True
                    if len(holders) == 1:          # upgrade S → X
                        state["mode"] = "X"
                        self._log(f"T{txn_id} upgraded S→X on [{item}] ✅")
                        return True

                # S + S → compatible, add to holders
                if held_mode == "S" and mode == "S":
                    holders.add(txn_id)
                    self._wait_for.pop(txn_id, None)
                    self._log(f"T{txn_id} joined S-lock on [{item}] (shared with T{holders - {txn_id}}) ✅")
                    return True

                # Incompatible → wait
                self._wait_for[txn_id] = item
                self._log(f"T{txn_id} WAITING for {mode}-lock on [{item}] "
                          f"(currently held as {held_mode} by T{holders}) ⏳")

            time.sleep(0.08)

        self._log(f"T{txn_id} TIMEOUT on [{item}] ❌")
        return False

    # ── Release ─────────────────────────────────────
    def release(self, txn_id, item=None):
        with self._mu:
            if item:
                items_to_release = [item]
            else:
                items_to_release = [k for k, v in self._locks.items()
                                    if txn_id in v["holders"]]
            for it in items_to_release:
                state = self._locks.get(it)
                if state and txn_id in state["holders"]:
                    state["holders"].discard(txn_id)
                    if not state["holders"]:
                        del self._locks[it]
                    self._log(f"T{txn_id} released lock on [{it}] 🔓")
            self._wait_for.pop(txn_id, None)

    # ── Deadlock Detection ──────────────────────────
    def detect_and_resolve_deadlock(self):
        """
        Build Wait-For Graph and find cycles via DFS.
        Aborts the youngest transaction in the cycle.
        Returns True if a deadlock was found and resolved.
        """
        with self._mu:
            wf    = dict(self._wait_for)
            locks = {k: dict(v) for k, v in self._locks.items()}

        # Build graph: waiter → {holder, holder, ...}
        graph = defaultdict(set)
        for waiter, item in wf.items():
            st = locks.get(item)
            if st:
                for holder in st["holders"]:
                    if holder != waiter:
                        graph[waiter].add(holder)

        if not graph:
            return False

        # DFS cycle detection
        visited, rec_stack, parent = set(), set(), {}

        def dfs(node):
            visited.add(node)
            rec_stack.add(node)
            for nb in graph.get(node, []):
                if nb not in visited:
                    parent[nb] = node
                    result = dfs(nb)
                    if result:
                        return result
                elif nb in rec_stack:
                    # Reconstruct the cycle path
                    cycle = [nb]
                    cur = node
                    while cur != nb:
                        cycle.append(cur)
                        cur = parent.get(cur, nb)
                    cycle.append(nb)
                    cycle.reverse()
                    return cycle
            rec_stack.discard(node)
            return None

        for start in list(graph):
            if start not in visited:
                result = dfs(start)
                if result:
                    cycle = result
                    print(f"\n  {'!'*55}")
                    print(f"  🔴 DEADLOCK DETECTED!")
                    print(f"  Wait-For Cycle: T{'→T'.join(map(str, cycle))}")
                    # Victim = youngest (highest id) in cycle
                    victim = max(cycle[:-1])
                    print(f"  🔧 Resolution: Aborting T{victim} (youngest transaction)")
                    print(f"  {'!'*55}\n")
                    with self._mu:
                        self._aborted.add(victim)
                        # Release all locks held by victim
                        to_free = [k for k, v in self._locks.items()
                                   if victim in v["holders"]]
                        for it in to_free:
                            self._locks[it]["holders"].discard(victim)
                            if not self._locks[it]["holders"]:
                                del self._locks[it]
                        self._wait_for.pop(victim, None)
                    self._log(f"T{victim} ABORTED by deadlock resolver — all locks freed 💀")
                    return True
        return False


# ───────────────────────────────────────────────────────
# Scenario demos
# ───────────────────────────────────────────────────────

def scenario_shared_locks(lm):
    """S + S — two readers, both granted."""
    print("\n  ┌─ Scenario A: Two concurrent READs (S+S) ─────────────────┐")
    print("  │  Expected: Both T1 and T2 get the lock simultaneously    │")
    print("  └────────────────────────────────────────────────────────────┘")

    done = threading.Event()
    def t2_read():
        lm.acquire(2, "inventory_A", "S")
        time.sleep(0.15)
        lm.release(2, "inventory_A")
        done.set()

    lm.acquire(1, "inventory_A", "S")
    t = threading.Thread(target=t2_read)
    t.start()
    time.sleep(0.15)
    lm.release(1, "inventory_A")
    done.wait()
    t.join()
    print("  ✔ Result: S+S compatible — both readers served concurrently\n")


def scenario_read_write_conflict(lm):
    """S held by T3 blocks X request from T4 until released."""
    print("\n  ┌─ Scenario B: READ then WRITE conflict (S then X) ─────────┐")
    print("  │  T3 holds S-lock. T4 wants X-lock → must WAIT for T3      │")
    print("  └────────────────────────────────────────────────────────────┘")

    lm.acquire(3, "order_99", "S")

    granted = threading.Event()
    def t4_write():
        ok = lm.acquire(4, "order_99", "X", timeout=2.0)
        if ok:
            granted.set()
            lm.release(4, "order_99")

    t = threading.Thread(target=t4_write)
    t.start()
    time.sleep(0.4)           # T4 waits here
    lm.release(3, "order_99") # T3 finishes → T4 can proceed
    t.join()
    print("  ✔ Result: T4 waited, then got X-lock after T3 released\n")


def scenario_deadlock(lm):
    """
    Classic deadlock:
      T5 holds X on product_A, wants product_B
      T6 holds X on product_B, wants product_A
    A background detector fires after 0.3s and resolves it.
    """
    print("\n  ┌─ Scenario C: DEADLOCK (circular X-lock wait) ──────────────┐")
    print("  │  T5: holds product_A, wants product_B                      │")
    print("  │  T6: holds product_B, wants product_A  → DEADLOCK          │")
    print("  └────────────────────────────────────────────────────────────┘")

    results = {}

    lm.acquire(5, "product_A", "X")
    lm.acquire(6, "product_B", "X")

    def t5():
        results["t5"] = lm.acquire(5, "product_B", "X", timeout=2.5)

    def t6():
        results["t6"] = lm.acquire(6, "product_A", "X", timeout=2.5)

    th5 = threading.Thread(target=t5, daemon=True)
    th6 = threading.Thread(target=t6, daemon=True)
    th5.start()
    th6.start()

    # Give threads a moment to enter waiting state
    time.sleep(0.3)

    # ── Deadlock detector fires ──
    found = lm.detect_and_resolve_deadlock()

    th5.join(timeout=3.0)
    th6.join(timeout=3.0)

    lm.release(5)
    lm.release(6)

    if found:
        print("  ✔ Result: Deadlock detected by Wait-For Graph DFS → victim aborted → system recovered\n")
    else:
        print("  ⚠  No cycle found (threads may have timed out before detector ran)\n")
    return found


# ═══════════════════════════════════════════════════════
# PART 2 — Timestamp Ordering Protocol
# ═══════════════════════════════════════════════════════

class TimestampScheduler:
    """
    Basic Timestamp Ordering (TO) with Thomas Write Rule.
    Rules:
      READ(Ti, X):
        if TS(Ti) < write_TS(X)  → abort Ti
        else                     → allow; update read_TS(X)

      WRITE(Ti, X):
        if TS(Ti) < read_TS(X)   → abort Ti
        if TS(Ti) < write_TS(X)  → ignore (Thomas Write Rule, no abort)
        else                     → allow; update write_TS(X)
    """
    def __init__(self):
        self._read_ts  = {}   # item → latest read timestamp
        self._write_ts = {}   # item → latest write timestamp
        self._aborted  = set()
        self._mu       = threading.Lock()

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        print(f"  [{ts}] {msg}")

    def read(self, txn_id, item):
        if txn_id in self._aborted:
            self._log(f"T{txn_id} READ  [{item}] — SKIPPED (already aborted)")
            return False
        ts = txn_id   # timestamp = txn_id (higher = newer)
        with self._mu:
            wts = self._write_ts.get(item, -1)
            if ts < wts:
                self._aborted.add(txn_id)
                self._log(f"T{txn_id} READ  [{item}] — ❌ ABORT  "
                          f"(TS={ts} < write_TS={wts}  →  reading outdated data)")
                return False
            self._read_ts[item] = max(self._read_ts.get(item, -1), ts)
            self._log(f"T{txn_id} READ  [{item}] — ✅ OK  "
                      f"(read_TS updated to {self._read_ts[item]})")
            return True

    def write(self, txn_id, item, value=None):
        if txn_id in self._aborted:
            self._log(f"T{txn_id} WRITE [{item}] — SKIPPED (already aborted)")
            return False
        ts = txn_id
        with self._mu:
            rts = self._read_ts.get(item, -1)
            wts = self._write_ts.get(item, -1)

            if ts < rts:
                self._aborted.add(txn_id)
                self._log(f"T{txn_id} WRITE [{item}={value}] — ❌ ABORT  "
                          f"(TS={ts} < read_TS={rts}  →  would overwrite already-read data)")
                return False

            if ts < wts:
                # Thomas Write Rule: skip this write — it is already obsolete
                self._log(f"T{txn_id} WRITE [{item}={value}] — ⚠️  IGNORED  "
                          f"(Thomas Write Rule: TS={ts} < write_TS={wts}  →  obsolete write skipped)")
                return True

            self._write_ts[item] = ts
            self._log(f"T{txn_id} WRITE [{item}={value}] — ✅ OK  "
                      f"(write_TS updated to {ts})")
            return True


def demo_timestamp():
    print("\n  ┌─ Timestamp Ordering Protocol ─────────────────────────────┐")
    print("  │  3 concurrent transactions on item 'stock_X'              │")
    print("  │  T1 (ts=1, oldest)  T2 (ts=2)  T3 (ts=3, newest)         │")
    print("  └────────────────────────────────────────────────────────────┘\n")

    tos = TimestampScheduler()

    print("  Step 1 — T2 writes 100 units (ts=2):")
    tos.write(2, "stock_X", 100)

    print("\n  Step 2 — T1 tries to read (ts=1 < write_TS=2 → should ABORT):")
    tos.read(1, "stock_X")

    print("\n  Step 3 — T3 writes 90 units (ts=3, newest → always wins):")
    tos.write(3, "stock_X", 90)

    print("\n  Step 4 — T1 tries to write 95 (ts=1 < write_TS=3 → Thomas Rule: IGNORE):")
    tos.write(1, "stock_X", 95)

    print("\n  Step 5 — T2 tries to read (ts=2 < write_TS=3 → ABORT):")
    tos.read(2, "stock_X")

    print(f"\n  Final state of item 'stock_X': value written by T3 = 90 units")
    print(f"  Aborted transactions: T{sorted(tos._aborted)}")
    print(f"  T1 write was IGNORED not aborted (Thomas Write Rule saves a restart)")
    return tos


# ═══════════════════════════════════════════════════════
# Demo Runner
# ═══════════════════════════════════════════════════════

def run_demo():
    print("\n" + "═"*60)
    print("    TASK 5: Concurrency Control Simulation")
    print("═"*60)

    # ── Part 1: Lock-Based ──
    print("\n" + "─"*55)
    print("  PART 1 — Lock-Based Protocol (S/X Locks)")
    print("─"*55)

    lm = LockManager()
    scenario_shared_locks(lm)
    scenario_read_write_conflict(lm)
    deadlock_found = scenario_deadlock(lm)

    print("\n  Lock Protocol Results:")
    print(f"  {'Scenario':<35} {'Outcome'}")
    print("  " + "─"*65)
    print(f"  {'S+S (Read+Read)':<35} Compatible — both granted simultaneously ✅")
    print(f"  {'S+X (Read+Write)':<35} T4 waited until T3 released ⏳→✅")
    dd = "Cycle detected → T6 aborted → resolved ✅" if deadlock_found else "Timed out (ran too fast)"
    print(f"  {'X+X Circular (Deadlock)':<35} {dd}")

    # ── Part 2: Timestamp Ordering ──
    print("\n" + "─"*55)
    print("  PART 2 — Timestamp Ordering Protocol")
    print("─"*55)
    demo_timestamp()

    # ── Summary ──
    print("\n" + "─"*55)
    print("  CONCEPT SUMMARY")
    print("─"*55)
    print("""
  Lock-Based Protocol:
    • Shared (S) lock  → multiple readers can hold simultaneously
    • Exclusive (X) lock → only ONE writer; blocks all others
    • Deadlock = circular wait  (T5 waits for T6, T6 waits for T5)
    • Detection = Wait-For Graph (DFS finds the cycle)
    • Resolution = abort the youngest transaction in the cycle

  Timestamp Ordering:
    • Every transaction gets a timestamp when it starts
    • READ rule  : if your TS < item's write_TS → you'd read stale data → ABORT
    • WRITE rule : if your TS < item's read_TS  → too late to write → ABORT
    • Thomas Write Rule: if your TS < item's write_TS → write is obsolete → IGNORE (no abort)
    • Guarantees conflict serializability without locks
  """)

    print("✔ Task 5 complete.")
    return lm


if __name__ == "__main__":
    run_demo()