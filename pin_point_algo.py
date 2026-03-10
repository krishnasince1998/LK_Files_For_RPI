import json
import numpy as np
from typing import Dict, List, Any, Optional
import logging
from copy import deepcopy


class SensorAlarmPriorityFilter:
    """
    A class to filter sensor alarms, keeping only the highest priority sensors 
    with alarm_status=True and setting others to False.
    """

    def __init__(self, sensor_flags: List[int], channel_id: int, logger: Optional[logging.Logger] = None):
        """
        Initialize the filter with sensor flags and channel ID.

        Args:
            sensor_flags: List of sensor IDs to process in sequence
            channel_id: Channel ID for this sensor group
            logger: Optional logger instance
        """
        self.sensor_flags = sensor_flags
        self.channel_id = channel_id
        self.logger = logger or self._setup_default_logger()

    def _setup_default_logger(self) -> logging.Logger:
        """Setup default logger if none provided."""
        logger = logging.getLogger(
            f'SensorAlarmPriorityFilter_CH{self.channel_id}')
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        return logger

    def filter_alarm_priorities(self, sensor_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main function to filter sensor alarms based on priority.

        Args:
            sensor_data: Dictionary containing sensor data

        Returns:
            Modified sensor data with alarm_status updated based on priorities
        """
        try:
            # Deep copy to avoid modifying original data
            filtered_data = deepcopy(sensor_data)

            # Extract sensor data from the input
            sensors = filtered_data.get('sensor_data', {})
            if not isinstance(sensors, dict):
                self.logger.error(f"Invalid sensor data format")
                return sensor_data

            # Get only alarmed sensors
            alarmed_sensors = self._get_alarmed_sensors(sensors)

            # print("\nAlarmed sensors before filtering:",
            #       alarmed_sensors)  # Debug output

            if not alarmed_sensors:
                self.logger.info("No alarms detected")
                return filtered_data

            self.logger.info(
                f"Channel {self.channel_id}: Total alarms detected: {len(alarmed_sensors)}")

            # Group the alarmed sensors
            groups = self._group_sensors(list(alarmed_sensors.keys()))

            print(f"\nGroups formed: {groups}")  # Debug output

            # Process each group and update alarm statuses
            for i, group in enumerate(groups):
                self.logger.info(
                    f"Channel {self.channel_id}: Processing group {i+1}/{len(groups)}: {group}")
                self._process_group_priorities(sensors, group)

            self.logger.info(
                f"Channel {self.channel_id}: Alarm priorities filtered successfully")

            # print(f"\n\nFiltered sensor data: {filtered_data}")  # Debug output
            return filtered_data

        except Exception as e:
            self.logger.error(f"Error filtering alarm priorities: {str(e)}")
            return sensor_data

    def _get_alarmed_sensors(self, sensors: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get only sensors with alarm_status = True.

        Args:
            sensors: Dictionary of all sensor data

        Returns:
            Dictionary of only alarmed sensors
        """
        alarmed = {}
        for sensor_id, sensor_info in sensors.items():
            if sensor_info.get('alarm_status', False):
                alarmed[sensor_id] = sensor_info
                self.logger.debug(
                    f"Channel {self.channel_id}: Alarmed sensor found: {sensor_id}")

        # print(f" Alarmed sensors: {alarmed}")  # Debug output

        return alarmed

    def _group_sensors(self, alarmed_sensor_ids: List[str]) -> List[List[str]]:
        """
        Group sensors based on predefined sequence.

        Args:
            alarmed_sensor_ids: List of alarmed sensor IDs

        Returns:
            List of sensor groups
        """
        # Convert to integers for comparison with sensor_flags
        alarmed_numbers = {int(sensor_id) for sensor_id in alarmed_sensor_ids}

        groups = []
        current_group = []

        for sensor in self.sensor_flags:
            if sensor in alarmed_numbers:
                if (not current_group or
                        self.sensor_flags.index(sensor) == self.sensor_flags.index(int(current_group[-1])) + 1):
                    current_group.append(str(sensor))
                else:
                    if current_group:
                        groups.append(current_group)
                    current_group = [str(sensor)]

        if current_group:
            groups.append(current_group)

        print(f" Formed groups: {groups}")  # Debug output

        self.logger.info(
            f"Channel {self.channel_id}: Sensor groups formed: {groups}")
        return groups

    def _process_group_priorities(self, sensors: Dict[str, Any], group: List[str]) -> None:
        """
        Process a group of sensors to determine the highest priority ones.
        Sets alarm_status=False for lower priority sensors.

        Args:
            sensors: Dictionary of all sensor data (modified in place)
            group: List of sensor IDs in the group
        """
        if len(group) <= 1:
            # No need to compare if only one sensor in group
            self.logger.info(
                f"Channel {self.channel_id}: Group {group} has only one sensor, keeping alarm_status=True")
            return

        self.logger.info(
            f"Channel {self.channel_id}: Processing group {group} with {len(group)} sensors")

        highest_priority_sensors = self._find_highest_priority_sensors(
            sensors, group)

        if not highest_priority_sensors:
            self.logger.warning(
                f"Channel {self.channel_id}: No highest priority sensors found in group {group}")
            return

        # Set alarm_status to False for all sensors in group first
        for sensor_id in group:
            sensors[sensor_id]['alarm_status'] = False

        # Set alarm_status to True only for highest priority sensors
        for sensor_id in highest_priority_sensors:
            sensors[sensor_id]['alarm_status'] = True
            self.logger.info(
                f"Channel {self.channel_id}: Sensor {sensor_id} kept as highest priority in group {group}")

        # Log sensors that were deprioritized
        deprioritized = set(group) - set(highest_priority_sensors)
        for sensor_id in deprioritized:
            self.logger.info(
                f"Channel {self.channel_id}: Sensor {sensor_id} alarm_status changed to False (lower priority)")

        self.logger.info(
            f"Channel {self.channel_id}: Group {group} processed - "
            f"Active: {highest_priority_sensors}, Deactivated: {list(deprioritized)}")

    def _find_highest_priority_sensors(self, sensors: Dict[str, Any],
                                       group: List[str]) -> List[str]:
        """
        Find sensors with highest priority based on intrusion parameters.

        Logic:
        - Find the sensor with highest stdd value
        - Find the sensor with highest maxrate value  
        - If same sensor has both highest values, return only that sensor
        - If different sensors have the highest values, return both sensors
        - All other sensors in the group get alarm_status=False

        Args:
            sensors: Dictionary of sensor data
            group: List of sensor IDs to compare

        Returns:
            List of sensor IDs with highest priority
        """
        sensor_scores = {}

        # Calculate scores for each sensor
        for sensor_id in group:
            sensor_data = sensors.get(sensor_id, {})

            try:
                stdd = sensor_data.get('Intrusion_parameter_stdd', [])
                maxrate = sensor_data.get('Intrusion_parameter_maxrate', [])

                if not stdd or not maxrate:
                    self.logger.warning(
                        f"Channel {self.channel_id}: Sensor {sensor_id} missing intrusion parameters")
                    sensor_scores[sensor_id] = (0.0, 0.0)  # Default low score
                    continue

                avg_stdd = float(np.mean(stdd))
                avg_maxrate = float(np.mean(maxrate))

                sensor_scores[sensor_id] = (avg_stdd, avg_maxrate)
                self.logger.debug(
                    f"Channel {self.channel_id}: Sensor {sensor_id} scores - STDD: {avg_stdd:.3f}, MaxRate: {avg_maxrate:.3f}")

            except (TypeError, ValueError, KeyError) as e:
                self.logger.warning(
                    f"Channel {self.channel_id}: Error calculating scores for sensor {sensor_id}: {str(e)}")
                sensor_scores[sensor_id] = (0.0, 0.0)

        if not sensor_scores:
            return []

        # Find maximum values across all sensors in the group
        max_stdd = max(score[0] for score in sensor_scores.values())
        max_maxrate = max(score[1] for score in sensor_scores.values())

        # Find sensors with the highest stdd
        highest_stdd_sensors = [
            sensor_id for sensor_id, (stdd, _) in sensor_scores.items()
            if stdd == max_stdd
        ]

        # Find sensors with the highest maxrate
        highest_maxrate_sensors = [
            sensor_id for sensor_id, (_, maxrate) in sensor_scores.items()
            if maxrate == max_maxrate
        ]

        # Combine both lists and remove duplicates
        highest_priority = list(
            set(highest_stdd_sensors + highest_maxrate_sensors))

        # Log the selection logic
        self.logger.info(
            f"Channel {self.channel_id}: Group {group} - Max STDD: {max_stdd:.3f} (sensors: {highest_stdd_sensors}), "
            f"Max MaxRate: {max_maxrate:.3f} (sensors: {highest_maxrate_sensors})")
        self.logger.info(
            f"Channel {self.channel_id}: Selected highest priority sensors: {highest_priority}")

        return highest_priority


def filter_sensor_alarm_priorities(sensor_data: Dict[str, Any],
                                   sensor_flags: List[int],
                                   channel_id: int,
                                   logger: Optional[logging.Logger] = None) -> Dict[str, Any]:
    """
    Convenience function to filter sensor alarm priorities.

    Args:
        sensor_data: Dictionary containing sensor data with alarm_status fields
        sensor_flags: List of sensor IDs in processing sequence
        channel_id: Channel ID for this sensor group
        logger: Optional logger instance

    Returns:
        Modified sensor data with updated alarm_status values
    """
    filter_obj = SensorAlarmPriorityFilter(sensor_flags, channel_id, logger)
    return filter_obj.filter_alarm_priorities(sensor_data)


# Example usage and testing
if __name__ == "__main__":
    pass  # Demo data removed for production use
