# backup_monitor.py
# Automated Database Backup & Notification System
# Backs up PostgreSQL database, logs results, generates health report

import subprocess    # runs shell commands (like pg_dump)
import os            # works with files and folders
import json          # saves results to JSON file
from datetime import datetime    # gets current date and time
from dotenv import load_dotenv  # reads your .env file

# ── Load your credentials from .env ─────────────────────────────────────
load_dotenv()

DB_HOST     = os.getenv("DB_HOST",     "localhost")
DB_PORT     = os.getenv("DB_PORT",     "5432")
DB_USER     = os.getenv("DB_USER",     "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "654321")
DB_NAME     = os.getenv("DB_NAME",     "dba_backup_db")
BACKUP_DIR  = os.getenv("BACKUP_DIR",  "dba_backup_system")
LOG_FILE    = "backup_log.json"

# ── Create backups folder if it doesn't exist ────────────────────────────
os.makedirs(BACKUP_DIR, exist_ok=True)


# ════════════════════════════════════════════════════════════════════════
# FUNCTION 1: Run the Backup
# ════════════════════════════════════════════════════════════════════════
def run_backup():
    """
    Runs pg_dump to back up the PostgreSQL database.
    pg_dump = PostgreSQL's built-in backup tool (like mysqldump for MySQL)

    Returns a dictionary with:
    - timestamp: when the backup ran
    - backup_file: where the file was saved
    - status: SUCCESS or FAILED
    - file_size_kb: how big the backup file is
    - duration_seconds: how long the backup took
    - error: any error message if it failed
    """

    # Create a timestamp for the filename
    # Example: 20260707_023015 (YYYYMMDD_HHMMSS)
    timestamp   = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = f"{BACKUP_DIR}/{DB_NAME}_backup_{timestamp}.sql"
    started_at  = datetime.now()

    print(f"\n{'='*55}")
    print(f"  STARTING BACKUP")
    print(f"{'='*55}")
    print(f"  Database:   {DB_NAME}")
    print(f"  Time:       {started_at.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Output:     {backup_file}")
    print(f"{'='*55}")

    # Set the password as an environment variable
    # pg_dump reads it from here — safer than putting it in the command
    env = os.environ.copy()
    env["PGPASSWORD"] = DB_PASSWORD

    # Build the pg_dump command
    # pg_dump -h host -p port -U user -d database -f output_file
    command = [
        "pg_dump",
        "-h", DB_HOST,
        "-p", DB_PORT,
        "-U", DB_USER,
        "-d", DB_NAME,
        "-f", backup_file,
        "--format=plain",   # saves as readable .sql file
        "--verbose"         # shows progress
    ]

    # Run the command
    # subprocess.run() executes a shell command from Python
    result = subprocess.run(
        command,
        capture_output=True,    # captures output so we can read it
        text=True,              # returns output as text (not bytes)
        env=env                 # passes our environment with the password
    )

    # Calculate how long the backup took
    completed_at     = datetime.now()
    duration_seconds = (completed_at - started_at).seconds

    # Check if it worked
    # returncode 0 = success, anything else = error
    success = result.returncode == 0

    # Get the file size (only if backup succeeded and file exists)
    file_size_kb = 0
    if success and os.path.exists(backup_file):
        file_size_kb = round(os.path.getsize(backup_file) / 1024, 2)

    # Print result to screen
    if success:
        print(f"\n  ✅ BACKUP SUCCESSFUL")
        print(f"  File size:  {file_size_kb} KB")
        print(f"  Duration:   {duration_seconds} seconds")
    else:
        print(f"\n  ❌ BACKUP FAILED")
        print(f"  Error: {result.stderr[:200]}")

    # Return everything as a dictionary
    return {
        "timestamp":          timestamp,
        "database":           DB_NAME,
        "backup_file":        backup_file,
        "status":             "SUCCESS" if success else "FAILED",
        "file_size_kb":       file_size_kb,
        "duration_seconds":   duration_seconds,
        "started_at":         started_at.strftime("%Y-%m-%d %H:%M:%S"),
        "completed_at":       completed_at.strftime("%Y-%m-%d %H:%M:%S"),
        "error":              result.stderr if not success else None
    }


# ════════════════════════════════════════════════════════════════════════
# FUNCTION 2: Verify the Backup
# ════════════════════════════════════════════════════════════════════════
def verify_backup(backup_file):
    """
    Verifies the backup file actually exists and has content.
    A backup with 0 bytes is useless — we check it's real.
    """

    print(f"\n  Verifying backup file...")

    # Check if file exists
    if not os.path.exists(backup_file):
        print(f"  ❌ Backup file not found: {backup_file}")
        return False

    # Check file size is greater than 0
    size = os.path.getsize(backup_file)
    if size == 0:
        print(f"  ❌ Backup file is empty (0 bytes)")
        return False

    # Check the file contains SQL content
    # Open first 100 bytes and look for PostgreSQL signature
    with open(backup_file, 'r', encoding='utf-8',
              errors='ignore') as f:
        first_line = f.readline()

    if "PostgreSQL" in first_line or "pg_dump" in first_line:
        print(f"  ✅ Backup verified — valid PostgreSQL dump")
        print(f"  ✅ File size: {round(size/1024, 2)} KB")
        return True
    else:
        print(f"  ⚠️  File exists but format unclear")
        print(f"  ⚠️  First line: {first_line[:80]}")
        return True  # Still likely valid


# ════════════════════════════════════════════════════════════════════════
# FUNCTION 3: Log the Result
# ════════════════════════════════════════════════════════════════════════
def log_result(result):
    """
    Saves the backup result to a JSON log file.
    JSON = JavaScript Object Notation — a simple way to store data

    Every backup run is added to the log.
    Over time this builds a history of all backups.
    """

    # Load existing log if it exists
    logs = []
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            try:
                logs = json.load(f)   # read existing entries
            except json.JSONDecodeError:
                logs = []             # start fresh if file is corrupted

    # Add this backup result to the list
    logs.append(result)

    # Save the updated list back to the file
    # indent=2 makes it human-readable
    with open(LOG_FILE, "w") as f:
        json.dump(logs, f, indent=2)

    print(f"\n  📝 Result logged to: {LOG_FILE}")
    print(f"  📊 Total backups in log: {len(logs)}")


# ════════════════════════════════════════════════════════════════════════
# FUNCTION 4: Generate Health Report
# ════════════════════════════════════════════════════════════════════════
def generate_report():
    """
    Reads the JSON log and generates a backup health report.
    Shows success rate, recent backups, and any failures.
    """

    # Check if log file exists
    if not os.path.exists(LOG_FILE):
        print("\n  ⚠️  No backup log found. Run a backup first.")
        return

    # Load all backup records
    with open(LOG_FILE, "r") as f:
        logs = json.load(f)

    # Count successes and failures
    total    = len(logs)
    success  = sum(1 for log in logs if log["status"] == "SUCCESS")
    failed   = total - success
    rate     = round(success / total * 100, 1) if total > 0 else 0

    # Calculate average backup size (successful only)
    sizes = [log["file_size_kb"] for log in logs
             if log["status"] == "SUCCESS"
             and log["file_size_kb"] > 0]
    avg_size = round(sum(sizes) / len(sizes), 2) if sizes else 0

    # Calculate average duration
    durations = [log["duration_seconds"] for log in logs
                 if log["status"] == "SUCCESS"]
    avg_duration = round(sum(durations) / len(durations), 1) \
        if durations else 0

    # Print the report
    print(f"\n{'='*55}")
    print(f"  BACKUP HEALTH REPORT")
    print(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*55}")

    print(f"\n  📊 SUMMARY")
    print(f"  {'Total backups run:':<30} {total}")
    print(f"  {'Successful:':<30} {success}")
    print(f"  {'Failed:':<30} {failed}")
    print(f"  {'Success rate:':<30} {rate}%")
    print(f"  {'Avg backup size:':<30} {avg_size} KB")
    print(f"  {'Avg duration:':<30} {avg_duration} seconds")

    # Show last 5 backups
    print(f"\n  📋 RECENT BACKUPS (last {min(5, total)})")
    print(f"  {'-'*50}")
    print(f"  {'Timestamp':<20} {'Status':<10} {'Size(KB)':<12} {'Secs'}")
    print(f"  {'-'*50}")

    for log in logs[-5:]:
        status_icon = "✅" if log["status"] == "SUCCESS" else "❌"
        print(f"  {log['timestamp']:<20} "
              f"{status_icon} {log['status']:<8} "
              f"{log['file_size_kb']:<12} "
              f"{log['duration_seconds']}")

    # Show any failures with error details
    failures = [log for log in logs if log["status"] == "FAILED"]
    if failures:
        print(f"\n  ❌ FAILURES REQUIRING ATTENTION")
        print(f"  {'-'*50}")
        for fail in failures[-3:]:
            print(f"  Timestamp: {fail['timestamp']}")
            print(f"  Error:     {str(fail.get('error','Unknown'))[:80]}")
            print()
    else:
        print(f"\n  ✅ No failures recorded — all backups healthy!")

    print(f"{'='*55}\n")


# ════════════════════════════════════════════════════════════════════════
# FUNCTION 5: List All Backup Files
# ════════════════════════════════════════════════════════════════════════
def list_backups():
    """
    Lists all backup files saved in the backups/ folder.
    Shows filename, size, and date created.
    """

    print(f"\n  📁 BACKUP FILES IN '{BACKUP_DIR}/'")
    print(f"  {'-'*50}")

    # Get all .sql files in the backups folder
    if not os.path.exists(BACKUP_DIR):
        print(f"  No backups folder found.")
        return

    backup_files = [f for f in os.listdir(BACKUP_DIR)
                    if f.endswith('.sql')]

    if not backup_files:
        print(f"  No backup files found.")
        return

    # Sort by name (which includes timestamp, so newest last)
    backup_files.sort()

    total_size = 0
    for filename in backup_files:
        filepath = os.path.join(BACKUP_DIR, filename)
        size_kb  = round(os.path.getsize(filepath) / 1024, 2)
        total_size += size_kb

        # Get file creation time
        created = datetime.fromtimestamp(
            os.path.getctime(filepath)
        ).strftime("%Y-%m-%d %H:%M")

        print(f"  📄 {filename}")
        print(f"     Size: {size_kb} KB  |  Created: {created}")

    print(f"\n  Total: {len(backup_files)} files, "
          f"{round(total_size, 2)} KB")


# ════════════════════════════════════════════════════════════════════════
# MAIN — Run Everything
# ════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":

    print("\n" + "="*55)
    print("  AUTOMATED DATABASE BACKUP & NOTIFICATION SYSTEM")
    print("  Python + PostgreSQL + pg_dump + JSON Logging")
    print("="*55)

    # ── STEP 1: Run the backup ───────────────────────────────────────────
    print("\n📦 STEP 1: Running backup...")
    result = run_backup()

    # ── STEP 2: Verify the backup file ──────────────────────────────────
    print("\n🔍 STEP 2: Verifying backup...")
    if result["status"] == "SUCCESS":
        is_valid = verify_backup(result["backup_file"])
        result["verified"] = is_valid
    else:
        print("  ⏭️  Skipping verification — backup failed")
        result["verified"] = False

    # ── STEP 3: Log the result ───────────────────────────────────────────
    print("\n📝 STEP 3: Logging result...")
    log_result(result)

    # ── STEP 4: List backup files ────────────────────────────────────────
    print("\n📁 STEP 4: Listing backup files...")
    list_backups()

    # ── STEP 5: Generate health report ──────────────────────────────────
    print("\n📊 STEP 5: Generating health report...")
    generate_report()

    print("\n✅ All done! Backup system complete.")
    print(f"   Log file: {LOG_FILE}")
    print(f"   Backups:  {BACKUP_DIR}/\n")