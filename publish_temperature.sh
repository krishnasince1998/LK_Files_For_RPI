#!/bin/bash

get_cpu_temp() {
    cpu_temp=$(vcgencmd measure_temp | cut -d "=" -f2 | cut -d "'" -f1)
    echo "$cpu_temp"
}

publish_temp_to_mqtt() {
    temp=$(get_cpu_temp)
    mosquitto_pub -h "192.168.2.187" -p 1883 -t "Master/Temperature" -m "$temp" -i "temp"
}

while true; do
    publish_temp_to_mqtt || echo "Failed to publish temperature to MQTT" >&2
    sleep 30
done &
