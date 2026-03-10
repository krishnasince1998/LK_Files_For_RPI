import json
from datetime import datetime
import subprocess
import psutil
import time
from mqtt_manager import MQTT_Handler, MQTT_Topic
from database_manager import DatabaseHandler
from logger import Logger
from config import DB_PATH


def get_throttled():
    """Get Raspberry Pi undervoltage / throttling status using vcgencmd."""
    try:
        out = subprocess.run(
            ["vcgencmd", "get_throttled"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()  # e.g. "throttled=0x0" or "throttled=0x50005"

        hex_val = out.split("=")[1]
        val = int(hex_val, 16)

        undervoltage_now = bool(val & (1 << 0))
        throttled_now = bool(val & (1 << 2))

        return {
            "undervoltage_now": undervoltage_now,
            "throttled_now": throttled_now,
        }
    except Exception as e:
        print(f"Error getting throttled state: {e}")
        return {
            "undervoltage_now": None,
            "throttled_now": None,
        }


def get_system_stats():
    """Get minimal system statistics in one function."""
    try:
        # CPU temperature
        temp_output = subprocess.run(
            ["vcgencmd", "measure_temp"],
            capture_output=True,
            text=True,
            check=True,
        )
        temperature = float(temp_output.stdout.strip().split("=")[1].split("'")[0])

        # CPU usage (overall)
        cpu_usage = psutil.cpu_percent(interval=1)

        # Memory usage (percent)
        vm = psutil.virtual_memory()
        mem_percent = vm.percent

        # Disk usage (root filesystem) in percent
        disk = psutil.disk_usage("/")
        disk_percent = disk.percent

        # Throttling / undervoltage info
        throttling = get_throttled()

        return {
            "timestamp": datetime.now().isoformat(),
            "temperature": temperature,
            "cpu_usage": cpu_usage,
            "mem_percent": mem_percent,
            "disk_percent": disk_percent,
            "undervoltage_now": throttling["undervoltage_now"],
            "throttled_now": throttling["throttled_now"],
        }

    except Exception as e:
        print(f"Error getting system stats: {e}")
        return None


def main():
    # Get configuration from database
    db = DatabaseHandler(DB_PATH)
    config = db.to_dict("SELECT * FROM my_config")
    db.close_connection()

    try:
        log_backup_days = int(config.get("log_backup_days", 0) or 0)
    except Exception:
        log_backup_days = 0

    # Setup MQTT client
    mqtt = MQTT_Handler(
        "0.0.0.0",
        config["mqtt_port"],
        "a1fence",
        "A1Fence@123",
        client_id=f"Stats_{config['id']}",
    )
    mqtt.connect()

    displayed_keys = False

    # Main monitoring loop
    while True:
        stats = get_system_stats()

        if stats:
            # Print header once
            if not displayed_keys:
                displayed_keys = True
                print(
                    "{:<26} {:<12} {:<10} {:<12} {:<12} {:<16} {:<14}".format(
                        "timestamp",
                        "temperature",
                        "cpu_usage",
                        "mem_percent",
                        "disk_percent",
                        "undervoltage_now",
                        "throttled_now",
                    )
                )

            # Print aligned row
            print(
                "{:<26} {:<12} {:<10} {:<12} {:<12} {:<16} {:<14}".format(
                    stats["timestamp"],
                    stats["temperature"],
                    stats["cpu_usage"],
                    stats["mem_percent"],
                    stats["disk_percent"],
                    stats["undervoltage_now"],
                    stats["throttled_now"],
                )
            )

            # Publish full stats
            mqtt.publish(MQTT_Topic.Kore.STATS, json.dumps(stats))

            # Log to CSV (expects a dict)
            Logger.save_stats(
                stats, log_backup_days=log_backup_days, storage_threshold_percent=70
            )
        else:
            print("Error getting system stats.")

        time.sleep(10)


if __name__ == "__main__":
    main()
