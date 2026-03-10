import json
import numpy as np
from typing import Dict, List, Any, Optional, Callable
import logging

class SensorAlarmEvaluator:
    """
    A class to evaluate sensor alarms and process sensor data without time delays.
    """
    
    def __init__(self, sensor_flags: List[int], logger: Optional[logging.Logger] = None):
        """
        Initialize the evaluator with sensor flags.
        
        Args:
            sensor_flags: List of sensor IDs to process
            logger: Optional logger instance
        """
        self.sensor_flags = sensor_flags
        self.logger = logger or self._setup_default_logger()
    
    def _setup_default_logger(self) -> logging.Logger:
        """Setup default logger if none provided."""
        logger = logging.getLogger('SensorAlarmEvaluator')
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        return logger
    
    def evaluate_sensor_data(self, sensor_data: Dict[str, Any], 
                           callback: Optional[Callable] = None) -> List[Dict[str, Any]]:
        """
        Main function to evaluate sensor data for alarms.
        
        Args:
            sensor_data: Dictionary containing sensor data
            callback: Optional callback function to handle results
            
        Returns:
            List of processed alarm data
        """
        try:
            # Extract sensor data from the input
            sensors = sensor_data.get('sensor_data', {})
            if not isinstance(sensors, dict):
                self.logger.error(f"Invalid sensor data format: {sensors}")
                return []
            
            # Detect alarmed sensors
            alarmed_sensors = self._detect_alarmed_sensors(sensors)
            
            if not alarmed_sensors:
                self.logger.info("No alarms detected")
                return []
            
            self.logger.info(f"Total alarms detected: {len(alarmed_sensors)}")
            
            # Process the alarmed sensors immediately
            result = self._process_alarmed_sensors(alarmed_sensors)
            
            # Execute callback if provided
            if callback:
                callback(result)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error evaluating sensor data: {str(e)}")
            return []
    
    def _detect_alarmed_sensors(self, sensor_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Detect sensors with alarm status.
        
        Args:
            sensor_data: Dictionary of sensor data
            
        Returns:
            List of alarmed sensors
        """
        alarmed_sensors = []
        
        for sensor_id, sensor_info in sensor_data.items():
            if sensor_info.get('alarm_status'):
                alarmed_sensors.append({sensor_id: sensor_info})
                self.logger.info(f"Alarmed sensor detected: {sensor_id}")
        
        return alarmed_sensors
    
    def _process_alarmed_sensors(self, alarmed_sensors: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Process the alarmed sensors data.
        
        Args:
            alarmed_sensors: List of alarmed sensor data
            
        Returns:
            Processed sensor data
        """
        # Flatten the sensor data
        all_sensor_data = [sensor for group in [alarmed_sensors] for sensor in group]
        
        # Create sensor data dictionary
        sensor_data_dict = {
            str(list(sensor.keys())[0]): list(sensor.values())[0]
            for sensor in all_sensor_data if isinstance(sensor, dict)
        }
        
        # Group sensors
        groups = self._group_sensors(all_sensor_data)
        
        # Process each group
        return self._process_each_group(sensor_data_dict, groups)
    
    def _group_sensors(self, sensor_data: List[Dict[str, Any]]) -> List[List[int]]:
        """
        Group sensors based on predefined sequence.
        
        Args:
            sensor_data: List of sensor data dictionaries
            
        Returns:
            List of sensor groups
        """
        sensor_numbers = {
            int(list(sensor.keys())[0]) 
            for sensor in sensor_data 
            if isinstance(sensor, dict)
        }
        
        groups = []
        current_group = []
        
        for sensor in self.sensor_flags:
            if sensor in sensor_numbers:
                if (not current_group or 
                    self.sensor_flags.index(sensor) == self.sensor_flags.index(current_group[-1]) + 1):
                    current_group.append(sensor)
                else:
                    groups.append(current_group)
                    current_group = [sensor]
        
        if current_group:
            groups.append(current_group)
        
        self.logger.info(f"Grouped sensors: {groups}")
        return groups
    
    def _process_each_group(self, sensor_data: Dict[str, Any], 
                          groups: List[List[int]]) -> List[Dict[str, Any]]:
        """
        Process each group of sensors separately.
        
        Args:
            sensor_data: Dictionary of sensor data
            groups: List of sensor groups
            
        Returns:
            List of processed results
        """
        grouped_results = []
        
        for group in groups:
            group_data = []
            for sensor_id in group:
                sensor_id_str = str(sensor_id)
                if sensor_id_str in sensor_data:
                    group_data.append({sensor_id_str: sensor_data[sensor_id_str]})
            
            # Process the group data
            result = self._compare_sensors(group_data)
            grouped_results.extend(result)
        
        return grouped_results
    
    def _compare_sensors(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Compare sensor data to identify highest averages.
        
        Args:
            data: List of sensor data dictionaries
            
        Returns:
            List of sensors with highest averages
        """
        highest_avg_stdd = -float('inf')
        highest_avg_maxrate = -float('inf')
        highest_avg_sensors = []
        sensor_ids_set = set()
        
        for sensor_group in data:
            for sensor_id, sensor_values in sensor_group.items():
                try:
                    stdd = sensor_values.get('Intrusion_parameter_stdd', [])
                    maxrate = sensor_values.get('Intrusion_parameter_maxrate', [])
                    
                    if not stdd or not maxrate:
                        continue
                    
                    avg_stdd = np.mean(stdd)
                    avg_maxrate = np.mean(maxrate)
                    
                    # Check for highest stdd
                    if avg_stdd > highest_avg_stdd:
                        highest_avg_stdd = avg_stdd
                        highest_avg_sensors = [{sensor_id: sensor_values}]
                        sensor_ids_set = {sensor_id}
                    elif avg_stdd == highest_avg_stdd and sensor_id not in sensor_ids_set:
                        highest_avg_sensors.append({sensor_id: sensor_values})
                        sensor_ids_set.add(sensor_id)
                    
                    # Check for highest maxrate
                    if avg_maxrate > highest_avg_maxrate:
                        highest_avg_maxrate = avg_maxrate
                        if sensor_id not in sensor_ids_set:
                            highest_avg_sensors.append({sensor_id: sensor_values})
                            sensor_ids_set.add(sensor_id)
                    elif avg_maxrate == highest_avg_maxrate and sensor_id not in sensor_ids_set:
                        highest_avg_sensors.append({sensor_id: sensor_values})
                        sensor_ids_set.add(sensor_id)
                        
                except (TypeError, ValueError) as e:
                    self.logger.warning(f"Error processing sensor {sensor_id}: {str(e)}")
                    continue
        
        return highest_avg_sensors


# Convenience function for simple usage
def evaluate_sensor_alarms(sensor_data: Dict[str, Any], 
                          sensor_flags: List[int],
                          callback: Optional[Callable] = None,
                          logger: Optional[logging.Logger] = None) -> List[Dict[str, Any]]:
    """
    Convenience function to evaluate sensor alarms.
    
    Args:
        sensor_data: Dictionary containing sensor data
        sensor_flags: List of sensor IDs to process
        callback: Optional callback function to handle results
        logger: Optional logger instance
        
    Returns:
        List of processed alarm data
    """
    evaluator = SensorAlarmEvaluator(sensor_flags, logger)
    return evaluator.evaluate_sensor_data(sensor_data, callback)


# Example usage
if __name__ == "__main__":
    # Example sensor data
    
    sensor_flags = [31, 32, 33, 34, 35, 36, 37, 38]
    
    # Method 1: Using the class
    evaluator = SensorAlarmEvaluator(sensor_flags)
    result = evaluator.evaluate_sensor_data(sample_data)
    print("Result:", result)
    
    # Method 2: Using the convenience function
    def handle_result(result):
        print("Callback received:", result)
    
    result = evaluate_sensor_alarms(sample_data, sensor_flags, callback=handle_result)