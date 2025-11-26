# ArchiveOrders/__init__.py
import logging
import datetime
import json
import os
from typing import Dict, Any

import pyodbc
import azure.functions as func
from azure.storage.blob import BlobServiceClient


def row_to_dict(columns: list, row: tuple) -> Dict[str, Any]:
    """Convert pyodbc row → dict with ISO dates"""
    result = {}
    for column, value in zip(columns, row):
        if isinstance(value, (datetime.datetime, datetime.date)):
            value = value.isoformat()
        result[column[0]] = value
    return result


def main(mytimer: func.TimerRequest) -> None:
    utc_now = datetime.datetime.now(datetime.timezone.utc)
    logging.info(f"Nightly cleanup started → {utc_now.isoformat()} UTC")

    # Read settings (works locally + Azure)
    sql_conn_str     = os.getenv("SQL_CONNECTION_STRING")
    storage_conn_str = os.getenv("STORAGE_CONNECTION_STRING", "UseDevelopmentStorage=true")
    container_name   = os.getenv("ARCHIVE_CONTAINER", "archive")

    if not sql_conn_str:
        logging.error("Missing SQL_CONNECTION_STRING in settings")
        return

    cutoff_date = (utc_now - datetime.timedelta(days=30)).date()
    logging.info(f"Looking for orders older than {cutoff_date}")

    blob_path = f"orders/{utc_now.year}/{utc_now.month:02d}/{utc_now.day:02d}/orders_{utc_now.strftime('%Y%m%d_%H%M%S')}.ndjson"

    # Connect to Blob Storage
    blob_service = BlobServiceClient.from_connection_string(storage_conn_str)
    container_client = blob_service.get_container_client(container_name)

    # Ensure container exists (Azurite + real Azure both accept this)
    try:
        container_client.create_container()
        logging.info(f"Container '{container_name}' created or already exists")
    except Exception:
        pass  # already exists → fine

    blob_client = container_client.get_blob_client(blob_path)

    total_archived = 0
    batch_size = 1000

    try:
        # Open stream properly (this works with every version of azure-storage-blob)
        with blob_client.upload_blob(data=b"", overwrite=True) as stream:
            with pyodbc.connect(sql_conn_str) as conn:
                conn.autocommit = False
                cursor = conn.cursor()

                while True:
                    sql = f"""
                        WITH Batch AS (
                            SELECT TOP ({batch_size}) *
                            FROM dbo.Orders
                            WHERE CAST(OrderDate AS DATE) < ?
                            ORDER BY OrderId
                        )
                        DELETE FROM Batch
                        OUTPUT DELETED.*;
                    """
                    cursor.execute(sql, cutoff_date)
                    rows = cursor.fetchall()
                    if not rows:
                        break

                    columns = [col[0] for col in cursor.description]
                    for row in rows:
                        line = json.dumps(row_to_dict(columns, row), ensure_ascii=False) + "\n"
                        stream.write(line.encode("utf-8"))

                    total_archived += len(rows)
                    conn.commit()
                    logging.info(f"Archived & deleted {len(rows)} rows (total: {total_archived})")

        if total_archived > 0:
            logging.info(f"SUCCESS! {total_archived} orders archived → {blob_client.url}")
        else:
            logging.info("No old orders found — nothing to do")

    except Exception as e:
        logging.error(f"Failed: {e}", exc_info=True)
        raise