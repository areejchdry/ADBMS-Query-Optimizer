# ADBMS Open-Ended Lab
### Advanced Database Management Systems — E-Commerce Infrastructure Upgrade

---

## Project Structure

```
ADBMS_Lab/
├── main_gui.py                  ← Launch this to run the full GUI
├── task1_cap.py                 ← CAP Theorem simulation
├── task2_mongo_replica.py       ← MongoDB replica set demo
├── task3_indexing.py            ← B+Tree vs Hash index benchmark
├── task4_query_optimization.py  ← Query optimization (before/after)
├── task5_concurrency.py         ← Concurrency control simulation
├── task6_mining.py              ← Star schema + Apriori + Decision Tree
├── requirements.txt             ← Python dependencies
├── README.md                    ← This file
└── Report.md                    ← Full lab report
```

---

## Quick Start

### 1. Install Python (3.9+)
Download from https://python.org

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

> **Note:** `tkinter` is built into Python on Windows and macOS.  
> On Ubuntu/Debian: `sudo apt-get install python3-tk`

### 3. (Optional) MongoDB for Task 2
- Download from https://www.mongodb.com/try/download/community
- For replica set, start 3 mongod instances on ports 27017, 27018, 27019
- **Task 2 fully works without MongoDB** using the built-in simulation

### 4. Run the GUI
```bash
python main_gui.py
```

### 5. Or run individual tasks
```bash
python task1_cap.py
python task2_mongo_replica.py
python task3_indexing.py
python task4_query_optimization.py
python task5_concurrency.py
python task6_mining.py
```

---

## Task Overview

| Task | Concept | Key Output |
|------|---------|------------|
| 1 | CAP Theorem | CA / CP / AP system behavior during partition |
| 2 | MongoDB Replication | Failover, election, read from secondary |
| 3 | Indexing | B+Tree vs Hash, 1M records, timing chart |
| 4 | Query Optimization | 3x+ speedup with indexes + CTEs |
| 5 | Concurrency Control | Locks, deadlock detection, timestamp ordering |
| 6 | Data Warehousing | Star schema, Apriori rules, Decision Tree |

---

## Optional Enhancements

```bash
pip install Pillow          # enables inline chart display in GUI
pip install mlxtend         # enables real Apriori algorithm
pip install scikit-learn    # enables real Decision Tree
pip install pandas numpy    # required by mlxtend
```

---

## MongoDB Replica Set Setup (Advanced)

```bash
# Terminal 1
mongod --replSet rs0 --port 27017 --dbpath /tmp/rs0 --bind_ip localhost

# Terminal 2
mongod --replSet rs0 --port 27018 --dbpath /tmp/rs1 --bind_ip localhost

# Terminal 3
mongod --replSet rs0 --port 27019 --dbpath /tmp/rs2 --bind_ip localhost

# Initiate replica set
mongosh --port 27017
> rs.initiate({
    _id: "rs0",
    members: [
      {_id: 0, host: "localhost:27017"},
      {_id: 1, host: "localhost:27018"},
      {_id: 2, host: "localhost:27019"}
    ]
  })
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError: tkinter` | `sudo apt-get install python3-tk` |
| `ModuleNotFoundError: pymongo` | `pip install pymongo` |
| Chart not shown in GUI | `pip install Pillow` |
| Task 3 very slow | Normal — inserting 1M records. Wait ~60s |
| MongoDB connection refused | Task 2 simulation still runs without it |