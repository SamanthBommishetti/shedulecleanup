## Shedule Cleanup

# Nightly Orders Cleanup – Azure Timer-Triggered Function  
**Archives orders older than 30 days from Azure SQL → Blob Storage (NDJSON) and safely deletes them**

Runs every day at 02:00 UTC | Fully tested locally + ready for Azure

### Features
- Timer trigger (daily at 2 AM UTC)
- Archives old orders as newline-delimited JSON (NDJSON)
- Safe transactional delete (only after successful upload)
- Zero hard-coded values (container name from settings)
- Works locally with Azurite + real Azure
- Detailed logs with exact blob URL and count

### Folder Structure
shedulecleanup/
├── ArchiveOrders/
│   ├── init.py          ← Main function code
│   ├── function.json        ← Timer trigger (0 0 2 * * *)
│   └── requirements.txt     ← Python packages
├── host.json
├── local.settings.json      ← Local connection strings
├── requirements.txt
└── README.md                ← This file


### How I Executed & Tested It (Step-by-Step)

#### Step 1: Set up local environment
```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

npx azurite

func start
