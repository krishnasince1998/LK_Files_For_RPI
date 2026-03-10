import json
import os
from datetime import datetime, timedelta
import csv

from config import (
    LOG_DIR,
    STATS_DIR,
    CAMERA_LOG_DIR,
    DATA_DIR,
    CHANNEL_1_LOG_DIR,
    CHANNEL_2_LOG_DIR,
    STATS_MAX_DIR_SIZE_BYTES,
    LOGS_MAX_DIR_SIZE_BYTES,
    DB_PATH,
)
from database_manager import DatabaseHandler


class Logger:
    stats_csv_file = None
    data_csv_file = None
    camera_log_file = None
    _last_cleanup_time = {}  # Track last cleanup time per directory
    _cleanup_interval_seconds = 300  # Run cleanup every 5 minutes
    _data_csv_file_path = None  # Store the data CSV file path
    _log_backup_days = None  # Cache log_backup_days from database

    # Data logging headers - comprehensive header with all possible columns
    @staticmethod
    def get_data_headers():
        """Comprehensive headers including all possible columns. Missing values will be padded with 0."""
        return [
            "Timestamp",
            "Channel_ID",
            "Sensor_ID",
            "Frame_count",
            "Voltage",
            "Temperature",
            "status",
            "alarm_status",
            "Orientation_parameter_z",
            "Orientation_parameter_y",
            "Orientation_parameter_x",
            "Intrusion_parameter_stdd_z",
            "Intrusion_parameter_stdd_y",
            "Intrusion_parameter_stdd_x",
            "Intrusion_parameter_rstdd_z",
            "Intrusion_parameter_rstdd_y",
            "Intrusion_parameter_rstdd_x",
            "Intrusion_parameter_maxrate_z",
            "Intrusion_parameter_maxrate_y",
            "Intrusion_parameter_maxrate_x",
            "C",
            "N",
        ]

    @staticmethod
    def get_data_csv_file_path():
        """Generate data CSV file path for main.py."""
        file_path = os.path.join(
            DATA_DIR, f"LK3_Data_{datetime.now().strftime('%y%m%d_%H%M%S')}.csv"
        )
        print(f"Logging to {file_path}")
        return file_path

    @staticmethod
    def get_channel_data_csv_file_path(channel_id):
        """Generate data CSV file path for main_nr.py and main_nr_w.py."""
        log_path = CHANNEL_1_LOG_DIR if channel_id == 1 else CHANNEL_2_LOG_DIR
        file_path = os.path.join(
            log_path,
            f"LK3_Data_CH{channel_id}_{datetime.now().strftime('%y%m%d_%H%M%S')}.csv",
        )
        print(f"Logging to {file_path}")
        return file_path

    @staticmethod
    def log(title, message, device, ids):
        return json.dumps(
            {"title": title, "message": message, "device": device, "id": ids}
        )

    @staticmethod
    def flag(cut, network, master_down):
        return json.dumps({"cut": cut, "network": network, "master_down": master_down})

    @staticmethod
    def _iter_files(dir_path):
        """Yield file paths (non-recursive) safely."""
        try:
            with os.scandir(dir_path) as it:
                for entry in it:
                    try:
                        if entry.is_file(follow_symlinks=False):
                            yield entry.path
                    except Exception:
                        continue
        except FileNotFoundError:
            return
        except Exception:
            return

    @staticmethod
    def _dir_size_bytes(dir_path):
        """Return total size (bytes) of files in a directory (non-recursive)."""
        total = 0
        for p in Logger._iter_files(dir_path):
            try:
                total += os.path.getsize(p)
            except FileNotFoundError:
                continue
            except Exception:
                continue
        return total

    @staticmethod
    def _normalize_paths(paths):
        out = set()
        for p in paths or []:
            if not p:
                continue
            try:
                out.add(os.path.abspath(p))
            except Exception:
                continue
        return out

    @staticmethod
    def save_stats(stats, log_backup_days=None, storage_threshold_percent=70):
        """
        Writes stats to a CSV that rotates DAILY (so retention works even if the
        process runs for months).
        """
        os.makedirs(STATS_DIR, exist_ok=True)

        keys = list(stats.keys())
        ordered_keys = []
        if "timestamp" in stats:
            ordered_keys.append("timestamp")
        if "type" in stats:
            ordered_keys.append("type")
        for key in keys:
            if key not in ordered_keys:
                ordered_keys.append(key)

        today = datetime.now().strftime("%Y%m%d")
        desired_path = os.path.join(STATS_DIR, f"LK3_Stats_{today}.csv")

        if Logger.stats_csv_file != desired_path:
            Logger.stats_csv_file = desired_path

        Logger._cleanup_logs(
            STATS_DIR,
            log_backup_days=log_backup_days,
            max_dir_size_bytes=STATS_MAX_DIR_SIZE_BYTES,
            protect_paths=[Logger.stats_csv_file],
        )

        # Ensure stats_csv_file is set (cleanup might have set it to None)
        if Logger.stats_csv_file is None:
            Logger.stats_csv_file = desired_path

        if not os.path.exists(Logger.stats_csv_file):
            with open(Logger.stats_csv_file, mode="w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(ordered_keys)

        with open(Logger.stats_csv_file, mode="a", newline="") as file:
            writer = csv.writer(file)
            writer.writerow([stats.get(key) for key in ordered_keys])

    @staticmethod
    def save_camera_log(channel_id, username, message, log_backup_days=None):
        """
        Save camera log to CSV file with daily rotation and automatic cleanup.

        Args:
            channel_id: Channel ID
            username: Username
            message: Log message
            log_backup_days: Number of days to keep logs (optional)
        """
        os.makedirs(CAMERA_LOG_DIR, exist_ok=True)

        # Rotate log file daily
        today = datetime.now().strftime("%Y%m%d")
        desired_path = os.path.join(CAMERA_LOG_DIR, f"LK3_Camera_Logs_{today}.csv")

        if Logger.camera_log_file != desired_path:
            Logger.camera_log_file = desired_path

        headers = ["timestamp", "channel_id", "username", "message"]
        log_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        row = [log_time, channel_id, username, message]

        Logger._cleanup_logs(
            CAMERA_LOG_DIR,
            log_backup_days=log_backup_days,
            max_dir_size_bytes=LOGS_MAX_DIR_SIZE_BYTES,
            protect_paths=[Logger.camera_log_file],
        )

        if not os.path.exists(Logger.camera_log_file):
            with open(Logger.camera_log_file, mode="w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(headers)

        with open(Logger.camera_log_file, mode="a", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(row)

    @staticmethod
    def save_raw(
        channel_id,
        sensor_id,
        data,
        no_res=False,
    ):
        """
        Save raw data to CSV file. Handles row construction, headers and file path internally.

        Args:
            channel_id: Channel ID (required). Uses channel-specific directory.
            sensor_id: Sensor ID (required)
            data: Data dictionary containing sensor information
            no_res: Boolean indicating if there was no response (defaults to False)
        """
        # Get log_backup_days from database if not cached
        if Logger._log_backup_days is None:
            try:
                db = DatabaseHandler(DB_PATH)
                my_config = db.to_dict("SELECT * FROM my_config")
                Logger._log_backup_days = int(my_config.get("log_backup_days", 0) or 0)
                db.close_connection()
            except Exception as e:
                print(f"Error fetching log_backup_days from database: {e}")
                Logger._log_backup_days = 0

        # Handle empty data or no_res case
        if not isinstance(data, dict) or no_res or len(data) == 0:
            data = {}
            no_res = True

        # Build row matching comprehensive headers, padding missing values with 0
        row = [
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),  # Timestamp
            channel_id,  # Channel_ID
            sensor_id,  # Sensor_ID
            data.get("Frame_count", 0) if not no_res else 0,  # Frame_count
            data.get("Voltage", 0) if not no_res else 0,  # Voltage
            data.get("Temperature", 0) if not no_res else 0,  # Temperature
            data.get("status", 0) if not no_res else 0,  # status
            data.get("alarm_status", 0) if not no_res else 0,  # alarm_status
        ]

        # Orientation_parameter (z, y, x) - expand array or pad with 0s
        orientation = (
            data.get("Orientation_parameter", [0, 0, 0]) if not no_res else [0, 0, 0]
        )
        if isinstance(orientation, list) and len(orientation) >= 3:
            row.extend([orientation[0], orientation[1], orientation[2]])  # z, y, x
        else:
            row.extend([0, 0, 0])  # Pad with 0s

        # Intrusion_parameter_stdd (z, y, x) - expand array or pad with 0s
        stdd = (
            data.get("Intrusion_parameter_stdd", [0, 0, 0]) if not no_res else [0, 0, 0]
        )
        if isinstance(stdd, list) and len(stdd) >= 3:
            row.extend([stdd[0], stdd[1], stdd[2]])  # z, y, x
        else:
            row.extend([0, 0, 0])  # Pad with 0s

        # Intrusion_parameter_rstdd (z, y, x) - expand array or pad with 0s
        rstdd = (
            data.get("Intrusion_parameter_rstdd", [0, 0, 0])
            if not no_res
            else [0, 0, 0]
        )
        if isinstance(rstdd, list) and len(rstdd) >= 3:
            row.extend([rstdd[0], rstdd[1], rstdd[2]])  # z, y, x
        else:
            row.extend([0, 0, 0])  # Pad with 0s

        # Intrusion_parameter_maxrate (z, y, x) - expand array or pad with 0s
        maxrate = (
            data.get("Intrusion_parameter_maxrate", [0, 0, 0])
            if not no_res
            else [0, 0, 0]
        )
        if isinstance(maxrate, list) and len(maxrate) >= 3:
            row.extend([maxrate[0], maxrate[1], maxrate[2]])  # z, y, x
        else:
            row.extend([0, 0, 0])  # Pad with 0s

        # Weldsense fields (C, N)
        c_data = data.get("C", [0, 0]) if not no_res else [0, 0]
        n_data = data.get("N", [0, 0, 0, 0]) if not no_res else [0, 0, 0, 0]
        row.extend(
            [
                str(c_data) if isinstance(c_data, list) else str(c_data),  # C
                str(n_data) if isinstance(n_data, list) else str(n_data),  # N
            ]
        )

        # Get headers
        headers = Logger.get_data_headers()

        # Get or create file path based on channel_id
        if Logger._data_csv_file_path is None:
            Logger._data_csv_file_path = Logger.get_channel_data_csv_file_path(
                channel_id
            )

        csv_path = Logger._data_csv_file_path
        directory = os.path.dirname(csv_path)
        os.makedirs(directory, exist_ok=True)

        cap = None
        if os.path.abspath(directory) == os.path.abspath(STATS_DIR):
            cap = STATS_MAX_DIR_SIZE_BYTES
        elif os.path.abspath(directory) == os.path.abspath(LOG_DIR):
            cap = LOGS_MAX_DIR_SIZE_BYTES

        Logger._cleanup_logs(
            directory,
            log_backup_days=Logger._log_backup_days,
            max_dir_size_bytes=cap,
            protect_paths=[csv_path],
        )

        if not os.path.exists(csv_path):
            with open(csv_path, mode="w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(headers)

        with open(csv_path, mode="a", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(row)

    @staticmethod
    def _cleanup_logs(
        dir_path,
        log_backup_days=None,
        max_dir_size_bytes=None,
        protect_paths=None,
    ):
        try:
            if not os.path.isdir(dir_path):
                return

            # ✅ Use absolute path as throttle key
            dir_key = os.path.abspath(dir_path)

            now = datetime.now().timestamp()
            last_cleanup = Logger._last_cleanup_time.get(dir_key, 0)
            if now - last_cleanup < Logger._cleanup_interval_seconds:
                return
            Logger._last_cleanup_time[dir_key] = now

            protect = Logger._normalize_paths(protect_paths)

            files = []
            for p in Logger._iter_files(dir_path):
                ap = os.path.abspath(p)
                if ap in protect:
                    continue
                files.append(ap)

            if log_backup_days and log_backup_days > 0:
                cutoff_ts = (
                    datetime.now() - timedelta(days=log_backup_days)
                ).timestamp()
                for p in list(files):
                    try:
                        if os.path.getmtime(p) < cutoff_ts:
                            try:
                                os.remove(p)
                            except Exception:
                                pass
                    except FileNotFoundError:
                        pass
                    except Exception:
                        pass

                files = [p for p in files if os.path.exists(p)]

            if max_dir_size_bytes and max_dir_size_bytes > 0:
                current_size = Logger._dir_size_bytes(dir_path)

                if current_size > max_dir_size_bytes:
                    candidates = []
                    for p in files:
                        try:
                            mtime = os.path.getmtime(p)
                            size = os.path.getsize(p)
                            candidates.append((mtime, p, size))
                        except FileNotFoundError:
                            continue
                        except Exception:
                            continue

                    for _, p, size in sorted(candidates, key=lambda x: x[0]):
                        if current_size <= max_dir_size_bytes:
                            break
                        try:
                            os.remove(p)
                            current_size -= size
                        except Exception:
                            continue

            # Only reset stats_csv_file if it's not in protect_paths (i.e., it was deleted)
            if (
                os.path.abspath(dir_path) == os.path.abspath(STATS_DIR)
                and Logger.stats_csv_file
                and not os.path.exists(Logger.stats_csv_file)
            ):
                # Check if the file is in protect_paths - if so, don't reset it (it might be created soon)
                stats_file_abs = os.path.abspath(Logger.stats_csv_file)
                if stats_file_abs not in protect:
                    Logger.stats_csv_file = None

        except Exception as e:
            print(f"Log cleanup failed in {dir_path}: {e}")
