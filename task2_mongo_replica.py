
import time
import random
from datetime import datetime

# ── Try real MongoDB ──
try:
    from pymongo import MongoClient, ReadPreference
    from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
    MONGO_AVAILABLE = True
except ImportError:
    MONGO_AVAILABLE = False


# ─────────────────────────────────────────────
# In-Memory Replica Set Simulation
# (used when MongoDB is not available)
# ─────────────────────────────────────────────
class SimulatedNode:
    def __init__(self, node_id, role):
        self.node_id = node_id
        self.role = role          # "primary" or "secondary"
        self.data = []            # stored documents
        self.online = True
        self.replication_lag = 0  # ms

    def insert(self, doc):
        if not self.online:
            raise ConnectionError(f"Node {self.node_id} offline")
        if self.role != "primary":
            raise PermissionError("Writes only go to Primary")
        doc["_id"] = f"doc_{len(self.data)+1}"
        doc["inserted_at"] = datetime.now().isoformat()
        self.data.append(doc)
        return doc["_id"]

    def replicate(self, doc):
        """Secondary receives replicated doc from primary's oplog."""
        time.sleep(self.replication_lag / 1000)
        self.data.append(doc)

    def find(self, query_key=None, query_val=None):
        if not self.online:
            raise ConnectionError(f"Node {self.node_id} offline")
        if query_key and query_val:
            return [d for d in self.data if d.get(query_key) == query_val]
        return list(self.data)

    def __repr__(self):
        status = "🟢 ONLINE" if self.online else "🔴 OFFLINE"
        return f"Node-{self.node_id} [{self.role.upper()}] {status} | Docs: {len(self.data)}"


class SimulatedReplicaSet:
    def __init__(self):
        self.nodes = [
            SimulatedNode(0, "primary"),
            SimulatedNode(1, "secondary"),
            SimulatedNode(2, "secondary"),
        ]
        self.nodes[1].replication_lag = 50  # 50ms lag
        self.nodes[2].replication_lag = 80  # 80ms lag
        self.election_in_progress = False

    @property
    def primary(self):
        for n in self.nodes:
            if n.role == "primary" and n.online:
                return n
        return None

    @property
    def secondaries(self):
        return [n for n in self.nodes if n.role == "secondary" and n.online]

    def status(self):
        print("\n  ┌─ REPLICA SET STATUS ───────────────────────────┐")
        for node in self.nodes:
            print(f"  │  {node}")
        print("  └────────────────────────────────────────────────┘")

    def write(self, document):
        p = self.primary
        if not p:
            print("  ❌ No primary available! Writes blocked.")
            return None
        doc_id = p.insert(document)
        # Replicate to secondaries asynchronously
        for s in self.secondaries:
            s.replicate(document)
        print(f"  ✅ Written to Primary (Node-{p.node_id}) → Replicated to {len(self.secondaries)} secondaries.")
        return doc_id

    def read_from_secondary(self, idx=0):
        secs = self.secondaries
        if not secs:
            print("  ⚠️  No secondaries available. Reading from primary.")
            p = self.primary
            return p.find() if p else []
        s = secs[idx % len(secs)]
        print(f"  📖 Reading from Secondary Node-{s.node_id} (replication lag: {s.replication_lag}ms)")
        return s.find()

    def simulate_primary_failure(self):
        p = self.primary
        if not p:
            return
        print(f"\n  💥 PRIMARY FAILURE: Node-{p.node_id} goes DOWN!")
        p.online = False
        p.role = "secondary"
        self._elect_new_primary()

    def _elect_new_primary(self):
        """Simulate Raft-like election among online secondaries."""
        candidates = [n for n in self.nodes if n.online and n.role == "secondary"]
        if not candidates:
            print("  ❌ No candidates for election! Replica set UNAVAILABLE.")
            return
        print(f"  🗳  Election started among {len(candidates)} candidate(s)...")
        time.sleep(0.5)  # Election time ~500ms
        winner = max(candidates, key=lambda n: len(n.data))  # Most up-to-date wins
        winner.role = "primary"
        print(f"  👑 NEW PRIMARY ELECTED: Node-{winner.node_id} (had {len(winner.data)} docs)")

    def heal_old_primary(self, node_id=0):
        node = self.nodes[node_id]
        node.online = True
        node.role = "secondary"
        # Sync from new primary
        p = self.primary
        if p:
            node.data = list(p.data)
        print(f"  🔧 Node-{node_id} rejoined as SECONDARY and synced from new primary.")


# ─────────────────────────────────────────────
# Real MongoDB connection
# ─────────────────────────────────────────────
def run_real_mongo():
    """Try to connect to actual MongoDB replica set."""
    print("  Attempting real MongoDB replica set connection...")
    try:
        # Replica set URI — adjust rs name as needed
        uri = "mongodb://localhost:27017,localhost:27018,localhost:27019/?replicaSet=rs0"
        client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        client.admin.command("ismaster")
        db = client["ecommerce"]
        col = db["orders"]

        print("  ✅ Connected to real MongoDB Replica Set!")

        # Write to primary
        doc = {"product": "Laptop", "price": 1200, "qty": 1, "customer": "Alice"}
        result = col.insert_one(doc)
        print(f"  ✅ Inserted order: {result.inserted_id}")

        # Read from secondary
        col_sec = db.get_collection("orders",
                                    read_preference=ReadPreference.SECONDARY_PREFERRED)
        count = col_sec.count_documents({})
        print(f"  📖 Read from secondary (SECONDARY_PREFERRED): {count} documents found.")

        # Show replica set status
        status = client.admin.command("replSetGetStatus")
        print("\n  Replica Set Members:")
        for m in status.get("members", []):
            print(f"    - {m['name']} | state: {m['stateStr']}")

        client.close()
        return True
    except Exception as e:
        print(f"  ⚠️  Real MongoDB not available ({e}). Using simulation instead.")
        return False


# ─────────────────────────────────────────────
# Demo runner
# ─────────────────────────────────────────────
def run_demo():
    print("\n" + "═" * 60)
    print("    TASK 2: MongoDB Replication & Failover Demo")
    print("═" * 60)

    # Try real MongoDB first
    if MONGO_AVAILABLE:
        real = run_real_mongo()
    else:
        real = False

    # Simulated demo (always runs for full visibility)
    print("\n" + "─" * 60)
    print("  [SIMULATION] In-Memory Replica Set")
    print("─" * 60)

    rs = SimulatedReplicaSet()

    # Step 1: Show initial status
    print("\n  Step 1 — Initial Replica Set Status:")
    rs.status()

    # Step 2: Write data
    print("\n  Step 2 — Writing 5 orders to Primary:")
    products = [
        {"product": "Laptop", "price": 1200, "customer": "Alice"},
        {"product": "Phone", "price": 800, "customer": "Bob"},
        {"product": "Tablet", "price": 600, "customer": "Carol"},
        {"product": "Monitor", "price": 400, "customer": "David"},
        {"product": "Keyboard", "price": 100, "customer": "Eve"},
    ]
    for p in products:
        rs.write(p)

    # Step 3: Read from secondary
    print("\n  Step 3 — Reading from Secondary:")
    docs = rs.read_from_secondary(0)
    print(f"  📄 {len(docs)} documents available on Secondary Node-1.")

    # Step 4: Primary failure + election
    print("\n  Step 4 — Simulating Primary Failure:")
    rs.simulate_primary_failure()
    rs.status()

    # Step 5: Write after failover
    print("\n  Step 5 — Write after failover (new primary serves request):")
    rs.write({"product": "Headphones", "price": 150, "customer": "Frank"})
    rs.status()

    # Step 6: Old primary recovers
    print("\n  Step 6 — Old Primary (Node-0) comes back online as Secondary:")
    rs.heal_old_primary(0)
    rs.status()

    print("\n  Summary:")
    print("  ┌─────────────────────────────────────────────────────┐")
    print("  │ Write preference : PRIMARY only                     │")
    print("  │ Read preference  : SECONDARY_PREFERRED              │")
    print("  │ Failover time    : ~500ms (election)                │")
    print("  │ Replication type : Asynchronous (oplog-based)       │")
    print("  │ Recovered node   : Rejoins as Secondary             │")
    print("  └─────────────────────────────────────────────────────┘")
    print("\n✔ Task 2 complete.")

    return rs


if __name__ == "__main__":
    run_demo()