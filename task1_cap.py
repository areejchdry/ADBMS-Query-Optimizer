

import time
import random
import threading
from datetime import datetime


# ─────────────────────────────────────────────
# Node: represents a single DB replica
# ─────────────────────────────────────────────
class Node:
    def __init__(self, node_id):
        self.node_id = node_id
        self.data = {}          # key → value store
        self.online = True      # is the node reachable?
        self.log = []           # write-ahead log for sync

    def write(self, key, value):
        if not self.online:
            raise ConnectionError(f"Node {self.node_id} is OFFLINE (partitioned)")
        self.data[key] = value
        self.log.append((key, value, datetime.now()))
        return True

    def read(self, key):
        if not self.online:
            raise ConnectionError(f"Node {self.node_id} is OFFLINE (partitioned)")
        return self.data.get(key, None)

    def apply_log(self, log_entry):
        """Used during partition healing to catch up."""
        key, value, _ = log_entry
        self.data[key] = value

    def __repr__(self):
        status = "ONLINE" if self.online else "OFFLINE"
        return f"Node-{self.node_id}[{status}]"


# ─────────────────────────────────────────────
# CA System — Consistency + Availability
# No partition tolerance: refuses to operate under partition
# ─────────────────────────────────────────────
class CASystem:
    def __init__(self):
        self.nodes = [Node(i) for i in range(3)]
        self.partitioned = False

    def write(self, key, value):
        if self.partitioned:
            print("  [CA] ❌ WRITE REFUSED — partition detected. CA system halts to preserve consistency.")
            return False
        # Write to ALL nodes synchronously (strong consistency)
        for node in self.nodes:
            node.write(key, value)
        print(f"  [CA] ✅ Written '{key}={value}' to ALL nodes (strong consistency).")
        return True

    def read(self, key):
        if self.partitioned:
            print("  [CA] ❌ READ REFUSED — partition detected.")
            return None
        val = self.nodes[0].read(key)
        print(f"  [CA] ✅ Read '{key}' → '{val}' (consistent across all nodes).")
        return val

    def simulate_partition(self):
        self.partitioned = True
        self.nodes[2].online = False
        print("  [CA] ⚡ Network partition simulated — Node-2 isolated.")

    def heal_partition(self):
        self.partitioned = False
        self.nodes[2].online = True
        # Sync node-2 from node-0's log
        for entry in self.nodes[0].log:
            self.nodes[2].apply_log(entry)
        print("  [CA] 🔧 Partition healed — Node-2 synced from primary log.")


# ─────────────────────────────────────────────
# CP System — Consistency + Partition Tolerance
# During partition: minority nodes refuse reads/writes
# ─────────────────────────────────────────────
class CPSystem:
    def __init__(self):
        self.nodes = [Node(i) for i in range(3)]
        self.partitioned = False
        self.majority = 2  # quorum required

    def _reachable_nodes(self):
        return [n for n in self.nodes if n.online]

    def write(self, key, value):
        reachable = self._reachable_nodes()
        if len(reachable) < self.majority:
            print(f"  [CP] ❌ WRITE REFUSED — only {len(reachable)}/{len(self.nodes)} nodes reachable (no quorum).")
            return False
        for node in reachable:
            node.write(key, value)
        print(f"  [CP] ✅ Written '{key}={value}' to {len(reachable)} nodes (quorum met, consistent).")
        return True

    def read(self, key):
        reachable = self._reachable_nodes()
        if len(reachable) < self.majority:
            print(f"  [CP] ❌ READ REFUSED — insufficient quorum for consistent read.")
            return None
        val = reachable[0].read(key)
        print(f"  [CP] ✅ Read '{key}' → '{val}' from quorum (consistent).")
        return val

    def simulate_partition(self):
        self.nodes[2].online = False
        self.nodes[1].online = False
        self.partitioned = True
        print("  [CP] ⚡ Network partition — Node-1 and Node-2 isolated. Only Node-0 online (minority side refuses ops).")

    def heal_partition(self):
        self.partitioned = False
        for node in self.nodes:
            node.online = True
            # Sync from node-0
            for entry in self.nodes[0].log:
                node.apply_log(entry)
        print("  [CP] 🔧 Partition healed — all nodes synced to consistent state.")


# ─────────────────────────────────────────────
# AP System — Availability + Partition Tolerance
# During partition: all nodes accept reads/writes (eventual consistency)
# ─────────────────────────────────────────────
class APSystem:
    def __init__(self):
        self.nodes = [Node(i) for i in range(3)]
        self.partitioned = False
        self._pending_sync = []  # writes that happened during partition

    def write(self, key, value):
        # Write to all ONLINE nodes regardless of partition
        written = []
        for node in self.nodes:
            if node.online:
                try:
                    node.write(key, value)
                    written.append(node.node_id)
                except ConnectionError:
                    pass
        if self.partitioned:
            self._pending_sync.append((key, value))
            print(f"  [AP] ✅ Written '{key}={value}' to nodes {written} — AVAILABLE despite partition.")
            print(f"       ⚠️  Divergence possible: offline nodes will sync later (eventual consistency).")
        else:
            print(f"  [AP] ✅ Written '{key}={value}' to all nodes.")
        return True

    def read(self, key):
        # Read from a random online node (may be stale during partition)
        online = [n for n in self.nodes if n.online]
        if not online:
            print("  [AP] ❌ No nodes online.")
            return None
        node = random.choice(online)
        val = node.read(key)
        if self.partitioned:
            print(f"  [AP] ✅ Read '{key}' → '{val}' from {node} — AVAILABLE (may be stale during partition).")
        else:
            print(f"  [AP] ✅ Read '{key}' → '{val}'.")
        return val

    def simulate_partition(self):
        self.nodes[2].online = False
        self.partitioned = True
        print("  [AP] ⚡ Network partition — Node-2 isolated. Remaining nodes STILL ACCEPT writes (availability).")

    def heal_partition(self):
        self.partitioned = False
        self.nodes[2].online = True
        # Propagate all writes that happened during partition
        for key, value in self._pending_sync:
            self.nodes[2].write(key, value)
        self._pending_sync.clear()
        print("  [AP] 🔧 Partition healed — Node-2 caught up via sync (eventual consistency achieved).")


# ─────────────────────────────────────────────
# Demo runner
# ─────────────────────────────────────────────
def run_demo():
    separator = "─" * 60

    print("\n" + "═" * 60)
    print("       CAP THEOREM SIMULATION — E-Commerce Database")
    print("═" * 60)

    # ── CA System ──
    print(f"\n{'■ CA SYSTEM (Consistency + Availability)':^60}")
    print(separator)
    ca = CASystem()
    ca.write("order:101", "{'item': 'Laptop', 'price': 1200}")
    ca.read("order:101")
    print("\n  → Simulating network partition...")
    ca.simulate_partition()
    ca.write("order:102", "{'item': 'Phone', 'price': 800}")
    ca.read("order:101")
    print("\n  → Healing partition...")
    ca.heal_partition()
    ca.write("order:102", "{'item': 'Phone', 'price': 800}")
    ca.read("order:102")

    # ── CP System ──
    print(f"\n\n{'■ CP SYSTEM (Consistency + Partition Tolerance)':^60}")
    print(separator)
    cp = CPSystem()
    cp.write("stock:A1", "500 units")
    cp.read("stock:A1")
    print("\n  → Simulating severe partition (2 nodes lost)...")
    cp.simulate_partition()
    cp.write("stock:A1", "450 units")
    cp.read("stock:A1")
    print("\n  → Healing partition...")
    cp.heal_partition()
    cp.write("stock:A1", "450 units")
    cp.read("stock:A1")

    # ── AP System ──
    print(f"\n\n{'■ AP SYSTEM (Availability + Partition Tolerance)':^60}")
    print(separator)
    ap = APSystem()
    ap.write("cart:user99", "['Book', 'Pen']")
    ap.read("cart:user99")
    print("\n  → Simulating partition...")
    ap.simulate_partition()
    ap.write("cart:user99", "['Book', 'Pen', 'Notebook']")  # Node-2 misses this
    ap.read("cart:user99")
    print("\n  → Healing partition (Node-2 syncs pending writes)...")
    ap.heal_partition()
    ap.read("cart:user99")

    # ── Summary Table ──
    print(f"\n\n{'■ CAP THEOREM SUMMARY':^60}")
    print(separator)
    print(f"{'System':<10} {'Consistency':<16} {'Availability':<16} {'Partition Tol.':<16}")
    print(separator)
    print(f"{'CA':<10} {'Strong':^16} {'Yes':^16} {'No':^16}")
    print(f"{'CP':<10} {'Strong':^16} {'Partial':^16} {'Yes':^16}")
    print(f"{'AP':<10} {'Eventual':^16} {'Yes':^16} {'Yes':^16}")
    print(separator)
    print("\n✔ Simulation complete.")

    return {
        "CA": "Halts operations during partition to preserve consistency",
        "CP": "Uses quorum — rejects ops when minority nodes available",
        "AP": "Stays available during partition; syncs on heal (eventual consistency)"
    }


if __name__ == "__main__":
    run_demo()